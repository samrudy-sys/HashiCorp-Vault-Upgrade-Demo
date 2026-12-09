terraform {
  required_version = ">= 1.5.0"

  required_providers {
    vault = {
      source  = "hashicorp/vault"
      version = "~> 3.18"
    }
  }
}

provider "vault" {
  # Address and auth token are injected via CI/CD OIDC (VAULT_ADDR / VAULT_TOKEN).
  # Never hardcode Vault credentials in Terraform files.
}
