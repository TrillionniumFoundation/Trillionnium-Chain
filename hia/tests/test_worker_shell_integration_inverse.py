"""Current-source mutations cannot enter the retained original Worker oracle."""
import unittest

from hia.tests import worker_audit_shell_projection as shell
from hia.tests import worker_shell_integration_inverse as integration


class WorkerShellIntegrationInverse(unittest.TestCase):
    def test_complete_current_sources_recover_exact_predecessor(self):
        live = integration.capture()
        rows = integration.contract()["sources"]
        for name in integration.SOURCES:
            self.assertEqual(integration.identity(integration.inverse(name, live[name])),
                             rows[name]["previous"])

    def test_stale_and_mutated_current_sources_are_rejected(self):
        live = integration.capture()
        for name in integration.SOURCES:
            raw = live[name]
            for altered in (raw + b"\n", raw[:-1], b" " + raw[1:],
                            integration.inverse(name, raw)):
                with self.subTest(name=name, size=len(altered)):
                    with self.assertRaises(ValueError):
                        integration.inverse(name, altered)

    def test_existing_exact_original_chain_stays_active(self):
        live, prior = shell.capture(integration.ROOT)
        for name in shell.ROWS:
            self.assertEqual(shell.identity(prior[name]), shell.ROWS[name][1])
        self.assertEqual(live["trillionnium/crates/trnm-worker-agent/src/main.rs"],
                         integration.capture()["trillionnium/crates/trnm-worker-agent/src/main.rs"])
