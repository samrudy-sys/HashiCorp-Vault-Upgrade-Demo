# Compliant control policy — already least-privilege and Vault 1.18 compatible.
# Do NOT modify during the upgrade.

path "sys/metrics" {
  capabilities = ["read"]
}

path "sys/health" {
  capabilities = ["read"]
}
