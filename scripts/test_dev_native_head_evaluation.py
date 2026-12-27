"""Strict protocol controls and opt-in execution of the actual native ELF.

The checked-in JSON is an explicit protocol fixture, not agent-user data.
Native tests require TRNM_NATIVE_HEAD_EVAL and TRNM_NATIVE_HEAD_BUILD_MANIFEST;
otherwise they report skips, never substituting a Python native producer.
"""
from copy import deepcopy
import os
from pathlib import Path
import shutil
import tempfile
import unittest

import dev_native_head_evaluation as native
import dev_owned_evaluation as owned

EXAMPLES = Path(__file__).resolve().parents[1] / "docs/development/specs/pon/examples"


def fixture():
    return owned.read_json(EXAMPLES / "native_head_admission_v1.json")


def protocol_output(request_raw):
    """Protocol-only constructor; never used as an executable producer."""
    request = owned.decode(request_raw)
    head = request["head"]
    return dict(profile=native.OUTPUT, request_digest=native.sha(request_raw),
                **{key: head[key] for key in ("cell_id", "generation", "encoder_digest", "head_digest",
                                              "input_width", "action_width", "action_ids")},
                **{key: request[key] for key in native.PINS}, feature_driver="supplied_q24_features",
                encoder_invocations=len(request["queries"]), head_evaluations=len(request["queries"]),
                evaluation_elapsed_nanos=1,
                queries=[native.replay_query(head, row) for row in request["queries"]])


def fixture_output(admission, arm, rows=None):
    raw = native.canonical(native.request_for(admission, admission[arm],
                           admission["evaluation_rows"] if rows is None else rows)) + b"\n"
    return raw, protocol_output(raw)


def protocol_build(admission):
    return dict(profile=native.BUILD, git_anchor=admission["source_pair"]["hepta"],
                source_state="working-tree-overlay", executable_sha256=admission["native_executable_sha256"],
                source_files={name: "1" * 64 for name in (
                    "codex-rs/hepta-neuron/examples/head_snapshot_eval.rs",
                    "codex-rs/hepta-neuron/examples/support/head_snapshot.rs",
                    "codex-rs/hepta-neuron/src/cell_head.rs", "codex-rs/hepta-neuron/src/shared_encoder.rs",
                    "codex-rs/hepta-types/src/digest.rs")})


class NativeHeadProtocolTests(unittest.TestCase):
    def test_checked_in_request_is_exact_candidate_request_without_labels(self):
        admission = native.validate_admission(fixture())
        expected = native.request_for(admission, admission["candidate"], admission["evaluation_rows"])
        self.assertEqual(owned.read_json(EXAMPLES / "native_head_request_v1.json"), expected)
        self.assertNotIn(b"expected_action", native.canonical(expected))
        self.assertNotIn(b"outcome_receipt", native.canonical(expected))

    def test_rust_negative_division_truncates_toward_zero_and_ties_choose_first(self):
        admission = fixture()
        head = admission["candidate"]
        head["weights_q24"][2] = -1
        head["head_digest"] = native.head_digest(head)
        row = deepcopy(admission["evaluation_rows"][0])
        row["features_q24"] = [1, 0]
        row["feature_digest"] = native.feature_digest(row["features_q24"])
        output = native.replay_query(head, row)
        self.assertEqual(output["action_logits_q24"], [0, 0])
        score = native.score_rows(head, [row], {"queries": [output]})[0]
        self.assertEqual(score["predicted_action_id"], "read")

    def test_abstention_is_strictly_greater_than_threshold(self):
        admission = fixture()
        head, row = admission["candidate"], admission["evaluation_rows"][0]
        head["bias_q24"][-1] = head["abstain_threshold_q24"]
        head["head_digest"] = native.head_digest(head)
        self.assertFalse(native.replay_query(head, row)["abstain"])
        head["bias_q24"][-1] += 1
        head["head_digest"] = native.head_digest(head)
        output = native.replay_query(head, row)
        self.assertTrue(output["abstain"])
        self.assertIsNone(native.score_rows(head, [row], {"queries": [output]})[0]["predicted_action_id"])

    def test_zero_or_nonconsecutive_generation_and_changed_coefficients_refuse(self):
        for mutation in ("zero", "repeat", "jump", "coefficient", "action_order"):
            admission = fixture()
            head = admission["candidate"]
            if mutation in ("zero", "repeat", "jump"):
                head["generation"] = {"zero": 0, "repeat": 1, "jump": 3}[mutation]
                head["head_digest"] = native.head_digest(head)
            elif mutation == "coefficient":
                head["weights_q24"][0] += 1
            else:
                head["action_ids"].reverse()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                native.validate_admission(admission)

    def test_task_cluster_and_original_event_overlap_refuse_before_execution(self):
        for split in ("training_rows", "evaluation_rows"):
            for key in ("task_id", "cluster_id", "source_event_sha256", "outcome_receipt_sha256"):
                admission = fixture()
                admission["next_use_rows"][0][key] = admission[split][0][key]
                with self.subTest(split=split, key=key), self.assertRaises(ValueError):
                    native.validate_admission(admission)
        admission = fixture()
        admission["evaluation_rows"][1]["cluster_id"] = admission["evaluation_rows"][0]["cluster_id"]
        with self.assertRaisesRegex(ValueError, "future/retention"):
            native.validate_admission(admission)

    def test_bool_unknown_fields_feature_mismatch_and_out_of_range_refuse(self):
        for mutation in ("bool", "extra", "feature", "range", "negative_uncertainty"):
            admission = fixture()
            if mutation == "bool":
                admission["candidate"]["generation"] = True
            elif mutation == "extra":
                admission["production_activation"] = True
            elif mutation == "feature":
                admission["evaluation_rows"][0]["features_q24"][0] += 1
            elif mutation == "range":
                admission["candidate"]["bias_q24"][0] = native.MAX_Q24 + 1
            else:
                admission["candidate"]["bias_q24"][-1] = -1
                admission["candidate"]["head_digest"] = native.head_digest(admission["candidate"])
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                native.validate_admission(admission)

    def test_output_mutations_refuse_even_with_self_consistent_json(self):
        admission = fixture()
        request, output = fixture_output(admission, "candidate")
        self.assertEqual(native.verify_native(native.canonical(output), request), output)
        for mutation in ("score", "value", "uncertainty", "abstain", "action_digest", "input_digest",
                         "counter", "order", "task", "generation", "request", "extra"):
            changed = deepcopy(output)
            if mutation == "score":
                changed["queries"][0]["action_logits_q24"][0] += 1
            elif mutation in ("value", "uncertainty"):
                changed["queries"][0][mutation + "_q24"] += 1
            elif mutation == "abstain":
                changed["queries"][0]["abstain"] = 0
            elif mutation in ("action_digest", "input_digest"):
                changed["queries"][0][mutation] = "1" * 64
            elif mutation == "counter":
                changed["head_evaluations"] += 1
            elif mutation == "order":
                changed["queries"].reverse()
            elif mutation == "task":
                changed["queries"][0]["task_id"] = "task:other"
            elif mutation == "generation":
                changed["generation"] = True
            elif mutation == "request":
                changed["request_digest"] = "1" * 64
            else:
                changed["queries"][0]["production_activation"] = True
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                native.verify_native(native.canonical(changed), request)

    def test_duplicate_json_keys_and_nonfinite_numbers_refuse(self):
        for raw in (b'{"schema":1,"schema":2}', b'{"score":NaN}', b'{"score":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                owned.decode(raw)

    def test_standalone_request_reader_refuses_labels_and_rebound_feature_content(self):
        raw, output = fixture_output(fixture(), "candidate")
        for mutation in ("label", "feature", "head", "duplicate", "empty"):
            request = owned.decode(raw)
            if mutation == "label":
                request["queries"][0]["expected_action_id"] = "search"
            elif mutation == "feature":
                request["queries"][0]["features_q24"][0] += 1
            elif mutation == "head":
                request["head"]["bias_q24"][0] += 1
            elif mutation == "duplicate":
                request["queries"][1]["task_id"] = request["queries"][0]["task_id"]
            else:
                request["queries"] = []
            changed = native.canonical(request)
            output["request_digest"] = native.sha(changed)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                native.verify_native(native.canonical(output), changed)

    def test_selection_requires_quality_retention_and_cost_gates(self):
        admission = fixture()
        _, parent = fixture_output(admission, "parent")
        _, candidate = fixture_output(admission, "candidate")
        cost = dict(cpu_ns=100, wall_ns=100)
        selected = native.select(admission, parent, candidate, cost, cost)
        self.assertEqual(selected["decision"], "Selection")
        for key in native.FALSE_FLAGS:
            self.assertIs(selected[key], False)
        for mutation in ("gain", "retention", "cpu", "wall"):
            changed = deepcopy(admission)
            candidate_cost = dict(cost)
            if mutation == "gain":
                changed["selection_rule"]["minimum_future_correct_gain"] = 2
            elif mutation == "retention":
                changed["candidate"]["bias_q24"][1] = 2 * native.Q24
                changed["candidate"]["head_digest"] = native.head_digest(changed["candidate"])
            elif mutation == "cpu":
                candidate_cost["cpu_ns"] += changed["selection_rule"]["candidate_max_cpu_over_parent_ns"] + 1
            else:
                candidate_cost["wall_ns"] += changed["selection_rule"]["candidate_max_wall_over_parent_ns"] + 1
            _, candidate = fixture_output(changed, "candidate")
            with self.subTest(mutation=mutation):
                result = native.select(changed, parent, candidate, cost, candidate_cost)
                self.assertEqual(result["decision"], "NoUpdate")
                self.assertEqual(result["selected_head_digest"], changed["parent"]["head_digest"])

    def test_build_manifest_is_strict_declaration_not_authentication(self):
        admission = fixture()
        build = protocol_build(admission)
        raw = native.canonical(build) + b"\n"
        admission["native_build_manifest_sha256"] = native.sha(raw)
        self.assertEqual(native.validate_build(raw, admission), build)
        for mutation in ("source", "elf", "extra", "path"):
            changed = deepcopy(build)
            if mutation == "source":
                changed["source_files"].pop(next(iter(changed["source_files"])))
            elif mutation == "elf":
                changed["executable_sha256"] = "f" * 64
            elif mutation == "extra":
                changed["source_build_authenticated"] = True
            else:
                changed["source_files"]["../outside"] = "1" * 64
            raw = native.canonical(changed)
            admission["native_build_manifest_sha256"] = native.sha(raw)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                native.validate_build(raw, admission)


class NativeHeadExecutionTests(unittest.TestCase):
    def setUp(self):
        kept = os.environ.get("TRNM_NATIVE_HEAD_TEST_ARTIFACTS")
        if kept:
            self.root = Path(kept) / self._testMethodName
            self.root.mkdir(parents=True, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory()
            self.addCleanup(temporary.cleanup)
            self.root = Path(temporary.name)

    def real_admission(self):
        executable = os.environ.get("TRNM_NATIVE_HEAD_EVAL")
        manifest = os.environ.get("TRNM_NATIVE_HEAD_BUILD_MANIFEST")
        if not executable or not manifest:
            self.skipTest("actual native ELF and original build manifest are required")
        admission = fixture()
        raw = owned.read_bytes(manifest)
        build = owned.decode(raw)
        admission["source_pair"]["hepta"] = build["git_anchor"]
        admission["native_executable"] = str(Path(executable).resolve())
        admission["native_executable_sha256"] = native.sha(owned.read_bytes(executable, 512 * 1024 * 1024))
        admission["native_build_manifest_sha256"] = native.sha(raw)
        native.validate_build(raw, admission)
        return admission, raw

    def execute(self, admission, build_raw):
        raw = native.canonical(admission) + b"\n"
        native.write_raw_new(self.root / "admission.json", raw)
        native.write_raw_new(self.root / "build.json", build_raw)
        result = native.execute(self.root / "admission.json", self.root / "build.json",
                                self.root / "run", native.sha(raw))
        self.assertEqual(native.review(self.root / "run", native.sha(raw)), result)
        return result, native.sha(raw)

    def test_actual_native_selection_and_disjoint_cold_next_use(self):
        admission, raw = self.real_admission()
        result, _ = self.execute(admission, raw)
        self.assertEqual(result["selection"]["decision"], "Selection")
        self.assertEqual(result["next_use"]["head_digest"], admission["candidate"]["head_digest"])
        self.assertEqual(result["next_use"]["correct"], 1)
        self.assertGreater(result["total_owned_cpu_ns"], 0)
        for flag in native.FALSE_FLAGS:
            self.assertIs(result[flag], False)
        for arm in native.ARMS:
            profile = owned.read_json(self.root / "run/profiles" / (arm + ".json"))
            archived = owned.verify_owned_readback(self.root / "run/measurements" / arm, owned.digest(profile))
            self.assertFalse(archived["command_success"])

    def test_actual_native_noupdate_evaluates_original_parent_in_next_process(self):
        admission, raw = self.real_admission()
        admission["candidate"]["weights_q24"] = list(admission["parent"]["weights_q24"])
        admission["candidate"]["head_digest"] = native.head_digest(admission["candidate"])
        result, _ = self.execute(admission, raw)
        self.assertEqual(result["selection"]["decision"], "NoUpdate")
        self.assertEqual(result["next_use"]["head_digest"], admission["parent"]["head_digest"])
        self.assertEqual(result["next_use"]["correct"], 0)

    def test_actual_native_fractional_q24_replay_uses_signed_truncation(self):
        admission, raw = self.real_admission()
        head = admission["candidate"]
        head["weights_q24"] = [-1, 0, 1, 0, -1, 0, 1, 0]
        head["bias_q24"][-1] = native.Q24
        head["head_digest"] = native.head_digest(head)
        for row, value in zip(admission["evaluation_rows"], (1, -1), strict=True):
            row["features_q24"] = [value, 0]
            row["feature_digest"] = native.feature_digest(row["features_q24"])
        result, _ = self.execute(admission, raw)
        self.assertEqual(result["selection"]["decision"], "NoUpdate")
        output = owned.read_json(self.root / "run/measurements/candidate/collector/stdout.log")
        self.assertEqual([row["action_logits_q24"] for row in output["queries"]], [[0, 0], [0, 0]])
        self.assertEqual([row["uncertainty_q24"] for row in output["queries"]], [native.Q24, native.Q24 - 1])
        self.assertFalse(any(row["abstain"] for row in output["queries"]))

    def test_failed_real_elf_never_becomes_noupdate_or_redispatch(self):
        # This actual /usr/bin/false process is a failure-control ELF, explicitly
        # not a native head evaluator or an authenticated build declaration.
        admission = fixture()
        admission["native_executable"] = str(Path(shutil.which("false")).resolve())
        admission["native_executable_sha256"] = native.sha(owned.read_bytes(admission["native_executable"]))
        raw = native.canonical(protocol_build(admission)) + b"\n"
        admission["native_build_manifest_sha256"] = native.sha(raw)
        with self.assertRaisesRegex(ValueError, "native child failed"):
            self.execute(admission, raw)
        root = self.root / "run"
        self.assertTrue((root / "EXECUTION_FAILURE.json").is_file())
        self.assertFalse((root / "SELECTION.json").exists())
        self.assertFalse((root / "COMPLETION.json").exists())
        measured = owned.read_json(root / "measurements/parent/MEASUREMENT_RESULT.json")
        self.assertEqual(measured["status"], "FAILED")
        self.assertEqual(measured["collector_returncode"], 1)
        with self.assertRaises(FileExistsError):
            native.execute(self.root / "admission.json", self.root / "build.json", root,
                           native.sha(owned.read_bytes(self.root / "admission.json")))

    def test_actual_archive_mutations_do_not_gain_selection_or_authority(self):
        admission, raw = self.real_admission()
        result, pin = self.execute(admission, raw)
        root = self.root / "run"
        for relative, mutate in (
            ("SELECTION.json", lambda x: x.update(candidate_future_correct=1000)),
            ("NEXT_USE.json", lambda x: x.update(head_digest=admission["parent"]["head_digest"])),
            ("attempts/candidate.json", lambda x: x["cost"].update(cpu_ns=0)),
            ("attempts/next_use.json", lambda x: x.update(candidate_adoption_authorized=True)),
            ("requests/next_use.json", lambda x: x.update(head=admission["parent"])),
        ):
            path = root / relative
            original = path.read_bytes()
            changed = owned.decode(original)
            mutate(changed)
            path.write_bytes(native.canonical(changed) + b"\n")
            # Rehashing the outer archive cannot bless a wrong internal claim.
            completion = deepcopy(result)
            completion["artifacts"] = native.inventory(root)
            (root / "COMPLETION.json").write_bytes(native.canonical(completion) + b"\n")
            with self.subTest(relative=relative), self.assertRaises(ValueError):
                native.review(root, pin)
            path.write_bytes(original)
            (root / "COMPLETION.json").write_bytes(native.canonical(result) + b"\n")
        self.assertEqual(native.review(root, pin), result)

    def test_successful_real_control_elf_over_cpu_acceptance_cap_is_not_noupdate(self):
        # No native prediction is claimed for this explicit actual /usr/bin/true
        # control. The process succeeds but its measured CPU exceeds one ns.
        admission = fixture()
        admission["native_executable"] = str(Path(shutil.which("true")).resolve())
        admission["native_executable_sha256"] = native.sha(owned.read_bytes(admission["native_executable"]))
        admission["execution_limits"]["cpu_limit_ns"] = 1
        admission["selection_rule"]["candidate_max_cpu_over_parent_ns"] = 0
        raw = native.canonical(protocol_build(admission)) + b"\n"
        admission["native_build_manifest_sha256"] = native.sha(raw)
        with self.assertRaisesRegex(ValueError, "CPU acceptance cap exceeded"):
            self.execute(admission, raw)
        root = self.root / "run"
        measured = owned.read_json(root / "measurements/parent/MEASUREMENT_RESULT.json")
        self.assertEqual(measured["status"], "COMPLETED")
        self.assertGreater(measured["cpu_ns"], 1)
        self.assertFalse((root / "SELECTION.json").exists())
        self.assertFalse((root / "COMPLETION.json").exists())
        self.assertIn("CPU acceptance cap exceeded", owned.read_json(root / "EXECUTION_FAILURE.json")["error_message"])


if __name__ == "__main__":
    unittest.main()
