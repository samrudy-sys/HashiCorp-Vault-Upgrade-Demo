# HashiCorp Vault 1.14 → 1.18 Upgrade Demo Guide

**Target duration:** 20–25 minutes  
**Audience:** Security architects, Platform / SRE leads, DevSecOps & Cloud Infrastructure stakeholders  
**Core message:** Devin eliminates weeks of manual discovery and remediation across Vault IaC, Terraform, HCL policies, client apps, and rollout pipelines — and verifies changes against a **real local Vault 1.18.3 Docker sandbox** — while being **100% transparent about hard security boundaries** (Devin never touches unseal keys, root tokens, KMS/HSM, or live production clusters).

---

## Pre-Demo Verification (30 seconds)

Run these commands on `main` to confirm the baseline "before upgrade" state:

```bash
# 1. Shows 12 baseline Vault 1.18 findings (10 HIGH, 2 MEDIUM) + Operator-Owned Gates
python3 scripts/audit_vault_upgrade.py

# 2. Spins up local Docker hashicorp/vault:1.18.3 — FAILS on legacy KV v1 / sys/policy client
python3 scripts/validate_vault_118_sandbox.py   # expected: FAIL

# 3. Regression suite — fails on upgrade checks, passes on untouched control files
python3 -m unittest discover -s tests -v         # expected: FAIL
```

---

## Live 3-Act Demo Script

### Act 1 — Blast-Radius Audit & Explicit Capability Boundaries (5 min)
**Show:** `docs/devin-capability-boundaries.md` and `docs/vault-1.18-upgrade-notes.md`.  
**Prompt to Devin:**
> Read `docs/vault-1.18-upgrade-notes.md` and `docs/devin-capability-boundaries.md`, then run `python3 scripts/audit_vault_upgrade.py`. Summarize the Vault 1.14 → 1.18 blast radius across Helm, `vault.hcl`, Terraform, HCL policies, client code, and CI/CD. Explicitly separate what you can automate and verify locally vs. what must remain with our Platform/SRE operators.

**Talking points:**
- Leads with **honesty and security posture** — immediately builds trust with CISO / Platform Security stakeholders.
- Shows Devin catches real Vault breaking changes (`disable_iss_validation` removal, KV v1 → v2 path/payload mismatch, `sys/policy/*` → `sys/policies/acl/*`, `raw_storage_endpoint`, `RollingUpdate` vs `OnDelete` for Raft).
- Points out that compliant control files (`infra/terraform/audit.tf` and `policies/readonly-metrics.hcl`) are already clean and will be left untouched.

---

### Act 2 — Playbook-Driven Remediation Across the Stack (10 min)
**Show:** `playbooks/vault-upgrade-playbook.md` (highlight the **Forbidden Actions** section!).  
**Prompt to Devin:**
> Follow `playbooks/vault-upgrade-playbook.md` to upgrade this repository from Vault 1.14.10 to 1.18.3. Remediate Helm, `vault.hcl`, Terraform, HCL policies, the Python payments client, and the GitHub Actions rollout pipeline. Do not touch compliant control files. Verify everything locally against `hashicorp/vault:1.18.3` in Docker and prepare a PR description that clearly distinguishes what was sandbox-verified vs. what requires staging/prod operator execution.

**Talking points while Devin works:**
- **Single coherent PR across 5 layers:** Helm + `vault.hcl` + Terraform provider v4 + HCL policies + Python client + GitHub Actions pipeline.
- **No blind version bump:** Notice Devin refuses to leave a single-hop `1.14 → 1.18` rollout in the pipeline; it enforces sequential minor hops (`1.15 → 1.16 → 1.17 → 1.18`) with pre-hop Raft snapshot checks and human approval gates.
- **Zero prod secrets needed:** Every remediation and local test runs without a single production credential.

---

### Act 3 — Real Vault 1.18.3 Docker Sandbox & Operator Handoff (5 min)
**Show:**
1. `python3 scripts/audit_vault_upgrade.py --fail-on-high` → **0 HIGH / 0 MEDIUM findings**, while still printing the **Operator-Owned Production Gates** so nothing is swept under the rug.
2. `python3 scripts/validate_vault_118_sandbox.py` → boots a real ephemeral `hashicorp/vault:1.18.3` container, loads all HCL policies via `vault policy write`, validates `vault.hcl` syntax, and runs live KV v2 + AppRole + `sys/policies/acl` integration tests against the real 1.18.3 binary — all green!
3. `python3 -m unittest discover -s tests -v` → 100% green, including verifying compliant control files were untouched.
4. `pipelines/github-actions-vault-upgrade.yml` + `docs/operator-upgrade-runbook.md` → show how GitHub Environments (`production-vault-approval`) and OIDC keep unseal keys, KMS access, and `vault operator step-down` strictly under SRE/Security control.

---

## Handling Common Security & Platform Architect Questions

- **"Does Devin ever need our Vault root token, unseal keys, or KMS credentials?"**  
  **No — never.** Devin works strictly in Git and an ephemeral local Docker sandbox with synthetic dev-mode data. Production credentials stay inside your CI/CD secret store, Cloud KMS, or HSM.
- **"Can Devin upgrade our live production Vault cluster directly?"**  
  **No, and by design you wouldn't want it to.** Taking production Raft snapshots, stepping down the active leader (`vault operator step-down`), and coordinating Enterprise DR/Performance Replication failover belong to your approval-gated pipeline and SRE operators. Devin does the 80% of slow, error-prone engineering work (audit, IaC/policy/SDK refactoring, local 1.18 verification, pipeline & runbook authoring) so the maintenance window is fast and low-risk.
- **"Can we jump straight from 1.14 to 1.18 in one upgrade?"**  
  **No** — HashiCorp requires sequential minor upgrades for Raft storage compatibility (and DR Secondary → Performance Secondary → Primary ordering for Enterprise). Devin enforces this in `pipelines/github-actions-vault-upgrade.yml` and `docs/operator-upgrade-runbook.md`.
- **"What can't the local Docker sandbox verify?"**  
  Be upfront: local dev-mode Docker validates HCL syntax, policy ingestion, and Vault 1.18 HTTP API behavior, **not** hardware HSM/PKCS#11 auto-unseal, live Enterprise AD/OIDC IdPs, production PKI root CAs, or Raft state migration from a real 1.14 snapshot. Those are explicitly listed as Staging/Pre-Prod Operator Gates in the PR checklist and runbook.
