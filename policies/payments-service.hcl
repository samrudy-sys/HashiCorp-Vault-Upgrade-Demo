# Vault 1.18 least-privilege policy for payments-service (KV v2)

path "secret/data/payments/*" {
  capabilities = ["read", "list"]
}

path "secret/metadata/payments/*" {
  capabilities = ["read", "list"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}
