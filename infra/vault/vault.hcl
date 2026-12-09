# Vault Server Configuration (Baseline: Vault 1.14.10)
ui = true
disable_mlock = true

# WARNING: Legacy setting left enabled from 1.14 migration — must be removed for 1.18 security baseline
raw_storage_endpoint = true

api_addr     = "https://vault.internal.example.com:8200"
cluster_addr = "https://vault-0.vault-internal:8201"

default_lease_ttl = "1h"
max_lease_ttl     = "24h"

listener "tcp" {
  address         = "0.0.0.0:8200"
  cluster_address = "0.0.0.0:8201"
  tls_cert_file   = "/vault/tls/tls.crt"
  tls_key_file    = "/vault/tls/tls.key"
  tls_min_version = "tls12"
}

storage "raft" {
  path    = "/vault/data"
  node_id = "vault-0"
}

telemetry {
  prometheus_retention_time = "24h"
  disable_hostname          = true
}
