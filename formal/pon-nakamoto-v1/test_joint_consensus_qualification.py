"""Defensive regressions for the joint research qualification boundary.

These controls alter local declarative inputs only. They do not generate
packets, mine forks, run a network, reproduce an exploit, or estimate risk.
"""
import argparse
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import joint_consensus_qualification as q


V1_INPUTS = "formal/pon-nakamoto-v1/vectors/joint-current-source-v1-inputs.json"
V1_INPUT_SHA256 = {
    "trillionnium/Cargo.lock": "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f",
    "trillionnium/crates/trnm-pon-node/Cargo.toml":
        "784fc652e4cd1de047e0838872f5af55ade8e2f8feaeab7e27251dabd783d2be",
}
V2_INPUTS = "formal/pon-nakamoto-v1/vectors/joint-current-source-v2-inputs.json"
V2_INPUT_SHA256 = {
    "trillionnium/crates/trnm-pon-node/Cargo.toml":
        "21f31a2cfa5c2f4a3a17e1eb0a28818d4e834521096aaed9207abebf59c1a9b0",
}

V3_INPUTS = "formal/pon-nakamoto-v1/vectors/joint-current-source-v3-inputs.json"
V3_INPUT_SHA256 = {
    "trillionnium/crates/trnm-pon-node/Cargo.toml":
        "3b9528aefbefdf75ed232cb48f495087dca0742054170ff9ec96ed2d9ec5e1a0",
}

V4_INPUTS = "formal/pon-nakamoto-v1/vectors/joint-current-source-v4-inputs.json"
V4_INPUT_SHA256 = {
    "trillionnium/crates/trnm-pon-node/Cargo.toml":
        "5eee4225b941733fb0e7a9317d409de83479099f70892b1e8be344493741c367",
}


def check_historical_git_bytes(commit, name, raw, expected):
    """The fixture's claim is checked against independently fixed Git bytes."""
    original = subprocess.check_output(
        ["/usr/bin/git", "--no-replace-objects", "show", commit + ":" + name], cwd=q.ROOT,
        env={"PATH": "/usr/bin:/bin", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
             "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"},
        stderr=subprocess.PIPE, timeout=30)
    if hashlib.sha256(original).hexdigest() != expected or original != raw:
        raise AssertionError("historical Git source digest: " + name)


def copy_contract_scope(root):
    paths = set(q.SOURCE_PATHS) | {
        q.MANIFEST, q.CURRENT_MANIFEST, q.CURRENT_V2_MANIFEST, q.CURRENT_V3_MANIFEST,
        q.CURRENT_V4_MANIFEST, q.CURRENT_V5_MANIFEST, q.CURRENT_V6_MANIFEST, q.CURRENT_V7_MANIFEST}
    paths.update(path for path, _ in q.OBLIGATIONS.values())
    for path in paths:
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((q.ROOT / path).read_bytes())


V5_INPUT_SHA256 = {
  "trillionnium/Cargo.lock": "994917d57495373360b5b45769e1dc5993af8ab8e661c5a39a6af91937f9ad87",
  "trillionnium/crates/trnm-pon-node/Cargo.toml": "85e1469ad6e5b23c8e31771f16c364202ba054b3d6321081120c07fc9938dddb",
  "trillionnium/crates/trnm-pon-node/src/lib.rs": "baafb16f125fda88b09d2342a0b6badb253497742c9a106921e8416e930f108d",
  "trillionnium/crates/trnm-pon-node/src/store.rs": "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820",
  "trillionnium/crates/trnm-pon-node/src/store/growth.rs": "79d4048bf04061cb839bb3c23f19ef1c63b0bdabb77aa68dc981abc152131ea2"
}


def restore_v5_test_inputs(root):
    """Recreate the V5 input scope only in the scratch directory of a historical test."""
    if root.resolve() == q.ROOT.resolve():
        raise AssertionError("historical scope must be temporary")
    anchor = "3e92b5f8e2079175a98300bb68c979d094a8ce2d"
    for name, expected in V5_INPUT_SHA256.items():
        raw = subprocess.check_output(
            ["/usr/bin/git", "--no-replace-objects", "show", anchor + ":" + name], cwd=q.ROOT,
            env={"PATH": "/usr/bin:/bin", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
                 "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"},
            stderr=subprocess.PIPE, timeout=30)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise AssertionError("historical V5 source digest: " + name)
        (root / name).write_bytes(raw)


def restore_v1_test_inputs(root):
    """Restore exactly two historical bytes in a disposable test scope only.

    The V1 reader still refuses the real current Cargo files. These independently
    anchored fixture bytes retain its original positive and refusal regressions;
    no worktree source, runtime/build receipt, map, or semantic claim is changed.
    """
    fixture = json.loads((q.ROOT / V1_INPUTS).read_text())
    if (fixture.get("schema") != "trnm-joint-current-source-v1-fixture-v1"
            or fixture.get("source_commit") != "38d70ae2c253fcc42db52f05d316fb16ab99b3b6"
            or set(fixture.get("files", {})) != set(V1_INPUT_SHA256)):
        raise AssertionError("historical V1 fixture identity")
    for name, expected in V1_INPUT_SHA256.items():
        item = fixture["files"][name]
        raw = item["content"].encode("utf-8")
        if item["sha256"] != expected or hashlib.sha256(raw).hexdigest() != expected:
            raise AssertionError("historical V1 fixture digest: " + name)
        check_historical_git_bytes("38d70ae2c253fcc42db52f05d316fb16ab99b3b6", name, raw, expected)
        (root / name).write_bytes(raw)


def restore_v2_test_inputs(root):
    """Restore the V39 Node manifest only inside the disposable V2 test scope."""
    fixture = json.loads((q.ROOT / V2_INPUTS).read_text())
    if (fixture.get("schema") != "trnm-joint-current-source-v2-fixture-v1"
            or fixture.get("source_commit") != "523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b"
            or set(fixture.get("files", {})) != set(V2_INPUT_SHA256)):
        raise AssertionError("historical V2 fixture identity")
    for name, expected in V2_INPUT_SHA256.items():
        item = fixture["files"][name]
        raw = item["content"].encode("utf-8")
        if item["sha256"] != expected or hashlib.sha256(raw).hexdigest() != expected:
            raise AssertionError("historical V2 fixture digest: " + name)
        check_historical_git_bytes("523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b", name, raw, expected)
        (root / name).write_bytes(raw)


def restore_v3_test_inputs(root):
    """Restore the V40 Node manifest only inside the disposable V3 test scope."""
    fixture = json.loads((q.ROOT / V3_INPUTS).read_text())
    if (fixture.get("schema") != "trnm-joint-current-source-v3-fixture-v1"
            or fixture.get("source_commit") != "f8b26a32b3767600c15be1167bf76b5dc7eb4a04"
            or set(fixture.get("files", {})) != set(V3_INPUT_SHA256)):
        raise AssertionError("historical V3 fixture identity")
    for name, expected in V3_INPUT_SHA256.items():
        item = fixture["files"][name]
        raw = item["content"].encode("utf-8")
        if item["sha256"] != expected or hashlib.sha256(raw).hexdigest() != expected:
            raise AssertionError("historical V3 fixture digest: " + name)
        check_historical_git_bytes("f8b26a32b3767600c15be1167bf76b5dc7eb4a04", name, raw, expected)
        (root / name).write_bytes(raw)


def restore_v4_test_inputs(root):
    """Retain the published payment context inside a disposable test scope."""
    fixture = json.loads((q.ROOT / V4_INPUTS).read_text())
    anchor = "9677fd9e5ace9b533ae5e026f7563248e0e71157"
    if (fixture.get("schema") != "trnm-joint-current-source-v4-fixture-v1"
            or fixture.get("source_commit") != anchor
            or set(fixture.get("files", {})) != set(V4_INPUT_SHA256)):
        raise AssertionError("historical V4 fixture identity")
    for name, expected in V4_INPUT_SHA256.items():
        item = fixture["files"][name]
        raw = item["content"].encode("utf-8")
        if item["sha256"] != expected or hashlib.sha256(raw).hexdigest() != expected:
            raise AssertionError("historical V4 fixture digest: " + name)
        check_historical_git_bytes(anchor, name, raw, expected)
        (root / name).write_bytes(raw)


class JointQualificationTests(unittest.TestCase):
    # The test runner must opt in explicitly, just like the production reader.
    current_source = False
    current_source_v2 = False
    current_source_v3 = False
    current_source_v4 = False
    current_source_v5 = False
    current_source_v6 = False
    current_source_v7 = False

    def inspect(self, root):
        return q.inspect(root, current_source=self.current_source,
                         current_source_v2=self.current_source_v2,
                         current_source_v3=self.current_source_v3,
                         current_source_v4=self.current_source_v4,
                         current_source_v5=self.current_source_v5,
                         current_source_v6=self.current_source_v6,
                         current_source_v7=self.current_source_v7)

    def cli(self, argv):
        selector = (["--current-source-v7"] if self.current_source_v7
                    else ["--current-source-v6"] if self.current_source_v6
                    else ["--current-source-v5"] if self.current_source_v5
                    else ["--current-source-v4"] if self.current_source_v4
                    else ["--current-source-v3"] if self.current_source_v3
                    else ["--current-source-v2"] if self.current_source_v2
                    else ["--current-source"] if self.current_source else [])
        return q.main(selector + argv)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="joint-qualification-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.manifest = (q.CURRENT_V7_MANIFEST if self.current_source_v7
                         else q.CURRENT_V6_MANIFEST if self.current_source_v6
                         else q.CURRENT_V5_MANIFEST if self.current_source_v5
                         else q.CURRENT_V4_MANIFEST if self.current_source_v4
                         else q.CURRENT_V3_MANIFEST if self.current_source_v3
                         else q.CURRENT_V2_MANIFEST if self.current_source_v2
                         else q.CURRENT_MANIFEST if self.current_source else q.MANIFEST)
        self.original = json.loads((q.ROOT / self.manifest).read_text())
        copy_contract_scope(self.root)
        if self.current_source_v6:
            restore_v6_test_inputs(self.root)
        if any((self.current_source, self.current_source_v2, self.current_source_v3,
                self.current_source_v4, self.current_source_v5)):
            restore_v5_test_inputs(self.root)
        if self.current_source:
            restore_v1_test_inputs(self.root)
        elif self.current_source_v2:
            restore_v2_test_inputs(self.root)
        elif self.current_source_v3:
            restore_v3_test_inputs(self.root)
        elif self.current_source_v4:
            restore_v4_test_inputs(self.root)

    def write(self, data):
        (self.root / self.manifest).write_text(json.dumps(data))

    def reject(self, data, code):
        self.write(data)
        with self.assertRaisesRegex(q.QualificationError, code):
            self.inspect(self.root)

    def test_current_contract_keeps_all_actual_probabilities_unknown(self):
        report = self.inspect(self.root)
        self.assertEqual(report["contract_validation"], "PASS")
        self.assertEqual(report["qualification"], "HOLD_NO_GO")
        self.assertEqual(report["source_files_checked"], 23)
        self.assertEqual(report["unknown_parameter_count"], 18)
        self.assertEqual(len(report["open_obligations"]), 13)
        self.assertEqual(len(report["fixed_probability_research_contract"]["unknown_cost_points"]), 16)
        for key in ("actual_lifetime_failure_bound", "common_prefix_failure_bound",
                    "chain_growth_failure_bound", "chain_quality_failure_bound",
                    "six_confirmations_failure_bound"):
            self.assertIsNone(report[key])
        for key in ("security_probability_calibrated", "native_execution_performed",
                    "native_semantics_formally_verified", "current_repository_ancestry_verified",
                    "full_build_closure_verified", "production_activation", "finalized",
                    "execution_authority"):
            self.assertIs(report[key], False)

    def test_prior_or_unknown_source_revision_is_refused(self):
        self.assertEqual(self.original["reviewed_native_source_commit"],
                         "2d9baf313e54e49a4507c5057578e89ddbe7a1b6")
        for revision in ("e2a02f9271b49f146e70806c8a66e161b5973971",
                         "2bb56596e637908c44b5a2ef5984c9c37c7d3cc8", "0" * 40):
            with self.subTest(revision=revision):
                data = deepcopy(self.original)
                data["reviewed_native_source_commit"] = revision
                self.reject(data, "REVIEWED_SOURCE")

    def test_both_owner_implementations_and_work_relation_are_bound(self):
        pins = self.inspect(self.root)["source_sha256"]
        for path in (
            "trillionnium/crates/trnm-pon-node/src/consensus.rs",
            "trillionnium/crates/trnm-pon-node/src/store.rs",
            "trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs",
            "trillionnium/crates/trnm-pon-node/src/store/growth/recovery.rs",
            "trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs",
        ):
            self.assertIn(path, pins)
            self.assertEqual(pins[path], hashlib.sha256((self.root / path).read_bytes()).hexdigest())

    def test_every_open_obligation_is_mandatory(self):
        for name in self.original["obligations"]:
            with self.subTest(name=name):
                data = deepcopy(self.original)
                del data["obligations"][name]
                self.reject(data, "OBLIGATION_ROSTER")

    def test_declaring_an_obligation_proved_does_not_promote_it(self):
        for name in self.original["obligations"]:
            with self.subTest(name=name):
                data = deepcopy(self.original)
                data["obligations"][name]["status"] = "proved"
                self.reject(data, "UNPROVED_OBLIGATION")

    def test_all_unknown_environment_inputs_reject_invented_numbers(self):
        for group, values in self.original["unknown_parameters"].items():
            for name in values:
                with self.subTest(group=group, name=name):
                    data = deepcopy(self.original)
                    data["unknown_parameters"][group][name] = 0
                    self.reject(data, "UNPROVED_ENVIRONMENT_PARAMETER")

    def test_true_is_not_an_authenticated_environment_assumption(self):
        data = deepcopy(self.original)
        data["unknown_parameters"]["clocks"]["wall_clock_skew_and_drift_bound"] = True
        self.reject(data, "UNPROVED_ENVIRONMENT_PARAMETER")

    def test_common_prefix_growth_quality_bounds_cannot_be_self_assigned(self):
        for key in ("common_prefix", "chain_growth", "chain_quality"):
            with self.subTest(key=key):
                data = deepcopy(self.original)
                data["properties"][key]["failure_bound"] = {"numerator": 1, "denominator": 1000000}
                self.reject(data, "UNPROVED_PROPERTY")

    def test_credit_quality_is_not_count_quality(self):
        data = deepcopy(self.original)
        data["properties"]["block_count_quality"]["derived_from_credit_quality"] = True
        self.reject(data, "UNPROVED_PROPERTY")

    def test_chain_growth_is_not_business_liveness(self):
        data = deepcopy(self.original)
        data["properties"]["business_liveness"]["derived_from_chain_growth"] = True
        self.reject(data, "UNPROVED_PROPERTY")

    def test_native_metrics_cannot_be_silently_changed(self):
        data = deepcopy(self.original)
        data["properties"]["chain_quality"]["metric"] = "honest-block-count-fraction"
        self.reject(data, "UNPROVED_PROPERTY")

    def test_six_successors_exclude_inclusion_work(self):
        semantics = self.inspect(self.root)["native_semantics"]
        self.assertEqual(semantics["confirmation_depth_counts"], "successors-excluding-inclusion-block")
        self.assertEqual(semantics["confirmation_work_counts"], "tip-chainwork-minus-inclusion-chainwork")
        self.assertEqual(semantics["confirmation_work_threshold_basis"], "included-block-required-work")
        self.assertIs(semantics["confirmation_requires_both_thresholds"], True)
        data = deepcopy(self.original)
        data["native_semantics"]["confirmation_depth_counts"] = "including-inclusion-block"
        self.reject(data, "NATIVE_SEMANTICS")

    def test_height_only_confirmation_is_refused(self):
        data = deepcopy(self.original)
        data["native_semantics"]["confirmation_requires_both_thresholds"] = False
        self.reject(data, "NATIVE_SEMANTICS")

    def test_header_time_is_not_a_real_cost_clock(self):
        data = deepcopy(self.original)
        data["native_semantics"]["header_time_certifies_elapsed_work"] = True
        self.reject(data, "NATIVE_SEMANTICS")

    def test_sqrt_credit_cannot_be_substituted(self):
        data = deepcopy(self.original)
        data["native_semantics"]["credit_formula"] = "sqrt(floor(2^256/(T+1)))"
        self.reject(data, "NATIVE_SEMANTICS")

    def test_scalar_honest_majority_cannot_be_inserted(self):
        data = deepcopy(self.original)
        data["unknown_parameters"]["participation"]["honest_majority"] = True
        self.reject(data, "UNPROVED_ENVIRONMENT_PARAMETER")

    def test_numeric_lifetime_bound_is_refused_even_if_zero(self):
        for value in (0, 1, True, {"numerator": 1, "denominator": 1000000}):
            with self.subTest(value=value):
                data = deepcopy(self.original)
                data["actual_lifetime_failure_bound"] = value
                self.reject(data, "UNPROVED_LIFETIME_BOUND")

    def test_boolean_and_integer_promotions_are_distinct(self):
        for key in ("security_probability_calibrated", "production_activation"):
            for value in (True, 0, 1, None):
                with self.subTest(key=key, value=value):
                    data = deepcopy(self.original)
                    data[key] = value
                    self.reject(data, "UNSUPPORTED_PROMOTION")

    def test_runtime_finality_and_authority_are_not_granted(self):
        for key in ("finalized", "execution_authority"):
            data = deepcopy(self.original)
            data["native_semantics"][key] = True
            self.reject(data, "NATIVE_SEMANTICS")

    def test_qualified_status_is_refused(self):
        data = deepcopy(self.original)
        data["qualification"] = "PASS"
        self.reject(data, "UNSUPPORTED_QUALIFICATION")

    def test_unknown_schema_or_extra_claim_is_refused(self):
        data = deepcopy(self.original)
        data["schema"] = "trnm-joint-consensus-qualification-v2"
        self.reject(data, "CONTRACT_SCHEMA")
        data = deepcopy(self.original)
        data["six_confirmations_failure_bound"] = 0
        self.reject(data, "CONTRACT_FIELDS")

    def test_changed_native_owner_is_refused(self):
        for path in ("trillionnium/crates/trnm-pon-node/src/store.rs",
                     "trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs"):
            source = self.root / path
            original = source.read_bytes()
            source.write_bytes(original + b"\n// changed source\n")
            with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
                self.inspect(self.root)
            source.write_bytes(original)

    def test_missing_owner_pin_or_extra_source_pin_is_refused(self):
        data = deepcopy(self.original)
        del data["source_sha256"]["trillionnium/crates/trnm-pon-node/src/store/growth/confirmation.rs"]
        self.reject(data, "SOURCE_ROSTER")
        data = deepcopy(self.original)
        data["source_sha256"]["different-profile.rs"] = "0" * 64
        self.reject(data, "SOURCE_ROSTER")

    def test_source_digest_format_and_missing_file_are_refused(self):
        data = deepcopy(self.original)
        data["source_sha256"][q.DEVNET] = "UNKNOWN"
        self.reject(data, "SOURCE_DIGEST_FORMAT")
        self.write(self.original)
        (self.root / q.DEVNET).unlink()
        with self.assertRaises(q.QualificationError):
            self.inspect(self.root)

    def test_repinning_changed_development_threshold_still_fails(self):
        path = self.root / q.DEVNET
        dev = json.loads(path.read_text())
        dev["confirmation_depth"] = 1
        path.write_text(json.dumps(dev))
        data = deepcopy(self.original)
        data["source_sha256"][q.DEVNET] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.reject(data, "REVIEWED_SOURCE_MAP")

    def test_parameter_manifest_cannot_override_installed_policy(self):
        data = deepcopy(self.original)
        data["parameters"]["confirmation_work_multiplier"] = 1
        self.reject(data, "PARAMETER_CONTRACT")

    def test_cost_model_remains_unproved_after_joint_source_repin(self):
        path = self.root / q.COST_CONTRACT
        cost = json.loads(path.read_text())
        cost["cost_envelopes"]["quantum"][0]["lower"] = 0
        path.write_text(json.dumps(cost))
        data = deepcopy(self.original)
        data["source_sha256"][q.COST_CONTRACT] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.reject(data, "REVIEWED_SOURCE_MAP")

    def test_cost_scope_cannot_be_promoted_to_native_credit(self):
        path = self.root / q.COST_CONTRACT
        cost = json.loads(path.read_text())
        cost["relation"]["native_consensus_credit"] = True
        path.write_text(json.dumps(cost))
        data = deepcopy(self.original)
        data["source_sha256"][q.COST_CONTRACT] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.reject(data, "REVIEWED_SOURCE_MAP")

    def test_repinning_native_source_requires_separate_checker_review(self):
        path = "trillionnium/crates/trnm-pon-node/src/consensus.rs"
        target = self.root / path
        target.write_bytes(target.read_bytes() + b"\n// changed source\n")
        data = deepcopy(self.original)
        data["source_sha256"][path] = hashlib.sha256(target.read_bytes()).hexdigest()
        self.reject(data, "REVIEWED_SOURCE_MAP")

    def test_actual_source_activation_flags_are_independently_checked(self):
        blobs = {path: (self.root / path).read_bytes() for path in q.SOURCE_PATHS}
        q.check_development_claims(blobs)
        for path, key in (("config/consensus-mainline.json", "release_ready"),
                          ("config/pon-nakamoto-v1.json", "production_consensus_activation"),
                          ("config/pon/work-profile-v1.json", "production_eligible")):
            data = json.loads(blobs[path])
            data[key] = True
            changed = dict(blobs)
            changed[path] = json.dumps(data).encode()
            with self.assertRaisesRegex(q.QualificationError, "ACTUAL_UNSUPPORTED_PROMOTION"):
                q.check_development_claims(changed)

    def test_actual_active_owner_cannot_be_created_by_json(self):
        blobs = {path: (self.root / path).read_bytes() for path in q.SOURCE_PATHS}
        data = json.loads(blobs["PROJECT_BOUNDARY.json"])
        data["consensus"]["active_implementation"] = "claimed-native-owner"
        blobs["PROJECT_BOUNDARY.json"] = json.dumps(data).encode()
        with self.assertRaisesRegex(q.QualificationError, "ACTUAL_ACTIVE_IMPLEMENTATION"):
            q.check_development_claims(blobs)

    def test_duplicate_json_float_nonfinite_and_oversize_are_refused(self):
        invalid = (b'{"a":1,"a":2}', b'{"a":0.01}', b'{"a":NaN}',
                   b'{"a":Infinity}', b'{"a":123456789012345678901}',
                   b'[' + b' ' * q.MAX_JSON_BYTES + b']', b'[]', b'{"a":"\\ud800"}')
        for raw in invalid:
            with self.subTest(raw=raw[:50]), self.assertRaises(q.QualificationError):
                q.strict_json(raw)

    def test_incomplete_model_contract_reference_fails(self):
        path = self.root / self.original["obligations"]["dynamic-participation"]["contract"]
        path.unlink()
        with self.assertRaises(q.QualificationError):
            self.inspect(self.root)

    def test_bound_scope_is_not_full_binary_closure(self):
        data = deepcopy(self.original)
        data["source_binding_scope"] = "complete-native-build-and-runtime"
        self.reject(data, "SOURCE_SCOPE")

    def test_cli_has_distinct_check_and_qualification_exit_codes(self):
        with redirect_stdout(io.StringIO()) as output:
            code = self.cli(["--root", str(self.root), "--check"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())["qualification"], "HOLD_NO_GO")
        with redirect_stdout(io.StringIO()) as output:
            code = self.cli(["--root", str(self.root), "--require-qualified"])
        self.assertEqual(code, 3)
        self.assertEqual(json.loads(output.getvalue())["qualification_request"],
                         "REFUSED_UNPROVED_JOINT_CONSENSUS")
        (self.root / self.manifest).write_bytes(b'{}')
        with redirect_stdout(io.StringIO()) as output:
            code = self.cli(["--root", str(self.root), "--check"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output.getvalue())["contract_validation"], "FAIL")


class SourceSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="joint-source-selection-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        copy_contract_scope(self.root)
        restore_v5_test_inputs(self.root)
        restore_v1_test_inputs(self.root)

    def test_both_maps_keep_independent_reviewed_identities(self):
        frozen_bytes = (self.root / q.MANIFEST).read_bytes()
        frozen = json.loads(frozen_bytes)
        current = json.loads((self.root / q.CURRENT_MANIFEST).read_bytes())
        self.assertEqual(hashlib.sha256(frozen_bytes).hexdigest(),
                         "abe5c09b3db2ef60ea6b23a7adfc92d492d41a15c83a71eb6c6c13c87567d3f5")
        self.assertEqual(q.REVIEWED_SOURCE_MAP_SHA256,
                         "f923c702372be072b3016ed10edbc766b6f0e1969430848767eefff003ab716e")
        self.assertEqual(q.CURRENT_REVIEWED_SOURCE_MAP_SHA256,
                         "96a09b2952e2b7a206916dc5e367aa1e678369ff401a89798fcdee64a11dee02")
        changes = {path for path in frozen["source_sha256"]
                   if frozen["source_sha256"][path] != current["source_sha256"][path]}
        self.assertEqual(changes, {"trillionnium/crates/trnm-pon-node/Cargo.toml"})
        current["source_sha256"] = frozen["source_sha256"]
        self.assertEqual(current, frozen)

    def test_default_mode_retains_the_frozen_source_refusal(self):
        with redirect_stdout(io.StringIO()) as output:
            code = q.main(["--root", str(self.root), "--check"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output.getvalue()), {
            "contract_validation": "FAIL",
            "error": "SOURCE_DIGEST_MISMATCH:trillionnium/crates/trnm-pon-node/Cargo.toml",
            "production_activation": False,
            "qualification": "HOLD_NO_GO",
        })

    def test_current_mode_keeps_explicit_identity_and_qualification_refusal(self):
        report = q.inspect(self.root, current_source=True)
        self.assertEqual(report["source_selection"], "explicit-current-source-v1")
        self.assertEqual(report["selected_manifest"], q.CURRENT_MANIFEST)
        self.assertEqual(report["reviewed_source_map_sha256"],
                         "96a09b2952e2b7a206916dc5e367aa1e678369ff401a89798fcdee64a11dee02")
        self.assertEqual(report["frozen_base_contract_sha256"],
                         "abe5c09b3db2ef60ea6b23a7adfc92d492d41a15c83a71eb6c6c13c87567d3f5")
        with redirect_stdout(io.StringIO()) as output:
            code = q.main(["--root", str(self.root), "--current-source", "--require-qualified"])
        self.assertEqual(code, 3)
        result = json.loads(output.getvalue())
        self.assertEqual(result["qualification_request"], "REFUSED_UNPROVED_JOINT_CONSENSUS")
        self.assertEqual(result["qualification"], "HOLD_NO_GO")
        self.assertIs(result["production_activation"], False)

    def test_current_mode_preserves_frozen_manifest_bytes(self):
        path = self.root / q.MANIFEST
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(q.QualificationError, "CURRENT_BASE_CONTRACT"):
            q.inspect(self.root, current_source=True)

    def test_missing_selected_manifest_has_no_fallback(self):
        (self.root / q.CURRENT_MANIFEST).unlink()
        with self.assertRaises(q.QualificationError):
            q.inspect(self.root, current_source=True)
        with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
            q.inspect(self.root)



class CurrentSourceV2Tests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="joint-source-v2-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        copy_contract_scope(self.root)
        restore_v5_test_inputs(self.root)
        restore_v2_test_inputs(self.root)

    def inspect(self):
        return q.inspect(self.root, current_source_v2=True)

    def test_v2_refuses_the_actual_v40_dependency_context(self):
        restore_v3_test_inputs(self.root)
        with self.assertRaisesRegex(q.QualificationError,
                                    "SOURCE_DIGEST_MISMATCH:trillionnium/crates/trnm-pon-node/Cargo.toml"):
            q.inspect(self.root, current_source_v2=True)

    def test_current_v2_checks_actual_bytes_without_qualification(self):
        report = self.inspect()
        self.assertEqual(report["source_selection"], "explicit-current-source-v2")
        self.assertEqual(report["selected_manifest"], q.CURRENT_V2_MANIFEST)
        self.assertEqual(report["current_source_review_commit"],
                         "523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b")
        self.assertEqual(report["contract_validation"], "PASS")
        self.assertEqual(report["qualification"], "HOLD_NO_GO")
        self.assertEqual(report["source_files_checked"], 23)
        self.assertEqual(report["unknown_parameter_count"], 18)
        self.assertEqual(len(report["open_obligations"]), 13)
        self.assertEqual(len(report["fixed_probability_research_contract"]["unknown_cost_points"]), 16)
        for field in ("production_activation", "finalized", "execution_authority",
                      "native_execution_performed", "native_semantics_formally_verified",
                      "current_repository_ancestry_verified", "full_build_closure_verified",
                      "security_probability_calibrated"):
            self.assertIs(report[field], False)
        for field in ("actual_lifetime_failure_bound", "common_prefix_failure_bound",
                      "chain_growth_failure_bound", "chain_quality_failure_bound",
                      "six_confirmations_failure_bound"):
            self.assertIsNone(report[field])

    def test_only_two_reviewed_dependency_context_pins_change(self):
        prior = json.loads((self.root / q.CURRENT_MANIFEST).read_bytes())
        current = json.loads((self.root / q.CURRENT_V2_MANIFEST).read_bytes())
        changes = {path for path in prior["source_sha256"]
                   if prior["source_sha256"][path] != current["source_sha256"][path]}
        self.assertEqual(changes, set(V1_INPUT_SHA256))
        for path in changes:
            self.assertEqual(prior["source_sha256"][path], V1_INPUT_SHA256[path])
            self.assertEqual(current["source_sha256"][path],
                             hashlib.sha256((self.root / path).read_bytes()).hexdigest())
        current["source_sha256"] = prior["source_sha256"]
        self.assertEqual(current, prior)

    def test_v2_and_both_prior_maps_have_independent_literal_anchors(self):
        self.assertEqual(q.CURRENT_V2_REVIEWED_SOURCE_MAP_SHA256,
                         "e8369d948aaef36302c80ba3e556acbbc31301299901299b17c4393590d7c811")
        self.assertEqual(q.CURRENT_V2_PREVIOUS_MANIFEST_SHA256,
                         "49e2d00d8e3d5f53663dc4a08b4c58909fb8aa3208d141a6e2ca9b05208a4197")
        self.assertEqual(hashlib.sha256((self.root / q.MANIFEST).read_bytes()).hexdigest(),
                         "abe5c09b3db2ef60ea6b23a7adfc92d492d41a15c83a71eb6c6c13c87567d3f5")
        self.assertEqual(hashlib.sha256((self.root / q.CURRENT_MANIFEST).read_bytes()).hexdigest(),
                         "49e2d00d8e3d5f53663dc4a08b4c58909fb8aa3208d141a6e2ca9b05208a4197")
        pins = json.loads((self.root / q.CURRENT_V2_MANIFEST).read_bytes())["source_sha256"]
        canonical = json.dumps(pins, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        self.assertEqual(hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
                         "e8369d948aaef36302c80ba3e556acbbc31301299901299b17c4393590d7c811")

    def test_old_modes_still_refuse_actual_current_dependency_bytes(self):
        for selector in ([], ["--current-source"]):
            with self.subTest(selector=selector), redirect_stdout(io.StringIO()) as output:
                code = q.main(["--root", str(self.root), *selector, "--check"])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(output.getvalue())["error"],
                             "SOURCE_DIGEST_MISMATCH:trillionnium/Cargo.lock")

    def test_relabeling_a_prior_map_is_not_a_source_selection(self):
        v1 = self.root / q.CURRENT_MANIFEST
        v2 = self.root / q.CURRENT_V2_MANIFEST
        original_v1, original_v2 = v1.read_bytes(), v2.read_bytes()
        v2.write_bytes(original_v1)
        with self.assertRaisesRegex(q.QualificationError, "REVIEWED_SOURCE_MAP"):
            self.inspect()
        v2.write_bytes(original_v2)
        v1.write_bytes(original_v2)
        with self.assertRaisesRegex(q.QualificationError, "REVIEWED_SOURCE_MAP"):
            q.inspect(self.root, current_source=True)

    def test_missing_v2_map_has_no_fallback(self):
        (self.root / q.CURRENT_V2_MANIFEST).unlink()
        with self.assertRaises(q.QualificationError):
            self.inspect()
        with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
            q.inspect(self.root, current_source=True)

    def test_v2_requires_both_historical_contracts_unchanged(self):
        for name, error in ((q.MANIFEST, "CURRENT_BASE_CONTRACT"),
                            (q.CURRENT_MANIFEST, "CURRENT_V1_CONTRACT")):
            with self.subTest(name=name):
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                with self.assertRaisesRegex(q.QualificationError, error):
                    self.inspect()
                path.write_bytes(original)

    def test_each_reviewed_dependency_file_still_requires_exact_bytes(self):
        for name in V1_INPUT_SHA256:
            with self.subTest(name=name):
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
                    self.inspect()
                path.write_bytes(original)

    def test_self_repinning_changed_dependency_context_is_refused(self):
        path = self.root / "trillionnium/Cargo.lock"
        path.write_bytes(path.read_bytes() + b"\n")
        manifest = self.root / q.CURRENT_V2_MANIFEST
        data = json.loads(manifest.read_bytes())
        data["source_sha256"]["trillionnium/Cargo.lock"] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(q.QualificationError, "REVIEWED_SOURCE_MAP"):
            self.inspect()

    def test_two_source_selectors_are_refused_by_api_and_cli(self):
        with self.assertRaisesRegex(q.QualificationError, "SOURCE_SELECTION"):
            q.inspect(self.root, current_source=True, current_source_v2=True)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as refusal:
            q.main(["--root", str(self.root), "--current-source", "--current-source-v2", "--check"])
        self.assertEqual(refusal.exception.code, 2)

    def test_historical_fixture_cannot_satisfy_the_v2_source_map(self):
        restore_v1_test_inputs(self.root)
        with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH:trillionnium/Cargo.lock"):
            self.inspect()

    def test_v1_contract_is_rechecked_after_composition_read(self):
        path = self.root / q.CURRENT_MANIFEST
        original_audit = q.audit_contract

        def change_after_read(*args, **kwargs):
            result = original_audit(*args, **kwargs)
            path.write_bytes(path.read_bytes() + b"\n")
            return result

        with patch.object(q, "audit_contract", side_effect=change_after_read):
            with self.assertRaisesRegex(q.QualificationError, "CURRENT_V1_CHANGED_DURING_INSPECTION"):
                self.inspect()

    def test_selected_v2_contract_is_rechecked_after_composition_read(self):
        path = self.root / q.CURRENT_V2_MANIFEST
        original_audit = q.audit_contract

        def change_after_read(*args, **kwargs):
            result = original_audit(*args, **kwargs)
            path.write_bytes(path.read_bytes() + b"\n")
            return result

        with patch.object(q, "audit_contract", side_effect=change_after_read):
            with self.assertRaisesRegex(q.QualificationError, "CONTRACT_CHANGED_DURING_INSPECTION"):
                self.inspect()

    def test_frozen_contract_is_rechecked_after_composition_read(self):
        path = self.root / q.MANIFEST
        original_audit = q.audit_contract

        def change_after_read(*args, **kwargs):
            result = original_audit(*args, **kwargs)
            path.write_bytes(path.read_bytes() + b"\n")
            return result

        with patch.object(q, "audit_contract", side_effect=change_after_read):
            with self.assertRaisesRegex(q.QualificationError, "CURRENT_BASE_CHANGED_DURING_INSPECTION"):
                self.inspect()


class CurrentSourceV3Tests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="joint-source-v3-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        copy_contract_scope(self.root)
        restore_v5_test_inputs(self.root)
        restore_v3_test_inputs(self.root)

    def inspect(self):
        return q.inspect(self.root, current_source_v3=True)

    def test_v3_checks_anchored_v40_bytes_without_upgrading_any_claim(self):
        report = self.inspect()
        self.assertEqual(report["source_selection"], "explicit-current-source-v3")
        self.assertEqual(report["selected_manifest"], q.CURRENT_V3_MANIFEST)
        self.assertEqual(report["current_source_review_commit"],
                         "7fa1174ac5086fed062af8d88c66623e5badb7db")
        self.assertEqual(report["contract_validation"], "PASS")
        self.assertEqual(report["qualification"], "HOLD_NO_GO")
        self.assertEqual(report["source_files_checked"], 23)
        self.assertEqual(report["unknown_parameter_count"], 18)
        self.assertEqual(len(report["open_obligations"]), 13)
        self.assertEqual(len(report["fixed_probability_research_contract"]["unknown_cost_points"]), 16)
        for name in ("production_activation", "finalized", "execution_authority", "native_execution_performed",
                     "native_semantics_formally_verified", "current_repository_ancestry_verified",
                     "full_build_closure_verified", "security_probability_calibrated"):
            self.assertIs(report[name], False)
        for name in ("actual_lifetime_failure_bound", "common_prefix_failure_bound", "chain_growth_failure_bound",
                     "chain_quality_failure_bound", "six_confirmations_failure_bound"):
            self.assertIsNone(report[name])

    def test_all_prior_contract_bytes_and_map_literals_remain_independent(self):
        for name, digest in (
                (q.MANIFEST, "abe5c09b3db2ef60ea6b23a7adfc92d492d41a15c83a71eb6c6c13c87567d3f5"),
                (q.CURRENT_MANIFEST, "49e2d00d8e3d5f53663dc4a08b4c58909fb8aa3208d141a6e2ca9b05208a4197"),
                (q.CURRENT_V2_MANIFEST, "8dfab5a57ff7728368985dd91a8577fd1b879e6d79070ddac2c070cf4a51983a"),
                (q.CURRENT_V3_MANIFEST, "29d6e3122c13b25908746fa9ecdce81258495396f71f28cf7bfcd2ffd9294d87")):
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((self.root / name).read_bytes()).hexdigest(), digest)
        self.assertEqual(q.CURRENT_REVIEWED_SOURCE_MAP_SHA256,
                         "96a09b2952e2b7a206916dc5e367aa1e678369ff401a89798fcdee64a11dee02")
        self.assertEqual(q.CURRENT_V2_REVIEWED_SOURCE_MAP_SHA256,
                         "e8369d948aaef36302c80ba3e556acbbc31301299901299b17c4393590d7c811")
        self.assertEqual(q.CURRENT_V3_REVIEWED_SOURCE_MAP_SHA256,
                         "b28a35aba7d0b75e918dfdb2f18d1a54c3cc5aad3fb467a7357fdf2ff19d6da8")
        report = self.inspect()
        self.assertEqual(report["previous_current_contract_sha256"],
                         "8dfab5a57ff7728368985dd91a8577fd1b879e6d79070ddac2c070cf4a51983a")
        self.assertEqual(report["frozen_v1_contract_sha256"],
                         "49e2d00d8e3d5f53663dc4a08b4c58909fb8aa3208d141a6e2ca9b05208a4197")

    def test_v3_changes_only_the_reviewed_node_dependency_context(self):
        previous = json.loads((self.root / q.CURRENT_V2_MANIFEST).read_bytes())
        current = json.loads((self.root / q.CURRENT_V3_MANIFEST).read_bytes())
        changes = {name for name in previous["source_sha256"]
                   if previous["source_sha256"][name] != current["source_sha256"][name]}
        self.assertEqual(changes, {"trillionnium/crates/trnm-pon-node/Cargo.toml"})
        for name in changes:
            self.assertEqual(current["source_sha256"][name],
                             hashlib.sha256((self.root / name).read_bytes()).hexdigest())
        current["source_sha256"] = previous["source_sha256"]
        self.assertEqual(current, previous)

    def test_previous_selectors_still_refuse_actual_current_inputs(self):
        for options, name in (({}, "trillionnium/Cargo.lock"),
                              ({"current_source": True}, "trillionnium/Cargo.lock"),
                              ({"current_source_v2": True}, "trillionnium/crates/trnm-pon-node/Cargo.toml")):
            with self.subTest(options=options), self.assertRaisesRegex(
                    q.QualificationError, "SOURCE_DIGEST_MISMATCH:" + name):
                q.inspect(self.root, **options)

    def test_prior_maps_cannot_be_relabelled_as_v3(self):
        for name in (q.CURRENT_MANIFEST, q.CURRENT_V2_MANIFEST):
            with self.subTest(name=name):
                (self.root / q.CURRENT_V3_MANIFEST).write_bytes((self.root / name).read_bytes())
                with self.assertRaisesRegex(q.QualificationError, "REVIEWED_SOURCE_MAP"):
                    self.inspect()

    def test_missing_v3_has_no_fallback_to_v2(self):
        (self.root / q.CURRENT_V3_MANIFEST).unlink()
        with self.assertRaises(q.QualificationError):
            self.inspect()
        with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
            q.inspect(self.root, current_source_v2=True)

    def test_v3_requires_all_historical_contract_bytes_unchanged(self):
        for name, error in ((q.MANIFEST, "CURRENT_BASE_CONTRACT"),
                            (q.CURRENT_MANIFEST, "CURRENT_V1_CONTRACT"),
                            (q.CURRENT_V2_MANIFEST, "CURRENT_V2_CONTRACT")):
            with self.subTest(name=name):
                path = self.root / name
                raw = path.read_bytes()
                path.write_bytes(raw + b"\n")
                with self.assertRaisesRegex(q.QualificationError, error):
                    self.inspect()
                path.write_bytes(raw)

    def test_v3_rechecks_all_prior_and_selected_contracts_after_composition(self):
        for name, error in ((q.MANIFEST, "CURRENT_BASE_CHANGED_DURING_INSPECTION"),
                            (q.CURRENT_MANIFEST, "CURRENT_V1_CHANGED_DURING_INSPECTION"),
                            (q.CURRENT_V2_MANIFEST, "CURRENT_V2_CHANGED_DURING_INSPECTION"),
                            (q.CURRENT_V3_MANIFEST, "CONTRACT_CHANGED_DURING_INSPECTION")):
            with self.subTest(name=name):
                path = self.root / name
                raw = path.read_bytes()
                original_audit = q.audit_contract

                def change_after_read(*args, **kwargs):
                    result = original_audit(*args, **kwargs)
                    path.write_bytes(path.read_bytes() + b"\n")
                    return result

                with patch.object(q, "audit_contract", side_effect=change_after_read):
                    with self.assertRaisesRegex(q.QualificationError, error):
                        self.inspect()
                path.write_bytes(raw)

    def test_self_repinning_the_v3_dependency_context_is_refused(self):
        name = "trillionnium/crates/trnm-pon-node/Cargo.toml"
        path = self.root / name
        path.write_bytes(path.read_bytes() + b"\n")
        manifest = self.root / q.CURRENT_V3_MANIFEST
        data = json.loads(manifest.read_bytes())
        data["source_sha256"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(q.QualificationError, "REVIEWED_SOURCE_MAP"):
            self.inspect()

    def test_historical_fixtures_cannot_satisfy_v3(self):
        for restore in (restore_v1_test_inputs, restore_v2_test_inputs):
            with self.subTest(restore=restore.__name__):
                copy_contract_scope(self.root)
                restore_v5_test_inputs(self.root)
                restore(self.root)
                with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
                    self.inspect()

    def test_historical_fixture_requires_the_fixed_git_source_bytes(self):
        name = "trillionnium/crates/trnm-pon-node/Cargo.toml"
        with self.assertRaisesRegex(AssertionError, "historical Git source digest"):
            check_historical_git_bytes("523f1bf1186f7f2ea0fc1fb9f1b40fb4dee49a9b", name,
                                       (self.root / name).read_bytes(), V2_INPUT_SHA256[name])

    def test_every_pair_of_source_selectors_is_refused(self):
        for fields in (("current_source", "current_source_v2"), ("current_source", "current_source_v3"),
                       ("current_source_v2", "current_source_v3"),
                       ("current_source", "current_source_v2", "current_source_v3")):
            with self.subTest(fields=fields):
                with self.assertRaisesRegex(q.QualificationError, "SOURCE_SELECTION"):
                    q.inspect(self.root, **{name: True for name in fields})
                flags = ["--" + name.replace("_", "-") for name in fields]
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as refusal:
                    q.main(["--root", str(self.root), *flags, "--check"])
                self.assertEqual(refusal.exception.code, 2)

    def test_v3_cannot_be_promoted_to_qualification(self):
        with redirect_stdout(io.StringIO()) as output:
            code = q.main(["--root", str(self.root), "--current-source-v3", "--require-qualified"])
        self.assertEqual(code, 3)
        report = json.loads(output.getvalue())
        self.assertEqual(report["qualification"], "HOLD_NO_GO")
        self.assertEqual(report["qualification_request"], "REFUSED_UNPROVED_JOINT_CONSENSUS")
        self.assertIs(report["production_activation"], False)


class CurrentSourceV4Tests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="joint-source-v4-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        copy_contract_scope(self.root)
        restore_v5_test_inputs(self.root)
        restore_v4_test_inputs(self.root)

    def inspect(self):
        return q.inspect(self.root, current_source_v4=True)

    def test_published_payment_source_map_keeps_all_holds_and_unknowns(self):
        report = self.inspect()
        self.assertEqual(report["source_selection"], "explicit-current-source-v4")
        self.assertEqual(report["selected_manifest"], q.CURRENT_V4_MANIFEST)
        self.assertEqual(report["reviewed_source_map_sha256"],
                         "eca2eb7bb924ed8e287d2c22ac3a983dab48c697eb5967efa872703b87c4e5b6")
        self.assertEqual(report["current_source_review_commit"], "7fcc8036d4b2c61e63dafd3f1f94d1c20cf96c15")
        self.assertEqual((report["contract_validation"], report["qualification"], report["source_files_checked"]),
                         ("PASS", "HOLD_NO_GO", 23))
        self.assertEqual((report["unknown_parameter_count"], len(report["open_obligations"])), (18, 13))
        for name in ("production_activation", "finalized", "execution_authority", "native_execution_performed",
                     "native_semantics_formally_verified", "current_repository_ancestry_verified",
                     "full_build_closure_verified", "security_probability_calibrated"):
            self.assertIs(report[name], False)
        for name in ("actual_lifetime_failure_bound", "common_prefix_failure_bound", "chain_growth_failure_bound",
                     "chain_quality_failure_bound", "six_confirmations_failure_bound"):
            self.assertIsNone(report[name])

    def test_only_actual_node_cargo_changed_in_the_reviewed_source_map(self):
        previous = json.loads((self.root / q.CURRENT_V3_MANIFEST).read_bytes())
        current = json.loads((self.root / q.CURRENT_V4_MANIFEST).read_bytes())
        changes = {name for name in previous["source_sha256"]
                   if previous["source_sha256"][name] != current["source_sha256"][name]}
        self.assertEqual(changes, {"trillionnium/crates/trnm-pon-node/Cargo.toml"})
        for name in changes:
            self.assertEqual(current["source_sha256"][name],
                             hashlib.sha256((self.root / name).read_bytes()).hexdigest())
        current["source_sha256"] = previous["source_sha256"]
        self.assertEqual(current, previous)

    def test_published_v3_bytes_and_all_prior_literals_remain_fixed(self):
        self.assertEqual(hashlib.sha256((self.root / q.CURRENT_V3_MANIFEST).read_bytes()).hexdigest(),
                         "29d6e3122c13b25908746fa9ecdce81258495396f71f28cf7bfcd2ffd9294d87")
        self.assertEqual(q.CURRENT_V3_REVIEWED_SOURCE_MAP_SHA256,
                         "b28a35aba7d0b75e918dfdb2f18d1a54c3cc5aad3fb467a7357fdf2ff19d6da8")
        report = self.inspect()
        self.assertEqual(report["previous_current_contract_sha256"], q.CURRENT_V4_PREVIOUS_MANIFEST_SHA256)
        self.assertEqual(report["frozen_v1_contract_sha256"], q.CURRENT_V2_PREVIOUS_MANIFEST_SHA256)
        self.assertEqual(report["frozen_v2_contract_sha256"], q.CURRENT_V3_PREVIOUS_MANIFEST_SHA256)

    def test_actual_old_selectors_refuse_the_current_payment_manifest(self):
        for options, path in (({}, "trillionnium/Cargo.lock"),
                              ({"current_source": True}, "trillionnium/Cargo.lock"),
                              ({"current_source_v2": True}, "trillionnium/crates/trnm-pon-node/Cargo.toml"),
                              ({"current_source_v3": True}, "trillionnium/crates/trnm-pon-node/Cargo.toml")):
            with self.subTest(options=options), self.assertRaisesRegex(
                    q.QualificationError, "SOURCE_DIGEST_MISMATCH:" + path):
                q.inspect(self.root, **options)

    def test_prior_map_relabelling_and_missing_v4_are_refused(self):
        path = self.root / q.CURRENT_V4_MANIFEST
        for name in (q.CURRENT_MANIFEST, q.CURRENT_V2_MANIFEST, q.CURRENT_V3_MANIFEST):
            path.write_bytes((self.root / name).read_bytes())
            with self.subTest(name=name), self.assertRaisesRegex(q.QualificationError, "REVIEWED_SOURCE_MAP"):
                self.inspect()
        path.unlink()
        with self.assertRaises(q.QualificationError):
            self.inspect()

    def test_each_historical_contract_is_checked_before_and_after_composition(self):
        for name, label in ((q.MANIFEST, "BASE"), (q.CURRENT_MANIFEST, "V1"),
                            (q.CURRENT_V2_MANIFEST, "V2"), (q.CURRENT_V3_MANIFEST, "V3")):
            with self.subTest(name=name):
                path = self.root / name
                raw = path.read_bytes()
                path.write_bytes(raw + b"\n")
                with self.assertRaisesRegex(q.QualificationError, "CURRENT_" + label + "_CONTRACT"):
                    self.inspect()
                path.write_bytes(raw)
                audit = q.audit_contract
                def mutate(*args, **kwargs):
                    result = audit(*args, **kwargs)
                    path.write_bytes(raw + b"\n")
                    return result
                with patch.object(q, "audit_contract", side_effect=mutate), self.assertRaisesRegex(
                        q.QualificationError, "CURRENT_" + label + "_CHANGED_DURING_INSPECTION"):
                    self.inspect()
                path.write_bytes(raw)

    def test_selected_v4_contract_is_rechecked_after_composition(self):
        path = self.root / q.CURRENT_V4_MANIFEST
        audit = q.audit_contract
        def mutate(*args, **kwargs):
            result = audit(*args, **kwargs)
            path.write_bytes(path.read_bytes() + b"\n")
            return result
        with patch.object(q, "audit_contract", side_effect=mutate), self.assertRaisesRegex(
                q.QualificationError, "CONTRACT_CHANGED_DURING_INSPECTION"):
            self.inspect()

    def test_repinning_a_changed_payment_dependency_does_not_make_a_review(self):
        name = "trillionnium/crates/trnm-pon-node/Cargo.toml"
        path = self.root / name
        path.write_bytes(path.read_bytes() + b"\n")
        manifest = self.root / q.CURRENT_V4_MANIFEST
        data = json.loads(manifest.read_bytes())
        data["source_sha256"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(q.QualificationError, "REVIEWED_SOURCE_MAP"):
            self.inspect()

    def test_all_historical_fixtures_fail_v4_and_v3_is_bound_to_published_git(self):
        for restore in (restore_v1_test_inputs, restore_v2_test_inputs, restore_v3_test_inputs):
            copy_contract_scope(self.root)
            restore_v5_test_inputs(self.root)
            restore(self.root)
            with self.subTest(restore=restore.__name__), self.assertRaisesRegex(
                    q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
                self.inspect()
        name = "trillionnium/crates/trnm-pon-node/Cargo.toml"
        with self.assertRaisesRegex(AssertionError, "historical Git source digest"):
            check_historical_git_bytes("f8b26a32b3767600c15be1167bf76b5dc7eb4a04", name,
                                       (q.ROOT / name).read_bytes(), V3_INPUT_SHA256[name])

    def test_v4_cannot_mix_selectors_or_grant_qualification(self):
        for prior in ("current_source", "current_source_v2", "current_source_v3"):
            with self.subTest(prior=prior), self.assertRaisesRegex(q.QualificationError, "SOURCE_SELECTION"):
                q.inspect(self.root, current_source_v4=True, **{prior: True})
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as refusal:
                q.main(["--root", str(self.root), "--current-source-v4", "--" + prior.replace("_", "-"), "--check"])
            self.assertEqual(refusal.exception.code, 2)
        with redirect_stdout(io.StringIO()) as output:
            code = q.main(["--root", str(self.root), "--current-source-v4", "--require-qualified"])
        self.assertEqual(code, 3)
        report = json.loads(output.getvalue())
        self.assertEqual(report["qualification"], "HOLD_NO_GO")
        self.assertEqual(report["qualification_request"], "REFUSED_UNPROVED_JOINT_CONSENSUS")


class CurrentSourceV5Tests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="joint-source-v5-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        copy_contract_scope(self.root)
        restore_v5_test_inputs(self.root)

    def inspect(self):
        return q.inspect(self.root, current_source_v5=True)

    def test_current_settlement_map_preserves_every_unproved_boundary(self):
        report = self.inspect()
        self.assertEqual(report["source_selection"], "explicit-current-source-v5")
        self.assertEqual(report["selected_manifest"], q.CURRENT_V5_MANIFEST)
        self.assertEqual(report["reviewed_source_map_sha256"],
                         "f789de5865bb209449f454b6cbe790da2f54d5f26acfac29e1c2f615fdc6352a")
        self.assertEqual(report["current_source_review_commit"],
                         "3e92b5f8e2079175a98300bb68c979d094a8ce2d")
        self.assertEqual((report["contract_validation"], report["qualification"],
                          report["source_files_checked"]), ("PASS", "HOLD_NO_GO", 23))
        self.assertEqual((report["unknown_parameter_count"], len(report["open_obligations"])), (18, 13))
        self.assertEqual(len(report["fixed_probability_research_contract"]["unknown_cost_points"]), 16)
        for name in ("production_activation", "finalized", "execution_authority", "native_execution_performed",
                     "native_semantics_formally_verified", "current_repository_ancestry_verified",
                     "full_build_closure_verified", "security_probability_calibrated"):
            self.assertIs(report[name], False)
        for name in ("actual_lifetime_failure_bound", "common_prefix_failure_bound", "chain_growth_failure_bound",
                     "chain_quality_failure_bound", "six_confirmations_failure_bound"):
            self.assertIsNone(report[name])

    def test_only_reviewed_settlement_node_dependency_changes(self):
        previous = json.loads((self.root / q.CURRENT_V4_MANIFEST).read_bytes())
        current = json.loads((self.root / q.CURRENT_V5_MANIFEST).read_bytes())
        changes = {name for name in previous["source_sha256"]
                   if previous["source_sha256"][name] != current["source_sha256"][name]}
        name = "trillionnium/crates/trnm-pon-node/Cargo.toml"
        self.assertEqual(changes, {name})
        expected = "85e1469ad6e5b23c8e31771f16c364202ba054b3d6321081120c07fc9938dddb"
        self.assertEqual(current["source_sha256"][name], expected)
        raw = (self.root / name).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), expected)
        current["source_sha256"] = previous["source_sha256"]
        self.assertEqual(current, previous)

    def test_all_prior_contracts_retain_independent_literal_identities(self):
        for name, digest in (
                (q.MANIFEST, "abe5c09b3db2ef60ea6b23a7adfc92d492d41a15c83a71eb6c6c13c87567d3f5"),
                (q.CURRENT_MANIFEST, "49e2d00d8e3d5f53663dc4a08b4c58909fb8aa3208d141a6e2ca9b05208a4197"),
                (q.CURRENT_V2_MANIFEST, "8dfab5a57ff7728368985dd91a8577fd1b879e6d79070ddac2c070cf4a51983a"),
                (q.CURRENT_V3_MANIFEST, "29d6e3122c13b25908746fa9ecdce81258495396f71f28cf7bfcd2ffd9294d87"),
                (q.CURRENT_V4_MANIFEST, "5a02b8b36772c2db18f89aea19fd448d2a7b3dc5004e3ee4ff4408e7742eab25")):
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((self.root / name).read_bytes()).hexdigest(), digest)
        self.assertEqual(q.CURRENT_V4_REVIEWED_SOURCE_MAP_SHA256,
                         "eca2eb7bb924ed8e287d2c22ac3a983dab48c697eb5967efa872703b87c4e5b6")
        report = self.inspect()
        self.assertEqual(report["previous_current_contract_sha256"], q.CURRENT_V5_PREVIOUS_MANIFEST_SHA256)
        self.assertEqual(report["frozen_v1_contract_sha256"], q.CURRENT_V2_PREVIOUS_MANIFEST_SHA256)
        self.assertEqual(report["frozen_v2_contract_sha256"], q.CURRENT_V3_PREVIOUS_MANIFEST_SHA256)
        self.assertEqual(report["frozen_v3_contract_sha256"], q.CURRENT_V4_PREVIOUS_MANIFEST_SHA256)

    def test_old_selectors_keep_refusing_actual_settlement_bytes(self):
        for options, name in (({}, "trillionnium/Cargo.lock"),
                              ({"current_source": True}, "trillionnium/Cargo.lock"),
                              ({"current_source_v2": True}, "trillionnium/crates/trnm-pon-node/Cargo.toml"),
                              ({"current_source_v3": True}, "trillionnium/crates/trnm-pon-node/Cargo.toml"),
                              ({"current_source_v4": True}, "trillionnium/crates/trnm-pon-node/Cargo.toml")):
            with self.subTest(options=options), self.assertRaisesRegex(
                    q.QualificationError, "SOURCE_DIGEST_MISMATCH:" + name):
                q.inspect(self.root, **options)

    def test_historical_fixture_bytes_cannot_satisfy_v5(self):
        for restore in (restore_v1_test_inputs, restore_v2_test_inputs,
                        restore_v3_test_inputs, restore_v4_test_inputs):
            copy_contract_scope(self.root)
            restore_v5_test_inputs(self.root)
            restore(self.root)
            with self.subTest(restore=restore.__name__), self.assertRaisesRegex(
                    q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
                self.inspect()

    def test_prior_maps_cannot_be_relabelled_and_missing_v5_has_no_fallback(self):
        path = self.root / q.CURRENT_V5_MANIFEST
        for name in (q.CURRENT_MANIFEST, q.CURRENT_V2_MANIFEST,
                     q.CURRENT_V3_MANIFEST, q.CURRENT_V4_MANIFEST):
            path.write_bytes((self.root / name).read_bytes())
            with self.subTest(name=name), self.assertRaisesRegex(q.QualificationError, "REVIEWED_SOURCE_MAP"):
                self.inspect()
        path.unlink()
        with self.assertRaises(q.QualificationError):
            self.inspect()
        with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
            q.inspect(self.root, current_source_v4=True)

    def test_all_historical_contracts_are_checked_before_and_after_composition(self):
        for name, label in ((q.MANIFEST, "BASE"), (q.CURRENT_MANIFEST, "V1"),
                            (q.CURRENT_V2_MANIFEST, "V2"), (q.CURRENT_V3_MANIFEST, "V3"),
                            (q.CURRENT_V4_MANIFEST, "V4")):
            with self.subTest(name=name):
                path = self.root / name
                raw = path.read_bytes()
                path.write_bytes(raw + b"\n")
                with self.assertRaisesRegex(q.QualificationError, "CURRENT_" + label + "_CONTRACT"):
                    self.inspect()
                path.write_bytes(raw)
                audit = q.audit_contract
                def mutate(*args, **kwargs):
                    result = audit(*args, **kwargs)
                    path.write_bytes(raw + b"\n")
                    return result
                with patch.object(q, "audit_contract", side_effect=mutate), self.assertRaisesRegex(
                        q.QualificationError, "CURRENT_" + label + "_CHANGED_DURING_INSPECTION"):
                    self.inspect()
                path.write_bytes(raw)

    def test_selected_v5_contract_is_rechecked_after_composition(self):
        path = self.root / q.CURRENT_V5_MANIFEST
        audit = q.audit_contract
        def mutate(*args, **kwargs):
            result = audit(*args, **kwargs)
            path.write_bytes(path.read_bytes() + b"\n")
            return result
        with patch.object(q, "audit_contract", side_effect=mutate), self.assertRaisesRegex(
                q.QualificationError, "CONTRACT_CHANGED_DURING_INSPECTION"):
            self.inspect()

    def test_self_repinning_changed_dependency_does_not_make_a_review(self):
        name = "trillionnium/crates/trnm-pon-node/Cargo.toml"
        path = self.root / name
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH:" + name):
            self.inspect()
        manifest = self.root / q.CURRENT_V5_MANIFEST
        data = json.loads(manifest.read_bytes())
        data["source_sha256"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data))
        with self.assertRaisesRegex(q.QualificationError, "REVIEWED_SOURCE_MAP"):
            self.inspect()

    def test_published_v4_fixture_is_bound_to_actual_git_bytes(self):
        name = "trillionnium/crates/trnm-pon-node/Cargo.toml"
        restore_v4_test_inputs(self.root)
        report = q.inspect(self.root, current_source_v4=True)
        self.assertEqual(report["qualification"], "HOLD_NO_GO")
        self.assertEqual(hashlib.sha256((self.root / name).read_bytes()).hexdigest(), V4_INPUT_SHA256[name])
        with self.assertRaisesRegex(AssertionError, "historical Git source digest"):
            check_historical_git_bytes("9677fd9e5ace9b533ae5e026f7563248e0e71157", name,
                                       (q.ROOT / name).read_bytes(), V4_INPUT_SHA256[name])

    def test_v5_cannot_mix_with_any_previous_selector(self):
        for prior in ("current_source", "current_source_v2", "current_source_v3", "current_source_v4"):
            with self.subTest(prior=prior), self.assertRaisesRegex(q.QualificationError, "SOURCE_SELECTION"):
                q.inspect(self.root, current_source_v5=True, **{prior: True})
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as refusal:
                q.main(["--root", str(self.root), "--current-source-v5", "--" + prior.replace("_", "-"), "--check"])
            self.assertEqual(refusal.exception.code, 2)

    def test_v5_explicit_qualification_request_is_still_refused(self):
        with redirect_stdout(io.StringIO()) as output:
            code = q.main(["--root", str(self.root), "--current-source-v5", "--require-qualified"])
        self.assertEqual(code, 3)
        result = json.loads(output.getvalue())
        self.assertEqual(result["qualification"], "HOLD_NO_GO")
        self.assertEqual(result["qualification_request"], "REFUSED_UNPROVED_JOINT_CONSENSUS")
        self.assertIs(result["production_activation"], False)



V6_INPUT_SHA256 = {
  "trillionnium/crates/trnm-pon-node/Cargo.toml": "dfd0e10524211d1fa12385b666963f4a361e12bc172d0cdb703daedfb2be2205"
}


def restore_v6_test_inputs(root):
    """Recreate the V6 input scope only in the scratch directory of a historical test."""
    if root.resolve() == q.ROOT.resolve():
        raise AssertionError("historical scope must be temporary")
    anchor = "d2fdf1054ac7ad6682b5bdc7c538be4971284d7a"
    for name, expected in V6_INPUT_SHA256.items():
        raw = subprocess.check_output(
            ["/usr/bin/git", "--no-replace-objects", "show", anchor + ":" + name], cwd=q.ROOT,
            env={"PATH": "/usr/bin:/bin", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
                 "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0"},
            stderr=subprocess.PIPE, timeout=30)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise AssertionError("historical V6 source digest: " + name)
        (root / name).write_bytes(raw)


class CurrentSourceV6Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="joint-v6-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        copy_contract_scope(self.root)
        restore_v6_test_inputs(self.root)

    def test_historical_listing_preserves_hold(self):
        r = q.inspect(self.root, current_source_v6=True)
        self.assertEqual(r["source_selection"], "explicit-current-source-v6")
        self.assertEqual(r["selected_manifest"], q.CURRENT_V6_MANIFEST)
        self.assertEqual(r["current_source_review_commit"], "d2fdf1054ac7ad6682b5bdc7c538be4971284d7a")
        self.assertEqual(r["reviewed_source_map_sha256"],
                         "32aa201e878be730aa79a74b2717cb182682333f0b91fcbff93bfbe789b4d7e1")
        self.assertEqual((r["source_files_checked"], r["unknown_parameter_count"],
                          len(r["open_obligations"])), (23, 18, 13))
        self.assertEqual(r["qualification"], "HOLD_NO_GO")
        self.assertFalse(r["production_activation"])
        self.assertFalse(r["execution_authority"])
        self.assertFalse(r["native_execution_performed"])
        self.assertFalse(r["full_build_closure_verified"])
        self.assertIsNone(r["actual_lifetime_failure_bound"])

    def test_exact_five_listed_changes(self):
        raw = (self.root / q.CURRENT_V5_MANIFEST).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), q.CURRENT_V6_PREVIOUS_MANIFEST_SHA256)
        old = json.loads(raw)
        new = json.loads((self.root / q.CURRENT_V6_MANIFEST).read_bytes())
        a, b = old.pop("source_sha256"), new.pop("source_sha256")
        self.assertEqual(old, new)
        self.assertEqual(set(a), set(b))
        self.assertEqual({k: a[k] for k in a if a[k] != b[k]}, V5_INPUT_SHA256)
        for name in b:
            self.assertEqual(hashlib.sha256((self.root / name).read_bytes()).hexdigest(), b[name])

    def test_earlier_selectors_refuse_the_v6_scope(self):
        for key in (None, "current_source", "current_source_v2", "current_source_v3",
                    "current_source_v4", "current_source_v5"):
            options = {key: True} if key else {}
            with self.subTest(key=key), self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
                q.inspect(self.root, **options)
            if key:
                with self.assertRaisesRegex(q.QualificationError, "SOURCE_SELECTION"):
                    q.inspect(self.root, current_source_v6=True, **options)

    def test_qualification_request_remains_a_refusal(self):
        with redirect_stdout(io.StringIO()) as stream:
            rc = q.main(["--root", str(self.root), "--current-source-v6", "--require-qualified"])
        r = json.loads(stream.getvalue())
        self.assertEqual(rc, 3)
        self.assertEqual(r["qualification_request"], "REFUSED_UNPROVED_JOINT_CONSENSUS")
        self.assertFalse(r["production_activation"])

    def test_no_historical_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_contract_scope(root)
            restore_v5_test_inputs(root)
            with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
                q.inspect(root, current_source_v6=True)
            self.assertEqual(q.inspect(root, current_source_v5=True)["source_files_checked"], 23)


class CurrentSourceV7Tests(unittest.TestCase):
    def test_actual_listing_preserves_hold(self):
        r = q.inspect(q.ROOT, current_source_v7=True)
        self.assertEqual(r["source_selection"], "explicit-current-source-v7")
        self.assertEqual(r["selected_manifest"], q.CURRENT_V7_MANIFEST)
        self.assertEqual(r["current_source_review_commit"], "efaf3be1d14b613b69c51746541717fb05817d52")
        self.assertEqual(r["reviewed_source_map_sha256"],
                         "859b576eb212c7592542545f80b6e13b1fc5a1d24e8593d36d0f6a73355398aa")
        self.assertEqual((r["source_files_checked"], r["unknown_parameter_count"],
                          len(r["open_obligations"])), (23, 18, 13))
        self.assertEqual(r["qualification"], "HOLD_NO_GO")
        self.assertFalse(r["production_activation"])
        self.assertFalse(r["execution_authority"])
        self.assertFalse(r["native_execution_performed"])
        self.assertFalse(r["full_build_closure_verified"])
        self.assertIsNone(r["actual_lifetime_failure_bound"])

    def test_exact_one_listed_change(self):
        raw = (q.ROOT / q.CURRENT_V6_MANIFEST).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), q.CURRENT_V7_PREVIOUS_MANIFEST_SHA256)
        old = json.loads(raw)
        new = json.loads((q.ROOT / q.CURRENT_V7_MANIFEST).read_bytes())
        a, b = old.pop("source_sha256"), new.pop("source_sha256")
        self.assertEqual(old, new)
        self.assertEqual(set(a), set(b))
        self.assertEqual({k: a[k] for k in a if a[k] != b[k]}, V6_INPUT_SHA256)
        for name in b:
            self.assertEqual(hashlib.sha256((q.ROOT / name).read_bytes()).hexdigest(), b[name])

    def test_every_earlier_selector_still_refuses_the_live_checkout(self):
        for key in (None, "current_source", "current_source_v2", "current_source_v3",
                    "current_source_v4", "current_source_v5", "current_source_v6"):
            options = {key: True} if key else {}
            with self.subTest(key=key), self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
                q.inspect(q.ROOT, **options)
            if key:
                with self.assertRaisesRegex(q.QualificationError, "SOURCE_SELECTION"):
                    q.inspect(q.ROOT, current_source_v7=True, **options)

    def test_qualification_request_remains_a_refusal(self):
        with redirect_stdout(io.StringIO()) as stream:
            rc = q.main(["--current-source-v7", "--require-qualified"])
        r = json.loads(stream.getvalue())
        self.assertEqual(rc, 3)
        self.assertEqual(r["qualification_request"], "REFUSED_UNPROVED_JOINT_CONSENSUS")
        self.assertFalse(r["production_activation"])

    def test_previous_map_is_bound_on_the_live_tree(self):
        r = q.inspect(q.ROOT, current_source_v7=True)
        self.assertEqual(r["previous_current_contract_sha256"], q.CURRENT_V7_PREVIOUS_MANIFEST_SHA256)
        self.assertEqual(r["frozen_v5_contract_sha256"], q.CURRENT_V6_PREVIOUS_MANIFEST_SHA256)
        with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH:trillionnium/crates/trnm-pon-node/Cargo.toml"):
            q.inspect(q.ROOT, current_source_v6=True)

    def test_no_historical_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            copy_contract_scope(root)
            restore_v6_test_inputs(root)
            with self.assertRaisesRegex(q.QualificationError, "SOURCE_DIGEST_MISMATCH"):
                q.inspect(root, current_source_v7=True)
            self.assertEqual(q.inspect(root, current_source_v6=True)["source_files_checked"], 23)


if __name__ == "__main__":
    selection = argparse.ArgumentParser(add_help=False)
    source = selection.add_mutually_exclusive_group()
    source.add_argument("--current-source", action="store_true")
    source.add_argument("--current-source-v2", action="store_true")
    source.add_argument("--current-source-v3", action="store_true")
    source.add_argument("--current-source-v4", action="store_true")
    source.add_argument("--current-source-v5", action="store_true")
    source.add_argument("--current-source-v6", action="store_true")
    source.add_argument("--current-source-v7", action="store_true")
    args, remaining = selection.parse_known_args()
    JointQualificationTests.current_source = args.current_source
    JointQualificationTests.current_source_v2 = args.current_source_v2
    JointQualificationTests.current_source_v3 = args.current_source_v3
    JointQualificationTests.current_source_v4 = args.current_source_v4
    JointQualificationTests.current_source_v5 = args.current_source_v5
    JointQualificationTests.current_source_v6 = args.current_source_v6
    JointQualificationTests.current_source_v7 = args.current_source_v7
    unittest.main(argv=[sys.argv[0], *remaining])
