# Baseline Vault 1.14 policy for payments-service
# Issues: legacy KV v1 path (secret/payments/*) and overly broad sys/* sudo

path "secret/payments/*" {
  capabilities = ["read", "list"]
}

path "sys/*" {
  capabilities = ["read", "sudo"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}
