# Operator Runbook: Production HashiCorp Vault 1.14 → 1.18 Upgrade

> **Ownership:** This runbook is executed by **Platform / SRE operators** and **approval-gated CI/CD pipelines** — **never directly by Devin**. Devin prepares the PR, validates syntax/policies/clients against an ephemeral local `vault:1.18.3` Docker sandbox, and hands off a clean package for controlled execution.

---

## 1. Pre-Flight Checklist (Operator-Owned)

Before starting any cluster hop:

- [ ] **Change Window & Freeze**: Confirm CAB approval and freeze non-emergency Terraform/Vault policy writes.
- [ ] **Key Custodians / KMS Health**: Verify Cloud KMS / HSM auto-unseal key health (or confirm quorum of Shamir key custodians is on call if manually unsealed).
- [ ] **Backup & Restore Drill**: Confirm recent Raft snapshot restore succeeded in an isolated staging cluster.
- [ ] **Client Traffic Audit**: Check live Vault audit logs / Prometheus metrics for any unmanaged consumers still calling KV v1 (`/v1/secret/...`) or `/v1/sys/policy/...`.
- [ ] **Enterprise Replication Status** *(if Vault Enterprise)*: Confirm DR and Performance Replication are healthy (`vault read sys/replication/status`) with zero WAL lag.

---

## 2. Supported Stepped Upgrade Path

**Do NOT jump directly from `1.14.10` to `1.18.3` in production.** Step sequentially through each minor version:

1. `1.14.10` → `1.15.11`
2. `1.15.11` → `1.16.10`
3. `1.16.10` → `1.17.9`
4. `1.17.9` → `1.18.3`

### Cluster Ordering (Vault Enterprise)
For each minor hop, upgrade clusters in this order:
1. **DR Secondary** clusters
2. **Performance Secondary** clusters
3. **Primary** cluster

---

## 3. Per-Hop Standby-First Procedure (`updateStrategy: OnDelete`)

Repeat for each minor version hop:

1. **Take & Verify Raft Snapshot** (via CI/CD or operator terminal with scoped snapshot token):
   ```bash
   vault operator raft snapshot save "vault-pre-${TARGET_VERSION}-$(date -u +%Y%m%dT%H%M%SZ).snap"
   vault operator raft snapshot inspect "vault-pre-${TARGET_VERSION}-*.snap"
   ```
2. **Confirm Cluster Quorum & Leader**:
   ```bash
   vault operator raft list-peers
   vault status
   ```
3. **Update Helm StatefulSet Spec** (`updateStrategy: OnDelete` ensures pods do NOT restart automatically).
4. **Upgrade Standby Nodes First (one at a time)**:
   - Delete one standby pod (`kubectl delete pod vault-1 -n vault`).
   - Wait for pod Ready, auto-unseal (`Sealed: false`), and Raft peer sync.
   - Repeat for remaining standby pods.
5. **Step Down Active Leader & Upgrade Final Node**:
   ```bash
   vault operator step-down
   ```
   - Confirm leadership transferred to an already-upgraded node (`vault operator raft list-peers`).
   - Delete the former leader pod and wait for Ready + unsealed status.
6. **Post-Hop Smoke Verification (Staging / Prod)**:
   - Verify `vault status` reports target version and `Sealed: false`.
   - Verify K8s auth login, KV v2 read, dynamic DB/PKI lease issuance, and SIEM audit log ingestion.

---

## 4. Rollback Procedure

> **Warning:** Vault Raft storage format changes across minor versions are **not backward-compatible** by simply downgrading the binary.

If a hop fails validation:
1. Stop rolling further pods immediately.
2. Restore the pre-hop Raft snapshot taken in Step 1 (`vault operator raft snapshot restore -force <snapshot>.snap`) onto pods running the **previous** minor version.
3. Re-verify `vault operator raft list-peers`, unseal state, and client auth before resuming traffic.
