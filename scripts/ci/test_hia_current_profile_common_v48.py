#!/usr/bin/env python3
"""V48 adapter refusal controls; synthetic fixtures never qualify native code."""
from __future__ import annotations

import copy
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

import hia_current_profile_common_v48 as common
import run_generation_current_consumers_v48 as runner


def original_profile(kind):
    return {"test": True, "debug_assertions": True, "overflow_checks": True,
            "debuginfo": 2, "opt_level": "3" if kind == "node" else "0"}


def fixture_archives(root, copies=1):
    """Ordinary fixture files for byte-binding tests, never executable objects."""
    result = {role: [] for role in common.COMMON_COMPONENTS}
    for index in range(copies):
        cargo_output = root / "target/debug/build" / ("trnm-generation-prepare-boundary-" + str(index)) / "out"
        for role in common.COMMON_COMPONENTS:
            spec, stem = runner.COORDINATORS[role], runner.object_stem(role)
            directory = cargo_output / spec["directory"]
            directory.mkdir(parents=True)
            row = {"cargo_output": str(cargo_output), "directory": str(directory),
                   "receipt_path": str(directory / spec["receipt"])}
            observed = {}
            for name, field in ((spec["receipt"], "receipt"), (stem + "-raw.o", "raw_object"),
                                (stem + ".o", "object"), (spec["archive"], "archive")):
                raw = ("NONEXECUTABLE_UNIT_FIXTURE:" + role + ":" + name).encode()
                (directory / name).write_bytes(raw)
                row[field] = common.identity(raw)
                observed[name] = common.identity(raw)
            row["independent_readback"] = {"status": "PASS", "role": stem,
                "artifact_directory": str(directory), "recorded_producer_directory": str(directory),
                "artifacts": observed, "synthetic_fixture_is_native_qualification": False}
            result[role].append(row)
    return result


class OriginalProfiles(unittest.TestCase):
    def test_all_three_original_profiles_are_accepted(self):
        for kind in common.LIBRARIES:
            common.verify_original_test_profile(original_profile(kind), kind)

    def test_reduced_or_coerced_profile_values_are_refused(self):
        for kind in common.LIBRARIES:
            profile = original_profile(kind)
            for key, changes in (("test", (False, 1, "true", None)),
                                 ("debug_assertions", (False, 1, "true", None)),
                                 ("overflow_checks", (False, 1, "true", None)),
                                 ("debuginfo", (0, 1, True, 2.0, "2", None)),
                                 ("opt_level", ("1", "2", 0, 3, None))):
                for change in changes:
                    with self.subTest(kind=kind, key=key, change=change), self.assertRaises(ValueError):
                        common.verify_original_test_profile({**profile, key: change}, kind)
                with self.subTest(kind=kind, missing=key), self.assertRaises(ValueError):
                    common.verify_original_test_profile({name: value for name, value in profile.items()
                                                         if name != key}, kind)

    def test_node_optimization_cannot_be_transferred_to_other_libraries(self):
        for kind in ("m12", "provider"):
            with self.assertRaises(ValueError):
                common.verify_original_test_profile(original_profile("node"), kind)
        with self.assertRaises(ValueError):
            common.verify_original_test_profile(original_profile("m12"), "node")

    def test_implicit_library_and_nonobject_profiles_are_refused(self):
        for kind in (None, "boundary", "default", "unknown", True):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                common.verify_original_test_profile(original_profile("m12"), kind)
        for value in (None, [], True, "profile"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                common.verify_original_test_profile(value, "m12")


class ActualSourceBinding(unittest.TestCase):
    def test_ordinary_new_runner_is_selected_without_historical_aliases(self):
        self.assertIs(common._runner(), runner)
        self.assertEqual(common.COMMON_COMPONENTS, runner.COMMON_COMPONENTS)
        self.assertEqual(common.DIGEST_COMPONENTS, runner.DIGEST_COMPONENTS)

    def test_foreign_runner_path_and_root_are_refused(self):
        values = {"__file__": runner.__file__, "ROOT": runner.ROOT,
                  "COMMON_COMPONENTS": runner.COMMON_COMPONENTS, "DIGEST_COMPONENTS": runner.DIGEST_COMPONENTS}
        for key, change in (("__file__", __file__), ("ROOT", runner.ROOT.parent),
                            ("COMMON_COMPONENTS", common.STREAM_COMPONENTS), ("DIGEST_COMPONENTS", ())):
            with patch.object(common.importlib, "import_module", return_value=SimpleNamespace(**{**values, key: change})):
                with self.subTest(key=key), self.assertRaises(ValueError):
                    common._runner()

    def test_actual_helper_must_be_present_and_byte_bound_in_source_interval(self):
        observed = common.identity((common.ROOT / common.HELPER).read_bytes())
        self.assertEqual(common._bound_helper({"sources": {common.HELPER: observed}}), observed)
        for source in ({}, {"sources": {}}, {"sources": {common.HELPER: None}},
                       {"sources": {common.HELPER: {**observed, "bytes": True}}},
                       {"sources": {common.HELPER: {**observed, "sha256": "0" * 64}}}):
            with self.subTest(source=source), self.assertRaises(ValueError):
                common._bound_helper(source)


class ActualCargoRosters(unittest.TestCase):
    def test_all_roles_share_every_actual_cargo_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rows = fixture_archives(root, copies=2)
            roster = common._receipt_roster(runner, root / "target", rows["readback"])
            self.assertEqual(set(roster), set(common.COMMON_COMPONENTS))
            self.assertTrue(all(len(paths) == 2 for paths in roster.values()))

    def test_missing_role_and_extra_cargo_invocations_are_refused(self):
        for role in common.COMMON_COMPONENTS:
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                rows = fixture_archives(root)
                Path(rows[role][0]["receipt_path"]).unlink()
                with self.subTest(role=role), self.assertRaisesRegex(ValueError, "omitted"):
                    common._receipt_roster(runner, root / "target", rows["readback"])
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rows = fixture_archives(root, copies=2)
            with self.assertRaisesRegex(ValueError, "different actual Cargo"):
                common._receipt_roster(runner, root / "target", rows["readback"][:1])

    def test_duplicate_relative_or_empty_fold_output_rosters_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rows = fixture_archives(root)
            for changed in (None, [], {}, rows["readback"] * 2, [{"cargo_output": "relative"}], [{}]):
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    common._receipt_roster(runner, root / "target", changed)


class RecoveryArtifactIntervals(unittest.TestCase):
    def test_both_objects_and_all_eight_artifacts_are_bound_independent_of_dict_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            rows = fixture_archives(Path(temporary), copies=2)
            rows = {role: rows[role] for role in sorted(rows)}
            objects, captured = common._recovery_objects(runner, rows)
            self.assertEqual(set(objects), {"context", "checkpoint"})
            self.assertEqual(len(captured), 16)
            self.assertTrue(all(raw.startswith(b"NONEXECUTABLE_UNIT_FIXTURE:") for raw in objects.values()))

    def test_any_actual_receipt_raw_normalized_or_archive_change_is_refused(self):
        for role in common.DIGEST_COMPONENTS:
            spec, stem = runner.COORDINATORS[role], runner.object_stem(role)
            for name in (spec["receipt"], stem + "-raw.o", stem + ".o", spec["archive"]):
                with tempfile.TemporaryDirectory() as temporary:
                    rows = fixture_archives(Path(temporary))
                    path = Path(rows[role][0]["directory"]) / name
                    path.write_bytes(path.read_bytes() + b"changed")
                    with self.subTest(role=role, name=name), self.assertRaisesRegex(ValueError, "artifact changed"):
                        common._recovery_objects(runner, rows)

    def test_a_linked_or_nonregular_artifact_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            rows = fixture_archives(Path(temporary))
            path = Path(rows["recovery_context"][0]["directory"]) / "context.o"
            renamed = path.with_suffix(".fixture")
            path.rename(renamed)
            path.symlink_to(renamed)
            with self.assertRaisesRegex(ValueError, "Noncanonical regular"):
                common._recovery_objects(runner, rows)

    def test_duplicate_missing_and_mixed_cargo_rosters_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            original = fixture_archives(Path(temporary))
            for role in common.COMMON_COMPONENTS:
                for action in ("missing", "empty", "duplicate", "different"):
                    rows = copy.deepcopy(original)
                    if action == "missing":
                        del rows[role]
                    elif action == "empty":
                        rows[role] = []
                    elif action == "duplicate":
                        rows[role] *= 2
                    else:
                        rows[role][0]["cargo_output"] += "-other"
                    with self.subTest(role=role, action=action), self.assertRaises(ValueError):
                        common._recovery_objects(runner, rows)

    def test_artifact_or_recorded_producer_directory_relabeling_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            original = fixture_archives(Path(temporary))
            for role in common.DIGEST_COMPONENTS:
                for key in ("directory", "receipt_path", "artifact_directory", "recorded_producer_directory"):
                    rows = copy.deepcopy(original)
                    row = rows[role][0]
                    target = row["independent_readback"] if key.endswith("_directory") else row
                    target[key] += "-other"
                    with self.subTest(role=role, key=key), self.assertRaises(ValueError):
                        common._recovery_objects(runner, rows)

    def test_independent_readback_must_cover_each_exact_artifact(self):
        with tempfile.TemporaryDirectory() as temporary:
            original = fixture_archives(Path(temporary))
            for role in common.DIGEST_COMPONENTS:
                row = original[role][0]
                for name in row["independent_readback"]["artifacts"]:
                    rows = copy.deepcopy(original)
                    del rows[role][0]["independent_readback"]["artifacts"][name]
                    with self.subTest(role=role, name=name), self.assertRaisesRegex(ValueError, "roster changed"):
                        common._recovery_objects(runner, rows)

    def test_updated_hashes_cannot_hide_different_objects_between_cargo_invocations(self):
        with tempfile.TemporaryDirectory() as temporary:
            rows = fixture_archives(Path(temporary), copies=2)
            row = rows["recovery_context"][1]
            path = Path(row["directory"]) / "context.o"
            path.write_bytes(path.read_bytes() + b"new-claim")
            changed = common.identity(path.read_bytes())
            row["object"] = changed
            row["independent_readback"]["artifacts"]["context.o"] = changed
            with self.assertRaisesRegex(ValueError, "different recovery objects"):
                common._recovery_objects(runner, rows)


class NativeEntryRosters(unittest.TestCase):
    pair = {runner.COORDINATORS[role]["entry"] for role in common.DIGEST_COMPONENTS}
    permitted = {*pair, "trnm_g44_readback_step", "trnm_g45_checkpoint_step"}

    @staticmethod
    def reader(names, info=18):
        parsed = SimpleNamespace(tables={1: [(name, info, 1, 0, 1) for name in names]})
        return SimpleNamespace(link_readback=SimpleNamespace(Image=Mock(return_value=parsed)))

    def test_consumers_keep_complete_rosters_and_boundary_keeps_mandatory_pair(self):
        for kind in ("m12", "node"):
            common._native_roster(runner, self.reader(self.permitted), b"fixture", kind, self.permitted)
            with self.assertRaisesRegex(ValueError, "omitted"):
                common._native_roster(runner, self.reader(self.pair), b"fixture", kind, self.permitted)
        common._native_roster(runner, self.reader(self.pair), b"fixture", "provider", self.permitted)
        common._native_roster(runner, self.reader(self.permitted), b"fixture", "provider", self.permitted)

    def test_boundary_cannot_omit_either_digest(self):
        for missing in self.pair:
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, "omitted"):
                common._native_roster(runner, self.reader(self.pair - {missing}), b"fixture", "provider", self.permitted)

    def test_unselected_or_nonglobal_native_entries_are_refused_for_every_library(self):
        for kind in common.LIBRARIES:
            for names, info in ((*[(self.permitted, flag) for flag in (2, 17, 34)],
                                 (self.permitted | {"trnm_g99_unselected"}, 18))):
                with self.subTest(kind=kind, names=names, info=info), self.assertRaises(ValueError):
                    common._native_roster(runner, self.reader(names, info), b"fixture", kind, self.permitted)


class LinkedReadbackAdmission(unittest.TestCase):
    def test_all_three_actual_libraries_and_explicit_pair_are_required_before_reading(self):
        pair = NativeEntryRosters.pair
        for suites in ({}, {"m12": {}, "node": {}}, {"m12": {}, "node": {}, "boundary": {}}, None):
            with self.subTest(suites=suites), self.assertRaises(ValueError):
                common.linked_recovery(Path("/fixture"), suites, {}, pair)
        for permitted in (None, [], set(), list(pair), {"trnm_g47_recovery_context"}, pair | {"rust_function"}):
            with self.subTest(permitted=permitted), self.assertRaises(ValueError):
                common.linked_recovery(Path("/fixture"), {kind: {} for kind in common.LIBRARIES}, {}, permitted)

    def test_changed_executed_image_is_refused_before_machine_reader(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rows = fixture_archives(root)
            executable = root / "changed-fixture"
            executable.write_bytes(b"non-executable fixture")
            suites = {kind: {"executable": str(executable), "identity": common.identity(b"prior bytes")}
                      for kind in common.LIBRARIES}
            with patch.object(runner.inputs, "run", side_effect=AssertionError("reader executed a fixture")):
                with self.assertRaisesRegex(ValueError, "Executed library changed"):
                    common.linked_recovery(root, suites, rows, NativeEntryRosters.pair)


if __name__ == "__main__":
    unittest.main()
