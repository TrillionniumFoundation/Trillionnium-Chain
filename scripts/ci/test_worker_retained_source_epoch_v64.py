"""Source-only controls for the explicit retained Worker current epoch."""
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.worker_current_graph_v64 import retained_source_epoch as epoch


class RetainedCurrentSourceEpochControls(unittest.TestCase):
    def test_exact_source_rosters_and_distinct_execution_claims(self):
        data = epoch.load_relation()
        self.assertEqual(len(data["changes"]), 27)
        self.assertEqual(len(data["current_support"]), 54)
        self.assertEqual(len(epoch.CARGO_FILES), 9)
        self.assertEqual(data["original_fixed_input_count"], 435)
        self.assertEqual(data["original_catalogue_union_count"], 838)
        self.assertEqual(data["named_audit_protocol_workspace_count"], 29)
        self.assertEqual(data["actual_current_graph_workspace_count"], 30)
        self.assertIs(data["current_build_observer_execution_claimed"], False)
        self.assertIs(data["source_epoch_qualifies_native"], False)

    def test_all_actual_current_files_have_complete_finite_inverse(self):
        data = epoch.load_relation()
        for name, item in data["changes"].items():
            with self.subTest(path=name):
                row = item["relation"]
                actual, _ = epoch.finite.read_exact(ROOT, name, row["after"]["mode"])
                old = epoch.finite.apply_modified(actual, row, reverse=True)
                self.assertEqual(epoch.verify_pair(name, old, actual, data), row)
                self.assertTrue(epoch.finite.matches(old, row["before"]))
                self.assertEqual(epoch.finite.apply_modified(old, row), actual)

    def test_every_changed_source_rejects_foreign_preimage_and_postimage(self):
        data = epoch.load_relation()
        for name, item in data["changes"].items():
            row = item["relation"]
            actual, _ = epoch.finite.read_exact(ROOT, name, row["after"]["mode"])
            old = epoch.finite.apply_modified(actual, row, reverse=True)
            with self.subTest(path=name, image="historical"):
                with self.assertRaises(ValueError):
                    epoch.verify_pair(name, old + b"\n", actual, data)
            with self.subTest(path=name, image="current"):
                with self.assertRaises(ValueError):
                    epoch.verify_pair(name, old, actual + b"\n", data)

    def test_unknown_or_removed_source_and_support_paths_are_refused(self):
        data = epoch.load_relation()
        for key in ("changes", "current_support"):
            missing = copy.deepcopy(data)
            missing[key].pop(next(iter(missing[key])))
            with self.subTest(collection=key, kind="missing"):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(missing)
            extra = copy.deepcopy(data)
            extra[key]["unexpected-current-source.py"] = next(iter(extra[key].values()))
            with self.subTest(collection=key, kind="extra"):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(extra)
        with self.assertRaises(ValueError):
            epoch.verify_pair("unexpected-current-source.py", b"", b"", data)

    def test_false_counts_modes_or_native_claims_are_refused(self):
        data = epoch.load_relation()
        for key in ("original_fixed_input_count", "original_catalogue_union_count",
                    "named_audit_protocol_workspace_count", "actual_current_graph_workspace_count"):
            changed = copy.deepcopy(data)
            changed[key] = float(changed[key])
            with self.subTest(field=key):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(changed)
        changed = copy.deepcopy(data)
        next(iter(changed["changes"].values()))["relation"]["after"]["mode"] = True
        with self.assertRaises(ValueError):
            epoch.validate_relation(changed)
        for key in ("original_native_commands_changed", "current_build_observer_execution_claimed",
                    "source_epoch_qualifies_native"):
            changed = copy.deepcopy(data)
            changed[key] = True
            with self.subTest(field=key):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(changed)

    def test_finite_operation_offset_or_payload_tampering_is_refused(self):
        data = epoch.load_relation()
        name = "hia/platform/bench/main_build.py"
        row = data["changes"][name]["relation"]
        current, _ = epoch.finite.read_exact(ROOT, name, row["after"]["mode"])
        old = epoch.finite.apply_modified(current, row, reverse=True)
        for field, value in (("before_offset", -1), ("after_offset", -1),
                             ("old_hex", "00"), ("new_hex", "00")):
            changed = copy.deepcopy(data)
            changed["changes"][name]["relation"]["edits"][0][field] = value
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    epoch.verify_pair(name, old, current, changed)

    def test_all_explicit_support_files_match_the_reviewed_current_identity(self):
        data = epoch.load_relation()
        for name, wanted in data["current_support"].items():
            with self.subTest(path=name):
                raw, _ = epoch.finite.read_exact(ROOT, name, wanted["mode"])
                self.assertTrue(epoch.finite.matches(raw, wanted))

    def test_named_audit_and_bench_acceptance_changes_are_not_hidden(self):
        data = epoch.load_relation()
        self.assertEqual(data["bench_image_capacity"], {
            "original_payload_limit": 950272, "current_payload_limit": 1043920,
            "image_capacity": 1048576, "prefix_bytes": 4656, "original_timeout_seconds": 30})
        self.assertEqual(data["changes"]["hia/platform/bench/main_build.py"]["category"],
                         "bench_image_acceptance_capacity")
        self.assertNotEqual(data["named_audit_protocol_workspace_count"],
                            data["actual_current_graph_workspace_count"])
        for field in ("original_payload_limit", "current_payload_limit", "original_timeout_seconds"):
            changed = copy.deepcopy(data)
            changed["bench_image_capacity"][field] += 1
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(changed)


if __name__ == "__main__":
    unittest.main()
