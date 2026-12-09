terraform {
  required_version = ">= 1.5.0"

  required_providers {
    vault = {
      source  = "hashicorp/vault"
      version = "~> 4.5"
    }
  }
}

provider "vault" {
  # Address and auth token are injected via CI/CD OIDC (VAULT_ADDR / VAULT_TOKEN).
  # Never hardcode Vault credentials in Terraform files.
}
