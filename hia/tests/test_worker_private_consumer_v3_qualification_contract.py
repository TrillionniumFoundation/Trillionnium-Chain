"""Focused source-admission and complete-suite accounting refusal controls."""
import copy
import os
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import check_worker_task_lock_consumer as retained
from hia.tests import test_worker_private_consumer_v3_qualification as full
from hia.tools import component_partition
from hia.platform.worker_private_consumer_v3_qualification import contract as c, qualify, worker


def observations():
    phases = {}
    additions = qualify.expected_additions(c.ROOT)
    for role in c.COUNTS:
        suites = {}
        for name in c.SUITES:
            original = [name + "::retained_" + str(i) for i in range(c.COUNTS["reference"][name])]
            roster = sorted(original + (additions if role == "candidate" and name == "trnm-worker-agent" else []))
            suites[name] = {"roster": roster, "execution": {
                "status": "PASS", "exit_code": 0, "timed_out": False,
                "passed": len(roster), "failed": 0, "failed_names": [],
                "complete_roster_executed": True,
            }}
        phases[role] = {"status": "PASS", "suites": suites}
    return phases, additions


class WorkerPrivateConsumerV3QualificationContract(unittest.TestCase):
    def test_actual_frozen_r4_original_and_effective_closure(self):
        proof = c.reference_admission(c.ROOT)
        self.assertEqual((proof["original_count"], proof["candidate_count"],
                          proof["original_inventory_admission_count"]), (435, 9, 439))
        self.assertEqual(c.effective_admission(c.ROOT, "reference")["source_count"], 439)
        self.assertEqual(len(qualify.expected_additions(c.ROOT)), 8)
        scope = c.selected_pack_scope(c.ROOT)
        self.assertEqual(scope["status"], "OPEN")
        self.assertEqual(len(scope["required_generated_sources"]), 5)
        self.assertEqual(scope["generated_paths_present_in_ordinary_inventory"], [])
        self.assertFalse(scope["selected_pack_acceptance"])

    def test_candidate_source_union_and_changed_generated_file_refusal(self):
        data = c.manifest(c.ROOT)
        with tempfile.TemporaryDirectory(prefix="trnm-v3-admission-") as temporary:
            root = Path(temporary)
            for name in (*data["sources"], *c.BRIDGE_FILES):
                destination = root / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(c.ROOT / name, destination)
            c.transform.materialize(c.ROOT, root)
            self.assertEqual(c.effective_admission(root, "candidate")["source_count"], 444)
            generated = sorted(set(data["candidate_sources"]) - set(data["sources"]))
            changed = root / generated[0]
            changed.write_bytes(changed.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "Actual r4 source drift"):
                c.effective_admission(root, "candidate")

    def test_retained_nested_lock_recovery_output_is_counted_once(self):
        nested = "tests_journal_security::task_lock_is_recoverable_after_process_exit"
        roster = sorted([nested, "ordinary"])
        raw = ("test ordinary ... ok\n"
               "test " + nested + " ... \nrunning 1 test\nok\n"
               "test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;\n").encode()
        result = retained.suite_observation(raw, roster, 0, False)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["passed"], 2)
        truncated = retained.suite_observation(raw.replace(b"test ordinary ... ok\n", b""), roster, 0, False)
        self.assertEqual(truncated["status"], "FAIL")
        self.assertFalse(truncated["complete_roster_executed"])

    def test_identical_original_failures_are_not_acceptance(self):
        phases, additions = observations()
        for role in phases:
            unit = phases[role]["suites"]["trnm-worker-agent"]["execution"]
            unit.update(status="FAIL", exit_code=101, failed=1,
                        failed_names=["trnm-worker-agent::retained_0"])
            unit["passed"] -= 1
        proof = qualify.compare_outcomes(phases["reference"], phases["candidate"], additions)
        self.assertTrue(proof["all_400_original_outcomes_equal"])
        self.assertTrue(proof["all_eight_additions_passed"])
        self.assertFalse(proof["full_worker_accepted"])

    def test_missing_renamed_or_incomplete_original_test_is_refused(self):
        phases, additions = observations()
        changed = copy.deepcopy(phases)
        changed["candidate"]["suites"]["flush_bounded_runtime"]["roster"][0] = "unexpected_replacement"
        with self.assertRaisesRegex(ValueError, "complete test name relationship"):
            qualify.compare_outcomes(changed["reference"], changed["candidate"], additions)
        phases["candidate"]["suites"]["trnm-worker-agent"]["execution"]["complete_roster_executed"] = False
        proof = qualify.compare_outcomes(phases["reference"], phases["candidate"], additions)
        self.assertFalse(proof["all_400_original_outcomes_equal"])
        self.assertFalse(proof["full_worker_accepted"])

    def test_timeout_or_failed_new_test_cannot_be_hidden_by_phase_status(self):
        phases, additions = observations()
        selected = phases["candidate"]["suites"]["trnm-worker-agent"]["execution"]
        selected["timed_out"] = True
        self.assertFalse(qualify.compare_outcomes(
            phases["reference"], phases["candidate"], additions)["full_worker_accepted"])
        selected.update(timed_out=False, passed=397, failed=1, failed_names=[additions[0]])
        proof = qualify.compare_outcomes(phases["reference"], phases["candidate"], additions)
        self.assertTrue(proof["all_400_original_outcomes_equal"])
        self.assertFalse(proof["all_eight_additions_passed"])
        self.assertFalse(proof["full_worker_accepted"])

    def test_all_complete_original_and_selected_outcomes_can_pass(self):
        phases, additions = observations()
        proof = qualify.compare_outcomes(phases["reference"], phases["candidate"], additions)
        self.assertTrue(proof["full_worker_accepted"])
        self.assertFalse(proof["identical_original_failure_is_acceptance"])

    def test_unfiltered_build_profile_and_unchanged_deadlines(self):
        for role in c.COUNTS:
            argv = worker.cargo_arguments(Path("/pinned/cargo"), Path("/owned/target"), role, tests=True)
            self.assertIn("--no-run", argv)
            self.assertNotIn("--test", argv)
            self.assertNotIn("--bin", argv)
            self.assertEqual(c.FEATURE in argv, role == "candidate")
        self.assertEqual(c.DEADLINES, {"trnm-worker-agent": 1200, "flush_bounded_runtime": 60,
                                      "private_submit_stdio": 60})

    def test_sparse_source_policy_keeps_every_bound_r4_and_qualifier_input(self):
        data = c.manifest(c.ROOT)
        for name in (*data["sources"], *c.BRIDGE_FILES, *c.OWN_FILES):
            self.assertTrue(c.active(name), name)
        self.assertFalse(c.active("hia/qualification/archived-result.json"))
        self.assertFalse(c.active("research/unrelated.md"))
        with self.assertRaisesRegex(ValueError, "Noncanonical"):
            c.active("../outside")

    def test_workspace_rustfmt_external_fuzz_module_is_physically_in_scope(self):
        source = "trillionnium/crates/trnm-pon-node/tests/work_fuzz_semantics.rs"
        raw = c.read_source(c.ROOT, source)
        [relative] = re.findall(rb'(?m)^#\[path = "([^"]+)"\]$', raw)
        target = (c.ROOT / source).parent.joinpath(relative.decode()).resolve(strict=True)
        name = target.relative_to(c.ROOT).as_posix()
        self.assertEqual(name, "tests/fuzz/fuzz_targets/support/work_certificate.rs")
        self.assertIn("tests/", c.PREFIXES)
        self.assertIn("/tests/\n", c.SPARSE)
        self.assertTrue(c.active(name))
        self.assertTrue(c.read_source(c.ROOT, name))
        self.assertIn("scripts/tests/trillionnium", c.POLICY)

    def test_existing_dynamic_worker_lane_owns_the_full_wrapper_once(self):
        suite = unittest.defaultTestLoader.loadTestsFromName(
            "hia.tests.test_worker_private_consumer_v3_qualification")
        identifiers = [case.id() for case in component_partition.flatten(suite)]
        self.assertEqual(identifiers, [
            "hia.tests.test_worker_private_consumer_v3_qualification."
            "WorkerPrivateConsumerV3Qualification.test_complete_original_and_selected_actual_worker",
        ])
        plan = component_partition.source_plan(c.ROOT)
        self.assertEqual(len(component_partition.groups_for(plan)), 37)
        self.assertEqual(component_partition.group_for(identifiers[0], plan), "general-worker")
        raw = c.read_source(c.ROOT, ".github/workflows/hia-native-migration.yml").decode()
        [job] = re.findall(r"(?ms)^  native-components-general-worker:\n.*?(?=^  [a-z][a-z0-9-]*:\n|\Z)", raw)
        self.assertIn("timeout-minutes: 20", job)
        self.assertIn("fetch-depth: 0", job)
        self.assertIn("persist-credentials: false", job)
        self.assertIn("ref: f33d8da316de8fdf27b504371f1a5310997ff548", job)
        self.assertIn("source scripts/ci/install_original_linux_rust_1_95.sh", job)
        self.assertIn("hia/tools/qualify.py --require-rust-oracle --shard general-worker", job)
        self.assertIn("HIA_WORKER_SUITE_EVIDENCE: ${{ runner.temp }}/hia-observations/worker-suite-processes", job)
        upload = job[job.index("- name: Retain success and failure observations"):]
        self.assertIn("if: always()", upload)
        self.assertIn("${{ runner.temp }}/hia-observations/", upload)
        self.assertNotIn("!${{ runner.temp }}/hia-observations/worker-suite-processes", upload)

    def test_ci_evidence_is_inside_the_existing_always_retained_directory(self):
        with patch.dict(os.environ, {
            "HIA_PRIVATE_CONSUMER_V3_EVIDENCE": "",
            "HIA_WORKER_SUITE_EVIDENCE": "/tmp/declared-worker-observations",
        }):
            self.assertEqual(full.evidence_parent(),
                             Path("/tmp/declared-worker-observations/private-consumer-v3-qualification"))
            os.environ["HIA_PRIVATE_CONSUMER_V3_EVIDENCE"] = "/tmp/explicit-private-evidence"
            self.assertEqual(full.evidence_parent(), Path("/tmp/explicit-private-evidence"))


if __name__ == "__main__":
    unittest.main()
