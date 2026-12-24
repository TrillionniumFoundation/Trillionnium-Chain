"""Admission and transport refusal controls; these tests do not qualify execution."""
from __future__ import annotations

import copy
import json
import unittest

from hia.platform.generation_streaming_checkpoint_v45 import compare_original, observe, run_original, wire


def structural_metadata_fixture():
    """Synthetic structure only: compare() still requires actual files and images."""
    native = {
        "status": "ACTUAL_NATIVE_CHECKPOINT_AND_MACHINE_READBACK_PASS",
        "producer_native_execution_qualified": True,
        "source_interval_unchanged": True,
        "observer_and_readback_inputs_captured": True,
        "backends": {name: {"cases": 96} for name in ("direct", "selfhost")},
    }
    original = {
        "status": "ORIGINAL_PUBLIC_CHECKPOINT_EXECUTED",
        "original_head": "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c",
        "rust_commit": "59807616e1fa2540724bfbac14d7976d7e4a3860",
        "actual_original_source_files": 20,
        "actual_compiled_dep_info": 63,
        "actual_compiled_caller": ["src/main.rs"],
        "cases": 96,
        "build_profiles": [{"debug_assertions": True, "debuginfo": 2,
                            "opt_level": "0", "overflow_checks": True, "test": False}],
    }
    for name in ("strict_clippy_passed", "original_public_method_executed", "source_interval_unchanged",
                 "registry_interval_unchanged", "caller_inputs_captured", "original_public_checkpoint_fields_observed",
                 "read_only_database_unchanged", "new_caller_compiled", "protected_cache_inputs_unchanged"):
        original[name] = True
    return native, original


class CompletedQualificationAdmission(unittest.TestCase):
    def test_complete_structure_is_only_a_metadata_precondition(self):
        native, original = structural_metadata_fixture()
        compare_original.require_qualified_metadata(native, original)

    def test_each_missing_original_execution_obligation_refuses(self):
        native, original = structural_metadata_fixture()
        flags = [name for name, value in original.items() if value is True]
        for name in flags:
            for replacement in (False, None, 1):
                with self.subTest(flag=name, replacement=replacement):
                    altered = dict(original, **{name: replacement})
                    with self.assertRaises(ValueError):
                        compare_original.require_qualified_metadata(native, altered)

    def test_other_public_method_or_unexecuted_status_refuses(self):
        native, original = structural_metadata_fixture()
        for status in ("RUNNING", "FAIL", "ORIGINAL_PUBLIC_REOBSERVE_EXECUTED",
                       "ORIGINAL_PUBLIC_SETTLEMENT_EXECUTED"):
            with self.subTest(status=status), self.assertRaises(ValueError):
                compare_original.require_qualified_metadata(native, dict(original, status=status))
        with self.assertRaises(ValueError):
            compare_original.require_qualified_metadata(dict(native, status="NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED"), original)

    def test_missing_or_miscounted_backend_cannot_be_accepted(self):
        native, original = structural_metadata_fixture()
        for value in (True, "96", 95, 97, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                altered = copy.deepcopy(native)
                altered["backends"]["selfhost"]["cases"] = value
                compare_original.require_qualified_metadata(altered, original)
        with self.assertRaises(ValueError):
            compare_original.require_qualified_metadata(dict(native, backends={"direct": {"cases": 96}}), original)

    def test_original_profile_and_compiler_are_not_negotiated(self):
        native, original = structural_metadata_fixture()
        for name, value in (("debug_assertions", False), ("overflow_checks", False),
                            ("debuginfo", 0), ("debuginfo", True), ("opt_level", "3"), ("test", True)):
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                altered = copy.deepcopy(original)
                altered["build_profiles"][0][name] = value
                compare_original.require_qualified_metadata(native, altered)
        for name in ("original_head", "rust_commit"):
            with self.subTest(identity=name), self.assertRaises(ValueError):
                compare_original.require_qualified_metadata(native, dict(original, **{name: "0" * 40}))

    def test_actual_source_and_dep_info_counts_are_strict_integers(self):
        native, original = structural_metadata_fixture()
        for name in ("actual_original_source_files", "actual_compiled_dep_info", "cases"):
            for value in (True, 0, "96", None):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    compare_original.require_qualified_metadata(native, dict(original, **{name: value}))


class CompleteSourceRosterAdmission(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((compare_original.HERE / "comparison-inputs.json").read_bytes())
        self.native = {
            inventory: {path: {"bytes": 1, "sha256": "a" * 64} for path in self.manifest[roster]}
            for roster, inventory in (("source_paths", "source_sha256"),
                                       ("observation_paths", "observation_input_sha256"))
        }

    def test_complete_roster_structure_admits_no_execution_claim(self):
        declared = compare_original.require_input_rosters(self.native, self.manifest)
        self.assertEqual(set(declared), set(self.manifest["source_paths"]) | set(self.manifest["observation_paths"]))

    def test_omitted_added_or_aliased_sources_refuse(self):
        for change in ("omit", "extra", "alias"):
            with self.subTest(change=change), self.assertRaises(ValueError):
                altered = copy.deepcopy(self.native)
                key = next(iter(altered["source_sha256"]))
                if change == "omit":
                    del altered["source_sha256"][key]
                else:
                    altered["source_sha256"]["../" + key if change == "alias" else "unexpected.py"] = altered["source_sha256"][key]
                compare_original.require_input_rosters(altered, self.manifest)

    def test_shared_identity_disagreement_and_noncanonical_types_refuse(self):
        shared = next(iter(set(self.native["source_sha256"]) & set(self.native["observation_input_sha256"])))
        for change in ({"bytes": True, "sha256": "a" * 64}, {"bytes": 1, "sha256": "A" * 64},
                       {"bytes": 2, "sha256": "a" * 64}, {"bytes": 1, "sha256": "a" * 64, "unverified": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                altered = copy.deepcopy(self.native)
                altered["observation_input_sha256"][shared] = change
                compare_original.require_input_rosters(altered, self.manifest)


class AdditionalExecutionAdmission(unittest.TestCase):
    def test_native_execution_flags_require_literal_true(self):
        native, original = structural_metadata_fixture()
        for name in ("producer_native_execution_qualified", "source_interval_unchanged",
                     "observer_and_readback_inputs_captured"):
            for value in (False, None, 1):
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    compare_original.require_qualified_metadata(dict(native, **{name: value}), original)

    def test_nonobject_or_extra_backend_refuses(self):
        native, original = structural_metadata_fixture()
        for value in (None, [], {"direct": [], "selfhost": {"cases": 96}},
                      {"direct": {"cases": 96}, "selfhost": {"cases": 96}, "fallback": {"cases": 96}}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compare_original.require_qualified_metadata(dict(native, backends=value), original)

    def test_prior_cache_profile_rejects_bool_number_coercions(self):
        profile = structural_metadata_fixture()[1]["build_profiles"][0]
        self.assertTrue(run_original.original_profile(profile))
        for name, value in (("debuginfo", 2.0), ("debug_assertions", 1), ("overflow_checks", 1),
                            ("test", 0), ("opt_level", 0)):
            with self.subTest(name=name):
                self.assertFalse(run_original.original_profile(dict(profile, **{name: value})))

    def test_missing_actual_caller_refuses(self):
        native, original = structural_metadata_fixture()
        for value in (None, [], "src/main.rs", ["unrelated.rs"]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compare_original.require_qualified_metadata(
                    native, dict(original, actual_compiled_caller=value))


class CheckpointWireAdmission(unittest.TestCase):
    def test_private_packet_preserves_both_public_fields(self):
        root = bytes(range(64))
        for sequence in (1, 256, (1 << 64) - 1):
            with self.subTest(sequence=sequence):
                self.assertEqual(wire.checkpoint(sequence.to_bytes(8, "little") + root),
                                 {"sequence": sequence, "root": root.hex()})

    def test_wrong_extent_or_nonbytes_refuses(self):
        packet = (1).to_bytes(8, "little") + bytes(64)
        for raw in (b"", packet[:-1], packet + b"\\0", bytearray(packet), None):
            with self.subTest(kind=type(raw).__name__), self.assertRaises(ValueError):
                wire.checkpoint(raw)

    def test_zero_sequence_refuses_without_inventing_root_policy(self):
        with self.assertRaises(ValueError):
            wire.checkpoint(bytes(72))
        self.assertEqual(wire.checkpoint((1).to_bytes(8, "little") + bytes(64))["root"], bytes(64).hex())

    def test_declared_case_matrix_remains_complete(self):
        cases = list(observe.cases())
        self.assertEqual(len(cases), 96)
        self.assertEqual(len({case.name for case in cases}), 96)
        self.assertEqual(sum(case.error is None for case in cases), 57)
        for row in observe.fixture_rows():
            self.assertEqual(len(bytes.fromhex(row["configuration"])), 100)
            self.assertEqual(len(bytes.fromhex(row["journal_identity"])), 32)
            self.assertEqual(len(bytes.fromhex(row["fence"])), 80)


if __name__ == "__main__":
    unittest.main()
