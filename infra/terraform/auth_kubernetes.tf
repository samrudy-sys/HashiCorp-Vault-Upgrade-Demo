resource "vault_auth_backend" "kubernetes" {
  type = "kubernetes"
  path = "kubernetes"
}

resource "vault_kubernetes_auth_backend_config" "prod_eks" {
  backend                = vault_auth_backend.kubernetes.path
  kubernetes_host        = var.kubernetes_host
  disable_iss_validation = true
}

resource "vault_kubernetes_auth_backend_role" "payments_api" {
  backend                          = vault_auth_backend.kubernetes.path
  role_name                        = "payments-api"
  bound_service_account_names      = ["payments-api"]
  bound_service_account_namespaces = ["payments"]
  token_ttl                        = 3600
  token_policies                   = ["payments-service"]
}
