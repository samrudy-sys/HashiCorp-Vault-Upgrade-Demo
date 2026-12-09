"""Regression test suite for the HashiCorp Vault 1.14 -> 1.18 upgrade demo.

Before remediation (on `main`), control-file & transparency-doc tests pass while
upgrade assertions fail. After Devin runs `playbooks/vault-upgrade-playbook.md`,
all tests must pass.
"""

from __future__ import annotations

import inspect
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "services" / "payments-secrets-client"))

import audit_vault_upgrade  # noqa: E402
from vault_client import PaymentsVaultClient  # noqa: E402


class TestControlFilesUntouched(unittest.TestCase):
    """Compliant control files must remain intact and minimal."""

    def test_audit_tf_control_file_intact(self) -> None:
        content = (REPO_ROOT / "infra/terraform/audit.tf").read_text(encoding="utf-8")
        self.assertIn('resource "vault_audit" "file_audit"', content)
        self.assertIn('log_raw   = "false"', content)

    def test_readonly_metrics_policy_control_file_intact(self) -> None:
        content = (REPO_ROOT / "policies/readonly-metrics.hcl").read_text(encoding="utf-8")
        self.assertIn('path "sys/metrics"', content)
        self.assertNotIn("sudo", content)


class TestTransparencyDocsPresent(unittest.TestCase):
    """Devin capability boundaries and operator runbook guardrails must exist."""

    def test_capability_boundaries_doc(self) -> None:
        doc = (REPO_ROOT / "docs/devin-capability-boundaries.md").read_text(encoding="utf-8")
        self.assertIn("Unseal Keys", doc)
        self.assertIn("sandbox-only", doc)

    def test_operator_runbook_stepped_hops(self) -> None:
        runbook = (REPO_ROOT / "docs/operator-upgrade-runbook.md").read_text(encoding="utf-8")
        for ver in ("1.15.11", "1.16.10", "1.17.9", "1.18.3"):
            self.assertIn(ver, runbook)
        self.assertIn("vault operator step-down", runbook)
        self.assertIn("vault operator raft snapshot save", runbook)


class TestVault118UpgradeState(unittest.TestCase):
    """Assertions that verify all 12 Vault 1.18 upgrade requirements are satisfied."""

    def test_audit_has_zero_findings(self) -> None:
        findings = audit_vault_upgrade.run_audit()
        self.assertEqual(
            findings,
            [],
            f"Expected 0 Vault 1.18 audit findings, found {len(findings)}: {[f.rule_id for f in findings]}",
        )

    def test_helm_uses_ondelete_and_118(self) -> None:
        helm = (REPO_ROOT / "infra/helm/vault-values.yaml").read_text(encoding="utf-8")
        self.assertIn('tag: "1.18.3"', helm)
        self.assertIn('chartVersion: "0.28.1"', helm)
        self.assertIn('updateStrategyType: "OnDelete"', helm)
        self.assertIn('tls_min_version = "tls13"', helm)

    def test_python_client_defaults_and_namespace(self) -> None:
        sig = inspect.signature(PaymentsVaultClient.__init__)
        self.assertTrue(
            sig.parameters["verify_tls"].default,
            "PaymentsVaultClient must default to verify_tls=True",
        )
        self.assertIn(
            "namespace",
            sig.parameters,
            "PaymentsVaultClient must support optional Enterprise `namespace` parameter",
        )
        src = (REPO_ROOT / "services/payments-secrets-client/vault_client.py").read_text(encoding="utf-8")
        self.assertIn("/v1/secret/data/payments/", src)
        self.assertIn("/v1/sys/policies/acl/", src)
        self.assertIn("X-Vault-Namespace", src)


if __name__ == "__main__":
    unittest.main()
