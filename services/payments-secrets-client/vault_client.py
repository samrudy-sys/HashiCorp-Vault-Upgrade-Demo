"""Payments service Vault client (Vault 1.18 / KV v2).

Supports KV v2 secret paths (`/v1/secret/data/payments/<key>`), ACL policy reads
via `/v1/sys/policies/acl/<name>`, strict TLS verification by default, and
optional Enterprise `X-Vault-Namespace` headers.
"""

from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.request
from typing import Any, Dict, Optional


class PaymentsVaultClient:
    def __init__(
        self,
        addr: str,
        token: str,
        verify_tls: bool = True,
        ca_bundle: Optional[str] = None,
        namespace: Optional[str] = None,
    ) -> None:
        self.addr = addr.rstrip("/")
        self.token = token
        self.verify_tls = verify_tls
        self.ca_bundle = ca_bundle
        self.namespace = namespace

    def _ssl_context(self) -> Optional[ssl.SSLContext]:
        if not self.addr.startswith("https://"):
            return None
        if not self.verify_tls:
            return ssl._create_unverified_context()
        return ssl.create_default_context(cafile=self.ca_bundle)

    def _request(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        url = f"{self.addr}{path}"
        headers = {
            "X-Vault-Token": self.token,
            "Content-Type": "application/json",
        }
        if self.namespace:
            headers["X-Vault-Namespace"] = self.namespace
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, context=self._ssl_context(), timeout=10) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else {}

    def write_payment_secret(self, name: str, secret_data: Dict[str, Any]) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"/v1/secret/data/payments/{name}",
            payload={"data": secret_data},
        )

    def read_payment_secret(self, name: str) -> Dict[str, Any]:
        resp = self._request("GET", f"/v1/secret/data/payments/{name}")
        return resp.get("data", {}).get("data", {})

    def read_acl_policy(self, policy_name: str) -> str:
        resp = self._request("GET", f"/v1/sys/policies/acl/{policy_name}")
        return resp.get("data", {}).get("policy", "")

    def login_approle(self, role_id: str, secret_id: str) -> str:
        resp = self._request(
            "POST",
            "/v1/auth/approle/login",
            payload={"role_id": role_id, "secret_id": secret_id},
        )
        token = resp["auth"]["client_token"]
        self.token = token
        return token
