"""Paired later-use controls; actual native integration is explicitly opt-in."""
from copy import deepcopy
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unittest

import dev_native_head_evaluation as native
import dev_native_head_next_use_pair as pair
from test_dev_native_head_evaluation import fixture, fixture_output, protocol_build


def frozen(admission):
    raw = native.canonical(admission) + b"\n"
    planned = pair.plan(raw, native.sha(raw))
    return raw, planned


def summary(admission, selected="candidate"):
    _, planned = frozen(admission)
    rows = admission["next_use_rows"]
    _, parent = fixture_output(admission, "parent", rows)
    _, candidate = fixture_output(admission, selected, rows)
    return pair._summarize(planned, native.score_rows(admission["parent"], rows, parent),
                           native.score_rows(admission[selected], rows, candidate))


def later_row(index, *, target="search", cluster=None, event=None, outcome=None):
    row = deepcopy(fixture()["next_use_rows"][0])
    row.update(task_id=f"later:task:{index}", cluster_id=f"later:cluster:{index if cluster is None else cluster}",
               source_event_sha256=native.sha(f"later:event:{index if event is None else event}".encode()),
               outcome_receipt_sha256=native.sha(f"later:outcome:{index if outcome is None else outcome}".encode()),
               expected_action_id=target)
    return row


class NextUsePairProtocolTests(unittest.TestCase):
    def test_parent_counterfactual_observes_paired_later_gain_and_raw_outcomes(self):
        result = summary(fixture())
        self.assertEqual(result["equal_component_correct_gain"], dict(numerator=1, denominator=1))
        unit = result["components"][0]["units"][0]
        self.assertIs(unit["parent_correct"], False)
        self.assertIs(unit["selected_correct"], True)
        self.assertEqual(len(unit["original_scores"]), 1)

    def test_noupdate_compares_identical_parent_and_never_invents_gain(self):
        result = summary(fixture(), selected="parent")
        self.assertEqual(result["equal_component_correct_gain"], dict(numerator=0, denominator=1))
        self.assertEqual(result["equal_component_parent_correct_rate"],
                         result["equal_component_selected_correct_rate"])

    def test_selection_on_earlier_rows_can_regress_on_later_rows(self):
        admission = fixture()
        admission["next_use_rows"][0]["expected_action_id"] = "read"
        _, parent = fixture_output(admission, "parent")
        _, candidate = fixture_output(admission, "candidate")
        cost = dict(cpu_ns=100, wall_ns=100)
        selected = native.select(admission, parent, candidate, cost, cost)
        self.assertEqual(selected["decision"], "Selection")
        self.assertEqual(summary(admission)["equal_component_correct_gain"],
                         dict(numerator=-1, denominator=1))

    def test_thirty_one_aliases_add_no_gain_mass(self):
        admission = fixture()
        admission["next_use_rows"].append(later_row(1, target="read"))
        before = summary(admission)
        for index in range(31):
            alias = deepcopy(admission["next_use_rows"][0])
            alias.update(task_id=f"later:alias:{index}", cluster_id=f"later:alias-cluster:{index}")
            admission["next_use_rows"].append(alias)
        after = summary(admission)
        self.assertEqual(before["equal_component_correct_gain"], dict(numerator=0, denominator=1))
        self.assertEqual(before["equal_component_correct_gain"], after["equal_component_correct_gain"])
        self.assertEqual(after["component_count"], 2)
        self.assertEqual(after["unique_observations"], 2)
        self.assertEqual(after["duplicate_rows"], 31)

    def test_transitive_event_and_outcome_links_form_one_component(self):
        admission = fixture()
        admission["next_use_rows"] = [
            later_row(1, event=10, outcome=20), later_row(2, event=10, outcome=21),
            later_row(3, event=11, outcome=21, target="read")]
        result = summary(admission)
        self.assertEqual(result["component_count"], 1)
        self.assertEqual(result["unique_observations"], 3)
        self.assertEqual(result["equal_component_correct_gain"], dict(numerator=1, denominator=3))

    def test_same_features_with_distinct_provenance_stay_distinct(self):
        admission = fixture()
        admission["next_use_rows"] += [later_row(1), later_row(2)]
        self.assertEqual(summary(admission)["component_count"], 3)

    def test_conflicting_target_for_same_observation_is_refused(self):
        admission = fixture()
        alias = deepcopy(admission["next_use_rows"][0])
        alias.update(task_id="later:conflict", expected_action_id="read")
        admission["next_use_rows"].append(alias)
        with self.assertRaisesRegex(ValueError, "conflicting targets"):
            frozen(admission)

    def test_original_train_and_evaluation_separation_cannot_be_weakened(self):
        for source in ("training_rows", "evaluation_rows"):
            admission = fixture()
            admission["next_use_rows"][0]["source_event_sha256"] = admission[source][0]["source_event_sha256"]
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "overlaps across splits"):
                frozen(admission)

    def test_plan_grouping_is_score_blind_and_order_invariant(self):
        admission = fixture()
        admission["next_use_rows"] += [later_row(1), later_row(2)]
        _, before = frozen(admission)
        admission["next_use_rows"].reverse()
        admission["candidate"]["weights_q24"] = list(admission["parent"]["weights_q24"])
        admission["candidate"]["head_digest"] = native.head_digest(admission["candidate"])
        _, after = frozen(admission)
        self.assertEqual(before["components"], after["components"])
        self.assertNotEqual(before["admission_sha256"], after["admission_sha256"])

    def test_rehashed_plan_cannot_change_frozen_members_or_promote_authority(self):
        raw, planned = frozen(fixture())
        for mutate in (
            lambda p: p["components"][0]["units"][0].update(task_ids=["invented:task"]),
            lambda p: p.update(net_usefulness_established=True),
            lambda p: p.update(counterfactual_head_digest="a" * 64),
        ):
            changed = deepcopy(planned)
            mutate(changed)
            plan_raw = native.canonical(changed)
            with self.assertRaisesRegex(ValueError, "input-only next-use pair plan differs"):
                pair._validate_plan(raw, native.sha(raw), plan_raw, native.sha(plan_raw))

    def test_missing_repeated_or_relabelled_scores_are_refused(self):
        admission = fixture()
        admission["next_use_rows"].append(later_row(1))
        _, planned = frozen(admission)
        rows = admission["next_use_rows"]
        _, parent = fixture_output(admission, "parent", rows)
        _, candidate = fixture_output(admission, "candidate", rows)
        left = native.score_rows(admission["parent"], rows, parent)
        right = native.score_rows(admission["candidate"], rows, candidate)
        for changed in (right[:-1], [right[0], right[0]], [dict(right[0], task_id="invented"), right[1]]):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                pair._summarize(planned, left, changed)

    def test_boolean_alias_cannot_be_relabelled_as_an_equal_integer(self):
        admission = fixture()
        alias = deepcopy(admission["next_use_rows"][0])
        alias["task_id"] = "later:integer-alias"
        admission["next_use_rows"].append(alias)
        _, planned = frozen(admission)
        rows = admission["next_use_rows"]
        _, left_output = fixture_output(admission, "parent", rows)
        _, right_output = fixture_output(admission, "candidate", rows)
        left = native.score_rows(admission["parent"], rows, left_output)
        right = native.score_rows(admission["candidate"], rows, right_output)
        right[1]["correct"] = 1
        with self.assertRaisesRegex(ValueError, "outcome type differs"):
            pair._summarize(planned, left, right)

    def test_plan_requires_independent_pin_and_writes_private_create_only_output(self):
        raw, planned = frozen(fixture())
        with self.assertRaisesRegex(ValueError, "admission pin differs"):
            pair.plan(raw, "a" * 64)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, output = root / "admission.json", root / "plan.json"
            source.write_bytes(raw)
            args = ["plan", "--admission", str(source), "--admission-sha256", native.sha(raw),
                    "--private-output", str(output)]
            pair.main(args)
            self.assertEqual(native.owned.read_json(output), native.owned.decode(native.canonical(planned)))
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                pair.main(args)
        for key in pair.FLAGS:
            self.assertIs(planned[key], False)


class ActualNativeNextUsePairTests(unittest.TestCase):
    def setUp(self):
        kept = os.environ.get("TRNM_NATIVE_PAIR_TEST_ARTIFACTS")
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
        build_raw = native.owned.read_bytes(manifest)
        build = native.owned.decode(build_raw)
        admission["source_pair"]["hepta"] = build["git_anchor"]
        admission["native_executable"] = str(Path(executable).resolve())
        admission["native_executable_sha256"] = native.sha(
            native.owned.read_bytes(executable, 512 * 1024 * 1024))
        admission["native_build_manifest_sha256"] = native.sha(build_raw)
        native.validate_build(build_raw, admission)
        return admission, build_raw

    def execute(self, admission, build_raw):
        raw, planned = frozen(admission)
        plan_raw = native.canonical(planned) + b"\n"
        native.write_raw_new(self.root / "admission.json", raw)
        native.write_raw_new(self.root / "build.json", build_raw)
        native.write_raw_new(self.root / "plan.json", plan_raw)
        pins = native.sha(raw), native.sha(plan_raw)
        result = pair.execute(self.root / "admission.json", self.root / "build.json",
                              self.root / "plan.json", self.root / "run", *pins)
        self.assertEqual(pair.review(self.root / "run", *pins), result)
        return result, pins

    def test_actual_four_cold_arms_bind_parent_later_baseline_and_all_batch_costs(self):
        admission, build = self.real_admission()
        result, _ = self.execute(admission, build)
        self.assertEqual(result["original_decision"], "Selection")
        self.assertEqual(result["selected_head_digest"], admission["candidate"]["head_digest"])
        self.assertEqual(result["summary"]["equal_component_correct_gain"], dict(numerator=1, denominator=1))
        self.assertEqual(len(result["collector_identities"]), 4)
        costs = result["batch_costs"]
        for kind in ("cpu_ns", "wall_ns"):
            self.assertGreater(costs["parent_next_use"][kind], 0)
            self.assertEqual(costs["four_arm_total"][kind],
                             costs["parent_next_use"][kind] + costs["original_three_arm_total"][kind])
        for key in pair.FLAGS:
            self.assertIs(result[key], False)

    def test_actual_noupdate_parent_pair_has_zero_gain(self):
        admission, build = self.real_admission()
        admission["candidate"]["weights_q24"] = list(admission["parent"]["weights_q24"])
        admission["candidate"]["head_digest"] = native.head_digest(admission["candidate"])
        result, _ = self.execute(admission, build)
        self.assertEqual(result["original_decision"], "NoUpdate")
        self.assertEqual(result["selected_head_digest"], result["parent_head_digest"])
        self.assertEqual(result["summary"]["equal_component_correct_gain"], dict(numerator=0, denominator=1))

    def test_actual_selected_candidate_can_lose_later_and_is_not_reselected(self):
        admission, build = self.real_admission()
        admission["next_use_rows"][0]["expected_action_id"] = "read"
        result, _ = self.execute(admission, build)
        self.assertEqual(result["original_decision"], "Selection")
        self.assertEqual(result["summary"]["equal_component_correct_gain"], dict(numerator=-1, denominator=1))
        self.assertIs(result["net_usefulness_established"], False)

    def test_actual_rehashed_parent_input_and_completion_tampering_refuse(self):
        admission, build = self.real_admission()
        result, pins = self.execute(admission, build)
        root = self.root / "run"
        for relative, mutate in (
            ("parent-next-use/requests/parent_next_use.json", lambda x: x.update(head=admission["candidate"])),
            ("parent-next-use/attempts/parent_next_use.json", lambda x: x["cost"].update(cpu_ns=0)),
            ("PAIR_PLAN.json", lambda x: x.update(net_usefulness_established=True)),
        ):
            path = root / relative
            old = path.read_bytes()
            changed = native.owned.decode(old)
            mutate(changed)
            path.write_bytes(native.canonical(changed) + b"\n")
            forged = deepcopy(result)
            forged["artifacts"] = native.inventory(root, excluded=(pair.FINISH,))
            (root / pair.FINISH).write_bytes(native.canonical(forged) + b"\n")
            with self.subTest(relative=relative), self.assertRaises(ValueError):
                pair.review(root, *pins)
            path.write_bytes(old)
            (root / pair.FINISH).write_bytes(native.canonical(result) + b"\n")
        self.assertEqual(pair.review(root, *pins), result)

    def test_actual_failed_control_process_retains_failure_and_refuses_replay(self):
        if not sys.platform.startswith("linux"):
            self.skipTest("real Linux collector failure control requires /proc and wait4")
        admission = fixture()
        admission["native_executable"] = str(Path(shutil.which("false")).resolve())
        admission["native_executable_sha256"] = native.sha(native.owned.read_bytes(admission["native_executable"]))
        build = native.canonical(protocol_build(admission)) + b"\n"
        admission["native_build_manifest_sha256"] = native.sha(build)
        with self.assertRaisesRegex(ValueError, "native child failed"):
            self.execute(admission, build)
        root = self.root / "run"
        self.assertTrue((root / pair.FAILURE).is_file())
        self.assertTrue((root / "original/EXECUTION_FAILURE.json").is_file())
        self.assertFalse((root / pair.FINISH).exists())
        self.assertFalse((root / "parent-next-use").exists())
        with self.assertRaises(FileExistsError):
            pair.execute(self.root / "admission.json", self.root / "build.json",
                         self.root / "plan.json", root,
                         native.sha(native.owned.read_bytes(self.root / "admission.json")),
                         native.sha(native.owned.read_bytes(self.root / "plan.json")))


if __name__ == "__main__":
    unittest.main()
