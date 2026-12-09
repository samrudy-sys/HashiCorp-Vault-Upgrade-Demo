variable "kubernetes_host" {
  type        = string
  description = "Kubernetes API server endpoint for Vault K8s auth backend"
  default     = "https://kubernetes.default.svc:443"
}
