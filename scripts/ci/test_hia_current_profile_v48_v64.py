#!/usr/bin/env python3
"""Source relations and actual Git/file refusals for the additive V23/V64 route.

No receipt fixture enters a runtime loader. Native qualification still requires
fresh current preparation and the complete original two-backend V23 execution.
"""
from __future__ import annotations

import ast
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
for entry in (ROOT, ROOT / "scripts/ci"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import hia_current_profile_v48_v64 as current
import hia_current_graph_compat_v42 as old_compat
from hia.platform.worker_private_consumer_v3_qualification import contract as capture_contract


def definitions(raw):
    return {node.name: node for node in ast.parse(raw).body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def dump(node):
    return ast.dump(node, include_attributes=False)


def assigned(raw, name):
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == name for target in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError("Missing original assignment: " + name)


class CompleteSuccessorRelations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = current.source_relation()
        cls.relation = cls.document["profiles"][current.PROFILE]
        cls.retained = (ROOT / current.RETAINED_DRIVER).read_bytes()
        cls.driver = (ROOT / current.DRIVER).read_bytes()
        cls.old_workflow = (ROOT / current.RETAINED_WORKFLOW).read_bytes()
        cls.workflow = (ROOT / current.WORKFLOW).read_bytes()

    def test_complete_prior_relation_and_both_actual_new_files_are_exact(self):
        previous = current.retained.source_relation(current.PROFILE, ROOT)
        self.assertEqual(self.relation["retained_identity"], previous["current_identity"])
        self.assertEqual(current.render_driver(self.retained, self.relation), self.driver)
        self.assertEqual(current.render_workflow(self.old_workflow, self.document["workflow"]),
                         self.workflow)
        self.assertFalse(self.document["historical_execution_qualifies_current"])
        self.assertFalse(self.document["runtime_obligations_changed"])

    def test_every_function_ast_is_original_except_the_new_result_namespace(self):
        left, right = definitions(self.retained), definitions(self.driver)
        self.assertEqual(set(left), set(right))

        class PreviousSchema(ast.NodeTransformer):
            def visit_Constant(self, node):
                if node.value == current.PROFILE_SCHEMA:
                    return ast.copy_location(ast.Constant(
                        "trnm.hia-current-profile.generation-physical-result-v23.v42"), node)
                return node

        for name in left:
            with self.subTest(function=name):
                self.assertEqual(dump(left[name]), dump(PreviousSchema().visit(copy.deepcopy(right[name]))))
        self.assertEqual(dump(left["validate_observation"]), dump(right["validate_observation"]))

    def test_all_native_calls_rosters_and_300_second_budget_remain_exact(self):
        for name in ("COUNTS", "TRUE_FLAGS", "FALSE_FLAGS", "CORPUS_SHA", "OBSERVATIONS"):
            self.assertEqual(assigned(self.retained, name), assigned(self.driver, name))
        self.assertEqual(assigned(self.driver, "COUNTS"), {
            "actual_native_calls": 664, "cases_per_backend": 332, "tests_run": 6,
            "test_failures": 0, "test_errors": 0, "test_skips": 0, "host_crypto_callbacks": 0})
        left = [n for n in ast.walk(ast.parse(self.retained))
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and isinstance(n.func.value, ast.Name)
                and n.func.value.id == "inputs" and n.func.attr == "run"]
        right = [n for n in ast.walk(ast.parse(self.driver))
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and isinstance(n.func.value, ast.Name)
                 and n.func.value.id == "inputs" and n.func.attr == "run"]
        self.assertEqual([dump(n) for n in left], [dump(n) for n in right])
        self.assertEqual(len(right), 1)
        self.assertEqual({k.arg: ast.literal_eval(k.value) for k in right[0].keywords
                          if k.arg in ("timeout", "check")}, {"timeout": 300, "check": False})

    def test_original_six_unit_methods_and_real_retained_execution_stay_present(self):
        path = ROOT / "hia/tests/test_settlement_generation_witness_physical_result_v23.py"
        suite = definitions(path.read_bytes())["GenerationWitnessPhysicalResultV23"]
        self.assertEqual([n.name for n in suite.body if isinstance(n, ast.FunctionDef)
                          and n.name.startswith("test_")], [
            "test_original_deadline_and_unavailable_precedence",
            "test_complete_receipt_requires_native_authentication_even_if_late",
            "test_terminal_os_result_preserves_actual_priority_and_progress",
            "test_malformed_physical_result_cannot_clear_entered_cas_risk",
            "test_structural_bounds_and_output_nonpublication",
            "test_frozen_source_lineage_and_exact_generation"])
        raw = (ROOT / "hia/platform/generation_witness_physical_result_v23/qualify.py").read_text()
        self.assertIn('actual = super().call_many(cases, timeout=timeout)', raw)
        self.assertIn('actual.testsRun != 6 or actual.skipped', raw)
        self.assertIn('left != right or set(builds) != {"selfhost", "direct"}', raw)

    def test_reordered_missing_numeric_and_unrelated_driver_edits_are_refused(self):
        variants = []
        for edit in (self.relation["edits"][:-1], list(reversed(self.relation["edits"]))):
            value = copy.deepcopy(self.relation)
            value["edits"] = edit
            variants.append(value)
        value = copy.deepcopy(self.relation)
        value["edits"][0]["occurrences"] = True
        variants.append(value)
        value = copy.deepcopy(self.relation)
        value["edits"].append({"old": "timeout=300", "new": "timeout=301", "occurrences": 1})
        variants.append(value)
        for value in variants:
            with self.subTest(edits=value["edits"]), self.assertRaises(ValueError):
                current.render_driver(self.retained, value)
        with self.assertRaises(ValueError):
            current.render_driver(self.retained + b"\n", self.relation)

    def test_complete_native_job_only_has_the_explicit_additive_route_changes(self):
        relation = self.document["workflow"]
        original = current.job_bytes(self.old_workflow, current.NATIVE_JOB)
        self.assertEqual(current.job_bytes(self.workflow, current.NATIVE_JOB),
                         current.apply_edits(original, relation["edits"]))
        self.assertIn(b"    timeout-minutes: 30\n", original)
        self.assertIn(b"    timeout-minutes: 30\n",
                      current.job_bytes(self.workflow, current.NATIVE_JOB))
        source_job = current.job_bytes(self.workflow, current.SOURCE_JOB)
        for name in (current.CONTROL, "scripts/ci/test_hia_current_cargo_graph_v48_v64.py",
                     "scripts/ci/test_hia_exact_ci_inputs_current_v48_v64.py",
                     "scripts/ci/check_repository.py"):
            self.assertIn(("python3 -B " + name).encode(), source_job)
        self.assertNotIn(b"continue-on-error", self.workflow)
        self.assertNotIn(b"if: false", self.workflow)
        self.assertEqual(self.workflow.count(b"cancel-in-progress: false"), 1)
        self.assertEqual(relation["retained_native_jobs_unchanged"], 27)

    def test_changed_workflow_budget_control_or_native_step_is_refused(self):
        for key, changed in (("runtime_job_timeout_minutes", 31),
                             ("native_command_timeout_seconds", 301),
                             ("retained_native_jobs_unchanged", 26)):
            value = copy.deepcopy(self.document["workflow"])
            value[key] = changed
            with self.subTest(field=key), self.assertRaises(ValueError):
                current.render_workflow(self.old_workflow, value)
        value = copy.deepcopy(self.document["workflow"])
        value["prefix"] = value["prefix"].replace("check_repository.py", "unreviewed.py")
        value["prefix_identity"] = current.identity(value["prefix"].encode())
        with self.assertRaisesRegex(ValueError, "source-control"):
            current.render_workflow(self.old_workflow, value)
        value = copy.deepcopy(self.document["workflow"])
        value["edits"].append({"old": "timeout-minutes: 30", "new": "timeout-minutes: 31",
                              "occurrences": 1})
        with self.assertRaises(ValueError):
            current.render_workflow(self.old_workflow, value)

    def test_new_source_scope_adds_every_leaf_and_preserves_the_entire_old_scope(self):
        old = set(current.retained.source_files(current.PROFILE, ROOT))
        new = set(current.source_files())
        self.assertEqual(new, old | set(current.OWN_FILES) | set(current.ADMISSION_FILES))
        for name in current.OWN_FILES:
            with self.subTest(source=name):
                self.assertTrue(capture_contract.active(name))
        self.assertEqual(len(current.OWN_FILES), 5)
        with self.assertRaises(ValueError):
            current.source_files("generation-native-current-v14")

    def test_current_reader_is_exact_and_actual_metadata_validation_is_not_replaced(self):
        raw = (ROOT / current.compat.CURRENT_INPUTS).read_bytes()
        self.assertEqual(current.compat.verify_reader_bytes(raw), current.identity(raw))
        with self.assertRaises(ValueError):
            current.compat.verify_reader_bytes(raw + b"\n")
        source = definitions(raw)["load_inputs"]
        calls = [n for n in ast.walk(source) if isinstance(n, ast.Call)]
        names = [ast.unparse(n.func) for n in calls]
        self.assertIn("graph_module.validate_metadata", names)
        self.assertIn("source_snapshot", names)
        self.assertIn("hepta_snapshot", names)
        source = definitions((ROOT / current.SELF).read_bytes())
        loader = ast.unparse(source["load_inputs"])
        self.assertLess(loader.index("reader_and_sources("), loader.index("reader.load_inputs("))
        self.assertLess(loader.index("reader.load_inputs("), loader.index("admit_pair("))
        self.assertLess(loader.index("admit_pair("), loader.index("unchanged_sources("))
        self.assertNotIn("retained.load_inputs", loader)
        self.assertNotIn("mock", loader)

    def test_each_historical_namespace_is_refused_before_a_runtime_loader(self):
        for graph_schema, profile in old_compat.PROFILES.items():
            malformed = {"schema": profile["input_schema"], "workspace_members": 29,
                         "producer_graph": {"schema": graph_schema, "workspace_members": 29,
                                            "registry_packages": 162}}
            with self.subTest(graph=graph_schema), self.assertRaises(ValueError):
                current.admit_pair(malformed)
        for value in (True, 30.0, "30", 29, None):
            malformed = {"schema": current.INPUT_SCHEMA, "workspace_members": value,
                         "producer_graph": {"schema": current.GRAPH_SCHEMA,
                                            "workspace_members": value, "registry_packages": 162}}
            with self.subTest(count=value), self.assertRaises(ValueError):
                current.admit_pair(malformed)

    def test_duplicate_relation_fields_and_duplicate_native_job_are_refused(self):
        with self.assertRaises(ValueError):
            json.loads('{"schema":"first","schema":"second"}', object_pairs_hook=current.unique)
        raw = b"name: fixture\njobs:\n  native-typed-result-v23:\n    x: 1\n  native-typed-result-v23:\n    x: 2\n"
        with self.assertRaises(ValueError):
            current.job_bytes(raw, current.NATIVE_JOB)


class GenuineGitFileControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="v23-v63-source-controls-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.name = "scripts/ci/control.py"
        self.path = self.root / self.name
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"print('genuine fixture')\n")
        self.path.chmod(0o644)
        self.git("init", "--quiet")
        self.git("add", "--", self.name)
        self.commit()
        self.head = self.git("rev-parse", "HEAD").decode().strip()

    def git(self, *arguments):
        environment = {"PATH": "/usr/bin:/bin", "LC_ALL": "C",
                       "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
        return subprocess.check_output(["/usr/bin/git", *arguments], cwd=self.root,
                                       env=environment, stderr=subprocess.PIPE, timeout=30)

    def commit(self):
        self.git("-c", "user.name=Source Control Fixture",
                 "-c", "user.email=source-control-fixture@example.invalid",
                 "-c", "commit.gpgSign=false", "-c", "core.hooksPath=/dev/null",
                 "commit", "--quiet", "-m", "Isolated real Git source-control fixture")

    def test_actual_git_blob_and_both_complete_regular_modes_are_accepted(self):
        self.assertEqual(current.tracked(self.root, self.head, self.name), self.path.read_bytes())
        self.path.chmod(0o755)
        self.git("add", "--", self.name)
        self.commit()
        head = self.git("rev-parse", "HEAD").decode().strip()
        self.assertEqual(current.tracked(self.root, head, self.name), self.path.read_bytes())

    def test_changed_file_bytes_are_refused_against_the_actual_git_object(self):
        self.path.write_bytes(b"print('changed fixture')\n")
        with self.assertRaisesRegex(ValueError, "bytes or complete mode"):
            current.tracked(self.root, self.head, self.name)

    def test_nonexecutable_permission_changes_are_also_refused(self):
        for mode in (0o600, 0o640, 0o664, 0o755):
            self.path.chmod(mode)
            with self.subTest(mode=oct(mode)), self.assertRaisesRegex(ValueError, "complete mode"):
                current.tracked(self.root, self.head, self.name)

    def test_symlink_and_hardlink_sources_are_refused_before_git_admission(self):
        target = self.root / "target"
        self.path.rename(target)
        self.path.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "linked or nonregular"):
            current.tracked(self.root, self.head, self.name)
        self.path.unlink()
        os.link(target, self.path)
        with self.assertRaisesRegex(ValueError, "linked or nonregular"):
            current.tracked(self.root, self.head, self.name)

    def test_untracked_file_and_noncanonical_aliases_are_refused(self):
        untracked = self.root / "scripts/ci/untracked.py"
        untracked.write_bytes(b"print('untracked')\n")
        untracked.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "unique actual Git blob"):
            current.tracked(self.root, self.head, "scripts/ci/untracked.py")
        for name in ("../control.py", "./scripts/ci/control.py", "scripts//ci/control.py",
                     "/scripts/ci/control.py", "scripts\\ci\\control.py"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "noncanonical"):
                current.tracked(self.root, self.head, name)

    def test_wrong_revision_and_foreign_worktree_bytes_are_refused(self):
        self.path.write_bytes(b"print('second real revision')\n")
        self.git("add", "--", self.name)
        self.commit()
        with self.assertRaises(ValueError):
            current.tracked(self.root, self.head, self.name)
        for head in ("HEAD", True, "f" * 39):
            with self.subTest(head=head), self.assertRaises(ValueError):
                current.tracked(self.root, head, self.name)

    def test_failed_source_cli_retains_failure_without_a_native_claim(self):
        output = self.root / "failed-current-source.json"
        process = subprocess.run(
            [sys.executable, "-B", str(ROOT / current.SELF),
             "--expected-head", "0" * 40, "--phase", "before", "--output", str(output)],
            cwd=ROOT, capture_output=True, timeout=30)
        self.assertEqual(process.returncode, 1, process.stderr.decode(errors="replace"))
        value = json.loads(output.read_bytes())
        self.assertEqual(value["status"], "FAIL")
        self.assertIn("error", value)
        self.assertIs(value["source_controls_are_native_qualification"], False)
        self.assertIs(value["historical_execution_qualifies_current"], False)
        self.assertIs(value["production_activation"], False)


if __name__ == "__main__":
    unittest.main()
