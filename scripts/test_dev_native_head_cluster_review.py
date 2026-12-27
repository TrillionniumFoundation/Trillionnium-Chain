"""Synthetic alias controls and an explicit actual-native archive integration."""
from copy import deepcopy
import os
from pathlib import Path
import stat
import tempfile
import unittest

import dev_native_head_cluster_review as clusters
import dev_native_head_evaluation as native
from test_dev_native_head_evaluation import fixture, fixture_output


def frozen(admission):
    raw = native.canonical(admission) + b"\n"
    return raw, clusters.plan(raw, native.sha(raw))


def selection(admission):
    _, parent = fixture_output(admission, "parent")
    _, candidate = fixture_output(admission, "candidate")
    cost = dict(cpu_ns=100, wall_ns=100)
    return native.select(admission, parent, candidate, cost, cost)


def row(number, *, target="search", cluster=None, event=None, outcome=None):
    value = deepcopy(fixture()["evaluation_rows"][0])
    value.update(task_id=f"task:extra:{number}", cluster_id=f"cluster:{number if cluster is None else cluster}",
                 source_event_sha256=native.sha(f"event:{number if event is None else event}".encode()),
                 outcome_receipt_sha256=native.sha(f"outcome:{number if outcome is None else outcome}".encode()),
                 expected_action_id=target)
    return value


class ProvenanceClusterTests(unittest.TestCase):
    def test_duplicated_winning_rows_change_v1_count_but_not_component_gain(self):
        admission = fixture()
        admission["evaluation_rows"].append(row(10, target="read"))
        _, original = frozen(admission)
        before = selection(admission)
        self.assertEqual(before["decision"], "NoUpdate")
        original_mean = clusters._summarize(original, before)["partitions"]["future"]
        for index in range(31):
            alias = deepcopy(admission["evaluation_rows"][0])
            alias["task_id"] = f"task:alias:{index}"
            alias["cluster_id"] = f"cluster:alias:{index}"
            admission["evaluation_rows"].append(alias)
        _, changed = frozen(admission)
        after = selection(admission)
        self.assertEqual(after["decision"], "Selection")
        summary = clusters._summarize(changed, after)
        self.assertEqual(summary["partitions"]["future"], original_mean)
        self.assertEqual(original_mean, dict(component_count=2,
                         equal_component_correct_gain=dict(numerator=0, denominator=1)))
        self.assertEqual(sum(c["duplicate_rows"] for c in summary["components"]), 31)

    def test_transitive_shared_event_then_outcome_merges_three_declared_clusters(self):
        admission = fixture()
        admission["evaluation_rows"] = [row(1, event=11, outcome=21),
            row(2, event=11, outcome=22), row(3, event=13, outcome=22),
            admission["evaluation_rows"][1]]
        _, planned = frozen(admission)
        components = [c for c in planned["components"] if c["partition"] == "future"]
        self.assertEqual(len(components), 1)
        self.assertEqual(len(components[0]["units"]), 3)

    def test_event_or_outcome_alias_cannot_cross_future_retention(self):
        for field in ("source_event_sha256", "outcome_receipt_sha256"):
            admission = fixture()
            admission["evaluation_rows"][1][field] = admission["evaluation_rows"][0][field]
            native.validate_admission(admission)  # V1 deliberately only isolates declared cluster IDs here.
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "crosses future/retention"):
                frozen(admission)

    def test_transitive_alias_cannot_hide_partition_overlap(self):
        admission = fixture()
        bridge = row(5, outcome=55)
        bridge["source_event_sha256"] = admission["evaluation_rows"][0]["source_event_sha256"]
        admission["evaluation_rows"][1]["outcome_receipt_sha256"] = bridge["outcome_receipt_sha256"]
        admission["evaluation_rows"].append(bridge)
        with self.assertRaisesRegex(ValueError, "crosses future/retention"):
            frozen(admission)

    def test_exact_observation_alias_with_conflicting_label_refuses(self):
        admission = fixture()
        alias = deepcopy(admission["evaluation_rows"][0])
        alias.update(task_id="task:conflict", expected_action_id="read")
        admission["evaluation_rows"].append(alias)
        native.validate_admission(admission)
        with self.assertRaisesRegex(ValueError, "conflicting targets"):
            frozen(admission)

    def test_same_features_with_distinct_provenance_remain_distinct(self):
        admission = fixture()
        admission["evaluation_rows"].extend([row(1), row(2)])
        _, planned = frozen(admission)
        self.assertEqual(len([c for c in planned["components"] if c["partition"] == "future"]), 3)

    def test_component_plan_is_order_invariant_and_score_blind(self):
        admission = fixture()
        admission["evaluation_rows"].extend([row(1), row(2)])
        _, original = frozen(admission)
        admission["evaluation_rows"].reverse()
        admission["candidate"]["weights_q24"] = list(admission["parent"]["weights_q24"])
        admission["candidate"]["head_digest"] = native.head_digest(admission["candidate"])
        _, changed = frozen(admission)
        self.assertEqual(original["components"], changed["components"])
        self.assertNotEqual(original["admission_sha256"], changed["admission_sha256"])

    def test_fractional_gain_is_exact_and_duplicate_alias_has_no_new_mass(self):
        admission = fixture()
        admission["evaluation_rows"] = [row(1, cluster=10), row(2, cluster=10),
                                        row(3, cluster=10, target="read"), admission["evaluation_rows"][1]]
        _, planned = frozen(admission)
        value = clusters._summarize(planned, selection(admission))["partitions"]["future"]
        self.assertEqual(value["equal_component_correct_gain"], dict(numerator=1, denominator=3))

    def test_original_admission_pin_and_native_split_checks_remain_required(self):
        raw, _ = frozen(fixture())
        with self.assertRaisesRegex(ValueError, "admission pin differs"):
            clusters.plan(raw, "1" * 64)
        admission = fixture()
        admission["evaluation_rows"][0]["cluster_id"] = admission["training_rows"][0]["cluster_id"]
        with self.assertRaisesRegex(ValueError, "overlap across splits"):
            frozen(admission)

    def test_plan_cli_writes_private_create_only_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw, expected = frozen(fixture())
            source, output = root / "admission.json", root / "plan.json"
            source.write_bytes(raw)
            args = ["plan", "--admission", str(source), "--admission-sha256", native.sha(raw),
                    "--private-output", str(output)]
            clusters.main(args)
            self.assertEqual(native.owned.read_json(output), native.owned.decode(native.canonical(expected)))
            self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
            with self.assertRaises(FileExistsError):
                clusters.main(args)

    def test_review_rejects_wrong_plan_pin_before_archive_access(self):
        with self.assertRaisesRegex(ValueError, "cluster plan pin differs"):
            clusters.review("/nonexistent", "1" * 64, b"{}", "1" * 64)


class ActualNativeClusterIntegration(unittest.TestCase):
    def test_prepared_plan_joins_actual_cold_process_and_refuses_rehashed_members(self):
        executable = os.environ.get("TRNM_NATIVE_HEAD_EVAL")
        manifest = os.environ.get("TRNM_NATIVE_HEAD_BUILD_MANIFEST")
        if not executable or not manifest:
            self.skipTest("actual native ELF and original build manifest are required")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            admission = fixture()
            build_raw = native.owned.read_bytes(manifest)
            build = native.owned.decode(build_raw)
            admission["source_pair"]["hepta"] = build["git_anchor"]
            admission["native_executable"] = str(Path(executable).resolve())
            admission["native_executable_sha256"] = native.sha(native.owned.read_bytes(executable))
            admission["native_build_manifest_sha256"] = native.sha(build_raw)
            raw, planned = frozen(admission)
            plan_raw = native.canonical(planned) + b"\n"
            pin, plan_pin = native.sha(raw), native.sha(plan_raw)
            native.write_raw_new(root / "admission.json", raw)
            native.write_raw_new(root / "build.json", build_raw)
            native.write_raw_new(root / "plan.json", plan_raw)
            native.execute(root / "admission.json", root / "build.json", root / "run", pin)
            result = clusters.review(root / "run", pin, plan_raw, plan_pin)
            self.assertEqual(result["native_selection"], "Selection")
            self.assertEqual(result["summary"]["partitions"]["future"], dict(component_count=1,
                             equal_component_correct_gain=dict(numerator=1, denominator=1)))
            for flag in clusters.FLAGS:
                self.assertIs(result[flag], False)
            planned["components"][0]["units"][0]["task_ids"] = ["task:invented"]
            changed = native.canonical(planned)
            with self.assertRaisesRegex(ValueError, "input-only cluster plan differs"):
                clusters.review(root / "run", pin, changed, native.sha(changed))


if __name__ == "__main__":
    unittest.main()
