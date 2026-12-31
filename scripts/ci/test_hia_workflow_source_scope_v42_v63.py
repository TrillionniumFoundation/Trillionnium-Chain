#!/usr/bin/env python3
"""Retain all 35 source-scope controls and exercise genuine partial Git objects.

This is source preparation and route verification, never native qualification.
The retained source test stays byte-identical. Current route comparisons
retain their complete arguments and budgets while selecting the exact V63
source-control entrypoints and reversible input transitions.
"""
from __future__ import annotations

from contextlib import contextmanager
import copy
import hashlib
from pathlib import Path
import os
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
RETAINED_TEST = "scripts/ci/test_hia_workflow_source_scope_v42.py"
path = ROOT / RETAINED_TEST
info = path.lstat()
raw = path.read_bytes()
if (path.resolve(strict=True) != path or not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o644
        or len(raw) != 36490
        or hashlib.sha256(raw).hexdigest()
        != "3cb909392c08f68e8dd7b3a9a3ebb0bc95ff0260a1c92abb773ca513e537b6fb"):
    raise ValueError("The complete retained 35-control source authority changed")

import test_hia_workflow_source_scope_v42 as previous
import hia_current_inputs_workflow_v48_v63 as routing

if Path(previous.__file__).resolve(strict=True) != path:
    raise ValueError("The retained source controls belong to another checkout")

historical, current = previous.historical, previous.current
run_steps = previous.run_steps
RuntimeEnvironmentControls = previous.RuntimeEnvironmentControls
ScopeRefusals = previous.ScopeRefusals


class CompleteSourceScope(previous.CompleteSourceScope):
    def test_full_31_context_commands_and_groups_keep_only_explicit_v48_routes_and_evidence(self):
        original = historical.jobs((ROOT / current.CONSUMER_ARCHIVE).read_bytes())[1]
        actual = historical.jobs(routing.original_consumers(
            (ROOT / current.CONSUMER_WORKFLOW).read_bytes()))[1]
        def routed(value):
            return (value.replace("scripts/ci/run_generation_current_consumers_v42.py",
                                  "scripts/ci/run_generation_current_consumers_v48.py")
                         .replace("scripts/ci/join_generation_current_consumers_v42.py",
                                  "scripts/ci/join_generation_current_consumers_v48.py")
                         .replace("gc42-", "gc48-")
                         .replace("generation-current-consumers-v42-", "generation-current-consumers-v48-")
                         .replace("no V42 native qualification", "no V48 native qualification"))
        self.assertEqual(set(actual), set(original))
        self.assertEqual(actual["current-complete-generation-v42-join"],
                         routed(original["current-complete-generation-v42-join"]))
        name = "current-complete-generation-v42"
        before, after = run_steps(original[name]), run_steps(actual[name])
        self.assertEqual({key: after[key] for key in before},
                         {key: routed(command) for key, command in before.items()})
        self.assertEqual(set(after) - set(before), {
            "Admit explicit current and historical source coverage",
            "Recheck explicit current and historical source coverage"})
        for group in ("a", "b", "c", "d", "e"):
            self.assertIn("- group: part-" + group, actual[name])
        self.assertNotIn("--context ", actual[name])


    def test_third_current_route_preserves_both_jobs_all_groups_deadlines_and_failures(self):
        actual = (ROOT / current.DIGEST_WORKFLOW).read_bytes()
        self.assertEqual(actual, current.current_digests(ROOT))
        jobs = historical.jobs(actual)[1]
        self.assertEqual(set(jobs), {"current-recovery-digests-v47", "current-recovery-digests-v47-join"})
        group, join = jobs["current-recovery-digests-v47"], jobs["current-recovery-digests-v47-join"]
        self.assertIn("timeout-minutes: 360", group)
        self.assertIn("timeout-minutes: 90", join)
        self.assertIn("scripts/ci/run_generation_current_consumers_v48.py", group)
        self.assertIn("scripts/ci/join_generation_current_consumers_v48.py", join)
        self.assertEqual(group.count("scripts/ci/test_hia_current_execution_scope_v48_v63.py -v"), 2)
        self.assertIn(current.current_source_step(phase="before"), group)
        self.assertIn(current.current_source_step(phase="after"), group)
        for part in "abcde":
            self.assertIn("- group: part-" + part, group)
            self.assertIn("gc48-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT-" + part + ".tar.gz", join)
        self.assertNotIn("--context ", group)
        self.assertIn("if: always()", group)
        self.assertIn("if: always()", join)
        self.assertIn("if-no-files-found: error", group)
        self.assertIn("if-no-files-found: error", join)


ORIGINAL_METHODS = [
    "test_all_29_workflows_and_31_jobs_have_complete_current_coverage",
    "test_archive_bytes_equal_their_actual_fixed_git_source",
    "test_historical_wrappers_are_manual_and_bind_every_genuine_job",
    "test_all_original_historical_native_commands_and_deadlines_are_byte_preserved",
    "test_historical_v41_join_uses_only_its_historical_group_artifacts",
    "test_v2_release_uses_the_original_rust_tree_without_changing_worker_v10",
    "test_current_jobs_keep_every_original_command_argument_and_deadline",
    "test_current_donor_reference_and_compiler_checkouts_are_unchanged",
    "test_v39_extra_native_obligations_remain_a_separate_current_job",
    "test_the_three_current_release_jobs_remain_separate",
    "test_full_31_context_commands_and_groups_keep_only_explicit_v48_routes_and_evidence",
    "test_all_three_current_routes_cover_the_entire_former_trigger_union",
    "test_published_previous_current_routes_are_exact_git_bytes_and_source_only",
    "test_third_current_route_preserves_both_jobs_all_groups_deadlines_and_failures",
    "test_third_route_and_history_mutations_are_refused",
    "test_current_source_gate_preserves_the_original_complete_repository_gate",
    "test_every_actual_adapter_input_includes_the_new_scope_authority",
    "test_all_runtime_paths_are_bound_in_steps_after_runner_allocation",
    "test_runtime_binding_steps_execute_with_space_containing_runner_paths",
    "test_allowed_job_contexts_and_runner_step_contexts_remain_distinct",
    "test_unavailable_job_env_contexts_and_special_functions_are_refused",
    "test_actual_current_and_historical_readers_refuse_illegal_job_env_context",
    "test_missing_or_late_runtime_binding_cannot_pass_exact_workflow_admission",
    "test_missing_reordered_or_duplicated_original_workflow_is_refused",
    "test_even_another_genuine_anchor_cannot_relabel_a_fixed_source",
    "test_missing_relabelled_or_extra_current_profile_is_refused",
    "test_missing_or_projected_v2_per_job_source_is_refused",
    "test_consumer_profile_cannot_describe_an_older_or_scoped_route",
    "test_changed_archive_and_same_length_replacement_are_refused",
    "test_changed_v2_archive_is_refused",
    "test_omitted_native_command_profile_deadline_or_failure_archive_is_refused",
    "test_scoped_consumer_or_narrow_trigger_cannot_replace_full_current_coverage",
    "test_automatic_historical_wrapper_or_current_head_projection_is_refused",
    "test_source_intervals_refuse_missing_failed_promoted_and_coerced_receipts",
    "test_current_snapshot_refuses_foreign_root_and_uncommitted_projection"
]


def fixture_git(root, *args):
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
    return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *args],
                                   cwd=root, env=env, stderr=subprocess.PIPE, timeout=60)


@contextmanager
def actual_partial_repository():
    """A real local Git server/partial clone; no mocked object or fetch result."""
    with tempfile.TemporaryDirectory(prefix="hia historical objects ") as directory:
        base = Path(directory).resolve(strict=True)
        server, partial = base / "server", base / "partial"
        server.mkdir()
        fixture_git(server, "init", "-b", "main")
        fixture_git(server, "config", "uploadpack.allowFilter", "true")
        first = b"retained historical source\n"
        (server / "fixed.txt").write_bytes(first)
        (server / "executable.py").write_text("print('fixture')\n")
        (server / "executable.py").chmod(0o755)
        fixture_git(server, "add", "--", "fixed.txt", "executable.py")
        fixture_git(server, "-c", "user.name=HIA Source Fixture",
                    "-c", "user.email=hia-fixture@example.invalid",
                    "commit", "-m", "retained source fixture")
        revision = fixture_git(server, "rev-parse", "HEAD").decode().strip()
        tree = fixture_git(server, "rev-parse", "HEAD^{tree}").decode().strip()
        blob = fixture_git(server, "rev-parse", "HEAD:fixed.txt").decode().strip()
        (server / "fixed.txt").write_bytes(b"current source is deliberately different\n")
        fixture_git(server, "add", "--", "fixed.txt")
        fixture_git(server, "-c", "user.name=HIA Source Fixture",
                    "-c", "user.email=hia-fixture@example.invalid",
                    "commit", "-m", "distinct current source fixture")
        head = fixture_git(server, "rev-parse", "HEAD").decode().strip()
        current_blob = fixture_git(server, "rev-parse", "HEAD:fixed.txt").decode().strip()
        fixture_git(base, "clone", "--filter=blob:none", "--no-checkout",
                    server.as_uri(), str(partial))
        yield partial, head, {
            "revision": revision, "tree": tree, "path": "fixed.txt",
            "bytes": len(first), "sha256": hashlib.sha256(first).hexdigest(),
        }, blob, current_blob, first


def local_object_names(root):
    return set(fixture_git(root, "cat-file", "--batch-all-objects",
                           "--batch-check=%(objectname)").decode().splitlines())


class HistoricalGitMaterializationControls(unittest.TestCase):
    def test_actual_partial_clone_fetches_the_fixed_blob_then_reads_it_offline(self):
        with actual_partial_repository() as (root, head, row, old_blob, current_blob, raw):
            before = local_object_names(root)
            self.assertNotIn(old_blob, before)
            self.assertNotIn(current_blob, before)
            report = routing._materialize_git_records(root, [row], expected_head=head)
            self.assertTrue(report["all_fixed_objects_materialized_and_read_back_offline"])
            self.assertEqual(report["head"], head)
            self.assertEqual(report["objects"], [
                {**row, "git_blob": old_blob, "git_mode": "100644", "offline_readback_equal": True}
            ])
            after = local_object_names(root)
            self.assertIn(old_blob, after)
            self.assertNotIn(current_blob, after)
            self.assertEqual(fixture_git(root, "show", row["revision"] + ":" + row["path"]), raw)
            fetches = [record for record in report["commands"] if record["lazy_fetch_permitted"]]
            self.assertEqual(len(fetches), 1)
            self.assertEqual(fetches[0]["argv"][-2:], ["show", row["revision"] + ":" + row["path"]])
            self.assertTrue(all(record["returncode"] == 0 for record in report["commands"]))

    def test_wrong_bytes_modes_paths_revisions_and_duplicate_records_are_refused(self):
        with actual_partial_repository() as (root, head, row, _, _, _):
            variants = []
            for key, wrong in (
                    ("sha256", "0" * 64), ("bytes", row["bytes"] + 1),
                    ("tree", "0" * 40), ("revision", "0" * 40),
                    ("path", "executable.py"), ("path", "../fixed.txt"),
                    ("path", "/fixed.txt"), ("path", "fixed.txt\nalias")):
                changed = copy.deepcopy(row)
                changed[key] = wrong
                variants.append([changed])
            variants.extend(([copy.deepcopy(row), copy.deepcopy(row)],
                             [{**row, "unreviewed": True}], []))
            for records in variants:
                with self.subTest(records=records), self.assertRaises(
                        (ValueError, subprocess.CalledProcessError)):
                    routing._materialize_git_records(root, records, expected_head=head)
            with self.assertRaises(ValueError):
                routing._materialize_git_records(root, [row], expected_head="0" * 40)
            self.assertEqual(fixture_git(root, "rev-parse", "HEAD").decode().strip(), head)

    def test_all_retained_controls_and_fixed_production_preparation_routes_are_present(self):
        classes = (previous.CompleteSourceScope, previous.RuntimeEnvironmentControls,
                   previous.ScopeRefusals)
        actual = [name for cls in classes
                  for name in unittest.defaultTestLoader.getTestCaseNames(cls)]
        self.assertEqual(sorted(actual), sorted(ORIGINAL_METHODS))
        self.assertEqual(len(actual), 35)
        self.assertEqual(
            unittest.defaultTestLoader.getTestCaseNames(CompleteSourceScope),
            unittest.defaultTestLoader.getTestCaseNames(previous.CompleteSourceScope))
        records = routing.historical_git_records()
        self.assertEqual(len(records), 10)
        self.assertEqual([row["path"] for row in records],
                         [*routing.ORIGINAL_WORKFLOWS, *routing.PROGRAM_IDENTITIES,
                          routing.LEGACY_SCOPE_COMPONENTS["path"], routing.LEGACY_SCOPE_NODE["path"]])
        self.assertEqual([row["revision"] for row in records],
                         [routing.previous.HISTORICAL_HEAD] * 2 + [routing.PROGRAM_HEAD] * 6
                         + [routing.LEGACY_SCOPE_COMPONENTS["revision"], routing.LEGACY_SCOPE_NODE["revision"]])
        self.assertEqual(records[-2], routing.LEGACY_SCOPE_COMPONENTS)
        self.assertEqual(records[-1], routing.LEGACY_SCOPE_NODE)
        for name in (routing.WORKFLOW, routing.DIGEST_WORKFLOW):
            actual_raw = (ROOT / name).read_bytes()
            self.assertEqual(routing.original_consumers(actual_raw, name),
                             routing.original_workflow(ROOT, name))
            jobs = historical.jobs(actual_raw)[1]
            self.assertEqual(len(jobs), 2)
            for job, body in jobs.items():
                self.assertEqual(body.count(routing.HYDRATE_STEP), 1)
                self.assertLess(body.index(routing.HYDRATE_STEP),
                                body.index("scripts/ci/join_generation_current_consumers_v48.py"
                                           if job.endswith("-join") else
                                           "scripts/ci/hia_exact_ci_inputs_current_v48_v63.py"))
        gate = historical.jobs((ROOT / current.WORKFLOW).read_bytes())[1][current.SOURCE_JOB]
        self.assertEqual(gate.count(routing.SOURCE_HYDRATE_LINE), 1)
        self.assertLess(gate.index(routing.SOURCE_HYDRATE_LINE),
                        gate.index("scripts/ci/test_hia_workflow_source_scope_v42_v63.py"))
        self.assertEqual(current.CONTROL_FILES[0], "test_hia_workflow_source_scope_v42_v63.py")
        self.assertIn("scripts/ci/test_hia_workflow_source_scope_v42_v63.py", routing.SOURCE_NAMES)
        self.assertIn("test_hia_current_execution_scope_v48_v63.py", current.CONTROL_FILES)
        self.assertNotIn("test_hia_current_execution_scope_v48.py", current.CONTROL_FILES)
        self.assertEqual(gate.count("test_hia_current_execution_scope_v48_v63"), 3)


if __name__ == "__main__":
    unittest.main()
