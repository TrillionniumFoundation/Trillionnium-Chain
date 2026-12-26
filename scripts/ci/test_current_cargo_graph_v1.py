"""Negative and scope controls for current graph-only V1, not native qualification."""
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest import mock

import check_current_cargo_graph_v1 as current
import check_native_cell_successor as historical


def graph(label, all_features):
    packages = tomllib.loads((current.ROOT / label / "Cargo.lock").read_text())["package"]
    if label == "trillionnium" and not all_features:
        packages = [p for p in packages if (p["name"], p["version"]) not in historical.OPTIONAL_NATIVE]
    packages = [dict(row, id=f"package-{n}") for n, row in enumerate(packages)]
    ids = [p["id"] for p in packages]
    members = [p["id"] for p in packages if p.get("source") is None]
    # Fuzz has path dependencies outside its one-member workspace, so select its
    # actual member rather than inferring membership from source=None alone.
    if label == "tests/fuzz":
        members = [p["id"] for p in packages if p["name"] == "trnm-development-fuzz"]
    return dict(packages=packages, resolve=dict(nodes=[{"id": i} for i in ids]),
                workspace_members=members, workspace_root=str(current.ROOT / label))


class CurrentGraphTests(unittest.TestCase):
    def test_current_locks_are_distinct_from_historical(self):
        self.assertEqual(current.lock_digests(), current.LOCK_SHA256)
        for label, digest in current.LOCK_SHA256.items():
            self.assertNotEqual(digest, historical.PINS[label + "/Cargo.lock"])

    def test_lock_change_refuses_before_starting_cargo(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for label in current.LOCK_SHA256:
                (root / label).mkdir(parents=True)
                (root / label / "Cargo.lock").write_bytes((current.ROOT / label / "Cargo.lock").read_bytes())
            for label in current.LOCK_SHA256:
                path = root / label / "Cargo.lock"
                exact = path.read_bytes()
                path.write_bytes(exact + b"\n")
                with mock.patch.object(current, "ROOT", root), mock.patch.object(current.subprocess, "run") as run:
                    with self.assertRaisesRegex(ValueError, "current V1 lock identity differs"):
                        current.check()
                    run.assert_not_called()
                path.write_bytes(exact)

    def test_all_graphs_reject_same_count_wrong_identity(self):
        for _, label, all_features, expected in current.GRAPHS:
            data = graph(label, all_features)
            self.assertEqual(current.check_graph(label, json.dumps(data), all_features, expected),
                             {"workspace_members": expected[0], "resolved_identities": expected[1]})
            for field in ("name", "version", "source"):
                changed = copy.deepcopy(data)
                changed["packages"][0][field] = "other"
                self.assertEqual(historical.graph_counts(label, json.dumps(changed), all_features=all_features), expected)
                with self.assertRaisesRegex(ValueError, "resolved lock identities differ"):
                    current.check_graph(label, json.dumps(changed), all_features, expected)
            changed = copy.deepcopy(data)
            for field in ("name", "version", "source"):
                if field in changed["packages"][1]:
                    changed["packages"][0][field] = changed["packages"][1][field]
                else:
                    changed["packages"][0].pop(field, None)
            with self.assertRaisesRegex(ValueError, "resolved lock identities differ"):
                current.check_graph(label, json.dumps(changed), all_features, expected)

    def test_default_native_cannot_stand_for_all_features(self):
        with self.assertRaisesRegex(ValueError, "different graph cardinality"):
            current.check_graph("trillionnium", json.dumps(graph("trillionnium", False)), True, (26, 187))

    def test_nonzero_cargo_is_not_a_graph_pass(self):
        with mock.patch.object(current.subprocess, "check_output", return_value="cargo test"), \
                mock.patch.object(current.subprocess, "run", return_value=subprocess.CompletedProcess(
                    ["cargo"], 101, stdout=b"{}", stderr=b"original failure")):
            with self.assertRaisesRegex(RuntimeError, "exit 101: original failure"):
                current.check()

    def test_success_report_keeps_qualification_out_of_scope(self):
        def run(argv, **_kwargs):
            label = argv[argv.index("--manifest-path") + 1].removesuffix("/Cargo.toml")
            self.assertIn("--locked", argv)
            self.assertIn("--offline", argv)
            return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(
                graph(label, "--all-features" in argv)).encode(), stderr=b"")
        with mock.patch.object(current.subprocess, "check_output", return_value="cargo test"), \
                mock.patch.object(current.subprocess, "run", side_effect=run):
            report = current.check(offline=True)
        self.assertEqual(report["result"], "LOCKED_GRAPH_IDENTITIES_MATCH")
        self.assertEqual(set(report["graphs"]), {row[0] for row in current.GRAPHS})
        for key in ("native_controls_executed", "historical_ci_qualified", "hosted_ci",
                    "worker_execution_verified", "payment_authority", "production_activation"):
            self.assertIs(report[key], False)


if __name__ == "__main__":
    unittest.main()
