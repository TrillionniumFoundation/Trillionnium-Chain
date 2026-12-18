"""Admission and transport refusal controls; these tests do not qualify execution."""
from __future__ import annotations

import copy
import json
import unittest

from hia.platform.generation_streaming_readback_v44 import compare_original, wire


def structural_metadata_fixture():
    """Synthetic structure only: compare() still requires actual files and images."""
    native = {
        "status": "ACTUAL_NATIVE_READBACK_AND_MACHINE_READBACK_PASS",
        "producer_native_execution_qualified": True,
        "source_interval_unchanged": True,
        "observer_and_readback_inputs_captured": True,
        "backends": {name: {"cases": 60} for name in ("direct", "selfhost")},
    }
    original = {
        "status": "ORIGINAL_PUBLIC_READBACK_EXECUTED",
        "original_head": "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c",
        "rust_commit": "59807616e1fa2540724bfbac14d7976d7e4a3860",
        "actual_original_source_files": 20,
        "actual_compiled_dep_info": 63,
        "actual_compiled_caller": ["src/main.rs"],
        "cases": 60,
        "build_profiles": [{"debug_assertions": True, "debuginfo": 2,
                            "opt_level": "0", "overflow_checks": True, "test": False}],
    }
    for name in ("strict_clippy_passed", "original_public_method_executed", "source_interval_unchanged",
                 "registry_interval_unchanged", "caller_inputs_captured", "original_public_nine_fields_observed",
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
        for value in (True, "60", 59, 61, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                altered = copy.deepcopy(native)
                altered["backends"]["selfhost"]["cases"] = value
                compare_original.require_qualified_metadata(altered, original)
        with self.assertRaises(ValueError):
            compare_original.require_qualified_metadata(dict(native, backends={"direct": {"cases": 60}}), original)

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
            for value in (True, 0, "60", None):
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


class PublicEnvelopeAdmission(unittest.TestCase):
    def setUp(self):
        self.binding = {"journal": bytes([1]) * 32, "record": bytes([2]) * 32,
                        "sequence": 3, "root": bytes([4]) * 32}
        body = bytes(608)
        self.packet = (b"GB44" + len(body).to_bytes(4, "little") + self.binding["journal"]
                       + self.binding["sequence"].to_bytes(8, "little") + self.binding["root"]
                       + self.binding["record"] + body)

    def test_envelope_only_splits_the_nine_opaque_public_fields(self):
        fields = wire.publication(self.packet, **self.binding)
        self.assertEqual(tuple(fields), wire.FIELD_NAMES)
        self.assertEqual(b"".join(fields.values()), self.packet[112:])

    def test_every_envelope_binding_rejects_a_changed_byte(self):
        for at in (0, 4, 8, 40, 48, 80):
            with self.subTest(at=at), self.assertRaises(ValueError):
                raw = bytearray(self.packet)
                raw[at] ^= 1
                wire.publication(bytes(raw), **self.binding)

    def test_trailing_truncated_and_noncanonical_optional_fields_refuse(self):
        for raw in (self.packet[:-1], self.packet + b"\0"):
            with self.subTest(extent=len(raw)), self.assertRaises(ValueError):
                wire.publication(raw, **self.binding)
        for at in range(112 + 569, 112 + 576):
            with self.subTest(tag=at), self.assertRaises(ValueError):
                raw = bytearray(self.packet)
                raw[at] = 2
                wire.publication(bytes(raw), **self.binding)


if __name__ == "__main__":
    unittest.main()
