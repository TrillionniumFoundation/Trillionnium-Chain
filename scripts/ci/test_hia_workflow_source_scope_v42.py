#!/usr/bin/env python3
"""Actual source relations and refusal controls; no native execution is claimed."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/ci"))
import hia_current_profile_v42 as source
import hia_workflow_source_scope_v42 as historical
import hia_current_workflow_v42 as current


def steps(body):
    starts = list(re.finditer(r"(?m)^      - name: (.+)\n", body))
    return [(step[1], body[step.start():starts[index + 1].start()
                         if index + 1 < len(starts) else len(body)])
            for index, step in enumerate(starts)]


def run_steps(body):
    result = {}
    for name, step in steps(body):
        if "        run:" in step:
            if name in result:
                raise ValueError("Duplicate original step")
            result[name] = step.split("        run:", 1)[1]
    return result


def changed_file(name, raw):
    original = source.regular
    def read(root, selected):
        before, mode = original(root, selected)
        return (raw, mode) if selected == name else (before, mode)
    return patch.object(source, "regular", side_effect=read)


def changed_catalog(value):
    return changed_file(source.CATALOG, json.dumps(value).encode())


class CompleteSourceScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = current.reviewed_catalog(ROOT)

    def test_all_29_workflows_and_31_jobs_have_complete_current_coverage(self):
        observed = current.validate(ROOT)
        self.assertEqual(tuple(observed[key] for key in (
            "historical_workflows", "original_jobs", "current_native_jobs",
            "current_native_profiles", "separate_current_consumer_contexts")), (29, 31, 27, 25, 31))
        self.assertIs(observed["actual_historical_git_bytes_checked"], False)
        self.assertEqual([(row["workflow"], row["job"], row["current_profile"])
                          for row in observed["original_job_scopes"]], list(current.OBLIGATIONS))

    def test_archive_bytes_equal_their_actual_fixed_git_source(self):
        observed = current.validate(ROOT, actual_git=True)
        self.assertIs(observed["actual_historical_git_bytes_checked"], True)
        self.assertEqual(len(observed["original_job_scopes"]), 31)

    def test_historical_wrappers_are_manual_and_bind_every_genuine_job(self):
        for row in self.catalog["workflows"]:
            raw = historical.archive(ROOT, row)
            original = historical.jobs(raw)[1]
            header, routed = historical.jobs((ROOT / row["path"]).read_bytes())
            with self.subTest(workflow=row["path"]):
                self.assertIn("on:\n  workflow_dispatch:\n", header)
                self.assertNotIn("  push:", header)
                self.assertNotIn("  pull_request:", header)
                self.assertEqual(set(routed), {"historical-" + name for name in original})
                for name, body in original.items():
                    selected, _ = historical.job_scope(ROOT, row, name, raw)
                    actual = routed["historical-" + name]
                    self.assertIn("      EXPECTED_HEAD: " + selected["historical_head"] + "\n", actual)
                    self.assertIn("--job " + name + " \\\n", actual)
                    self.assertIn("--phase before", actual)
                    self.assertIn("--phase after", actual)
                    self.assertIn("if: always()", actual)
                    self.assertIn("name: historical-source-scope-", actual)

    def test_all_original_historical_native_commands_and_deadlines_are_byte_preserved(self):
        for row in self.catalog["workflows"]:
            original = historical.jobs(historical.archive(ROOT, row))[1]
            actual = historical.jobs((ROOT / row["path"]).read_bytes())[1]
            for name, body in original.items():
                with self.subTest(workflow=row["path"], job=name):
                    before, after = run_steps(body), run_steps(actual["historical-" + name])
                    self.assertEqual({key: after[key] for key in before}, before)
                    self.assertEqual(set(after) - set(before), {
                        "Bind historical scope after runner allocation",
                        "Admit genuine historical source scope",
                        "Recheck historical source scope without current qualification"})
                    self.assertEqual(re.findall(r"(?m)^    timeout-minutes: .+$", body),
                                     re.findall(r"(?m)^    timeout-minutes: .+$", actual["historical-" + name]))

    def test_historical_v41_join_uses_only_its_historical_group_artifacts(self):
        bodies = historical.jobs((ROOT / ".github/workflows/generation-current-consumers-v41.yml").read_bytes())[1]
        join = bodies["historical-current-complete-generation-v41-join"]
        self.assertIn("needs: historical-current-complete-generation-v41", join)
        self.assertIn("pattern: historical-", join)
        self.assertNotIn("needs: current-complete-generation-v41\n", join)
        self.assertIn("scripts/ci/join_generation_current_consumers_v41.py", join)
        for body in bodies.values():
            self.assertIn("      EXPECTED_HEAD: c8f1837dd06584ad3b6d4924588386e6e50cc87a", body)

    def test_v2_release_uses_the_original_rust_tree_without_changing_worker_v10(self):
        row = next(row for row in self.catalog["workflows"]
                   if row["path"].endswith("worker-persisted-v9-qualification.yml"))
        raw = historical.archive(ROOT, row)
        selected, selected_raw = historical.job_scope(ROOT, row, "complete-release-unsigned-v2", raw)
        self.assertEqual(selected, historical.RELEASE_V2_SCOPE)
        self.assertEqual(historical.jobs(selected_raw)[1]["complete-release-unsigned-v2"],
                         historical.jobs(raw)[1]["complete-release-unsigned-v2"])
        self.assertEqual(historical.git(ROOT, "rev-parse", selected["historical_head"] + ":trillionnium").decode().strip(),
                         "590c080d68b458b7cfc574ed368bb7bfc271a63c")
        worker, worker_raw = historical.job_scope(ROOT, row, "complete-worker-current-graph-v10", raw)
        self.assertEqual(worker["historical_head"], "a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c")
        self.assertEqual(worker_raw, raw)

    def test_current_jobs_keep_every_original_command_argument_and_deadline(self):
        routed = historical.jobs((ROOT / current.WORKFLOW).read_bytes())[1]
        for row in self.catalog["workflows"]:
            for name, body in historical.jobs(historical.archive(ROOT, row))[1].items():
                profile = current.original_profile(row, name)
                if profile == "current-consumers-v42":
                    continue
                spec = self.catalog["profiles"][profile]
                with self.subTest(workflow=row["path"], job=name):
                    before, after = run_steps(body), run_steps(routed[name])
                    if profile == current.WITNESS_V3_PROFILE:
                        before = {step.replace("Verify exact V41 graph", "Verify exact V42 graph"): command
                                  for step, command in before.items()}
                    if profile == current.WORKER_V12_PROFILE:
                        before = {step.replace("Check the V41 documents and new Worker source relation",
                                               "Check the V42 documents and V12 Worker source relation").replace(
                            "Prepare original Rust registry and Hepta fixed point under exact V41 inputs",
                            "Prepare original Rust registry and Hepta fixed point under exact V42 inputs"): command
                            for step, command in before.items()}
                    for step, command in before.items():
                        pattern = (r"scripts/ci/hia_exact_ci_inputs(?:_v41)?\.py" if row["path"] == current.RELEASE_V5_WORKFLOW
                                   else r"scripts/ci/hia_exact_ci_inputs_v41\.py"
                                   if profile in (current.WITNESS_V3_PROFILE, current.WORKER_V12_PROFILE)
                                   else r"scripts/ci/hia_exact_ci_inputs(?:_v32)?\.py")
                        expected = re.sub(pattern,
                                          "scripts/ci/hia_exact_ci_inputs_v49.py", command)
                        retained = spec["retained_driver"] if name != "complete-release-unsigned-v2" else "scripts/ci/hia_release_unsigned_full_v2.py"
                        if row["path"] == current.RELEASE_V5_WORKFLOW:
                            retained = "scripts/ci/hia_release_unsigned_full_v5.py"
                        expected = expected.replace(retained, spec["current_driver"])
                        expected = expected.replace("scripts/ci/test_hia_current_graph_compat_v37.py --graph-documents", "scripts/ci/test_hia_exact_ci_graph_v49.py")
                        expected = expected.replace("scripts/ci/test_generation_witness_optimized_native_stack_current_v1.py", "scripts/ci/test_generation_witness_optimized_native_stack_current_v49.py")
                        if row["path"] == current.RELEASE_V5_WORKFLOW:
                            expected = expected.replace("scripts/ci/test_hia_release_unsigned_full_v5.py", "scripts/ci/test_hia_release_unsigned_current_v49.py")
                            expected = expected.replace("scripts/ci/test_hia_exact_ci_graph_v41.py", "scripts/ci/test_hia_exact_ci_graph_v49.py")
                        else:
                            expected = expected.replace("scripts/ci/test_hia_release_unsigned_full_v4.py", "scripts/ci/test_hia_release_unsigned_current_v49.py")
                        if profile == current.WITNESS_V3_PROFILE:
                            expected = expected.replace("scripts/ci/test_hia_exact_ci_graph_v41.py", "scripts/ci/test_hia_exact_ci_graph_v49.py")
                            expected = expected.replace("scripts/ci/test_generation_witness_owned_transport_current_v2.py", "scripts/ci/test_generation_witness_owned_transport_current_v49.py")
                            expected = expected.replace("TRNM_V41_GRAPH_TEST_BASELINE", "TRNM_V42_GRAPH_TEST_BASELINE")
                        if profile == current.WORKER_V12_PROFILE:
                            expected = expected.replace("scripts/ci/test_hia_exact_ci_graph_v41.py", "scripts/ci/test_hia_exact_ci_graph_v49.py")
                            expected = expected.replace("scripts/ci/test_worker_current_graph_v11.py", "scripts/ci/test_worker_current_graph_v49.py")
                        self.assertEqual(after[step], expected)
                    self.assertEqual(set(after) - set(before), {
                        "Admit explicit current and historical source coverage",
                        "Recheck explicit current and historical source coverage"})
                    self.assertEqual(re.findall(r"(?m)^    timeout-minutes: .+$", body),
                                     re.findall(r"(?m)^    timeout-minutes: .+$", routed[name]))
                    self.assertIn("    needs: " + current.SOURCE_JOB + "\n", routed[name])

    def test_current_donor_reference_and_compiler_checkouts_are_unchanged(self):
        routed = historical.jobs((ROOT / current.WORKFLOW).read_bytes())[1]
        for row in self.catalog["workflows"]:
            for name, body in historical.jobs(historical.archive(ROOT, row))[1].items():
                if current.original_profile(row, name) == "current-consumers-v42":
                    continue
                actual = dict(steps(routed[name]))
                for step, original in steps(body):
                    if "        uses: actions/checkout@" in original and "          path: chain\n" not in original:
                        with self.subTest(job=name, checkout=step):
                            self.assertEqual(actual[step], original)
                producer = [value for _, value in steps(routed[name]) if "          path: chain\n" in value]
                self.assertEqual(len(producer), 1)
                self.assertIn("          fetch-depth: 0\n", producer[0])
                self.assertNotIn("sparse-checkout:", producer[0])

    def test_v39_extra_native_obligations_remain_a_separate_current_job(self):
        body = historical.jobs((ROOT / current.WORKFLOW).read_bytes())[1]["native-generation-verify-v39"]
        for item in ("a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c", "80d569af0eda35f49c05a4425e9db5c9a8ce4be3",
                     "Build the original pinned static OpenSSL 3.5.9 provider", "bash scripts/ci/prepare_pq_provider.sh",
                     '--pq-provider "$EVIDENCE/pq-provider/provider.json"',
                     "scripts/ci/run_current_profile_v49_generation_verify_consumer_v39.py",
                     "hia/platform/generation_streaming_local_mutation_v33/authoring/generate.py"):
            self.assertIn(item, body)
        self.assertNotIn("run_generation_current_consumers_v42.py", body)
        self.assertNotIn("run_generation_current_consumers_v45.py", body)
        self.assertNotIn("run_generation_current_consumers_v49.py", body)

    def test_the_three_current_release_jobs_remain_separate(self):
        bodies = historical.jobs((ROOT / current.WORKFLOW).read_bytes())[1]
        for name in ("current-release-unsigned-current-graph-v4", "complete-release-unsigned-v2",
                     "current-release-unsigned-current-graph-v5"):
            self.assertIn("scripts/ci/run_current_profile_v49_release_unsigned_current_v6.py", bodies[name])
            self.assertIn("d7624f818394c5d365f5d610dbd125396aa3cf7d", bodies[name])
            self.assertIn("timeout-minutes: 240", bodies[name])
        self.assertNotIn("scripts/ci/hia_release_unsigned_full_v2.py", bodies["complete-release-unsigned-v2"])

    def test_full_31_context_commands_and_groups_keep_only_explicit_v49_routes_and_evidence(self):
        original = historical.jobs((ROOT / current.CONSUMER_ARCHIVE).read_bytes())[1]
        actual = historical.jobs((ROOT / current.CONSUMER_WORKFLOW).read_bytes())[1]
        def routed(value):
            return (value.replace("scripts/ci/hia_exact_ci_inputs_v42.py",
                                  "scripts/ci/hia_exact_ci_inputs_v49.py")
                         .replace("scripts/ci/run_generation_current_consumers_v42.py",
                                  "scripts/ci/run_generation_current_consumers_v49.py")
                         .replace("scripts/ci/join_generation_current_consumers_v42.py",
                                  "scripts/ci/join_generation_current_consumers_v49.py")
                         .replace("gc42-", "gc49-")
                         .replace("generation-current-consumers-v42-", "generation-current-consumers-v49-")
                         .replace("no V42 native qualification", "no V49 native qualification"))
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

    def test_all_three_current_routes_cover_the_entire_former_trigger_union(self):
        for name in (current.WORKFLOW, current.CONSUMER_WORKFLOW, current.DIGEST_WORKFLOW):
            header = historical.jobs((ROOT / name).read_bytes())[0]
            self.assertIn("on:\n  workflow_dispatch:\n  push:\n    branches: [feature/chain-hia-native]\n", header)
            self.assertNotIn("paths:", header)
            self.assertNotIn("paths-ignore:", header)
            self.assertIn("cancel-in-progress: false", header)
            self.assertIn("contents: read", header)


    def test_published_previous_current_routes_are_exact_git_bytes_and_source_only(self):
        manifest = current.routing_history(ROOT, actual_git=True)
        self.assertEqual(len(manifest["files"]), 10)
        self.assertIs(manifest["historical_execution_qualifies_current"], False)
        for original, record in manifest["files"].items():
            self.assertEqual((ROOT / record["archive"]).read_bytes(),
                             historical.git(ROOT, "show", current.ROUTING_HISTORY_HEAD + ":" + original))
            self.assertIn(record["archive"], current.source_names(ROOT))

    def test_third_current_route_preserves_both_jobs_all_groups_deadlines_and_failures(self):
        actual = (ROOT / current.DIGEST_WORKFLOW).read_bytes()
        self.assertEqual(actual, current.current_digests(ROOT))
        jobs = historical.jobs(actual)[1]
        self.assertEqual(set(jobs), {"current-recovery-digests-v47", "current-recovery-digests-v47-join"})
        group, join = jobs["current-recovery-digests-v47"], jobs["current-recovery-digests-v47-join"]
        self.assertIn("timeout-minutes: 360", group)
        self.assertIn("timeout-minutes: 90", join)
        self.assertIn("scripts/ci/run_generation_current_consumers_v49.py", group)
        self.assertIn("scripts/ci/join_generation_current_consumers_v49.py", join)
        self.assertEqual(group.count("scripts/ci/test_hia_current_execution_scope_v49.py -v"), 2)
        self.assertIn(current.current_source_step(phase="before"), group)
        self.assertIn(current.current_source_step(phase="after"), group)
        for part in "abcde":
            self.assertIn("- group: part-" + part, group)
            self.assertIn("gc49-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT-" + part + ".tar.gz", join)
        self.assertNotIn("--context ", group)
        self.assertIn("if: always()", group)
        self.assertIn("if: always()", join)
        self.assertIn("if-no-files-found: error", group)
        self.assertIn("if-no-files-found: error", join)

    def test_current_registry_migration_uses_complete_genuine_previous_objects(self):
        migration = current.current_source_migration(ROOT, actual_git=True)
        self.assertEqual(migration["previous_component_count"], 742)
        self.assertEqual(migration["current_component_count"], 747)
        self.assertEqual(len(migration["added_components"]), 5)
        self.assertIs(migration["historical_execution_qualifies_current"], False)
        self.assertIs(migration["native_execution_performed"], False)
        self.assertEqual(current.validate(ROOT)["current_execution_namespace"], "v49")

    def test_third_route_and_history_mutations_are_refused(self):
        raw = (ROOT / current.DIGEST_WORKFLOW).read_bytes()
        for old, new in ((b"run_generation_current_consumers_v49.py", b"run_generation_current_consumers_v47.py"),
                         (b"join_generation_current_consumers_v49.py", b"join_generation_current_consumers_v47.py"),
                         (b"gc49-", b"gc47-"), (b"--group ", b"--context "),
                         (b"timeout-minutes: 360", b"timeout-minutes: 35"),
                         (b"          - group: part-e\n            short: e\n", b""),
                         (b"        if: always()\n", b"")):
            changed = raw.replace(old, new, 1)
            self.assertNotEqual(changed, raw)
            with changed_file(current.DIGEST_WORKFLOW, changed), self.assertRaises(ValueError):
                current.validate(ROOT)
        for name in (source.ROUTING_HISTORY, *source.ROUTING_HISTORY_FILES):
            with self.subTest(name=name), changed_file(name, (ROOT / name).read_bytes() + b"\n"), self.assertRaises(ValueError):
                current.routing_history(ROOT)

    def test_current_source_gate_preserves_the_original_complete_repository_gate(self):
        body = historical.jobs((ROOT / current.WORKFLOW).read_bytes())[1][current.SOURCE_JOB]
        for name in current.CONTROL_FILES:
            self.assertIn("python3 -B scripts/ci/" + name + " -v", body)
        self.assertIn("python3 -B scripts/ci/check_repository.py", body)
        for forbidden in ("sparse-checkout:", "continue-on-error", "|| true"):
            self.assertNotIn(forbidden, body)
        self.assertIn("if: always()", body)

    def test_every_actual_adapter_input_includes_the_new_scope_authority(self):
        for name, profile in self.catalog["profiles"].items():
            if "retained_driver" in profile:
                names = source.source_files(name, ROOT)
                for required in (current.HELPER, historical.HELPER, current.WORKFLOW,
                                 current.CONSUMER_WORKFLOW, current.DIGEST_WORKFLOW, current.CONSUMER_ARCHIVE,
                                 source.ROUTING_HISTORY, *source.ROUTING_HISTORY_FILES):
                    with self.subTest(profile=name, required=required):
                        self.assertIn(required, names)
        self.assertIn(historical.RELEASE_V2_SCOPE["archive"], source.source_files("release-unsigned-current-v6", ROOT))


class RuntimeEnvironmentControls(unittest.TestCase):
    @staticmethod
    def workflow(environment, step="        run: echo ready\n"):
        return ("name: Job environment control\non: workflow_dispatch\njobs:\n"
                "  checked:\n    runs-on: ubuntu-24.04\n" + environment
                + "    steps:\n      - name: Actual runner step\n" + step).encode()

    def test_all_runtime_paths_are_bound_in_steps_after_runner_allocation(self):
        catalog = current.reviewed_catalog(ROOT)
        count = 0
        for row in catalog["workflows"]:
            raw = (ROOT / row["path"]).read_bytes()
            historical.validate_job_env_contexts(raw)
            for name, body in historical.jobs(raw)[1].items():
                with self.subTest(workflow=row["path"], job=name):
                    selected = steps(body)
                    self.assertEqual(selected[0][0], "Bind historical scope after runner allocation")
                    self.assertIn('"$RUNNER_TEMP" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" >> "$GITHUB_ENV"', selected[0][1])
                    self.assertIn("working-directory: ${{ github.workspace }}", selected[0][1])
                    self.assertNotIn("HISTORICAL_SCOPE:", body.split("    steps:\n", 1)[0])
                    self.assertIn("-" + name.removeprefix("historical-") + "\\n'", selected[0][1])
                    count += 1
        self.assertEqual(count, 31)
        raw = (ROOT / current.WORKFLOW).read_bytes()
        historical.validate_job_env_contexts(raw)
        body = historical.jobs(raw)[1][current.SOURCE_JOB]
        self.assertEqual(steps(body)[0][0], "Bind current source evidence after runner allocation")
        self.assertNotIn("EVIDENCE:", body.split("    steps:\n", 1)[0])

    def test_runtime_binding_steps_execute_with_space_containing_runner_paths(self):
        catalog = current.reviewed_catalog(ROOT)
        row = catalog["workflows"][-1]
        historical_name, historical_body = next(iter(historical.jobs((ROOT / row["path"]).read_bytes())[1].items()))
        current_body = historical.jobs((ROOT / current.WORKFLOW).read_bytes())[1][current.SOURCE_JOB]
        with tempfile.TemporaryDirectory(prefix="trnm runtime env ") as directory:
            root = Path(directory)
            runner = root / "runner temp with spaces"
            runner.mkdir()
            for label, body, key, suffix in (
                ("historical", historical_body, "HISTORICAL_SCOPE", "historical-scope-123-4-" + historical_name.removeprefix("historical-")),
                ("current", current_body, "EVIDENCE", "current-v42-source-123-4")):
                env_file = root / (label + "-github-env.txt")
                script = textwrap.dedent(steps(body)[0][1].split("        run: |\n", 1)[1])
                process = subprocess.run(["/bin/bash", "-c", script], cwd=root,
                    env={"PATH": "/usr/bin:/bin", "RUNNER_TEMP": str(runner),
                         "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "4", "GITHUB_ENV": str(env_file)},
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=10)
                self.assertEqual(process.stdout, b"")
                self.assertEqual(env_file.read_text(), key + "=" + str(runner / suffix) + "\n")

    def test_allowed_job_contexts_and_runner_step_contexts_remain_distinct(self):
        environment = "    env:\n" + "".join(
            "      VALUE_" + str(index) + ": ${{ " + expression + " }}\n"
            for index, expression in enumerate(("github.sha", "needs.prepare.outputs.head", "strategy.job-index",
                "matrix['group']", "vars.SOURCE", "secrets.PREPARE", "inputs.source", "toJSON(github)",
                "format('runner.temp {0}', github.run_id)", "true && 'runner' || null")))
        raw = self.workflow(environment, "        env:\n          STEP_TEMP: ${{ runner.temp }}\n"
                            "        run: echo '${{ steps.prepare.outputs.path }} ${{ env.STEP_TEMP }}'\n")
        self.assertEqual(historical.validate_job_env_contexts(raw), 1)

    def test_unavailable_job_env_contexts_and_special_functions_are_refused(self):
        for expression in ("runner.temp", "runner['temp']", "runner . temp", "toJSON(runner)", "RUNNER.temp",
                           "env.EVIDENCE", "steps.prepare.outputs.path", "job.status", "jobs.other.outputs.path",
                           "unknown.path", "format('{0}', runner.temp)", "hashFiles('*.rs')", "success()"):
            for environment in ("    env:\n      EVIDENCE: ${{ " + expression + " }}\n",
                                "    env: { EVIDENCE: \"${{ " + expression + " }}\" }\n",
                                "    env:\n      EVIDENCE: >-\n        ${{ " + expression + " }}\n"):
                with self.subTest(expression=expression, environment=environment), self.assertRaisesRegex(ValueError, "Unavailable job-level env"):
                    historical.validate_job_env_contexts(self.workflow(environment))
        for environment in ("    env:\n      EVIDENCE: ${{ runner.temp\n",
                            "    env:\n      A: one\n    env:\n      B: two\n"):
            with self.assertRaises(ValueError):
                historical.validate_job_env_contexts(self.workflow(environment))

    def test_actual_current_and_historical_readers_refuse_illegal_job_env_context(self):
        catalog = current.reviewed_catalog(ROOT)
        for name in (current.WORKFLOW, current.CONSUMER_WORKFLOW, *(row["path"] for row in catalog["workflows"])):
            raw = (ROOT / name).read_bytes()
            changed = raw.replace(b"    env:\n", b"    env:\n      INVALID_RUNNER_TEMP: ${{ runner.temp }}\n", 1)
            self.assertNotEqual(raw, changed)
            with self.subTest(workflow=name), changed_file(name, changed), self.assertRaisesRegex(ValueError, "Unavailable job-level env context"):
                current.validate(ROOT)

    def test_missing_or_late_runtime_binding_cannot_pass_exact_workflow_admission(self):
        catalog = current.reviewed_catalog(ROOT)
        for name, job in ((current.WORKFLOW, current.SOURCE_JOB),
                          (current.WORKER_V11_WORKFLOW, "historical-complete-worker-current-v41")):
            raw = (ROOT / name).read_bytes()
            body = historical.jobs(raw)[1][job]
            runtime = steps(body)[0][1].encode()
            for changed in (raw.replace(runtime, b"", 1),
                            raw.replace(runtime, b"", 1) + runtime):
                with self.subTest(workflow=name), changed_file(name, changed), self.assertRaises(ValueError):
                    current.validate(ROOT)


class ScopeRefusals(unittest.TestCase):
    def setUp(self):
        self.catalog = current.reviewed_catalog(ROOT)

    def test_missing_reordered_or_duplicated_original_workflow_is_refused(self):
        for change in (lambda rows: rows.pop(), lambda rows: rows.reverse(),
                       lambda rows: rows.__setitem__(1, rows[0])):
            value = copy.deepcopy(self.catalog)
            change(value["workflows"])
            with changed_catalog(value), self.assertRaises(ValueError):
                current.reviewed_catalog(ROOT)

    def test_even_another_genuine_anchor_cannot_relabel_a_fixed_source(self):
        value = copy.deepcopy(self.catalog)
        value["workflows"][0]["historical_head"] = historical.ANCHORS[0]
        with changed_catalog(value), self.assertRaises(ValueError):
            current.reviewed_catalog(ROOT)

    def test_missing_relabelled_or_extra_current_profile_is_refused(self):
        for key in ("current_profiles", "historical_blob"):
            value = copy.deepcopy(self.catalog)
            value["workflows"][0][key] = [] if key == "current_profiles" else "0" * 40
            with self.subTest(key=key), changed_catalog(value), self.assertRaises(ValueError):
                current.reviewed_catalog(ROOT)
        value = copy.deepcopy(self.catalog)
        del value["profiles"]["generation-verify-consumer-v39"]
        with changed_catalog(value), self.assertRaises(ValueError):
            current.reviewed_catalog(ROOT)
        value = copy.deepcopy(self.catalog)
        value["profiles"]["unreviewed-profile"] = {}
        with changed_catalog(value), self.assertRaises(ValueError):
            current.reviewed_catalog(ROOT)

    def test_missing_or_projected_v2_per_job_source_is_refused(self):
        for replacement in ({}, None, {"complete-release-unsigned-v2": {
                **historical.RELEASE_V2_SCOPE, "historical_head": historical.ANCHORS[0]}}):
            value = copy.deepcopy(self.catalog)
            row = next(row for row in value["workflows"]
                       if row["path"].endswith("worker-persisted-v9-qualification.yml"))
            row["historical_job_scopes"] = replacement
            with changed_catalog(value), self.assertRaises(ValueError):
                current.reviewed_catalog(ROOT)

    def test_consumer_profile_cannot_describe_an_older_or_scoped_route(self):
        for key, replacement in (("current_driver", "scripts/ci/run_generation_current_consumers_v41.py"),
                                  ("current_workflow", current.WORKFLOW),
                                  ("scope", "selfhost-payment")):
            value = copy.deepcopy(self.catalog)
            value["profiles"]["current-consumers-v42"][key] = replacement
            with self.subTest(key=key), changed_catalog(value), self.assertRaises(ValueError):
                current.reviewed_catalog(ROOT)
        for key, replacement in (("current_workflow", current.CONSUMER_WORKFLOW),
                                  ("require_original_native_profile_and_commands", 1),
                                  ("require_original_native_profile_and_commands", "true")):
            value = copy.deepcopy(self.catalog)
            value["profiles"]["generation-verify-consumer-v39"][key] = replacement
            with self.subTest(key=key), changed_catalog(value), self.assertRaises(ValueError):
                current.reviewed_catalog(ROOT)

    def test_changed_archive_and_same_length_replacement_are_refused(self):
        for row in self.catalog["workflows"]:
            raw = (ROOT / row["archive"]).read_bytes()
            with self.subTest(archive=row["archive"]), changed_file(row["archive"], b"x" + raw[1:]), self.assertRaises(ValueError):
                current.reviewed_catalog(ROOT)

    def test_changed_v2_archive_is_refused(self):
        name = historical.RELEASE_V2_SCOPE["archive"]
        with changed_file(name, (ROOT / name).read_bytes() + b"\n"), self.assertRaises(ValueError):
            current.reviewed_catalog(ROOT)

    def test_omitted_native_command_profile_deadline_or_failure_archive_is_refused(self):
        raw = (ROOT / current.WORKFLOW).read_bytes()
        for old, new in (
            (b"bash scripts/ci/prepare_pq_provider.sh", b"true"),
            (b"timeout-minutes: 180", b"timeout-minutes: 1"),
            (b"scripts/ci/hia_exact_ci_inputs_v49.py archive", b"scripts/ci/no_archive.py archive"),
            (b"scripts/ci/run_current_profile_v49_generation_verify_consumer_v39.py", b"scripts/ci/run_generation_verify_consumer_v39.py"),
            (b"scripts/ci/run_current_profile_v49_generation_checked_bulk_consumer_v37.py", b"scripts/ci/run_current_profile_v42_generation_checked_bulk_consumer_v37.py"),
            (b"    needs: source-and-archive-current-v42\n", b"")):
            changed = raw.replace(old, new, 1)
            self.assertNotEqual(changed, raw)
            with changed_file(current.WORKFLOW, changed), self.assertRaises(ValueError):
                current.validate(ROOT)

    def test_scoped_consumer_or_narrow_trigger_cannot_replace_full_current_coverage(self):
        raw = (ROOT / current.CONSUMER_WORKFLOW).read_bytes()
        for old, new in (
            (b"scripts/ci/run_generation_current_consumers_v49.py", b"scripts/ci/run_generation_current_consumers_v45.py"),
            (b"scripts/ci/join_generation_current_consumers_v49.py", b"scripts/ci/join_generation_current_consumers_v45.py"),
            (b"--group ", b"--context "),
            (b"    branches: [feature/chain-hia-native]\n", b"    branches: [feature/chain-hia-native]\n    paths: [README.md]\n"),
            (b"          - group: part-e\n            short: e\n", b"")):
            changed = raw.replace(old, new, 1)
            self.assertNotEqual(changed, raw)
            with changed_file(current.CONSUMER_WORKFLOW, changed), self.assertRaises(ValueError):
                current.validate(ROOT)

    def test_automatic_historical_wrapper_or_current_head_projection_is_refused(self):
        row = self.catalog["workflows"][0]
        raw = (ROOT / row["path"]).read_bytes()
        for old, new in ((b"  workflow_dispatch:\n", b"  workflow_dispatch:\n  push:\n"),
                         (row["historical_head"].encode(), b"f" * 40)):
            with changed_file(row["path"], raw.replace(old, new, 1)), self.assertRaises(ValueError):
                current.validate(ROOT)

    def test_source_intervals_refuse_missing_failed_promoted_and_coerced_receipts(self):
        after = {"head": "a" * 40, "coverage": {"original_jobs": 28, "actual_historical_git_bytes_checked": True}}
        pairs = ((current.previous_scope, current.SCHEMA,
                  ("native_execution_performed", "historical_results_qualify_current",
                   "current_native_profiles_qualified", "current_31_contexts_qualified", "whole_chain_native",
                   "production_activation")),
                 (historical.previous_scope, "trnm.historical-workflow-source-scope.v42",
                  ("current_source_qualified", "historical_native_execution_claimed", "old_results_promoted",
                   "production_activation")))
        for reader, schema, flags in pairs:
            before = {"schema": schema, "status": "PASS", "phase": "before", "source": after,
                      **{name: False for name in flags}}
            reader(before, after)
            for key in before:
                value = dict(before)
                del value[key]
                with self.subTest(reader=reader.__module__, missing=key), self.assertRaises(ValueError):
                    reader(value, after)
            for key in flags:
                for value in (True, 0, 1, "false", None):
                    with self.subTest(reader=reader.__module__, flag=key, value=value), self.assertRaises(ValueError):
                        reader({**before, key: value}, after)
            for key, value in (("status", "FAIL"), ("phase", "after"), ("schema", "trnm.historical-unscoped")):
                with self.assertRaises(ValueError):
                    reader({**before, key: value}, after)
            for key, value in (("original_jobs", 28.0), ("actual_historical_git_bytes_checked", 1)):
                coerced = copy.deepcopy(after)
                coerced["coverage"][key] = value
                with self.assertRaises(ValueError):
                    reader({**before, "source": coerced}, after)

    def test_current_snapshot_refuses_foreign_root_and_uncommitted_projection(self):
        with self.assertRaises(ValueError):
            current.snapshot(ROOT.parent, "a" * 40)
        head = historical.git(ROOT, "rev-parse", "HEAD").decode().strip()
        with patch.object(historical, "git", side_effect=((head + "\n").encode(),
                          b" M trillionnium/Cargo.lock\n")), self.assertRaises(ValueError):
            current.snapshot(ROOT, head)


if __name__ == "__main__":
    unittest.main()
