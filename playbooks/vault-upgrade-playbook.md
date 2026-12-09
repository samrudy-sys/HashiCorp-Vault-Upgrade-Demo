# Playbook: HashiCorp Vault 1.14 → 1.18 Upgrade (Git + Local Sandbox)

## Overview
Audit and remediate a HashiCorp Vault infrastructure, Terraform, policy, client application, and CI/CD repository for **Vault 1.18.3**, verify syntax/policies/API compatibility against an ephemeral local `hashicorp/vault:1.18.3` Docker container, and produce an operator-ready PR with explicit transparency on what remains human/pipeline-owned.

## What's Needed From User
- Git repository containing Vault IaC (`infra/`), HCL policies (`policies/`), client services (`services/`), and rollout pipeline (`pipelines/`)
- Target release notes (`docs/vault-1.18-upgrade-notes.md`) and capability boundaries (`docs/devin-capability-boundaries.md`)
- Local Docker daemon (optional — falls back to `--no-docker` static checks if unavailable, clearly labeled)

## Procedure
1. Read `docs/vault-1.18-upgrade-notes.md` and `docs/devin-capability-boundaries.md`.
2. Run `python3 scripts/audit_vault_upgrade.py` to generate the baseline blast-radius report and separate **Devin-Automatable** findings from **Operator-Owned** gates.
3. Remediate Infrastructure & Helm (`infra/helm/vault-values.yaml` and `infra/vault/vault.hcl`):
   - Bump Vault image to `1.18.3` and Helm chart version to `0.28.1`.
   - Set StatefulSet `updateStrategy` to `OnDelete` (required for safe standby-first upgrades).
   - Remove `raw_storage_endpoint = true` from `infra/vault/vault.hcl`.
   - Enforce `tls_min_version = "tls13"` in both `infra/vault/vault.hcl` and `infra/helm/vault-values.yaml`.
4. Remediate Terraform (`infra/terraform/`):
   - Bump `hashicorp/vault` provider in `versions.tf` to `~> 4.5`.
   - Remove deprecated `disable_iss_validation = true` from `auth_kubernetes.tf`.
   - Upgrade KV mount in `secrets_engines.tf` to KV v2 (`options = { version = "2" }`) and replace deprecated `vault_pki_secret_backend` with `vault_mount` (`type = "pki"`).
   - Leave compliant control file `infra/terraform/audit.tf` untouched.
5. Remediate Vault Policies (`policies/`):
   - Update `policies/payments-service.hcl` to use KV v2 paths (`secret/data/payments/*`, `secret/metadata/payments/*`) and remove wildcard `sys/*` `sudo`.
   - Update `policies/ci-deployer.hcl` to use `sys/policies/acl/*` instead of `sys/policy/*` and remove `sys/raw/*`.
   - Leave compliant control policy `policies/readonly-metrics.hcl` untouched.
6. Remediate Application Client (`services/payments-secrets-client/vault_client.py`):
   - Update secret reads/writes to KV v2 (`/v1/secret/data/payments/...`) and unwrap `data.data`.
   - Update policy reads to `/v1/sys/policies/acl/<name>`.
   - Default `verify_tls=True` (no unverified SSL by default) and support optional `X-Vault-Namespace` header.
7. Remediate Rollout Pipeline (`pipelines/github-actions-vault-upgrade.yml`):
   - Replace single-hop `1.14 → 1.18` rollout with stepped hops (`1.15.11`, `1.16.10`, `1.17.9`, `1.18.3`).
   - Add pre-hop Raft snapshot verification and GitHub Environment human approval gate.
   - Ensure zero secrets or tokens are hardcoded (all credentials come from OIDC / GitHub Environments).
8. Verify all gates:
   - `python3 scripts/audit_vault_upgrade.py --fail-on-high` (0 HIGH findings)
   - `python3 scripts/validate_vault_118_sandbox.py` (real local Docker `hashicorp/vault:1.18.3` validation)
   - `python3 -m unittest discover -s tests -v` (100% pass)
9. Open a PR containing:
   - Summary table of all remediated files (confirming control files were untouched)
   - Explicit **"Verified in Local Sandbox vs. Remaining Operator / Staging Gates"** checklist referencing `docs/operator-upgrade-runbook.md`

## Specifications
- Zero HIGH or MEDIUM findings in `python3 scripts/audit_vault_upgrade.py --fail-on-high`
- Local `hashicorp/vault:1.18.3` Docker sandbox passes policy load, HCL validation, and live client KV v2 / AppRole / ACL tests
- All unit & regression tests in `tests/test_upgrade_regression.py` pass
- Control files (`infra/terraform/audit.tf` and `policies/readonly-metrics.hcl`) have zero diff

## Advice and Pointers
- Always distinguish **sandbox-verified** results (local Docker `vault:1.18.3` dev mode) from **staging/prod-only** validations (KMS/HSM unseal, Raft state migration, Enterprise DR/PR replication, live IdPs).
- Keep diffs minimal and reviewable so Platform Security and SRE teams can audit every policy and Terraform change line-by-line.

## Forbidden Actions
- **NEVER** request, log, or hardcode Vault root tokens, unseal keys, recovery keys, or production kubeconfigs.
- **NEVER** run `terraform apply`, `helm upgrade`, `vault operator step-down`, or `vault operator raft snapshot restore` against a live staging/production cluster.
- **NEVER** generate a single-hop `1.14 → 1.18` production rollout pipeline; always enforce sequential minor hops.
- **NEVER** modify compliant control files (`infra/terraform/audit.tf`, `policies/readonly-metrics.hcl`).
- **NEVER** claim local Docker dev-mode tests prove production Raft or HSM/KMS compatibility.
