#!/usr/bin/env python3
"""Execute the real SARIF readback on control files, never a CodeQL qualification.

The workflow must retain parseable original files and exact-source receipts
without hiding analysis or source failures. These local controls do not run CodeQL or GitHub
Actions, produce a substitute SARIF, or qualify a remote security check.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/codeql-real-exact-source.yml"
EXPORT_WORKFLOW = ROOT / ".github/workflows/codeql-analysis-export.yml"
VALIDATION_WORKFLOW = ROOT / ".github/workflows/codeql-exporter-pr-validation.yml"


def step(text, name):
    return text.split(f"      - name: {name}\n", 1)[1].split("\n      - name:", 1)[0]


def field(text, key):
    return re.search(rf"^          {re.escape(key)}: (.+)$", text, re.MULTILINE).group(1)


def shell_script(workflow, name, source="head"):
    script = step(workflow, name).split("        run: |\n", 1)[1]
    script = "\n".join(line[10:] for line in script.splitlines()) + "\n"
    return script.replace("${{ matrix.language }}", "python").replace("${{ matrix.source }}", source)


class CodeqlRetentionTests(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text(encoding="utf-8")
        self.verify = step(self.workflow, "Verify generated SARIF is present and parseable")
        self.script = shell_script(self.workflow, "Verify generated SARIF is present and parseable")

    def readback(self, directory):
        return subprocess.run(
            ["bash", "-c", self.script],
            env=dict(os.environ, SARIF_DIR=str(directory)),
            capture_output=True, text=True, check=False,
        )

    def require_pr_source_contract(self, workflow, exporter, validation):
        # Read the literal event mapping, refusing any PR branch/path/type filter.
        # No event or job is dispatched by these local workflow controls.
        for text, expected_events in ((workflow, {"push", "pull_request"}),
                                      (exporter, {"workflow_dispatch", "workflow_run"}),
                                      (validation, {"pull_request"})):
            self.assertNotIn("pull_request_target", text)
            sections = re.findall(r"^on:\n(.*?)(?=^\S|\Z)", text, re.MULTILINE | re.DOTALL)
            self.assertEqual(len(sections), 1)
            events = list(re.finditer(r"^  ([a-z_]+):[^\n]*", sections[0], re.MULTILINE))
            self.assertEqual(len(events), len(expected_events))
            self.assertEqual({event.group(1) for event in events}, expected_events)
            if "pull_request" in expected_events:
                index = next(i for i, event in enumerate(events) if event.group(1) == "pull_request")
                self.assertEqual(events[index].group(0), "  pull_request:")
                end = events[index + 1].start() if index + 1 < len(events) else len(sections[0])
                body = sections[0][events[index].end():end]
                self.assertEqual([line for line in body.splitlines()
                                  if line.strip() and not line.lstrip().startswith("#")], [])
        guard = ("    if: github.event_name != 'pull_request' || "
                 "github.event.pull_request.head.repo.full_name == github.repository\n")
        self.assertEqual(workflow.count(guard), 1)
        checkout = step(workflow, "Checkout exact event source")
        source = ("${{ matrix.source == 'head' && github.event_name == 'pull_request' && "
                  "github.event.pull_request.head.sha || github.sha }}")
        self.assertEqual(field(checkout, "ref"), source)
        self.assertEqual(field(checkout, "persist-credentials"), "false")
        for name in ("Refuse any other source identity", "Recheck exact source after analysis"):
            self.assertEqual(field(step(workflow, name), "EXPECTED_SOURCE_SHA"), source)
        analyze = step(workflow, "Generate local exact-source SARIF for exact source SHA")
        self.assertEqual(field(analyze, "upload"), "never")
        self.assertEqual(field(analyze, "ref"), "${{ github.event_name == 'pull_request' && "
                         "matrix.source == 'head' && format('refs/pull/{0}/head', "
                         "github.event.pull_request.number) || github.ref }}")
        self.assertEqual(field(analyze, "sha"), "${{ github.event_name == 'pull_request' && "
                         "matrix.source == 'head' && github.event.pull_request.head.sha || github.sha }}")

    def require_local_only_permissions(self, workflow):
        sections = re.findall(r"^    permissions:\n((?:      [^\n]*\n)+)",
                              workflow, re.MULTILINE)
        self.assertEqual(len(sections), 1)
        pairs = re.findall(r"^      ([a-z-]+): ([^\n]+)$",
                           sections[0], re.MULTILINE)
        self.assertEqual(len(pairs), 3)
        self.assertEqual(dict(pairs), {
            "contents": "read", "actions": "read", "security-events": "read",
        })
        analyze = step(workflow, "Generate local exact-source SARIF for exact source SHA")
        self.assertEqual(re.findall(r"^          upload: (.+)$", analyze, re.MULTILINE),
                         ["never"])
        # The pinned action defaults database upload on independently of SARIF upload.
        self.assertEqual(re.findall(r"^          upload-database: (.+)$",
                                    analyze, re.MULTILINE), ["false"])

    def test_local_analysis_keeps_read_only_status_access_and_disables_database_upload(self):
        self.require_local_only_permissions(self.workflow)

    def test_write_permissions_or_implicit_database_upload_are_refused(self):
        changes = [
            ("      security-events: read\n", "      security-events: write\n"),
            ("      security-events: read\n", ""),
            ("      actions: read\n", "      actions: write\n"),
            ("          upload: never\n", "          upload: always\n"),
            ("          upload-database: false\n", "          upload-database: true\n"),
            ("          upload-database: false\n", ""),
            ("          upload-database: false\n",
             "          upload-database: false\n          upload-database: true\n"),
        ]
        for old, new in changes:
            with self.subTest(replacement=new):
                self.assertIn(old, self.workflow)
                with self.assertRaises(AssertionError):
                    self.require_local_only_permissions(self.workflow.replace(old, new, 1))

    def test_local_sarif_covers_exporter_pr_scope_with_immutable_same_repository_sources(self):
        self.require_pr_source_contract(self.workflow, EXPORT_WORKFLOW.read_text(encoding="utf-8"),
                                        VALIDATION_WORKFLOW.read_text(encoding="utf-8"))

    def require_validation_contract(self, validation):
        # A PR candidate is tested only inside a PR-only, read-only workflow.
        # The privileged consumer is not another job in this trust domain.
        sections = re.findall(r"^on:\n(.*?)(?=^\S|\Z)", validation, re.MULTILINE | re.DOTALL)
        self.assertEqual(sections, ["  pull_request:\n"])
        self.assertEqual(re.findall(r"^  ([a-z-]+): ([^\n]+)$",
                                    validation.split("permissions:\n", 1)[1].split("#", 1)[0],
                                    re.MULTILINE), [("contents", "read")])
        self.assertEqual(re.findall(r"^  ([a-z-]+):\n", validation.split("jobs:\n", 1)[1],
                                    re.MULTILINE), ["validate-exporter"])
        self.assertEqual(re.findall(r"^    if: (.+)$", validation, re.MULTILINE), [
            "github.event_name == 'pull_request' && github.event.pull_request.head.repo.full_name == github.repository"])
        self.assertEqual(re.findall(r"^    permissions:\n((?:      [^\n]*\n)+)",
                                    validation, re.MULTILINE), ["      contents: read\n"])
        self.require_no_export_cache_capability(validation)
        self.assertNotIn("GITHUB_TOKEN", validation)
        self.assertNotIn("scripts/export_codeql_analysis.py", validation)
        self.assertNotIn("actions/cache", validation)
        self.assertNotIn("download-artifact", validation)
        self.assertNotIn("continue-on-error", validation)
        self.assertNotIn("workflow_dispatch", validation)
        self.assertNotIn("workflow_run", validation)
        self.assertEqual(re.findall(r"^      EXPORTER_HEAD: (.+)$", validation, re.MULTILINE),
                         ["${{ github.event.pull_request.head.sha }}"])
        checkout = step(validation, "Checkout the exact candidate for offline exporter controls")
        self.assertEqual(field(checkout, "ref"), "${{ env.EXPORTER_HEAD }}")
        self.assertEqual(field(checkout, "fetch-depth"), "0")
        self.assertEqual(field(checkout, "persist-credentials"), "false")
        before = step(validation, "Validate candidate exporter without an API token")
        after = step(validation, "Verify unchanged candidate exporter source")
        for command in ('python3 scripts/ci/verify_ci_source.py --kind head --expected-head "$EXPORTER_HEAD"',
                        'bash scripts/project-preflight.sh --audit',
                        'python3 scripts/test_export_codeql_analysis.py',
                        'python3 scripts/ci/test_codeql_retention.py'):
            self.assertEqual(before.count(command), 1)
        self.assertIn("        if: always()\n", after)
        self.assertIn('python3 scripts/ci/verify_ci_source.py --kind head --expected-head "$EXPORTER_HEAD"', after)

    def require_export_completion_contract(self, exporter):
        sections = re.findall(r"^on:\n(.*?)(?=^\S|\Z)", exporter, re.MULTILINE | re.DOTALL)
        self.assertEqual(len(sections), 1)
        self.assertEqual(re.findall(r"^  ([a-z_]+):[^\n]*", sections[0], re.MULTILINE),
                         ["workflow_run", "workflow_dispatch"])
        self.assertEqual(re.findall(r"^  ([a-z-]+):\n", exporter.split("jobs:\n", 1)[1],
                                    re.MULTILINE), ["export"])
        self.assertNotIn("validate-exporter", exporter)
        event = re.search(r"^  workflow_run:\n(.*?)(?=^  [a-z_]+:|^\S)", exporter,
                          re.MULTILINE | re.DOTALL).group(1)
        self.assertEqual(event, "    workflows: [CodeQL]\n    types: [completed]\n")
        permissions = re.search(r"^permissions:\n(.*?)(?=^\S)", exporter,
                                re.MULTILINE | re.DOTALL).group(1)
        self.assertEqual(permissions, "  contents: read\n  security-events: read\n"
                         "  checks: read\n  pull-requests: read\n")
        self.require_no_export_cache_capability(exporter)
        self.assertRegex(exporter, r"      head_sha:\n        description: [^\n]+\n"
                         r"        required: true\n        type: string\n")
        consumer = exporter.split("  export:\n", 1)[1]
        self.assertEqual(re.findall(r"^    if: (.+)$", consumer, re.MULTILINE), [
            "github.repository == 'TrillionniumFoundation/Trillionnium-Chain' "
            "&& github.event.repository.default_branch == 'main' "
            "&& github.ref == 'refs/heads/main' && github.ref_protected == true "
            "&& (github.event_name == 'workflow_dispatch' || (github.event_name == 'workflow_run' "
            "&& github.event.workflow_run.path == 'dynamic/github-code-scanning/codeql' "
            "&& github.event.workflow_run.event == 'dynamic' "
            "&& github.event.workflow_run.head_repository.full_name == github.repository "
            "&& startsWith(github.event.workflow_run.head_branch, 'refs/pull/') "
            "&& endsWith(github.event.workflow_run.head_branch, '/head')))"])
        self.assertEqual(re.findall(r"^      EXPORTER_HEAD: (.+)$", consumer, re.MULTILINE),
                         ["${{ github.sha }}"])
        checkout = step(consumer, "Checkout the immutable exporter source")
        self.assertEqual(re.findall(r"^          repository: (.+)$", checkout, re.MULTILINE),
                         ["TrillionniumFoundation/Trillionnium-Chain"])
        self.assertEqual(re.findall(r"^          ref: (.+)$", checkout, re.MULTILINE),
                         ["refs/heads/main"])
        self.assertEqual(field(checkout, "fetch-depth"), "0")
        self.assertEqual(field(checkout, "persist-credentials"), "false")
        self.assertNotIn("download-artifact", consumer)
        self.assertNotIn("actions/cache", consumer)
        self.assertNotIn("continue-on-error", consumer)
        self.assertEqual(re.findall(r"^    timeout-minutes: (.+)$", consumer, re.MULTILINE), ["30"])
        export_step = step(consumer, "Export exact PR analyses with the existing read-only token")
        self.assertTrue(export_step.endswith('--wait-seconds 1200 --poll-seconds 30'))
        self.assertNotRegex(export_step, r"(?m)^        if:")
        head_check = '          test "$(git rev-parse --verify HEAD)" = "$EXPORTER_HEAD"\n'
        for name in ("Verify exporter source before reading existing analyses",
                     "Export exact PR analyses with the existing read-only token",
                     "Verify unchanged exporter source"):
            body = step(consumer, name).split("        run: |\n", 1)[1]
            self.assertTrue(body.startswith("          set -euo pipefail\n" + head_check))
            self.assertEqual(body.count(head_check), 1)
        self.assertEqual(consumer.count("GITHUB_TOKEN:"), 1)
        for name in ("Verify unchanged exporter source", "Hash all available evidence, including failures",
                     "Preserve metadata, API SARIF subsets and partial failures"):
            self.assertIn("        if: always()\n", step(consumer, name))

    def test_export_wait_starts_after_managed_analysis_and_runs_trusted_consumer_only(self):
        exporter = EXPORT_WORKFLOW.read_text(encoding="utf-8")
        self.require_export_completion_contract(exporter)

    def require_no_export_cache_capability(self, exporter):
        # The Actions cache token is distinct from GITHUB_TOKEN permissions.
        # A job override can restore write access despite a workflow-level ban.
        # Check every declaration, not just the top-level setting.
        self.assertEqual(re.findall(r"^cache-mode: (.+)$", exporter, re.MULTILINE), ["none"])
        declarations = re.findall(r"^([ ]*)cache-mode:[ ]*([^\n]*)$", exporter, re.MULTILINE)
        self.assertEqual(declarations, [("", "none")])

    def test_exporter_has_no_cache_capability_even_on_default_branch_dispatch(self):
        exporter = EXPORT_WORKFLOW.read_text(encoding="utf-8")
        self.require_no_export_cache_capability(exporter)
        self.assertNotIn("actions/cache", exporter)
        for change in ("", "cache-mode: read\n", "cache-mode: write\n",
                       "cache-mode: write-only\n", "cache-mode: none\ncache-mode: write\n"):
            with self.subTest(workflow_cache=change):
                with self.assertRaises(AssertionError):
                    self.require_no_export_cache_capability(exporter.replace("cache-mode: none\n", change, 1))
        validation = VALIDATION_WORKFLOW.read_text(encoding="utf-8")
        self.require_no_export_cache_capability(validation)
        for workflow, job in ((validation, "validate-exporter"), (exporter, "export")):
            for mode in ("read", "write", "write-only", "none", "${{ inputs.cache_mode }}"):
                with self.subTest(job=job, cache_override=mode):
                    changed = workflow.replace(f"  {job}:\n", f"  {job}:\n    cache-mode: {mode}\n", 1)
                    with self.assertRaises(AssertionError):
                        self.require_no_export_cache_capability(changed)

    def test_completion_privilege_source_and_budget_mutations_are_refused(self):
        exporter = EXPORT_WORKFLOW.read_text(encoding="utf-8")
        changes = [
            ("    types: [completed]\n", "    types: [requested, completed]\n"),
            ("    workflows: [CodeQL]\n", "    workflows: ['*']\n"),
            ("  security-events: read\n", "  security-events: write\n"),
            ("  checks: read\n", "  checks: read\n  actions: read\n"),
            ("      EXPORTER_HEAD: ${{ github.sha }}\n",
             "      EXPORTER_HEAD: ${{ github.event.workflow_run.head_sha }}\n"),
            ("--wait-seconds 1200 --poll-seconds 30", "--wait-seconds 1500 --poll-seconds 30"),
            ("&& github.event.workflow_run.head_repository.full_name == github.repository",
             "&& true"),
            ("github.repository == 'TrillionniumFoundation/Trillionnium-Chain'", "true"),
            ("github.event.repository.default_branch == 'main'", "true"),
            ("github.ref == 'refs/heads/main'", "true"),
            ("github.ref_protected == true", "true"),
            ("          repository: TrillionniumFoundation/Trillionnium-Chain\n", ""),
            ("          repository: TrillionniumFoundation/Trillionnium-Chain\n",
             "          repository: ${{ github.repository }}\n"),
            ("          ref: refs/heads/main\n", "          ref: ${{ env.EXPORTER_HEAD }}\n"),
            ("          ref: refs/heads/main\n", "          ref: refs/heads/other\n"),
            ("          ref: refs/heads/main\n",
             "          ref: refs/heads/main\n          ref: refs/heads/main\n"),
            ("      - name: Export exact PR analyses with the existing read-only token\n",
             "      - name: Export exact PR analyses with the existing read-only token\n        if: always()\n"),
            ("        required: true\n        type: string\npermissions:",
             "        required: false\n        type: string\npermissions:"),
        ]
        for old, new in changes:
            with self.subTest(replacement=new):
                self.assertIn(old, exporter)
                with self.assertRaises(AssertionError):
                    self.require_export_completion_contract(exporter.replace(old, new, 1))
        head_check = '          test "$(git rev-parse --verify HEAD)" = "$EXPORTER_HEAD"\n'
        _, consumer = exporter.split("  export:\n", 1)
        self.assertEqual(consumer.count(head_check), 3)
        before = exporter[:len(exporter) - len(consumer)]
        pieces = consumer.split(head_check)
        for index in range(3):
            with self.subTest(source_guard_missing=index):
                modified = head_check.join(pieces[:index + 1]) + head_check.join(pieces[index + 1:])
                with self.assertRaises(AssertionError):
                    self.require_export_completion_contract(before + modified)

    def test_pr_trigger_and_source_mutations_are_refused(self):
        exporter = EXPORT_WORKFLOW.read_text(encoding="utf-8")
        validation = VALIDATION_WORKFLOW.read_text(encoding="utf-8")
        changes = [
            ("  pull_request:\n", "  pull_request:\n    branches: [main]\n"),
            ("  pull_request:\n", "  pull_request:\n    branches-ignore: ['fix/**']\n"),
            ("  pull_request:\n", "  pull_request:\n    paths: ['trillionnium/**']\n"),
            ("  pull_request:\n", "  pull_request:\n    paths-ignore: ['scripts/**']\n"),
            ("  pull_request:\n", "  pull_request:\n    types: [opened]\n"),
            ("  pull_request:\n", "  pull_request_target:\n"),
            ("  pull_request:\n", ""),
            ("    if: github.event_name != 'pull_request' || "
             "github.event.pull_request.head.repo.full_name == github.repository\n", "    if: true\n"),
            ("          ref: ${{ matrix.source == 'head' && github.event_name == 'pull_request' && "
             "github.event.pull_request.head.sha || github.sha }}\n", "          ref: main\n"),
            ("          persist-credentials: false\n", "          persist-credentials: true\n"),
            ("          upload: never\n", "          upload: always\n"),
            ("          sha: ${{ github.event_name == 'pull_request' && matrix.source == 'head' && "
             "github.event.pull_request.head.sha || github.sha }}\n", "          sha: ${{ github.sha }}\n"),
        ]
        for old, new in changes:
            with self.subTest(replacement=new):
                self.assertIn(old, self.workflow)
                with self.assertRaises(AssertionError):
                    self.require_pr_source_contract(self.workflow.replace(old, new, 1), exporter, validation)
        for old, new in changes[:7]:
            with self.subTest(validation_trigger=new):
                self.assertIn(old, validation)
                with self.assertRaises(AssertionError):
                    self.require_pr_source_contract(self.workflow, exporter, validation.replace(old, new, 1))

    def test_exporter_pr_validation_is_exact_read_only_and_separate(self):
        exporter = EXPORT_WORKFLOW.read_text(encoding="utf-8")
        validation = VALIDATION_WORKFLOW.read_text(encoding="utf-8")
        self.require_pr_source_contract(self.workflow, exporter, validation)
        self.require_validation_contract(validation)
        self.require_export_completion_contract(exporter)

    def test_mixed_privilege_events_and_pr_validation_regressions_are_refused(self):
        exporter = EXPORT_WORKFLOW.read_text(encoding="utf-8")
        validation = VALIDATION_WORKFLOW.read_text(encoding="utf-8")
        for changed in (exporter.replace("on:\n", "on:\n  pull_request:\n", 1),
                        exporter.replace("jobs:\n", "jobs:\n  validate-exporter:\n", 1)):
            with self.assertRaises(AssertionError):
                self.require_export_completion_contract(changed)
        for old, new in (
            ("  pull_request:\n", "  pull_request:\n  workflow_dispatch:\n"),
            ("  pull_request:\n", "  pull_request:\n  workflow_run:\n"),
            ("  contents: read\n", "  contents: write\n"),
            ("      contents: read\n", "      contents: write\n"),
            ("cache-mode: none\n", "cache-mode: read\n"),
            ("          persist-credentials: false\n", "          persist-credentials: true\n"),
            ("          ref: ${{ env.EXPORTER_HEAD }}\n", "          ref: main\n"),
            ("          python3 scripts/test_export_codeql_analysis.py\n", ""),
            ("          python3 scripts/ci/test_codeql_retention.py\n", ""),
            ("        if: always()\n", ""),
            ("      PYTHONDONTWRITEBYTECODE: \"1\"\n", "      GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}\n"),
        ):
            with self.subTest(replacement=new):
                self.assertIn(old, validation)
                with self.assertRaises(AssertionError):
                    self.require_validation_contract(validation.replace(old, new, 1))

    def test_failure_retention_does_not_hide_or_skip_real_analysis(self):
        analyze = step(self.workflow, "Generate local exact-source SARIF for exact source SHA")
        retain = step(self.workflow, "Retain exact-source local SARIF for independent review")
        self.assertIn("        id: codeql\n", analyze)
        init = step(self.workflow, "Initialize pinned official CodeQL")
        self.assertIn("uses: github/codeql-action/init@33d7b85da1a04171e211befe2c739303b9a4c066", init)
        self.assertIn("uses: github/codeql-action/analyze@33d7b85da1a04171e211befe2c739303b9a4c066", analyze)
        self.assertEqual(field(analyze, "upload"), "never")
        self.assertNotIn("continue-on-error", self.workflow)
        self.assertNotIn("skip-queries:", self.workflow)
        self.assertIn("        id: sarif_verify\n", self.verify)
        self.assertIn("        if: always() && steps.codeql.outcome != 'skipped'\n", self.verify)
        self.assertIn("if: ${{ always() && steps.sarif_verify.outcome == 'success' }}", retain)
        output = field(analyze, "output")
        self.assertEqual(field(self.verify, "SARIF_DIR"), output)
        self.assertEqual(field(retain, "path"), "|")
        self.assertIn("            " + output + "/*.sarif\n", retain)
        identity = "${{ runner.temp }}/codeql-identity/${{ matrix.language }}/${{ matrix.source }}/"
        self.assertIn("            " + identity + "\n", retain)
        self.assertEqual(field(retain, "if-no-files-found"), "error")
        self.assertNotIn("steps.codeql.outputs.sarif-output", self.verify + retain)
        self.assertIn("run: python3 -B scripts/ci/test_codeql_retention.py", self.workflow)

    def test_full_matrix_and_failed_source_outcomes_are_preserved(self):
        self.assertIn("language: [rust, python, actions]", self.workflow)
        self.assertIn("source: ${{ github.event_name == 'pull_request' && fromJSON('[\"head\",\"prospective-merge\"]') || fromJSON('[\"head\"]') }}", self.workflow)
        self.assertIn("if: github.event_name != 'pull_request' || github.event.pull_request.head.repo.full_name == github.repository", self.workflow)
        before = step(self.workflow, "Refuse any other source identity")
        after = step(self.workflow, "Recheck exact source after analysis")
        record = step(self.workflow, "Record source and analysis outcomes")
        diagnostics = step(self.workflow, "Retain diagnostics when no valid SARIF was produced")
        self.assertIn("        id: source_before\n", before)
        self.assertIn("        id: source_after\n", after)
        self.assertIn("        if: always()\n", record)
        self.assertIn("SOURCE_BEFORE_OUTCOME: ${{ steps.source_before.outcome }}", record)
        self.assertIn("ANALYZE_OUTCOME: ${{ steps.codeql.outcome }}", record)
        self.assertIn("SARIF_VERIFY_OUTCOME: ${{ steps.sarif_verify.outcome }}", record)
        self.assertIn("SOURCE_AFTER_OUTCOME: ${{ steps.source_after.outcome }}", record)
        self.assertIn("if: ${{ always() && steps.sarif_verify.outcome != 'success' }}", diagnostics)
        self.assertTrue(field(diagnostics, "name").startswith("codeql-diagnostics-"))
        self.assertNotIn("codeql-results", diagnostics)
        for block in (before, after):
            self.assertIn("set -euo pipefail", block)
            self.assertNotIn("|| true", block)
            self.assertIn('--expected-base "$EXPECTED_BASE_SHA" --expected-merge "$EXPECTED_SOURCE_SHA"', block)
        self.assertIn('cmp "$identity/source-before.json" "$identity/source-after.json"', after)
        self.assertLess(self.workflow.index('      - name: Retain post-analysis worktree observations\n'),
                        self.workflow.index('      - name: Recheck exact source after analysis\n'))

    def test_existing_parseable_files_are_read_without_rewriting_or_synthesizing(self):
        with tempfile.TemporaryDirectory(prefix="trnm-sarif-readback-") as directory:
            root = Path(directory)
            for name in ("python.sarif", "second.sarif"):
                (root / name).write_text(json.dumps({
                    "version": "2.1.0",
                    "runs": [{"tool": {"driver": {"name": "fixture-only"}}, "results": []}],
                }) + "\n", encoding="utf-8")
            before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}
            result = self.readback(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("CODEQL_SARIF_FILES=2", result.stdout)
            self.assertEqual(before, {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()
            })

    def test_missing_original_output_is_explicit_failure_without_a_replacement(self):
        with tempfile.TemporaryDirectory(prefix="trnm-sarif-missing-") as directory:
            root = Path(directory)
            for candidate in (root / "absent", root):
                with self.subTest(candidate=candidate.name):
                    result = self.readback(candidate)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("CODEQL_SARIF_MISSING", result.stderr)
                    self.assertEqual(list(root.iterdir()), [])

    def test_malformed_or_incomplete_file_refuses_the_whole_set(self):
        controls = [b"{", b"null", b"[]", b"{}", b'{"version":"2.1.0","runs":[]}',
                    b'{"version":"2.0.0","runs":[{}]}',
                    b'{"version":"2.1.0","runs":{}}']
        for bad in controls:
            with self.subTest(bad=bad), tempfile.TemporaryDirectory(prefix="trnm-sarif-invalid-") as directory:
                root = Path(directory)
                (root / "valid.sarif").write_text('{"version":"2.1.0","runs":[{}]}\n')
                original = root / "invalid.sarif"
                original.write_bytes(bad)
                result = self.readback(root)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertNotIn("CODEQL_SARIF_FILES=", result.stdout)
                self.assertEqual(original.read_bytes(), bad)
                self.assertEqual(sorted(p.name for p in root.iterdir()), ["invalid.sarif", "valid.sarif"])


class CodeqlSourceIdentityTests(unittest.TestCase):
    """Run the actual workflow source shell with the retained verifier and real Git."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="trnm-codeql-source-")
        self.addCleanup(temporary.cleanup)
        self.area = Path(temporary.name)
        self.checkout = self.area / "repo"
        self.output = self.area / "receipts"
        (self.checkout / "scripts/ci").mkdir(parents=True)
        self.output.mkdir()
        shutil.copyfile(ROOT / "scripts/ci/verify_ci_source.py",
                        self.checkout / "scripts/ci/verify_ci_source.py")
        self.git("init", "-q", "-b", "base")
        self.git("config", "user.name", "CodeQL source fixture")
        self.git("config", "user.email", "source-fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.source = self.checkout / "actual.py"
        self.source.write_text("value = 'base'\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base fixture")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-qb", "candidate")
        self.source.write_text("value = 'candidate'\n")
        self.git("commit", "-qam", "candidate fixture")
        self.head = self.git("rev-parse", "HEAD")
        self.workflow = WORKFLOW.read_text(encoding="utf-8")
        self.env = dict(os.environ, RUNNER_TEMP=str(self.output),
                        PYTHONDONTWRITEBYTECODE="1", GITHUB_SHA=self.head,
                        EXPECTED_SOURCE_SHA=self.head, EXPECTED_CANDIDATE_SHA=self.head,
                        EXPECTED_BASE_SHA=self.base, SOURCE_KIND="head")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.checkout,
                                       text=True, stderr=subprocess.DEVNULL).strip()

    def run_step(self, name):
        command = shell_script(self.workflow, name, self.env["SOURCE_KIND"])
        return subprocess.run(["bash", "-euo", "pipefail", "-c", command],
                              cwd=self.checkout, env=self.env, capture_output=True,
                              text=True, check=False)

    def identity(self, filename):
        return self.output / "codeql-identity/python" / self.env["SOURCE_KIND"] / filename

    def before(self):
        result = self.run_step("Refuse any other source identity")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_unchanged_head_produces_identical_deterministic_receipts(self):
        self.before()
        result = self.run_step("Recheck exact source after analysis")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        initial = self.identity("source-before.json").read_bytes()
        self.assertEqual(initial, self.identity("source-after.json").read_bytes())
        value = json.loads(initial)
        self.assertEqual(value["tested_commit"], self.head)
        self.assertTrue(value["tracked_worktree_verified"])
        self.assertFalse(value["tests_executed_by_identity_check"])

    def test_changed_tracked_bytes_fail_after_check_and_preserve_before_record(self):
        self.before()
        initial = self.identity("source-before.json").read_bytes()
        self.source.write_text("value = 'tampered'\n")
        result = self.run_step("Recheck exact source after analysis")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(initial, self.identity("source-before.json").read_bytes())
        self.assertFalse(self.identity("source-after.json").exists())
        self.assertIn("source is not clean", self.identity("source-after.log").read_text())

    def test_changed_before_receipt_fails_cmp_even_with_unchanged_source(self):
        self.before()
        value = json.loads(self.identity("source-before.json").read_text())
        value["tested_commit"] = "0" * 40
        self.identity("source-before.json").write_text(json.dumps(value) + "\n")
        result = self.run_step("Recheck exact source after analysis")
        self.assertNotEqual(result.returncode, 0)
        actual = json.loads(self.identity("source-after.json").read_text())
        self.assertEqual(actual["tested_commit"], self.head)
        self.assertTrue(self.identity("source-comparison.log").read_text())

    def test_worktree_observations_retain_dirty_paths_without_waiving_after_check(self):
        self.before()
        initial = self.identity("source-before.json").read_bytes()
        untracked_name = "untracked file\nwith newline.py"
        (self.checkout / untracked_name).write_text("value = 'untracked'\n")
        self.source.write_text("value = 'modified'\n")
        for tracked_modified in (True, False):
            with self.subTest(tracked_modified=tracked_modified):
                if not tracked_modified:
                    self.git("checkout", "--", "actual.py")
                observation = self.run_step("Retain post-analysis worktree observations")
                self.assertEqual(observation.returncode, 0, observation.stdout + observation.stderr)
                status = self.identity("worktree-status.z").read_bytes().split(b"\0")
                self.assertEqual(status[-1], b"")
                self.assertIn(b"?? " + untracked_name.encode(), status)
                names = self.identity("worktree-diff-names.z").read_bytes()
                stats = self.identity("worktree-diff-stat.txt").read_bytes()
                if tracked_modified:
                    self.assertIn(b" M actual.py", status)
                    self.assertEqual(names, b"M\0actual.py\0")
                    self.assertIn(b"actual.py", stats)
                else:
                    self.assertEqual(status, [b"?? " + untracked_name.encode(), b""])
                    self.assertEqual(names, b"")
                    self.assertEqual(stats, b"")
                result = self.run_step("Recheck exact source after analysis")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(initial, self.identity("source-before.json").read_bytes())
                self.assertFalse(self.identity("source-after.json").exists())
                self.assertIn("source is not clean", self.identity("source-after.log").read_text())

    def select_merge(self, reverse=False):
        parents = (self.head, self.base) if reverse else (self.base, self.head)
        tree = self.git("rev-parse", self.head + "^{tree}")
        merged = self.git("commit-tree", tree, "-p", parents[0], "-p", parents[1],
                          "-m", "prospective merge fixture")
        self.git("checkout", "-q", "--detach", merged)
        self.env.update(EXPECTED_SOURCE_SHA=merged, GITHUB_SHA=merged,
                        SOURCE_KIND="prospective-merge")
        return merged

    def test_exact_ordered_prospective_merge_is_checked_before_and_after(self):
        merged = self.select_merge()
        self.before()
        result = self.run_step("Recheck exact source after analysis")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        value = json.loads(self.identity("source-after.json").read_text())
        self.assertEqual((value["base"], value["candidate"], value["prospective_merge"]),
                         (self.base, self.head, merged))
        self.assertEqual(self.identity("source-before.json").read_bytes(),
                         self.identity("source-after.json").read_bytes())

    def test_reversed_merge_parents_refuse_before_analysis(self):
        self.select_merge(reverse=True)
        result = self.run_step("Refuse any other source identity")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.identity("source-before.json").exists())
        self.assertIn("merge parents differ", self.identity("source-before.log").read_text())

    def test_outcome_record_preserves_analysis_and_source_failure_states(self):
        stages = ("source_before", "retention_controls", "initialize", "analyze",
                  "sarif_verify", "source_after")
        for failed in ("source_before", "analyze", "sarif_verify", "source_after"):
            with self.subTest(failed=failed):
                outcomes = {stage: "failure" if stage == failed else "skipped" for stage in stages}
                self.env.update({stage.upper() + "_OUTCOME": value for stage, value in outcomes.items()})
                self.env.update(IDENTITY_DIR=str(self.identity("step-outcomes.json").parent),
                                CODEQL_LANGUAGE="python")
                result = self.run_step("Record source and analysis outcomes")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                value = json.loads(self.identity("step-outcomes.json").read_text())
                self.assertEqual(value["outcomes"], outcomes)
                self.assertEqual(value["code_scanning_upload"], "never")
                self.assertEqual(value["expected_source_commit"], self.head)


if __name__ == "__main__":
    unittest.main(verbosity=2)
