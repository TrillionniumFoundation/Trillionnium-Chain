from pathlib import Path
from unittest import TestCase
from hia.tests.node_history_binding_current_scope_v2 import serde_artifact
from hia.tests.node_history_binding_current_scope_v3 import admit

ROOT = Path(__file__).resolve().parents[2]

class CurrentOrdinaryReferenceScopeTestsV3(TestCase):
    def test_exact_current_two_source_roles(self):
        self.assertEqual(len(admit(ROOT, "history")), 12)
        self.assertEqual(len(admit(ROOT, "binding")), 12)
        with self.assertRaises(ValueError):
            admit(ROOT, "unknown")

    def test_exact_current_dependency_and_historical_refusal(self):
        row = {"target":{"name":"serde_json"}, "package_id":"registry+https://github.com/rust-lang/crates.io-index#serde_json@1.0.157","features":["default","std"]}
        self.assertEqual(serde_artifact(row), row)
        for bad in ({**row,"package_id":row["package_id"].replace("1.0.157","1.0.149")}, {**row,"features":[]}, {**row,"target":{"name":"other"}}):
            with self.assertRaises(ValueError):
                serde_artifact(bad)
