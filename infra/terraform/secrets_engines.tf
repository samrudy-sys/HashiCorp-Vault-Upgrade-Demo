# Legacy KV v1 mount — must be upgraded to KV v2 for Vault 1.18 target architecture
resource "vault_mount" "payments_kv" {
  path        = "secret"
  type        = "kv"
  description = "Payments application secrets"
  options = {
    version = "1"
  }
}

# Deprecated resource removed in hashicorp/vault provider v4 — replace with vault_mount (type = "pki")
resource "vault_pki_secret_backend" "internal_pki" {
  path                      = "pki_int"
  description               = "Internal service mTLS intermediate CA"
  default_lease_ttl_seconds = 86400
  max_lease_ttl_seconds     = 2592000
}
