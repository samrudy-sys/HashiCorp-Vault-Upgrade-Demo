# HashiCorp Vault 1.14 → 1.18 Upgrade Demo

A realistic, runnable demo repository showing how **Devin accelerates a HashiCorp Vault platform upgrade (1.14 → 1.18)** across Kubernetes/Helm, Raft server configuration, Terraform Vault provider resources, HCL policies, client application code, and GitOps rollout pipelines — while being **100% transparent about what Devin can and cannot do** around secrets, live clusters, and production cutovers.

> **Repo state on `main`:** Intentionally configured in the **"before upgrade" (Vault 1.14.10)** baseline state so you can run the live 3-act demo from a clean starting point. See [`DEMO_GUIDE.md`](DEMO_GUIDE.md) for the live script.

---

## Transparency First: What Devin Can and Cannot Do

HashiCorp Vault is a Tier-0 security control plane. Security and platform teams should never hand an AI agent root tokens, unseal keys, or production cluster-admin access. This demo draws an explicit, enforceable boundary:

| Category | What Devin **CAN** Do (Automated & Verified) | What Devin **CANNOT / MUST NOT** Do (Operator / CI-CD Owned) |
|---|---|---|
| **Discovery & Impact Analysis** | Audit `vault.hcl`, Helm values, Terraform `vault` provider resources, HCL policies, and client SDK/API calls against Vault 1.18 breaking changes. | Inspect live production Vault audit logs, runtime secret leases, or active client traffic without read-only telemetry exports. |
| **Code, IaC & Policy Remediation** | Upgrade Helm charts, `vault.hcl`, Terraform resources, HCL policies, and app clients via minimal, reviewable PRs (leaving compliant control files untouched). | Directly `terraform apply`, `helm upgrade`, or mutate live staging/production Vault clusters. |
| **Local Verification** | Spin up an ephemeral local `hashicorp/vault:1.18.3` Docker container (dev mode, zero prod secrets) to verify policy parsing, HCL syntax, KV v2 / AppRole / ACL API compatibility, and client tests. | Validate production-only integrations: HSM/PKCS#11 auto-unseal hardware, live Enterprise AD/LDAP/OIDC IdPs, production PKI root CAs, or live SIEM audit sinks. |
| **Cluster Upgrade Execution** | Encode HashiCorp's **stepped minor upgrade path** (`1.14 → 1.15 → 1.16 → 1.17 → 1.18`), Raft snapshot gates, and standby-first (`OnDelete`) rollout steps into CI/CD pipelines and operator runbooks. | Touch production **unseal keys, recovery keys, root tokens, or Cloud KMS/HSM keys**; execute `vault operator raft snapshot save` or `vault operator step-down` in prod; manage Enterprise DR/Performance Replication failover. |

For the full capability matrix and security rationale, see [`docs/devin-capability-boundaries.md`](docs/devin-capability-boundaries.md).

---

## Repository Structure

```text
.
├── DEMO_GUIDE.md                              # 20–25 min 3-Act live demo script & architect Q&A
├── docs/
│   ├── devin-capability-boundaries.md         # Green / Yellow / Red boundary matrix (Devin vs Operator)
│   ├── vault-1.18-upgrade-notes.md            # Vault 1.14 -> 1.18 breaking changes & deprecations
│   └── operator-upgrade-runbook.md            # Stepped prod rollout, Raft snapshots, DR/PR ordering, rollback
├── playbooks/
│   └── vault-upgrade-playbook.md              # Reusable Devin playbook with explicit Forbidden Actions
├── infra/
│   ├── helm/vault-values.yaml                 # Vault K8s Helm values (1.14.10 baseline -> 1.18.3)
│   ├── vault/vault.hcl                        # Vault Raft server config (TLS 1.2, raw_storage_endpoint, etc.)
│   └── terraform/
│       ├── versions.tf                        # hashicorp/vault provider ~> 3.18 -> ~> 4.5
│       ├── auth_kubernetes.tf                 # Deprecated disable_iss_validation=true
│       ├── secrets_engines.tf                 # Legacy KV v1 & deprecated vault_pki_secret_backend
│       └── audit.tf                           # Compliant control file (must stay untouched)
├── policies/
│   ├── payments-service.hcl                   # Legacy KV v1 paths & overly broad sys/* sudo
│   ├── ci-deployer.hcl                        # Deprecated sys/policy/* & sys/raw/*
│   └── readonly-metrics.hcl                   # Compliant control policy (must stay untouched)
├── services/
│   └── payments-secrets-client/
│       ├── vault_client.py                    # Python client using legacy KV v1, sys/policy, disabled TLS verify
│       └── requirements.txt
├── pipelines/
│   └── github-actions-vault-upgrade.yml       # Approval-gated, stepped rollout workflow (secrets stay in GH Env)
├── scripts/
│   ├── audit_vault_upgrade.py                 # Static impact audit + operator-gate report
│   └── validate_vault_118_sandbox.py          # Ephemeral Docker hashicorp/vault:1.18.3 verification harness
└── tests/
    └── test_upgrade_regression.py             # Regression gate for upgraded repo artifacts & runbook guardrails
```

---

## Quick Baseline Check (Before Upgrade)

```bash
# 1. Static impact audit — flags 12 baseline Vault 1.18 issues + lists Operator-Owned Gates
python3 scripts/audit_vault_upgrade.py

# 2. Local Docker Vault 1.18.3 sandbox validation — fails on legacy KV v1 / sys/policy client & config
python3 scripts/validate_vault_118_sandbox.py

# 3. Regression test suite — fails before remediation (control-file checks pass, upgrade checks fail)
python3 -m unittest discover -s tests -v
```
