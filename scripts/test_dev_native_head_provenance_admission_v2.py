"""V2 input controls and explicitly mocked runner-boundary controls.

No test in this file executes a native model, collector, trainer, or reward path.
Synthetic V1 outputs only exercise deterministic protocol helpers or the wrapper
archive boundary. They are not native execution or model-improvement evidence.
"""
from copy import deepcopy
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import dev_native_head_evaluation as native
import dev_native_head_provenance_admission_v2 as guard
from test_dev_native_head_evaluation import fixture, fixture_output, protocol_build


def encoded(value):
    return native.canonical(value) + b"\n"


def prepared(admission):
    raw = encoded(admission)
    return raw, guard.plan(raw, native.sha(raw))


def new_row(original, suffix):
    row = deepcopy(original)
    row.update(task_id="v2:task:" + suffix, cluster_id="v2:cluster:" + suffix,
               source_event_sha256=native.sha(("v2:event:" + suffix).encode()),
               outcome_receipt_sha256=native.sha(("v2:outcome:" + suffix).encode()))
    return row


class ProvenanceInputTests(unittest.TestCase):
    def test_valid_profile_is_explicit_v2_and_all_authority_flags_stay_false(self):
        admission = fixture()
        raw, profile = prepared(admission)
        self.assertEqual(profile["schema"], guard.PROFILE)
        self.assertEqual(profile["inner_admission_schema"], native.ADMISSION)
        self.assertEqual(profile["inner_admission_sha256"], native.sha(raw))
        self.assertEqual(len(profile["component_plan"]["components"]),
                         len(admission["evaluation_rows"]) + len(admission["next_use_rows"]))
        for key in guard.FALSE_FLAGS:
            self.assertIs(profile[key], False)
        self.assertEqual(native.validate_admission(admission)["schema"], native.ADMISSION)

    def test_old_31_alias_selection_counterexample_is_rejected_without_changing_v1(self):
        admission = fixture()
        losing = new_row(admission["evaluation_rows"][0], "losing")
        losing["expected_action_id"] = "read"
        admission["evaluation_rows"].append(losing)
        cost = dict(cpu_ns=100, wall_ns=100)

        def old_decision():
            _, parent = fixture_output(admission, "parent")
            _, candidate = fixture_output(admission, "candidate")
            return native.select(admission, parent, candidate, cost, cost)["decision"]

        self.assertEqual(old_decision(), "NoUpdate")
        prepared(admission)
        for index in range(31):
            alias = deepcopy(admission["evaluation_rows"][0])
            alias.update(task_id=f"alias:task:{index}", cluster_id=f"alias:cluster:{index}")
            admission["evaluation_rows"].append(alias)
        native.validate_admission(admission)
        self.assertEqual(old_decision(), "Selection")
        with self.assertRaisesRegex(ValueError, "one row per declared provenance component"):
            prepared(admission)

    def test_each_shared_provenance_identity_refuses_in_both_evaluated_splits(self):
        for split in ("evaluation", "next_use"):
            for identity in guard.IDENTITIES:
                with self.subTest(split=split, identity=identity):
                    admission = fixture()
                    first = admission[split + "_rows"][0]
                    alias = new_row(first, "shared")
                    alias[identity] = first[identity]
                    admission[split + "_rows"].append(alias)
                    native.validate_admission(admission)
                    with self.assertRaisesRegex(ValueError, "one row per declared provenance component"):
                        prepared(admission)

    def test_transitive_event_then_outcome_connections_refuse(self):
        admission = fixture()
        first = admission["evaluation_rows"][0]
        middle, last = new_row(first, "middle"), new_row(first, "last")
        middle["source_event_sha256"] = first["source_event_sha256"]
        last["outcome_receipt_sha256"] = middle["outcome_receipt_sha256"]
        admission["evaluation_rows"].extend((middle, last))
        with self.assertRaisesRegex(ValueError, "one row per declared provenance component"):
            prepared(admission)

    def test_shared_event_or_outcome_cannot_cross_future_retention(self):
        for identity in ("source_event_sha256", "outcome_receipt_sha256"):
            with self.subTest(identity=identity):
                admission = fixture()
                future = next(row for row in admission["evaluation_rows"] if row["partition"] == "future")
                retention = next(row for row in admission["evaluation_rows"] if row["partition"] == "retention")
                retention[identity] = future[identity]
                native.validate_admission(admission)
                with self.assertRaisesRegex(ValueError, "crosses evaluation partitions"):
                    prepared(admission)

    def test_existing_training_and_next_use_split_rejections_are_preserved(self):
        for split in ("training", "next_use"):
            admission = fixture()
            admission[split + "_rows"][0]["source_event_sha256"] = admission["evaluation_rows"][0]["source_event_sha256"]
            with self.subTest(split=split), self.assertRaisesRegex(ValueError, "overlaps across splits"):
                prepared(admission)

    def test_training_rows_can_retain_one_teacher_event_without_fabricating_sources(self):
        admission = fixture()
        teacher = deepcopy(admission["training_rows"][0])
        teacher["task_id"] = "teacher:second-task"
        admission["training_rows"].append(teacher)
        _, profile = prepared(admission)
        self.assertEqual(profile["component_plan"]["protected_splits"], ["evaluation", "next_use"])

    def test_identical_features_with_distinct_declared_provenance_are_not_called_independent(self):
        admission = fixture()
        admission["evaluation_rows"].append(new_row(admission["evaluation_rows"][0], "distinct"))
        _, profile = prepared(admission)
        self.assertIs(profile["component_independence_established"], False)
        self.assertIs(profile["provenance_authenticated"], False)

    def test_component_topology_is_input_only_and_order_invariant(self):
        admission = fixture()
        _, original = prepared(admission)
        changed = deepcopy(admission)
        changed["evaluation_rows"].reverse()
        changed["evaluation_rows"][0]["expected_action_id"] = "search"
        changed["selection_rule"]["minimum_future_correct_gain"] += 1
        _, other = prepared(changed)
        self.assertEqual(other["component_plan"], original["component_plan"])
        self.assertNotEqual(other["inner_admission_sha256"], original["inner_admission_sha256"])
        for row in other["component_plan"]["components"]:
            self.assertNotIn("expected_action_id", row)
            self.assertNotIn("features_q24", row)

    def test_conflicting_label_on_an_alias_is_refusal_not_a_negative_score(self):
        admission = fixture()
        alias = deepcopy(admission["evaluation_rows"][0])
        alias.update(task_id="conflict:task", cluster_id="conflict:cluster", expected_action_id="read")
        admission["evaluation_rows"].append(alias)
        with self.assertRaisesRegex(ValueError, "one row per declared provenance component"):
            prepared(admission)

    def test_rehashed_profile_cannot_change_rule_members_namespace_or_authority(self):
        raw, profile = prepared(fixture())
        for mutation in ("rule", "members", "schema", "authority", "extra"):
            changed = deepcopy(profile)
            if mutation == "rule":
                changed["component_plan"]["grouping_rule"] = "allow-aliases"
            elif mutation == "members":
                changed["component_plan"]["components"].pop()
            elif mutation == "schema":
                changed["schema"] = native.ADMISSION
            elif mutation == "authority":
                changed["candidate_adoption_authorized"] = True
            else:
                changed["dispatch_authorized"] = True
            altered = encoded(changed)
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, "frozen input-only profile differs"):
                guard.validate_profile(raw, native.sha(raw), altered, native.sha(altered))

    def test_independent_profile_and_admission_pins_are_required(self):
        raw, profile = prepared(fixture())
        profile_raw = encoded(profile)
        with self.assertRaisesRegex(ValueError, "profile bytes differ"):
            guard.validate_profile(raw, native.sha(raw), profile_raw, "f" * 64)
        with self.assertRaisesRegex(ValueError, "admission bytes differ"):
            guard.validate_profile(raw, "f" * 64, profile_raw, native.sha(profile_raw))

    def test_original_v1_still_refuses_the_wrapper_profile(self):
        _, profile = prepared(fixture())
        with self.assertRaisesRegex(ValueError, "admission fields differ"):
            native.validate_admission(profile)


class MockedRunnerBoundaryTests(unittest.TestCase):
    """These are wrapper filesystem/dispatch controls, never actual ELF results."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-provenance-v2-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def inputs(self, admission=None):
        admission = deepcopy(fixture() if admission is None else admission)
        build_raw = encoded(protocol_build(admission))
        admission["native_build_manifest_sha256"] = native.sha(build_raw)
        raw, profile = prepared(admission)
        profile_raw = encoded(profile)
        paths = dict(admission_path=self.root / "caller-admission.json",
                     build_manifest_path=self.root / "caller-build.json",
                     profile_path=self.root / "caller-profile.json", output=self.root / "job",
                     expected_admission_sha256=native.sha(raw), expected_profile_sha256=native.sha(profile_raw))
        for key, data in (("admission_path", raw), ("build_manifest_path", build_raw), ("profile_path", profile_raw)):
            paths[key].write_bytes(data)
        return paths

    def fixture_execution(self, admission_path, build_path, output, expected):
        raw = native.owned.read_bytes(admission_path)
        self.assertEqual(native.sha(raw), expected)
        admission = native.validate_admission(native.owned.decode(raw))
        build_raw = native.owned.read_bytes(build_path)
        native.validate_build(build_raw, admission)
        output.mkdir()
        native.write_raw_new(output / "ADMISSION.json", raw)
        native.write_raw_new(output / "BUILD_MANIFEST.json", build_raw)
        _, parent = fixture_output(admission, "parent")
        _, candidate = fixture_output(admission, "candidate")
        parent_cost, candidate_cost = dict(cpu_ns=10, wall_ns=10), dict(cpu_ns=11, wall_ns=11)
        selection = native.select(admission, parent, candidate, parent_cost, candidate_cost)
        _, later = fixture_output(admission, selection["selected_arm"], admission["next_use_rows"])
        next_use = native.next_use_result(admission, selection, later, dict(cpu_ns=12, wall_ns=12))
        result = dict(schema=native.COMPLETION, scope=native.SCOPE,
                      status="COMPLETED_LOCAL_RESEARCH_READBACK", selection=selection, next_use=next_use,
                      cost_scope="SYNTHETIC_PROTOCOL_FIXTURE_ONLY", total_owned_cpu_ns=33,
                      total_owned_wall_ns=33, **native.FALSE_FLAGS)
        native.write_new(output / "COMPLETION.json", result)
        return result

    def fixture_review(self, output, expected):
        self.assertEqual(native.sha(native.owned.read_bytes(output / "ADMISSION.json")), expected)
        return native.owned.read_json(output / "COMPLETION.json")

    def test_invalid_alias_refuses_before_build_read_directory_creation_or_dispatch(self):
        args = self.inputs()
        admission = native.owned.read_json(args["admission_path"])
        alias = deepcopy(admission["evaluation_rows"][0])
        alias.update(task_id="late:alias", cluster_id="late:cluster")
        admission["evaluation_rows"].append(alias)
        raw = encoded(admission)
        args["admission_path"].write_bytes(raw)
        args["expected_admission_sha256"] = native.sha(raw)
        args["build_manifest_path"].unlink()
        with patch.object(native, "execute") as dispatch:
            with self.assertRaisesRegex(ValueError, "one row per declared provenance component"):
                guard.execute(**args)
            dispatch.assert_not_called()
        self.assertFalse(args["output"].exists())

    def test_changed_admission_after_plan_refuses_before_dispatch(self):
        args = self.inputs()
        args["admission_path"].write_bytes(args["admission_path"].read_bytes() + b" ")
        with patch.object(native, "execute") as dispatch:
            with self.assertRaisesRegex(ValueError, "admission bytes differ"):
                guard.execute(**args)
            dispatch.assert_not_called()
        self.assertFalse(args["output"].exists())

    def test_changed_build_manifest_refuses_before_dispatch(self):
        args = self.inputs()
        args["build_manifest_path"].write_bytes(b"{}\n")
        with patch.object(native, "execute") as dispatch:
            with self.assertRaisesRegex(ValueError, "build manifest bytes differ"):
                guard.execute(**args)
            dispatch.assert_not_called()
        self.assertFalse(args["output"].exists())

    def test_source_change_between_profile_check_and_freeze_refuses_before_dispatch(self):
        args = self.inputs()
        first = guard._source_bytes()
        changed = dict(first)
        changed[guard.ENTRYPOINT] += b"\n# concurrent local source change\n"
        with patch.object(guard, "_source_bytes", side_effect=(first, changed)), \
                patch.object(native, "execute") as dispatch:
            with self.assertRaisesRegex(ValueError, "source changed before freezing"):
                guard.execute(**args)
            dispatch.assert_not_called()
        self.assertFalse(args["output"].exists())

    def test_replacement_of_captured_input_is_rejected_by_the_actual_v1_pin_check(self):
        args = self.inputs()
        original_execute = native.execute

        def replace_before_original_entry(admission_path, build_path, output, expected):
            admission_path.write_bytes(admission_path.read_bytes() + b" ")
            # Actual V1 code rejects at its initial digest check, before ELF or collector access.
            return original_execute(admission_path, build_path, output, expected)

        with patch.object(native, "execute", side_effect=replace_before_original_entry):
            with self.assertRaisesRegex(ValueError, "independent admission pin differs"):
                guard.execute(**args)
        self.assertFalse((args["output"] / "native-v1").exists())
        self.assertFalse((args["output"] / guard.FINISH).exists())
        self.assertEqual(native.owned.read_json(args["output"] / guard.FAILURE)["status"],
                         "FAILED_OR_UNKNOWN_NOT_NOUPDATE")

    def test_exact_captured_bytes_and_guard_exist_before_runner_entry(self):
        args = self.inputs()
        admission_raw, build_raw = args["admission_path"].read_bytes(), args["build_manifest_path"].read_bytes()

        def stop_after_inspection(admission_path, build_path, output, expected):
            self.assertNotEqual(admission_path, args["admission_path"])
            self.assertNotEqual(build_path, args["build_manifest_path"])
            args["admission_path"].write_bytes(b"replaced caller input")
            args["build_manifest_path"].write_bytes(b"replaced caller build")
            self.assertEqual(admission_path.read_bytes(), admission_raw)
            self.assertEqual(build_path.read_bytes(), build_raw)
            self.assertEqual(native.sha(admission_raw), expected)
            self.assertEqual(native.owned.read_json(args["output"] / "DISPATCH_GUARD.json")["status"],
                             "FROZEN_BEFORE_LOCAL_DISPATCH")
            self.assertEqual(stat.S_IMODE(args["output"].stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(admission_path.stat().st_mode), 0o600)
            for name in (guard.ENTRYPOINT, *guard.BASELINE_SOURCES):
                self.assertTrue((args["output"] / "guard-sources" / name).is_file())
            raise RuntimeError("test boundary stops before any native execution")

        with patch.object(native, "execute", side_effect=stop_after_inspection) as dispatch:
            with self.assertRaisesRegex(RuntimeError, "test boundary stops"):
                guard.execute(**args)
            dispatch.assert_called_once()
        self.assertFalse((args["output"] / guard.FINISH).exists())
        failure = native.owned.read_json(args["output"] / guard.FAILURE)
        self.assertEqual(failure["status"], "FAILED_OR_UNKNOWN_NOT_NOUPDATE")
        for key in guard.FALSE_FLAGS:
            self.assertIs(failure[key], False)
        with self.assertRaisesRegex(ValueError, "failed V2 execution"):
            guard.review(args["output"], args["expected_admission_sha256"], args["expected_profile_sha256"])

    def test_existing_output_is_not_reused_or_marked_as_new_failure(self):
        args = self.inputs()
        args["output"].mkdir()
        sentinel = args["output"] / "sentinel"
        sentinel.write_text("previous state")
        with patch.object(native, "execute") as dispatch:
            with self.assertRaises(FileExistsError):
                guard.execute(**args)
            dispatch.assert_not_called()
        self.assertEqual(sentinel.read_text(), "previous state")
        self.assertFalse((args["output"] / guard.FAILURE).exists())

    def test_synthetic_boundary_preserves_original_selection_costs_and_false_flags(self):
        args = self.inputs()
        with patch.object(native, "execute", side_effect=self.fixture_execution), \
                patch.object(native, "review", side_effect=self.fixture_review):
            result = guard.execute(**args)
            self.assertEqual(result["local_decision"], "Selection")
            self.assertEqual(result["selection"]["schema"], native.SELECTION)
            self.assertEqual(result["cost_scope"], "SYNTHETIC_PROTOCOL_FIXTURE_ONLY")
            self.assertEqual(result["total_owned_cpu_ns"], 33)
            for key in guard.FALSE_FLAGS:
                self.assertIs(result[key], False)
            self.assertEqual(guard.review(args["output"], args["expected_admission_sha256"],
                                         args["expected_profile_sha256"]), result)

    def test_synthetic_boundary_preserves_cost_failure_as_valid_noupdate(self):
        admission = fixture()
        admission["selection_rule"]["candidate_max_cpu_over_parent_ns"] = 0
        args = self.inputs(admission)
        with patch.object(native, "execute", side_effect=self.fixture_execution), \
                patch.object(native, "review", side_effect=self.fixture_review):
            result = guard.execute(**args)
        self.assertEqual(result["local_decision"], "NoUpdate")
        self.assertIs(result["selection"]["gates"]["cpu_excess"], False)
        self.assertEqual(result["selection"]["selected_arm"], "parent")

    def test_inner_authority_promotion_cannot_be_laundered_by_the_wrapper(self):
        args = self.inputs()

        def promoted_review(output, expected):
            result = self.fixture_review(output, expected)
            result["candidate_adoption_authorized"] = True
            return result

        with patch.object(native, "execute", side_effect=self.fixture_execution), \
                patch.object(native, "review", side_effect=promoted_review):
            with self.assertRaisesRegex(ValueError, "inner authority promotion"):
                guard.execute(**args)
        self.assertFalse((args["output"] / guard.FINISH).exists())

    def test_outer_completion_or_frozen_inner_input_tampering_refuses(self):
        for mutation in ("completion", "inner-admission", "profile", "guard", "source"):
            with self.subTest(mutation=mutation):
                args = self.inputs()
                args["output"] = self.root / ("job-" + mutation)
                with patch.object(native, "execute", side_effect=self.fixture_execution), \
                        patch.object(native, "review", side_effect=self.fixture_review):
                    guard.execute(**args)
                    if mutation == "completion":
                        path = args["output"] / guard.FINISH
                        value = native.owned.read_json(path)
                        value["candidate_adoption_authorized"] = True
                        path.write_bytes(encoded(value))
                    elif mutation == "inner-admission":
                        path = args["output"] / "native-v1/ADMISSION.json"
                        path.write_bytes(path.read_bytes() + b" ")
                    elif mutation == "profile":
                        path = args["output"] / "V2_PROFILE.json"
                        path.write_bytes(path.read_bytes() + b" ")
                    elif mutation == "guard":
                        path = args["output"] / "DISPATCH_GUARD.json"
                        value = native.owned.read_json(path)
                        value["consensus_credit_authorized"] = True
                        path.write_bytes(encoded(value))
                    else:
                        path = args["output"] / "guard-sources" / guard.ENTRYPOINT
                        path.write_bytes(path.read_bytes() + b"# changed\n")
                    with self.assertRaises(ValueError):
                        guard.review(args["output"], args["expected_admission_sha256"],
                                     args["expected_profile_sha256"])

    def test_plan_cli_is_create_only_private_and_does_not_dispatch(self):
        args = self.inputs()
        output = self.root / "fresh-profile.json"
        command = [sys.executable, "-B", str(Path(guard.__file__).resolve()), "plan",
                   "--admission", str(args["admission_path"]),
                   "--admission-sha256", args["expected_admission_sha256"],
                   "--private-output", str(output)]
        first = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(first.returncode, 0, first.stderr)
        published = json.loads(first.stdout)
        self.assertEqual(published["profile_sha256"], native.sha(output.read_bytes()))
        self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
        self.assertFalse(args["output"].exists())
        second = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(second.returncode, 0)
        self.assertEqual(json.loads(second.stderr)["status"], "REFUSED_OR_FAILED_NOT_NOUPDATE")


if __name__ == "__main__":
    unittest.main()
