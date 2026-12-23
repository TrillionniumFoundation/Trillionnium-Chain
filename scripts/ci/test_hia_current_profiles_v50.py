#!/usr/bin/env python3
"""V50 source and interval controls; no native or input qualification is run."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

CI = Path(__file__).resolve().parent
ROOT = CI.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(CI))
import hia_current_profile_v50 as source
import hia_current_workflow_v50 as routing
import hia_workflow_source_scope_v42 as historical


def substituted(name, raw):
    original = source.regular
    def read(root, path):
        return (raw, original(root, path)[1]) if path == name else original(root, path)
    return patch.object(source, "regular", side_effect=read)


class SourceControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = source.catalogue(ROOT)
        cls.relations = json.loads((ROOT / source.RELATIONS).read_bytes())

    def test_actual_three_profiles_have_complete_new_and_retained_source_closures(self):
        self.assertEqual(set(self.catalog["profiles"]), set(source.PROFILE_SPECS))
        self.assertEqual(self.catalog["jobs"], source.JOB_PROFILES)
        for profile in source.PROFILE_SPECS:
            self.assertEqual(source.source_relation(profile, ROOT), self.relations["profiles"][profile])
            names = source.source_files(profile, ROOT)
            self.assertEqual(len(names), len(set(names)))
            self.assertTrue(set(source.COMMON_SOURCES) <= set(names))
            self.assertTrue(set(source.retained.source_files(profile, ROOT)) <= set(names))

    def test_each_complete_driver_delta_has_a_unique_reverse_and_refuses_wrong_source(self):
        for profile, relation in self.relations["profiles"].items():
            delta = {key: value for key, value in relation.items() if key != "current_schema"}
            old = (ROOT / relation["retained_driver"]).read_bytes()
            self.assertEqual(source.transform(old, delta), (ROOT / relation["current_driver"]).read_bytes())
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                source.transform(old + b"\n", delta)
            for value in (True, 0, 2, "1", 1.0, None):
                changed = copy.deepcopy(delta)
                changed["edits"][0]["occurrences"] = value
                with self.subTest(profile=profile, value=value), self.assertRaises(ValueError):
                    source.transform(old, changed)

    def test_missing_job_profile_new_source_or_borrowed_execution_claim_is_refused(self):
        changes = []
        for group in ("jobs", "profiles"):
            changed = copy.deepcopy(self.catalog)
            changed[group].pop(next(iter(changed[group])))
            changes.append(changed)
        for profile in source.PROFILE_SPECS:
            changed = copy.deepcopy(self.catalog)
            changed["profiles"][profile]["extra_source_files"].remove(source.HELPER)
            changes.append(changed)
        for flag in ("current_qualification_claimed", "historical_execution_qualifies_current"):
            changed = copy.deepcopy(self.catalog)
            changed[flag] = True
            changes.append(changed)
        for index, value in enumerate(changes):
            with self.subTest(index=index), substituted(source.CATALOG, json.dumps(value).encode()), \
                    self.assertRaises(ValueError):
                source.catalogue(ROOT)

    def test_every_new_family_file_and_the_original_routing_are_bound(self):
        for profile in ("worker-current-v42", "release-unsigned-current-v6"):
            names = set(source.FAMILY_FILES[source.PROFILE_SPECS[profile]["family"]])
            names |= {source.retained.HELPER, source.retained.CATALOG, source.retained.RELATIONS,
                      source.BASE_WORKFLOW, "scripts/ci/test_worker_current_graph_v13.py",
                      "scripts/ci/test_hia_release_unsigned_current_v7.py"}
            for name in sorted(names):
                with self.subTest(profile=profile, path=name), substituted(
                        name, (ROOT / name).read_bytes() + b"\n"), self.assertRaises(ValueError):
                    source.source_relation(profile, ROOT)


class LoaderControls(unittest.TestCase):
    def test_retained_parameterized_loader_is_enclosed_and_its_objects_are_not_projected(self):
        prepared, env = {"fixture_only": True}, {"fixture_only": "no input qualification"}
        with patch.object(source, "capture_sources", return_value={"fixture": 1}) as capture, \
                patch.object(source.retained, "load_inputs", return_value=(prepared, env)) as old:
            result = source.load_inputs("worker-current-v42", "not-an-input-receipt", ROOT, "a" * 40)
        self.assertIs(result[0], prepared)
        self.assertIs(result[1], env)
        self.assertEqual(capture.call_count, 2)
        old.assert_called_once_with("worker-current-v42", "not-an-input-receipt", ROOT, "a" * 40)
        self.assertEqual(prepared, {"fixture_only": True})

    def test_late_source_change_refuses_the_old_reader_result(self):
        with patch.object(source, "capture_sources", side_effect=[{"fixture": 1}, {"fixture": 2}]), \
                patch.object(source.retained, "load_inputs", return_value=({"fixture_only": True}, {})):
            with self.assertRaisesRegex(ValueError, "interval changed"):
                source.load_inputs("worker-current-v42", "not-an-input-receipt", ROOT, "a" * 40)

    def test_foreign_root_is_refused_before_git_or_input_execution(self):
        with tempfile.TemporaryDirectory(prefix="v50-foreign-") as directory, \
                patch.object(source.subprocess, "check_output") as git, \
                patch.object(source.retained, "load_inputs") as old:
            with self.assertRaises(ValueError):
                source.capture_sources("worker-current-v42", Path(directory), "a" * 40)
            git.assert_not_called()
            old.assert_not_called()


class WorkflowControls(unittest.TestCase):
    def test_five_job_transformations_restore_every_original_job_byte(self):
        catalog = routing.reviewed_catalog(ROOT)
        original = historical.jobs((ROOT / source.BASE_WORKFLOW).read_bytes())[1]
        actual = historical.jobs((ROOT / routing.WORKFLOW).read_bytes())[1]
        self.assertEqual(set(actual), {routing.SOURCE_JOB, *source.JOB_PROFILES})
        for name, row in source.JOB_PROFILES.items():
            profile = source.PROFILE_SPECS[row["profile"]]
            body = routing.current_job(name, original[row["retained_job"]], catalog)
            self.assertEqual(actual[name], body)
            restored = body.replace("          name: current-v50-", "          name: current-v42-", 1)
            restored = restored.replace(source.WORKFLOW_HELPER, "scripts/ci/hia_current_workflow_v42.py")
            restored = restored.replace(profile["current_driver"], profile["retained_driver"], 1)
            restored = restored.replace("    needs: " + routing.SOURCE_JOB + "\n",
                                        "    needs: source-and-archive-current-v42\n", 1)
            restored = restored.replace("  " + name + ":\n", "  " + row["retained_job"] + ":\n", 1)
            self.assertEqual(restored, original[row["retained_job"]], name)

    def test_exact_generated_workflow_keeps_five_deadlines_and_original_trigger_bytes(self):
        raw = (ROOT / routing.WORKFLOW).read_bytes()
        self.assertEqual(raw, routing.current_workflow(ROOT))
        self.assertIn(b"  workflow_dispatch:\n  push:\n    branches: [feature/chain-hia-native]\n", raw)
        self.assertEqual(raw.count(b"    timeout-minutes: 240\n"), 5)
        self.assertEqual(source.identity((ROOT / source.BASE_WORKFLOW).read_bytes()), source.BASE_WORKFLOW_IDENTITY)

    def test_distinct_release_v5_retains_v4_source_control_and_missing_job_is_refused(self):
        raw = (ROOT / routing.WORKFLOW).read_bytes()
        jobs = historical.jobs(raw)[1]
        body = jobs["v50-current-release-unsigned-current-graph-v5"]
        self.assertIn("ref: 61e9e73113653c23fc53e6dba5e8bd68a1a08577\n", body)
        self.assertIn("path: unsigned-v4-controls\n", body)
        self.assertIn("unsigned-v4-controls/scripts/ci/test_hia_release_unsigned_full_v4.py", body)
        omitted = jobs["v50-complete-release-unsigned-v2"].encode()
        with substituted(routing.WORKFLOW, raw.replace(omitted, b"", 1)), self.assertRaises(ValueError):
            routing.validate(ROOT)

    def test_scoped_source_gate_neither_executes_nor_claims_old_complete_or_native_gates(self):
        gate = routing.source_job()
        self.assertNotIn("check_repository.py", gate)
        self.assertNotIn("run_worker_current", gate)
        self.assertNotIn("python3 -B scripts/ci/hia_release_unsigned_current_v8.py", gate)
        for control in routing.CONTROL_FILES:
            self.assertIn("scripts/ci/" + control, gate)
        observed = routing.validate(ROOT)
        for flag in ("native_execution_performed", "retained_native_execution_performed",
                     "original_complete_source_gate_executed"):
            self.assertIs(observed[flag], False)


if __name__ == "__main__":
    unittest.main()
