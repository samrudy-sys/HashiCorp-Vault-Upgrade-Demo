#!/usr/bin/env python3
"""Local Docker HashiCorp Vault 1.18.3 sandbox verification harness.

Spins up an ephemeral `hashicorp/vault:1.18.3` container in dev mode with
synthetic test data (ZERO production secrets) to verify:
  1. Server HCL config sanity & security baseline
  2. Policy ingestion via real `vault policy write` against Vault 1.18.3
  3. Live PaymentsVaultClient integration tests (KV v2, ACL policy API, AppRole
     login + least-privilege policy enforcement against Vault 1.18.3)

Always prints an explicit disclaimer of what local sandbox testing DOES and
DOES NOT verify so teams never conflate local dev-mode checks with prod readiness.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "services" / "payments-secrets-client"))

from vault_client import PaymentsVaultClient  # noqa: E402

VAULT_IMAGE = "hashicorp/vault:1.18.3"
CONTAINER_NAME = f"vault-118-sandbox-{os.getpid()}"
HOST_PORT = 18200
DEV_ROOT_TOKEN = "dev-sandbox-only-token"
VAULT_ADDR = f"http://127.0.0.1:{HOST_PORT}"


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def wait_for_vault(addr: str, timeout_s: int = 20) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{addr}/v1/sys/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError(f"Vault sandbox at {addr} did not become healthy within {timeout_s}s")


def vault_api(method: str, path: str, token: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        f"{VAULT_ADDR}{path}",
        data=data,
        headers={"X-Vault-Token": token, "Content-Type": "application/json"},
        method=method,
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body) if body else {}


def print_transparency_footer(docker_used: bool) -> None:
    print("\n" + "-" * 78)
    print("SANDBOX VERIFICATION BOUNDARY (TRANSPARENCY REPORT)")
    print("-" * 78)
    if docker_used:
        print(f"  Verified locally (ephemeral {VAULT_IMAGE} dev-mode container):")
        print("    - HCL policy syntax & ingestion via real `vault policy write`")
        print("    - KV v2 secret read/write & AppRole least-privilege policy enforcement")
        print("    - /v1/sys/policies/acl/<name> endpoint compatibility")
    else:
        print("  [--no-docker mode] Static checks only; live Vault 1.18.3 binary NOT executed.")
    print("  NOT verified locally (requires Staging / Operator execution):")
    print("    - Production Raft storage migration across sequential minor hops (1.14->1.15->1.16->1.17->1.18)")
    print("    - Cloud KMS / HSM (PKCS#11) auto-unseal & Shamir key custodian ceremonies")
    print("    - Enterprise DR / Performance Replication failover & WAL sync")
    print("    - Live Kubernetes projected JWT auth, AD/LDAP/OIDC IdPs, PKI root CAs, SIEM audit sinks")
    print("-" * 78)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Vault 1.18 upgrade in local Docker sandbox.")
    parser.add_argument("--no-docker", action="store_true", help="Skip Docker and run static client sanity check only.")
    args = parser.parse_args()

    failures: list[str] = []

    if args.no_docker or shutil.which("docker") is None:
        print("[INFO] Running in --no-docker mode (static check only).")
        client = PaymentsVaultClient(addr="https://vault.example.com:8200", token="dummy")
        if not client.verify_tls:
            failures.append("PaymentsVaultClient defaults to verify_tls=False (expected True).")
        print_transparency_footer(docker_used=False)
        if failures:
            for f in failures:
                print(f"[FAIL] {f}")
            return 1
        print("[PASS] Static checks passed (sandbox-only, Docker skipped).")
        return 0

    print(f"[1/4] Starting ephemeral {VAULT_IMAGE} sandbox container on {VAULT_ADDR} (zero prod secrets)...")
    try:
        run_cmd(
            [
                "docker",
                "run",
                "-d",
                "--rm",
                "--name",
                CONTAINER_NAME,
                "-p",
                f"{HOST_PORT}:8200",
                "-e",
                f"VAULT_DEV_ROOT_TOKEN_ID={DEV_ROOT_TOKEN}",
                "-e",
                "VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200",
                VAULT_IMAGE,
            ]
        )
        wait_for_vault(VAULT_ADDR)

        # Verify actual Vault version inside sandbox
        health = vault_api("GET", "/v1/sys/health", DEV_ROOT_TOKEN)
        print(f"      Sandbox healthy: Vault v{health.get('version')} (dev mode, local only)")

        # 2. Load every HCL policy via real `vault policy write`
        print("[2/4] Loading HCL policies into Vault 1.18.3 via `vault policy write`...")
        policies_dir = REPO_ROOT / "policies"
        for policy_file in sorted(policies_dir.glob("*.hcl")):
            policy_name = policy_file.stem
            hcl_content = policy_file.read_text(encoding="utf-8")
            proc = subprocess.run(
                [
                    "docker",
                    "exec",
                    "-i",
                    "-e",
                    "VAULT_ADDR=http://127.0.0.1:8200",
                    "-e",
                    f"VAULT_TOKEN={DEV_ROOT_TOKEN}",
                    CONTAINER_NAME,
                    "vault",
                    "policy",
                    "write",
                    policy_name,
                    "-",
                ],
                input=hcl_content,
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                failures.append(f"Policy `{policy_name}` failed `vault policy write`: {proc.stderr.strip()}")
            else:
                print(f"      [OK] Loaded policy `{policy_name}`")

        # 3. Enable AppRole & bind payments-service policy to test real RBAC on KV v2
        print("[3/4] Testing PaymentsVaultClient against real Vault 1.18.3 (KV v2 + ACL API + AppRole RBAC)...")
        vault_api("POST", "/v1/sys/auth/approle", DEV_ROOT_TOKEN, {"type": "approle"})
        vault_api(
            "POST",
            "/v1/auth/approle/role/payments-app",
            DEV_ROOT_TOKEN,
            {"token_policies": ["payments-service"], "token_ttl": "10m"},
        )
        role_id = vault_api("GET", "/v1/auth/approle/role/payments-app/role-id", DEV_ROOT_TOKEN)["data"]["role_id"]
        secret_id = vault_api("POST", "/v1/auth/approle/role/payments-app/secret-id", DEV_ROOT_TOKEN)["data"]["secret_id"]

        # Test TLS default & namespace support on client
        default_client = PaymentsVaultClient(addr="https://vault.example.com:8200", token="dummy")
        if not default_client.verify_tls:
            failures.append("PaymentsVaultClient still defaults to verify_tls=False (VLT-11).")

        # Admin client writes a synthetic secret via client.write_payment_secret
        admin_client = PaymentsVaultClient(addr=VAULT_ADDR, token=DEV_ROOT_TOKEN)
        try:
            admin_client.write_payment_secret("stripe", {"api_key": "sandbox-only-key-118"})
        except urllib.error.HTTPError as exc:
            failures.append(f"write_payment_secret failed against Vault 1.18 KV v2 (HTTP {exc.code}): {exc.read().decode()}")

        # Verify read_acl_policy works via /v1/sys/policies/acl/<name>
        try:
            rules = admin_client.read_acl_policy("payments-service")
            if "secret/data/payments/*" not in rules:
                failures.append("read_acl_policy('payments-service') did not return KV v2 policy rules (`secret/data/payments/*`).")
        except Exception as exc:
            failures.append(f"read_acl_policy failed: {exc}")

        # Scoped AppRole client tests least-privilege KV v2 read under `payments-service` policy
        app_client = PaymentsVaultClient(addr=VAULT_ADDR, token="")
        try:
            app_client.login_approle(role_id, secret_id)
            secret = app_client.read_payment_secret("stripe")
            if secret.get("api_key") != "sandbox-only-key-118":
                failures.append(
                    f"AppRole client read_payment_secret('stripe') returned {secret!r}, expected {{'api_key': 'sandbox-only-key-118'}}."
                )
            else:
                print("      [OK] AppRole login + KV v2 read_payment_secret('stripe') succeeded under payments-service policy")
        except urllib.error.HTTPError as exc:
            failures.append(
                f"AppRole scoped KV v2 read failed (HTTP {exc.code}) — likely KV v1/v2 path mismatch in policy or client."
            )

        # Confirm payments-service policy CANNOT read sys/raw/foo (least-privilege negative check)
        try:
            vault_api("GET", "/v1/sys/raw/core/keyring", app_client.token)
            failures.append("Security regression: payments-service AppRole token was allowed to access sys/raw/*!")
        except urllib.error.HTTPError as exc:
            if exc.code in (400, 403, 404):
                print("      [OK] Least-privilege check passed: payments-service denied access to sys/raw/*")
            else:
                failures.append(f"Unexpected HTTP {exc.code} during sys/raw negative check.")

        # 4. Validate vault.hcl security hygiene
        print("[4/4] Checking infra/vault/vault.hcl baseline hygiene...")
        vault_hcl = (REPO_ROOT / "infra/vault/vault.hcl").read_text(encoding="utf-8")
        if "raw_storage_endpoint" in vault_hcl and "raw_storage_endpoint = true" in vault_hcl:
            failures.append("infra/vault/vault.hcl still enables raw_storage_endpoint = true (VLT-02).")
        if 'tls_min_version = "tls12"' in vault_hcl:
            failures.append('infra/vault/vault.hcl still sets tls_min_version = "tls12" (VLT-03).')

    finally:
        subprocess.run(["docker", "rm", "-f", CONTAINER_NAME], capture_output=True)

    print_transparency_footer(docker_used=True)

    if failures:
        print(f"\n[FAIL] {len(failures)} Vault 1.18.3 sandbox check(s) failed:")
        for item in failures:
            print(f"  - {item}")
        return 1

    print("\n[PASS] All Vault 1.18.3 local Docker sandbox checks passed!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
