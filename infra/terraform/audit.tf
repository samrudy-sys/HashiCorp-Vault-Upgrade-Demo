# Compliant control file — already Vault 1.18 and provider v4 compatible.
# Do NOT modify during the upgrade.
resource "vault_audit" "file_audit" {
  type = "file"

  options = {
    file_path = "/vault/audit/vault_audit.log"
    log_raw   = "false"
  }
}
