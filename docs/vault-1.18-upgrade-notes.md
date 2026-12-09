# HashiCorp Vault 1.14 → 1.18 Upgrade Notes & Breaking Changes

Reference guide for upgrading this estate from **Vault 1.14.10** to **Vault 1.18.3** (OSS / Enterprise compatible patterns).

> **Production Upgrade Rule:** HashiCorp supports sequential minor-version upgrades. Live clusters with Raft Integrated Storage must step through **`1.14.x → 1.15.x → 1.16.x → 1.17.x → 1.18.3`** with a verified Raft snapshot before each hop — never jump 4 minor versions in one step in production.

---

## Summary of Breaking Changes & Deprecations Affecting This Repo

| ID | Severity | Component | Legacy (1.14) Pattern | Required (1.18) Target |
|---|---|---|---|---|
| **VLT-01** | HIGH | `infra/helm/vault-values.yaml` | Vault image `1.14.10`, chart `0.25.0`, `RollingUpdate` strategy | Target image `1.18.3`, chart `0.28.1`, `updateStrategy: OnDelete` (standby-first rolling upgrade) |
| **VLT-02** | HIGH | `infra/vault/vault.hcl` | `raw_storage_endpoint = true` enabled | Remove `raw_storage_endpoint` (critical security exposure; deprecated for normal operation) |
| **VLT-03** | MEDIUM | `infra/vault/vault.hcl` & Helm | `tls_min_version = "tls12"` | Enforce `tls_min_version = "tls13"` per 1.18 security baseline |
| **VLT-04** | HIGH | `infra/terraform/versions.tf` | `hashicorp/vault` provider `~> 3.18` | Upgrade to `hashicorp/vault` `~> 4.5` (required for Vault 1.16–1.18 APIs) |
| **VLT-05** | HIGH | `infra/terraform/auth_kubernetes.tf` | `disable_iss_validation = true` | Remove `disable_iss_validation` (deprecated in 1.13, removed in Vault 1.16+ / provider v4); rely on projected K8s ServiceAccount tokens |
| **VLT-06** | HIGH | `infra/terraform/secrets_engines.tf` | KV v1 mount (`type = "kv"`, `version = "1"`) and deprecated `vault_pki_secret_backend` resource | Migrate KV mount to KV v2 (`options = { version = "2" }`) and replace `vault_pki_secret_backend` with `vault_mount` (`type = "pki"`) |
| **VLT-07** | HIGH | `policies/payments-service.hcl` | Legacy KV v1 path `secret/payments/*` and wildcard `sys/*` with `sudo` | Migrate to KV v2 paths (`secret/data/payments/*`, `secret/metadata/payments/*`) and remove wildcard `sys/*` `sudo` |
| **VLT-08** | HIGH | `policies/ci-deployer.hcl` | Deprecated `sys/policy/*` endpoint and `sys/raw/*` access | Migrate to `sys/policies/acl/*` and remove `sys/raw/*` |
| **VLT-09** | HIGH | `services/payments-secrets-client/vault_client.py` | Calls KV v1 path `/v1/secret/payments/...` without KV v2 `data.data` unwrapping | Call `/v1/secret/data/payments/...` and unwrap `response["data"]["data"]` |
| **VLT-10** | HIGH | `services/payments-secrets-client/vault_client.py` | Calls deprecated `/v1/sys/policy/<name>` endpoint | Call `/v1/sys/policies/acl/<name>` |
| **VLT-11** | HIGH | `services/payments-secrets-client/vault_client.py` | Disables TLS certificate verification (`verify_tls=False` default / unverified SSL context) and lacks Enterprise namespace header | Default `verify_tls=True` with CA bundle support, and support optional `X-Vault-Namespace` header |
| **VLT-12** | MEDIUM | `pipelines/github-actions-vault-upgrade.yml` | Single-hop `1.14 → 1.18` rollout without Raft snapshot gate or approval environment | Enforce stepped hops (`1.15`, `1.16`, `1.17`, `1.18`), pre-hop Raft snapshot verification, and GitHub Environment human approval gate |

---

## Control Files (Already 1.18-Compliant — Do Not Modify)

- `infra/terraform/audit.tf` — already uses `vault_audit` with file device and compliant options.
- `policies/readonly-metrics.hcl` — already scoped to `sys/metrics` with `["read"]` only.

Keeping compliant control files untouched proves Devin makes minimal, disciplined diffs.
