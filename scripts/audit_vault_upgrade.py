#!/usr/bin/env python3
"""Static impact audit for HashiCorp Vault 1.14 -> 1.18 upgrade.

Separates Devin-automatable repository findings from operator-owned
production gates so security & platform teams have full transparency.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Finding:
    rule_id: str
    severity: str  # HIGH | MEDIUM
    file: str
    owner: str
    summary: str
    remediation: str


OPERATOR_OWNED_GATES = [
    "Unseal / recovery keys, root tokens, and Cloud KMS / HSM auto-unseal health (never shared with Devin)",
    "Sequential minor cluster hops in prod (1.14 -> 1.15 -> 1.16 -> 1.17 -> 1.18) with verified Raft snapshots before each hop",
    "Enterprise DR Secondary -> Performance Secondary -> Primary upgrade ordering (if Vault Enterprise)",
    "Standby-first pod rotation & active leader step-down (`vault operator step-down`) during approved change window",
    "Staging/pre-prod verification of live AD/LDAP/OIDC IdPs, dynamic DB/PKI root CAs, and SIEM audit log delivery",
]


def read_text(rel_path: str) -> str:
    p = REPO_ROOT / rel_path
    return p.read_text(encoding="utf-8") if p.exists() else ""


def run_audit() -> List[Finding]:
    findings: List[Finding] = []

    # VLT-01: Helm chart version, Vault image tag, and OnDelete updateStrategy
    helm = read_text("infra/helm/vault-values.yaml")
    if (
        'tag: "1.18.3"' not in helm
        or 'chartVersion: "0.28.1"' not in helm
        or 'updateStrategyType: "OnDelete"' not in helm
    ):
        findings.append(
            Finding(
                rule_id="VLT-01",
                severity="HIGH",
                file="infra/helm/vault-values.yaml",
                owner="Devin (Git PR)",
                summary="Helm values still target Vault 1.14.10 / chart 0.25.0 or use RollingUpdate instead of OnDelete",
                remediation="Set chartVersion 0.28.1, Vault image tags to 1.18.3, and updateStrategyType to OnDelete for standby-first Raft upgrades.",
            )
        )

    # VLT-02: raw_storage_endpoint in vault.hcl
    vault_hcl = read_text("infra/vault/vault.hcl")
    if re.search(r"^\s*raw_storage_endpoint\s*=\s*true", vault_hcl, re.MULTILINE):
        findings.append(
            Finding(
                rule_id="VLT-02",
                severity="HIGH",
                file="infra/vault/vault.hcl",
                owner="Devin (Git PR)",
                summary="raw_storage_endpoint = true is enabled in server config",
                remediation="Remove raw_storage_endpoint from infra/vault/vault.hcl.",
            )
        )

    # VLT-03: tls_min_version = "tls12" in vault.hcl or Helm values
    if 'tls_min_version = "tls12"' in vault_hcl or 'tls_min_version = "tls12"' in helm:
        findings.append(
            Finding(
                rule_id="VLT-03",
                severity="MEDIUM",
                file="infra/vault/vault.hcl, infra/helm/vault-values.yaml",
                owner="Devin (Git PR)",
                summary='Listener allows legacy TLS 1.2 (tls_min_version = "tls12")',
                remediation='Enforce tls_min_version = "tls13" in both infra/vault/vault.hcl and infra/helm/vault-values.yaml.',
            )
        )

    # VLT-04: Terraform vault provider version
    tf_versions = read_text("infra/terraform/versions.tf")
    if not re.search(r'version\s*=\s*"~>\s*4\.[5-9]', tf_versions):
        findings.append(
            Finding(
                rule_id="VLT-04",
                severity="HIGH",
                file="infra/terraform/versions.tf",
                owner="Devin (Git PR)",
                summary="Terraform hashicorp/vault provider is pinned below ~> 4.5",
                remediation='Upgrade hashicorp/vault provider constraint to "~> 4.5".',
            )
        )

    # VLT-05: disable_iss_validation in auth_kubernetes.tf
    tf_k8s = read_text("infra/terraform/auth_kubernetes.tf")
    if re.search(r"^\s*disable_iss_validation\s*=", tf_k8s, re.MULTILINE):
        findings.append(
            Finding(
                rule_id="VLT-05",
                severity="HIGH",
                file="infra/terraform/auth_kubernetes.tf",
                owner="Devin (Git PR)",
                summary="Deprecated/removed disable_iss_validation parameter set on vault_kubernetes_auth_backend_config",
                remediation="Remove disable_iss_validation and rely on Kubernetes projected ServiceAccount tokens.",
            )
        )

    # VLT-06: KV v1 mount & deprecated vault_pki_secret_backend
    tf_secrets = read_text("infra/terraform/secrets_engines.tf")
    if re.search(r'version\s*=\s*"1"', tf_secrets) or 'resource "vault_pki_secret_backend"' in tf_secrets:
        findings.append(
            Finding(
                rule_id="VLT-06",
                severity="HIGH",
                file="infra/terraform/secrets_engines.tf",
                owner="Devin (Git PR)",
                summary="Uses legacy KV v1 mount or deprecated vault_pki_secret_backend resource",
                remediation='Set KV mount options version = "2" and replace vault_pki_secret_backend with vault_mount (type = "pki").',
            )
        )

    # VLT-07: payments-service.hcl KV v1 paths and wildcard sys/* sudo
    pay_policy = read_text("policies/payments-service.hcl")
    if 'path "secret/payments/*"' in pay_policy or 'path "sys/*"' in pay_policy:
        findings.append(
            Finding(
                rule_id="VLT-07",
                severity="HIGH",
                file="policies/payments-service.hcl",
                owner="Devin (Git PR)",
                summary="Policy uses legacy KV v1 path (secret/payments/*) or overly broad sys/* sudo",
                remediation='Migrate to KV v2 paths ("secret/data/payments/*" and "secret/metadata/payments/*") and remove wildcard sys/* sudo.',
            )
        )

    # VLT-08: ci-deployer.hcl deprecated sys/policy/* and sys/raw/*
    ci_policy = read_text("policies/ci-deployer.hcl")
    if 'path "sys/policy/*"' in ci_policy or 'path "sys/raw/*"' in ci_policy:
        findings.append(
            Finding(
                rule_id="VLT-08",
                severity="HIGH",
                file="policies/ci-deployer.hcl",
                owner="Devin (Git PR)",
                summary="Policy references deprecated sys/policy/* endpoint or dangerous sys/raw/* path",
                remediation='Migrate to "sys/policies/acl/*" and remove "sys/raw/*".',
            )
        )

    # VLT-09: Python client KV v1 path
    client_py = read_text("services/payments-secrets-client/vault_client.py")
    if "/v1/secret/payments/" in client_py or "/v1/secret/data/payments/" not in client_py:
        findings.append(
            Finding(
                rule_id="VLT-09",
                severity="HIGH",
                file="services/payments-secrets-client/vault_client.py",
                owner="Devin (Git PR + Local Vault 1.18 Sandbox)",
                summary="Payments client calls legacy KV v1 path /v1/secret/payments/ instead of KV v2 /v1/secret/data/payments/",
                remediation="Update read/write calls to /v1/secret/data/payments/<name>, wrap writes in {'data': ...}, and unwrap resp['data']['data'].",
            )
        )

    # VLT-10: Python client deprecated /v1/sys/policy/ endpoint
    if "/v1/sys/policy/" in client_py or "/v1/sys/policies/acl/" not in client_py:
        findings.append(
            Finding(
                rule_id="VLT-10",
                severity="HIGH",
                file="services/payments-secrets-client/vault_client.py",
                owner="Devin (Git PR + Local Vault 1.18 Sandbox)",
                summary="Payments client calls deprecated /v1/sys/policy/<name> endpoint",
                remediation="Update read_acl_policy() to call /v1/sys/policies/acl/<name> and read resp['data']['policy'].",
            )
        )

    # VLT-11: Python client TLS verification default & X-Vault-Namespace support
    if "verify_tls: bool = False" in client_py or "X-Vault-Namespace" not in client_py:
        findings.append(
            Finding(
                rule_id="VLT-11",
                severity="HIGH",
                file="services/payments-secrets-client/vault_client.py",
                owner="Devin (Git PR + Local Vault 1.18 Sandbox)",
                summary="Payments client defaults to verify_tls=False or lacks X-Vault-Namespace header support",
                remediation="Default verify_tls=True and accept an optional namespace parameter sent as X-Vault-Namespace.",
            )
        )

    # VLT-12: GitHub Actions pipeline stepped hops, Raft snapshot, and approval gate
    pipeline = read_text("pipelines/github-actions-vault-upgrade.yml")
    has_stepped_hops = all(v in pipeline for v in ("1.15", "1.16", "1.17", "1.18.3"))
    has_raft_snapshot = "raft snapshot" in pipeline.lower()
    has_approval_env = "environment:" in pipeline
    if not (has_stepped_hops and has_raft_snapshot and has_approval_env):
        findings.append(
            Finding(
                rule_id="VLT-12",
                severity="MEDIUM",
                file="pipelines/github-actions-vault-upgrade.yml",
                owner="Devin (Git PR); Operator (Approval & Execution)",
                summary="Rollout pipeline attempts single-hop 1.14 -> 1.18 upgrade or lacks Raft snapshot & human approval gate",
                remediation="Enforce stepped hops (1.15 -> 1.16 -> 1.17 -> 1.18.3), pre-hop Raft snapshot verification, and a GitHub Environment approval gate.",
            )
        )

    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit repo for Vault 1.14 -> 1.18 upgrade readiness.")
    parser.add_argument("--fail-on-high", action="store_true", help="Exit non-zero if any HIGH findings exist.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    args = parser.parse_args()

    findings = run_audit()
    high_count = sum(1 for f in findings if f.severity == "HIGH")
    med_count = sum(1 for f in findings if f.severity == "MEDIUM")

    if args.json:
        print(
            json.dumps(
                {
                    "total_findings": len(findings),
                    "high": high_count,
                    "medium": med_count,
                    "findings": [asdict(f) for f in findings],
                    "operator_owned_gates": OPERATOR_OWNED_GATES,
                },
                indent=2,
            )
        )
    else:
        print("=" * 78)
        print("HashiCorp Vault 1.14 -> 1.18 Upgrade Impact Audit")
        print("=" * 78)
        print(f"Devin-Automatable Findings: {len(findings)} total ({high_count} HIGH, {med_count} MEDIUM)\n")

        if not findings:
            print("  [PASS] Zero static Vault 1.18 upgrade findings remaining in Git.\n")
        else:
            for f in findings:
                print(f"  [{f.severity}] {f.rule_id} — {f.file}")
                print(f"      Owner:       {f.owner}")
                print(f"      Issue:       {f.summary}")
                print(f"      Remediation: {f.remediation}\n")

        print("-" * 78)
        print("OPERATOR-OWNED PRODUCTION GATES (OUTSIDE DEVIN'S SCOPE — ALWAYS MANUAL / CI-CD)")
        print("-" * 78)
        for idx, gate in enumerate(OPERATOR_OWNED_GATES, 1):
            print(f"  {idx}. {gate}")
        print("=" * 78)

    if args.fail_on_high and high_count > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
