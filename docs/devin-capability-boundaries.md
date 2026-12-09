# Devin Capability Boundaries: HashiCorp Vault Upgrades

HashiCorp Vault sits at the root of trust for enterprise secrets, PKI, and dynamic credentials. Being explicit about **where AI automation stops and human/pipeline governance begins** is essential for security sign-off.

This document classifies every activity in a Vault 1.14 → 1.18 upgrade into three clear tiers.

---

## 1. GREEN — Devin Automates End-to-End (Git + Local Sandbox)

Devin can execute and verify these steps autonomously with zero access to production credentials or clusters:

- **Upgrade Blast-Radius Audit**: Scan Helm charts, `vault.hcl`, Terraform `vault` provider modules, HCL policies, CI/CD workflows, and application client SDKs/API calls against Vault 1.15–1.18 release notes.
- **Infrastructure-as-Code Remediation**:
  - Upgrade Helm chart versions, container image tags, `updateStrategy` (`OnDelete` for standby-first rolling upgrades), and Vault Agent Injector configurations.
  - Upgrade `hashicorp/vault` Terraform provider constraints (`~> 3.18` → `~> 4.5`) and replace removed/deprecated arguments (e.g., `disable_iss_validation` in `vault_kubernetes_auth_backend_config`, deprecated `vault_pki_secret_backend` / KV v1 resources).
  - Harden `vault.hcl` (remove `raw_storage_endpoint`, enforce `tls_min_version = "tls13"`, clean up deprecated listener/storage blocks).
- **Policy Modernization**: Migrate legacy `sys/policy/*` to `sys/policies/acl/*`, KV v1 paths (`secret/<app>/*`) to KV v2 (`secret/data/<app>/*` and `secret/metadata/<app>/*`), and strip unnecessary `sys/raw/*` or wildcard `sudo` grants.
- **Application Client Remediation**: Update service code calling Vault HTTP APIs or SDKs (`hvac`, Go `vault/api`, Spring Vault) to use KV v2 paths/payloads, `sys/policies/acl/*`, strict TLS verification, and namespace headers.
- **Real Binary Sandbox Verification (Local Docker)**: Spin up an ephemeral local `hashicorp/vault:1.18.3` container (dev mode, synthetic test data only) to verify policy ingestion (`vault policy write`), server HCL parsing, and live client API integration tests against the actual target Vault binary.
- **Pipeline & Runbook Authoring**: Update CI/CD rollout workflows and operator runbooks to enforce sequential minor hops (`1.14 → 1.15 → 1.16 → 1.17 → 1.18`), pre-hop Raft snapshots, and rollback checks.

---

## 2. YELLOW — Devin Prepares; Human Operators & CI/CD Execute

Devin generates the PR, pipeline stages, and verification checklists, but execution requires staging/production environments and approvals outside Devin's trust boundary:

- **Staging / Pre-Prod Dry Run**: Running `terraform plan`/`apply` and Helm upgrades in a non-prod cluster with real cloud IAM, real Kubernetes projected service account tokens, and real OIDC/LDAP providers.
- **Enterprise Replication Ordering**: Upgrading Vault Enterprise **DR Secondaries → Performance Secondaries → Primary** in strict sequence. Devin encodes the ordering in the pipeline and runbook; SRE/Platform engineers authorize and monitor each cluster hop.
- **External Integrations & Hardware**: Validating Cloud KMS / HSM (PKCS#11) auto-unseal, live dynamic database secrets engines, internal PKI intermediate/root CA signing chains, and Splunk/SIEM audit device delivery.
- **Client Traffic Discovery**: Auditing live Vault audit logs or Prometheus metrics to catch shadow consumers not tracked in Git. (If an operator exports a sanitized audit log summary to Devin, Devin can analyze it, but Devin does not hold live audit-log credentials.)

---

## 3. RED — Hard Boundary (Never Delegated to Devin)

Devin **must never** perform, request, or be granted access to:

- **Unseal Keys, Recovery Keys, or Root Tokens**: Shamir unseal/rekey ceremonies and break-glass root token generation remain strictly with human key custodians (or hardware HSM / Cloud KMS).
- **Direct Production Cluster Mutations**: Devin never holds `cluster-admin` kubeconfigs, SSH access to prod Vault nodes, or permissions to run `vault operator step-down` or `vault operator raft snapshot restore` against production.
- **Bypassing Supported Upgrade Paths**: Jumping straight from Vault 1.14 to 1.18 in a live Raft cluster without sequential minor upgrades risks Raft storage/state incompatibility. Devin will refuse to generate a single-hop production rollout and instead enforces stepped minor hops in the pipeline and runbook.
- **Claiming Production Verification from Local Tests**: Passing local Docker `vault:1.18.3` dev-mode tests proves syntax, policy, and API compatibility — **not** production Raft state migration, KMS unseal, or HSM compatibility. Every PR and validation report must label local checks as **sandbox-only**.
