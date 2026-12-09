# KV v2 mount for Vault 1.18 target architecture
resource "vault_mount" "payments_kv" {
  path        = "secret"
  type        = "kv"
  description = "Payments application secrets"
  options = {
    version = "2"
  }
}

resource "vault_mount" "internal_pki" {
  path                      = "pki_int"
  type                      = "pki"
  description               = "Internal service mTLS intermediate CA"
  default_lease_ttl_seconds = 86400
  max_lease_ttl_seconds     = 2592000
}
