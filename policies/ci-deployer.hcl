# Baseline Vault 1.14 policy for CI policy deployer
# Issues: deprecated sys/policy/* path and dangerous sys/raw/* capability

path "sys/policy/*" {
  capabilities = ["create", "read", "update", "delete", "list"]
}

path "sys/raw/*" {
  capabilities = ["read", "list"]
}

path "sys/mounts" {
  capabilities = ["read"]
}
