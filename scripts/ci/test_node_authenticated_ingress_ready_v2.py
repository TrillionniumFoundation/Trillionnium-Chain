"""Explicit current serde157 dependency admission; historical drivers unchanged."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from hia.platform.node_authenticated_ingress import ready_v2 as current
from hia.platform.node_authenticated_ingress import ready_current_dependency_v2 as dependency

ROOT = Path(__file__).resolve().parents[2]

class ReadyIngressSerde157SuccessorTests(TestCase):
    def test_exact_current_lock_and_historical_refusal(self):
        self.assertEqual(dependency.require_current_lock(ROOT), dependency.CURRENT_LOCK)
        with TemporaryDirectory() as d:
            tree = Path(d)
            lock = tree / "trillionnium/Cargo.lock"
            lock.parent.mkdir()
            lock.write_bytes(b"not the admitted lock")
            with self.assertRaises(ValueError):
                dependency.require_current_lock(tree)

    def test_exact_selected_serde_graph_and_negative_controls(self):
        row = {"features": ["default", "std"], "package_id": "registry+https://github.com/rust-lang/crates.io-index#serde_json@1.0.157"}
        self.assertEqual(dependency.require_current_serde_artifacts([row]), row)
        for rejected in ([], [row, row], [{**row, "features": ["default", "std", "arbitrary_precision"]}],
                         [{**row, "package_id": row["package_id"].replace("1.0.157", "1.0.149")}]):
            with self.subTest(rejected=rejected), self.assertRaises(ValueError):
                dependency.require_current_serde_artifacts(rejected)

    def test_original_and_current_compile_routes_remain_distinct(self):
        q = object.__new__(current.Qualification)
        q.env = {}
        q.trees = {"old": {"path": ROOT}, "new": {"path": ROOT}}
        with mock.patch.object(current.legacy, "file_identity", return_value=current.OLD_LOCK), \
             mock.patch.object(current.legacy.Qualification, "compile", return_value="historical") as old, \
             mock.patch.object(dependency, "compile_current", return_value="current") as new:
            self.assertEqual(q.compile("original", "old", []), "historical")
            old.assert_called_once_with("original", "old", [])
            self.assertEqual(q.compile("default", "new", []), "current")
            new.assert_called_with(q, "default", "new", [])
            self.assertEqual(q.compile("native", "new", ["--all-features"]), "current")
            new.assert_called_with(q, "native", "new", ["--all-features"])
            self.assertEqual(q.env, {})
        q.env[next(iter(current.NATIVE_PROFILES))] = "selfhost"
        with self.assertRaises(ValueError):
            q.compile("default", "new", [])

    def test_current_build_report_refuses_historical_profile(self):
        with self.assertRaises(ValueError):
            dependency.validate_current_build_report("original", {}, {}, {}, {})
