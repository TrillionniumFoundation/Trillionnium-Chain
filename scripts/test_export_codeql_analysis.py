#!/usr/bin/env python3
"""Offline regressions for exact PR refs, incomplete CodeQL checks and evidence."""

import contextlib
import copy
import http.client
import io
import json
import os
from pathlib import Path
import socket
import ssl
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import urllib.parse

sys.dont_write_bytecode = True
import export_codeql_analysis as export

REPO = "TrillionniumFoundation/Trillionnium-Chain"
HEAD, BASE, MERGE, STALE = (char * 40 for char in "abcd")
HEAD_REF, MERGE_REF = "refs/pull/323/head", "refs/pull/323/merge"
TOKEN = "offline-fixture-secret-must-never-appear-in-evidence-982517"
PR = {"number": 323, "state": "open", "head": {"sha": HEAD, "repo": {"full_name": REPO}},
      "base": {"sha": BASE, "repo": {"full_name": REPO}}, "merge_commit_sha": MERGE}
MISSING = {
    "title": "1 configuration not found",
    "summary": "**Warning**: Code scanning cannot determine the alerts introduced by this pull request, "
               "because 1 configuration present on \x60refs/heads/main\x60 was not found:\n\n"
               "### Default setup\n\n* :question:&nbsp;&nbsp;\x60/language:rust\x60\n",
    "text": None,
}


def analysis(ident=1, ref=HEAD_REF, commit=HEAD, category="language:rust"):
    return {"id": ident, "ref": ref, "commit_sha": commit,
            "tool": {"name": "CodeQL", "version": "fixture"},
            "category": category, "environment": json.dumps({"language": category}),
            "error": "", "results_count": 1}


def check(status="completed", conclusion="failure", output=None, ident=501, commit=HEAD):
    return {"id": ident, "name": "CodeQL", "app": {"id": 57789, "slug": "github-advanced-security"},
            "head_sha": commit, "status": status, "conclusion": conclusion,
            "pull_requests": [{"number": 323, "head": {"sha": HEAD, "repo": {"url": API_BASE}},
                               "base": {"sha": BASE, "repo": {"url": API_BASE}}}],
            "output": output or {"title": "Security alerts", "summary": "Existing failing gate",
                                 "annotations_count": 0,
                                 "annotations_url": f"{API_BASE}/check-runs/{ident}/annotations"}}


API_BASE = "https://api.github.com/repos/" + REPO


def completed_event():
    # Actual default setup uses a display name and has no PR association list.
    path = "dynamic/github-code-scanning/codeql"
    return {"action": "completed", "repository": {"full_name": REPO, "default_branch": "main"},
            "workflow": {"id": 701, "name": "CodeQL", "path": path},
            "workflow_run": {"id": 801, "run_attempt": 1, "workflow_id": 701,
                             "name": "PR #323", "path": path, "event": "dynamic",
                             "head_branch": HEAD_REF, "head_sha": HEAD, "pull_requests": [],
                             "status": "completed", "conclusion": "success",
                             "repository": {"full_name": REPO},
                             "head_repository": {"full_name": REPO}}}


def annotation(line):
    # Documented Checks API shape: no annotation ID or guaranteed alert number.
    return {"path": "src/fixture.rs", "start_line": line, "end_line": line,
            "annotation_level": "failure", "title": "Fixture rule",
            "message": "Fixture source to sink", "raw_details": "Fixture detail"}


class Clock:
    def __init__(self):
        self.now = 0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class Server:
    """Serve only the actual read endpoints; unexpected requests fail the test."""

    def __init__(self, rows=None, checks=None):
        self.rows = rows if rows is not None else [analysis()]
        self.checks = checks or [check()]
        self.merge_checks = []
        self.polls = 0
        self.requests = []
        self.pr = PR
        self.parents = [BASE, HEAD]
        self.forbidden = False
        self.rows_at_poll = lambda _: self.rows
        self.annotations = {501: []}
        self.annotation_forbidden_page = None
        self.check_reads = {}
        self.metadata_at_read = lambda ident, _: next(
            row for row in [self.checks[min(self.polls - 1, len(self.checks) - 1)],
                            *self.merge_checks] if row["id"] == ident)

    def open(self, request, timeout):
        assert request.method == "GET"
        url = urllib.parse.urlsplit(request.full_url)
        assert url.netloc == "api.github.com" and url.scheme == "https"
        self.requests.append(request.full_url)
        path, query = url.path, urllib.parse.parse_qs(url.query)
        if path.endswith("/pulls/323"):
            value = self.pr
        elif path.endswith("/git/commits/" + MERGE):
            value = {"sha": MERGE, "parents": [{"sha": item} for item in self.parents]}
        elif path.endswith("/check-runs"):
            value = {"check_runs": []}
            if HEAD in path:
                self.polls += 1
                value["check_runs"] = [self.checks[min(self.polls - 1, len(self.checks) - 1)]]
            else:
                value["check_runs"] = self.merge_checks
        elif "/check-runs/" in path:
            parts = path.rsplit("/check-runs/", 1)[1].split("/")
            ident = int(parts[0])
            if len(parts) == 2 and parts[1] == "annotations":
                assert query["per_page"] == ["100"]
                page = int(query["page"][0])
                if page == self.annotation_forbidden_page:
                    raise urllib.error.HTTPError(request.full_url, 403, TOKEN, {}, None)
                value = self.annotations.get(ident, [])[(page - 1) * 100:page * 100]
            else:
                assert len(parts) == 1
                self.check_reads[ident] = self.check_reads.get(ident, 0) + 1
                value = self.metadata_at_read(ident, self.check_reads[ident])
        elif path.endswith("/code-scanning/analyses"):
            if self.forbidden:
                raise urllib.error.HTTPError(request.full_url, 403, TOKEN, {}, None)
            assert query["pr"] == ["323"] and query["tool_name"] == ["CodeQL"]
            assert "ref" not in query, "A merge-only query loses actual default-setup head analyses"
            page = int(query["page"][0])
            value = self.rows_at_poll(self.polls)[(page - 1) * 100:page * 100]
        elif "/code-scanning/analyses/" in path:
            ident = int(path.rsplit("/", 1)[1])
            value = next(row for row in self.rows if row["id"] == ident)
            if request.get_header("Accept") == "application/sarif+json":
                value = {"version": "2.1.0", "runs": [{"results": [{"ruleId": "fixture-rule"}]}]}
        else:
            raise AssertionError("Unexpected endpoint: " + path)
        return Response(json.dumps(value).encode())


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="trnm-codeql-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        event = self.root / "event.json"
        event.write_text(json.dumps({"number": 323, "pull_request": PR}))
        self.env = {"GITHUB_REPOSITORY": REPO, "GITHUB_EVENT_NAME": "pull_request",
                    "GITHUB_EVENT_PATH": str(event), "GITHUB_SHA": MERGE,
                    "GITHUB_REF": MERGE_REF, "GITHUB_TOKEN": TOKEN}
        self.attempt = 0

    def event(self, name, value, ref="refs/heads/main", source=STALE):
        Path(self.env["GITHUB_EVENT_PATH"]).write_text(json.dumps(value))
        self.env.update(GITHUB_EVENT_NAME=name, GITHUB_REF=ref, GITHUB_SHA=source)

    def run_export(self, server, forbidden_text=()):
        self.attempt += 1
        out = self.root / f"export-{self.attempt}"
        args = ["export", "--out", str(out), "--wait-seconds", "5", "--poll-seconds", "1"]
        logs = io.StringIO()
        with patch.dict(os.environ, self.env), patch.object(sys, "argv", args), \
                patch.object(export, "time", Clock()), \
                patch.object(export.urllib.request, "build_opener", return_value=server), \
                contextlib.redirect_stdout(logs), contextlib.redirect_stderr(logs):
            code = export.main()
        self.assertNotIn(TOKEN, logs.getvalue())
        for text in forbidden_text:
            self.assertNotIn(text, logs.getvalue())
        for path in out.rglob("*"):
            if path.is_file():
                self.assertNotIn(TOKEN.encode(), path.read_bytes())
                for text in forbidden_text:
                    self.assertNotIn(text.encode(), path.read_bytes())
        result = json.loads((out / "result.json").read_text())
        self.assertEqual(code == 0, result["complete"])
        self.assertTrue((out / "sha256.json").is_file())
        return code, result, out

    def test_default_setup_head_ref_exports_all_pages_and_categories(self):
        rows = [analysis(i, category=f"language:{i % 4}") for i in range(1, 104)]
        rows.append(analysis(104, commit=STALE))
        server = Server(rows)
        code, result, out = self.run_export(server)
        self.assertEqual(code, 0)
        self.assertEqual(len(result["analyses"]), 103)
        self.assertEqual(len(list((out / "analyses").glob("*.sarif"))), 103)
        self.assertTrue(any("page=2" in request for request in server.requests))
        self.assertEqual({(row["ref_kind"], row["source_kind"]) for row in result["analyses"]},
                         {("head", "head")})
        self.assertEqual(result["last_checks"][0]["conclusion"], "failure")

    def test_completed_default_run_binds_pr_head_and_separate_trusted_consumer(self):
        self.event("workflow_run", completed_event())
        current = check()
        current["pull_requests"] = []
        server = Server(checks=[current])
        code, result, out = self.run_export(server)
        self.assertEqual(code, 0)
        self.assertEqual(result["target"]["pr"], 323)
        self.assertEqual(result["target"]["head"], HEAD)
        trigger = result["target"]["completed_default_run"]
        self.assertEqual(trigger["head_ref"], HEAD_REF)
        self.assertEqual(trigger["exporter_head"], STALE)
        self.assertEqual(trigger["exporter_ref"], "refs/heads/main")
        self.assertEqual((trigger["run_id"], trigger["run_attempt"], trigger["workflow_id"]),
                         (801, 1, 701))
        self.assertEqual(json.loads((out / "completed-default-run.json").read_text()), trigger)
        self.assertEqual(json.loads((out / "workflow-run-event.json").read_text()), completed_event())
        self.assertFalse(trigger["artifacts_downloaded_or_executed"])
        self.assertFalse(result["target_pr_gate_authenticated"])
        self.assertEqual(result["check_annotations"][0]["pr_association"], "unavailable-source-only")
        self.assertFalse(any("/actions/" in path for path in server.requests))

    def test_completed_run_does_not_replace_existing_full_result_gate(self):
        self.event("workflow_run", completed_event())
        server = Server(checks=[check(conclusion="neutral", output=MISSING)])
        code, result, out = self.run_export(server)
        self.assertEqual(code, 1)
        self.assertIn("did not complete and stabilize", result["error"])
        self.assertEqual(result["analyses"], [])
        self.assertTrue((out / "completed-default-run.json").is_file())
        self.assertFalse(result["security_gate_changed"])

    def test_untrusted_or_incomplete_workflow_completion_refuses_before_api_reads(self):
        changes = [
            (("action",), "requested"),
            (("repository", "full_name"), "other/repository"),
            (("workflow",), None),
            (("workflow", "name"), "CodeQL imitation"),
            (("workflow", "id"), 702),
            (("workflow", "path"), ".github/workflows/codeql.yml"),
            (("workflow_run", "path"), ".github/workflows/codeql.yml"),
            (("workflow_run", "event"), "pull_request"),
            (("workflow_run", "status"), "in_progress"),
            (("workflow_run", "conclusion"), "failure"),
            (("workflow_run", "conclusion"), "cancelled"),
            (("workflow_run", "conclusion"), "skipped"),
            (("workflow_run", "repository", "full_name"), "other/repository"),
            (("workflow_run", "head_repository", "full_name"), "other/fork"),
            (("workflow_run", "id"), True),
            (("workflow_run", "run_attempt"), 0),
            (("workflow_run", "workflow_id"), "701"),
            (("workflow_run", "head_sha"), "refs/heads/main"),
            (("workflow_run", "head_branch"), "refs/heads/main"),
            (("workflow_run", "head_branch"), MERGE_REF),
            (("workflow_run", "head_branch"), "refs/pull/0323/head"),
            (("workflow_run", "head_branch"), HEAD_REF + "/extra"),
            (("workflow_run", "head_branch"), HEAD_REF + "\n"),
            (("workflow_run", "head_branch"), "323"),
        ]
        for keys, value in changes:
            with self.subTest(keys=keys, value=value):
                event = completed_event()
                parent = event
                for key in keys[:-1]:
                    parent = parent[key]
                parent[keys[-1]] = value
                self.event("workflow_run", event)
                server = Server()
                code, result, out = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertEqual(server.requests, [])
                self.assertEqual(result["analyses"], [])
                self.assertEqual(json.loads((out / "workflow-run-event.json").read_text()), event)

    def test_completion_cannot_run_candidate_code_or_rebind_a_moved_pr(self):
        for ref, source in ((HEAD_REF, STALE), ("refs/heads/feature", STALE),
                            ("refs/heads/main", "main")):
            with self.subTest(ref=ref, source=source):
                self.event("workflow_run", completed_event(), ref, source)
                server = Server()
                code, _, _ = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertEqual(server.requests, [])
        self.event("workflow_run", completed_event())
        changes = [("head", "sha", STALE), ("base", "repo", {"full_name": "other/repository"})]
        for first, second, value in changes:
            with self.subTest(field=(first, second)):
                server = Server()
                server.pr = copy.deepcopy(PR)
                server.pr[first][second] = value
                code, result, _ = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertEqual(result["analyses"], [])
                self.assertFalse(any("code-scanning" in url for url in server.requests))
        for value in ({**PR, "state": "closed"}, {**PR, "number": 324}):
            server = Server()
            server.pr = value
            code, result, _ = self.run_export(server)
            self.assertEqual(code, 1)
            self.assertEqual(result["analyses"], [])

    def test_manual_export_requires_explicit_exact_pr_head(self):
        self.event("workflow_dispatch", {"inputs": {"pr_number": "323", "head_sha": HEAD}})
        code, result, _ = self.run_export(Server())
        self.assertEqual(code, 0)
        self.assertEqual(result["target"]["head"], HEAD)
        self.assertNotIn("completed_default_run", result["target"])
        for value in (None, "main", STALE, HEAD.upper()):
            with self.subTest(value=value):
                self.event("workflow_dispatch", {"inputs": {"pr_number": "323", "head_sha": value}})
                code, result, _ = self.run_export(Server())
                self.assertEqual(code, 1)
                self.assertEqual(result["analyses"], [])

    def test_merge_ref_keeps_actual_commit_provenance(self):
        rows = [analysis(1), analysis(2, MERGE_REF, MERGE), analysis(3, MERGE_REF, HEAD)]
        code, result, _ = self.run_export(Server(rows))
        self.assertEqual(code, 0)
        self.assertEqual([(row["ref_kind"], row["source_kind"]) for row in result["analyses"]],
                         [("head", "head"), ("merge", "prospective-merge"), ("merge", "head")])

    def test_head_ref_cannot_claim_merge_commit(self):
        code, result, _ = self.run_export(Server([analysis(commit=MERGE)]))
        self.assertEqual(code, 1)
        self.assertIn("not bound to the frozen head", result["error"])

    def test_wrong_ref_and_stale_only_source_cannot_complete(self):
        for row in [analysis(ref="refs/heads/main"), analysis(commit=STALE)]:
            with self.subTest(row=row):
                code, result, _ = self.run_export(Server([row]))
                self.assertEqual(code, 1)
                self.assertEqual(result["analyses"], [])

    def test_real_neutral_missing_configuration_updates_in_place(self):
        server = Server(checks=[check(conclusion="neutral", output=MISSING), check()])
        code, result, out = self.run_export(server)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(server.polls, 4)
        first = json.loads((out / "poll-001/selection.json").read_text())
        self.assertFalse(first["ready"])
        self.assertEqual(first["checks"][0]["output"], MISSING)
        self.assertEqual(result["last_checks"][0]["conclusion"], "failure")

    def test_pending_or_missing_configurations_wait_then_fail(self):
        for pending in [check("in_progress", None), check(conclusion="neutral", output=MISSING),
                        check(output=MISSING), check(conclusion="cancelled")]:
            with self.subTest(pending=pending):
                server = Server(checks=[pending])
                code, result, _ = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertGreater(server.polls, 1)
                self.assertIn("deadline", result["error"])

    def test_permission_denial_and_processing_error_fail_with_evidence(self):
        denied = Server()
        denied.forbidden = True
        broken = Server([{**analysis(), "error": "Processing failed"}])
        for server, reason in [(denied, "HTTP 403"), (broken, "processing error")]:
            with self.subTest(reason=reason):
                code, result, out = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertIn(reason, result["error"])
                self.assertTrue((out / "initial-pr.json").exists())

    def test_transport_failures_keep_safe_typed_diagnostics_and_no_security_verdict(self):
        cases = [
            (urllib.error.URLError(TimeoutError(TOKEN)), "url-error", "timeout", None),
            (urllib.error.URLError(socket.gaierror(-2, TOKEN)), "url-error", "dns", -2),
            (ConnectionResetError(104, TOKEN), "os-error", "connection-reset", 104),
            (ssl.SSLError(1, TOKEN), "os-error", "tls", 1),
            (urllib.error.URLError(TOKEN), "url-error", "unclassified", None),
        ]
        for failure, category, reason, number in cases:
            with self.subTest(category=category, reason=reason):
                server = Server()
                original = server.open

                def fail_checks(request, timeout):
                    if "/check-runs?" in request.full_url:
                        raise failure
                    return original(request, timeout)

                server.open = fail_checks
                code, result, out = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertFalse(result["target_pr_gate_authenticated"])
                self.assertIsNone(result["target_pr_gate_verdict"])
                paths = list((out / "request-failures").glob("*.json"))
                self.assertEqual(len(paths), 1)
                row = json.loads(paths[0].read_text())
                self.assertEqual(row["schema"], "codeql-read-request-failure-v1")
                self.assertEqual(row["category"], category)
                self.assertEqual(row["reason_category"], reason)
                self.assertEqual(row["errno"], number)
                self.assertIsNone(row["http_status"])
                self.assertEqual(row["method"], "GET")
                self.assertIn(HEAD, row["api_path"])
                self.assertEqual(row["remaining_seconds_at_start"], 5)
                self.assertEqual(row["configured_timeout_seconds"], 5)
                self.assertFalse(row["deadline_reached_at_observation"])
                self.assertFalse(row["expected_result_received"])
                self.assertFalse(row["exception_text_persisted"])
                self.assertTrue((out / "initial-pr.json").exists())
                self.assertIn(str(paths[0].relative_to(out)),
                              json.loads((out / "sha256.json").read_text()))

    def test_transport_deadline_observation_is_separate_from_error_class(self):
        server = Server()
        original = server.open

        def fail_at_deadline(request, timeout):
            if "/check-runs?" in request.full_url:
                export.time.now += timeout + 0.25
                raise ConnectionResetError(104, TOKEN)
            return original(request, timeout)

        server.open = fail_at_deadline
        code, _, out = self.run_export(server)
        self.assertEqual(code, 1)
        row = json.loads(next((out / "request-failures").glob("*.json")).read_text())
        self.assertEqual(row["reason_category"], "connection-reset")
        self.assertTrue(row["deadline_reached_at_observation"])
        self.assertEqual(row["elapsed_seconds"], 5.25)

    def test_http_protocol_errors_never_persist_response_lines_or_partial_bytes(self):
        signed_url = "https://example.invalid/private-result?sig=offline-signed-url-sentinel-43792"
        for failure, reason, during_read in (
            (http.client.BadStatusLine(signed_url), "bad-status-line", False),
            (http.client.IncompleteRead(signed_url.encode(), 100), "incomplete-read", True),
            (http.client.HTTPException(signed_url), "http-protocol", False),
        ):
            with self.subTest(reason=reason, during_read=during_read):
                server = Server()
                original = server.open

                class BrokenResponse(Response):
                    def read(self, _size=-1):
                        raise failure

                def fail_protocol(request, timeout):
                    if "/check-runs?" in request.full_url:
                        if during_read:
                            return BrokenResponse(b"")
                        raise failure
                    return original(request, timeout)

                server.open = fail_protocol
                code, result, out = self.run_export(server, forbidden_text=(signed_url,))
                self.assertEqual(code, 1)
                self.assertFalse(result["target_pr_gate_authenticated"])
                self.assertIsNone(result["target_pr_gate_verdict"])
                row = json.loads(next((out / "request-failures").glob("*.json")).read_text())
                self.assertEqual(row["category"], "http-protocol-error")
                self.assertEqual(row["reason_category"], reason)
                self.assertIsNone(row["http_status"])
                self.assertIsNone(row["errno"])
                self.assertFalse(row["exception_text_persisted"])

    def test_http_status_observation_does_not_store_error_body_or_claim_transport_cause(self):
        server = Server()
        server.forbidden = True
        code, result, out = self.run_export(server)
        self.assertEqual(code, 1)
        row = json.loads(next((out / "request-failures").glob("*.json")).read_text())
        self.assertEqual(row["category"], "http-error")
        self.assertEqual(row["http_status"], 403)
        self.assertIsNone(row["reason_category"])
        self.assertIsNone(row["errno"])
        self.assertIsNone(result["target_pr_gate_verdict"])

    def test_http_error_response_closes_before_diagnostic_write_failure(self):
        response = Response(b"untrusted HTTP response body")
        failure = urllib.error.HTTPError(API_BASE + "/pulls/323", 403, TOKEN, {}, response)
        server = Server()

        def fail_request(request, timeout):
            raise failure

        server.open = fail_request
        with patch.object(export.urllib.request, "build_opener", return_value=server), \
                patch.object(export, "time", Clock()):
            api = export.API(REPO, TOKEN, self.root, 5)
            with patch.object(api, "save_json", side_effect=OSError("offline-disk-failure")):
                with self.assertRaisesRegex(OSError, "offline-disk-failure"):
                    api.get("/pulls/323", "pr.json")
        self.assertTrue(response.closed)

    def test_http_error_cleanup_failure_keeps_safe_failure_and_diagnostics(self):
        sentinel = "https://example.invalid/error?sig=offline-close-sentinel-92607"
        for close_error in (OSError, http.client.HTTPException, ValueError):
            with self.subTest(close_error=close_error.__name__):
                class CloseFailure(Response):
                    def close(self):
                        super().close()
                        raise close_error(sentinel)

                response = CloseFailure(sentinel.encode())
                failure = urllib.error.HTTPError(API_BASE + "/pulls/323", 403,
                                                 sentinel, {}, response)
                server = Server()

                def fail_request(request, timeout):
                    raise failure

                server.open = fail_request
                code, result, out = self.run_export(server, forbidden_text=(sentinel,))
                self.assertEqual(code, 1)
                self.assertTrue(response.closed)
                self.assertIn("HTTP 403", result["error"])
                self.assertFalse(result["target_pr_gate_authenticated"])
                self.assertIsNone(result["target_pr_gate_verdict"])
                row = json.loads(next((out / "request-failures").glob("*.json")).read_text())
                self.assertEqual(row["category"], "http-error")
                self.assertEqual(row["http_status"], 403)

    def test_changed_snapshot_after_export_cannot_claim_completion(self):
        server = Server()
        server.rows_at_poll = lambda poll: server.rows if poll <= 2 else [
            analysis(category=f"changed-category-{poll}")]
        code, result, out = self.run_export(server)
        self.assertEqual(code, 1)
        self.assertIn("deadline", result["error"])
        self.assertTrue((out / "analyses/1.sarif").exists())
        self.assertTrue((out / "poll-002-after-export/selection.json").exists())

    def test_shifted_pagination_restarts_complete_snapshots_without_deduplication(self):
        rows = [analysis(i) for i in range(1, 102)]
        server = Server(rows)
        server.rows_at_poll = lambda poll: [*rows[:100], rows[99]] if poll == 1 else rows
        code, result, out = self.run_export(server)
        self.assertEqual(code, 0)
        self.assertEqual(server.polls, 4)  # failed, two stable, post-export
        self.assertEqual([row["id"] for row in result["analyses"]], list(range(1, 102)))
        first = json.loads((out / "poll-001/analyses-1.json").read_text())
        second = json.loads((out / "poll-001/analyses-2.json").read_text())
        self.assertEqual(first[-1], second[0])
        self.assertFalse((out / "poll-001/selection.json").exists())
        record = json.loads((out / result["unstable_pagination"][0]).read_text())
        self.assertEqual(record["raw_pages_prefix"], "poll-001/analyses")
        self.assertFalse(record["snapshot_accepted"])
        self.assertTrue((out / "poll-003-after-export/selection.json").is_file())

    def test_repeated_pagination_drift_exhausts_original_deadline_without_export(self):
        rows = [analysis(i) for i in range(1, 101)]
        server = Server([*rows, rows[-1]])
        code, result, out = self.run_export(server)
        self.assertEqual(code, 1)
        self.assertEqual(server.polls, 5)
        self.assertEqual(len(result["unstable_pagination"]), 5)
        self.assertIn("deadline", result["error"])
        self.assertEqual(result["analyses"], [])
        self.assertFalse((out / "analyses").exists())
        self.assertFalse(result["target_pr_gate_authenticated"])
        self.assertIsNone(result["target_pr_gate_verdict"])

    def test_post_export_pagination_drift_requires_two_fresh_snapshots(self):
        rows = [analysis(i) for i in range(1, 102)]
        server = Server(rows)
        server.rows_at_poll = lambda poll: [*rows[:100], rows[99]] if poll == 3 else rows
        code, result, out = self.run_export(server)
        self.assertEqual(code, 0)
        self.assertEqual(server.polls, 6)
        record = json.loads((out / result["unstable_pagination"][0]).read_text())
        self.assertEqual(record["raw_pages_prefix"], "poll-002-after-export/analyses")
        self.assertTrue((out / "poll-004-after-export/selection.json").is_file())
        self.assertFalse((out / "poll-003-after-export").exists())

    def test_source_or_permission_failure_after_pagination_drift_is_still_fatal(self):
        rows = [analysis(i) for i in range(1, 102)]
        for failure in ("source", "permission"):
            with self.subTest(failure=failure):
                server = Server(rows)
                server.rows_at_poll = lambda poll: [*rows[:100], rows[99]] if poll == 1 else rows
                original = server.open

                def fail_after_drift(request, timeout):
                    if server.polls == 1 and request.full_url.endswith("/pulls/323"):
                        if failure == "source":
                            server.pr = {**PR, "head": {**PR["head"], "sha": STALE}}
                        else:
                            raise urllib.error.HTTPError(request.full_url, 403, TOKEN, {}, None)
                    return original(request, timeout)

                server.open = fail_after_drift
                code, result, _ = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertEqual(server.polls, 1)
                self.assertIn("head/base moved" if failure == "source" else "HTTP 403",
                              result["error"])
                self.assertEqual(result["analyses"], [])

    def test_pr_source_drift_and_wrong_merge_parents_fail(self):
        moved = Server()
        moved.pr = {**PR, "head": {**PR["head"], "sha": STALE}}
        wrong_merge = Server()
        wrong_merge.parents.reverse()
        for server, reason in [(moved, "head/base moved"), (wrong_merge, "ordered base/head parents")]:
            with self.subTest(reason=reason):
                code, result, _ = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertIn(reason, result["error"])

    def test_annotations_without_ids_keep_pages_duplicates_and_gate_subset_limit(self):
        for count in (100, 103):
            with self.subTest(count=count):
                current = check()
                current["output"].update({
                    "annotations_count": count,
                    "title": "142 new alerts including 121 critical severity security vulnerabilities",
                    "summary": "Security Alerts: 121 critical, 21 high",
                })
                server = Server(checks=[current])
                rows = [annotation(line) for line in range(1, count + 1)]
                rows[-1] = rows[0].copy()  # Repeated annotations must not be deduplicated.
                server.annotations[501] = rows
                code, result, out = self.run_export(server)
                self.assertEqual(code, 0)
                evidence = result["check_annotations"][0]
                self.assertEqual(evidence["reported_annotations_count"], count)
                self.assertEqual(evidence["exported_annotations_count"], count)
                self.assertEqual(evidence["gate_alert_count_from_title"], 142)
                self.assertTrue(evidence["all_reported_check_annotations_exported"])
                self.assertFalse(evidence["complete_pr_gate_alert_mapping"])
                prefix = evidence["raw_pages_prefix"]
                self.assertEqual(json.loads((out / (prefix + "1.json")).read_text()), rows[:100])
                self.assertEqual(json.loads((out / (prefix + "2.json")).read_text()), rows[100:])
                self.assertTrue((out / "analyses/1.sarif").is_file())

    def test_annotation_metadata_cannot_change_source_pr_or_endpoint(self):
        wrong_source = check(commit=STALE)
        wrong_pr = check()
        wrong_pr["pull_requests"][0]["base"]["sha"] = STALE
        wrong_endpoint = check()
        wrong_endpoint["output"]["annotations_url"] = "https://other.invalid/annotations"
        wrong_app = check()
        wrong_app["app"]["slug"] = "different-check-owner"
        wrong_app_id = check()
        wrong_app_id["app"]["id"] = 1
        for metadata in (wrong_source, wrong_pr, wrong_endpoint, wrong_app, wrong_app_id):
            with self.subTest(metadata=metadata):
                server = Server()
                server.metadata_at_read = lambda _, __: metadata
                code, result, out = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertEqual(result["check_annotations"], [])
                self.assertFalse(any("/annotations?" in request for request in server.requests))
                self.assertTrue((out / "poll-002-annotations/501/before.json").is_file())

    def test_absent_pr_association_is_source_only_never_a_pr_gate_claim(self):
        current = check()
        current["pull_requests"] = []
        current["output"].update(annotations_count=1, title="35 new alerts")
        server = Server(checks=[current])
        server.annotations[501] = [annotation(7)]
        code, result, _ = self.run_export(server)
        self.assertEqual(code, 0)
        self.assertEqual(result["schema"], "codeql-exact-source-analysis-export-v2")
        self.assertFalse(result["target_pr_gate_authenticated"])
        self.assertIsNone(result["target_pr_gate_verdict"])
        evidence = result["check_annotations"][0]
        self.assertIsNone(evidence["pr"])
        self.assertEqual(evidence["requested_pr"], 323)
        self.assertEqual(evidence["pr_association"], "unavailable-source-only")
        self.assertIsNone(evidence["check_alert_count_from_title"])
        self.assertIsNone(evidence["gate_alert_count_from_title"])
        self.assertEqual(evidence["annotation_analysis_association"], "unproven")
        self.assertFalse(evidence["complete_pr_gate_alert_mapping"])
        self.assertEqual(evidence["exported_annotations_count"], 1)

    def test_absent_pr_binding_cannot_hide_metadata_change_or_malformed_associations(self):
        current = check()
        current["pull_requests"] = []
        missing = dict(current)
        del missing["pull_requests"]
        for altered in (check(), {**current, "pull_requests": None}, missing):
            with self.subTest(altered=altered):
                server = Server(checks=[current])
                server.metadata_at_read = lambda _, __: altered
                code, result, _ = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertEqual(result["check_annotations"], [])
                self.assertFalse(any("/annotations?" in request for request in server.requests))

    def test_annotation_count_change_or_short_page_cannot_claim_completion(self):
        current = check()
        current["output"]["annotations_count"] = 1
        for changed_after in (False, True):
            with self.subTest(changed_after=changed_after):
                server = Server(checks=[current])
                if changed_after:
                    server.annotations[501] = [annotation(1)]
                    altered = {**current, "output": {**current["output"], "annotations_count": 2}}
                    server.metadata_at_read = lambda _, read: current if read == 1 else altered
                code, result, out = self.run_export(server)
                self.assertEqual(code, 1)
                self.assertFalse(result["complete"])
                self.assertTrue((out / "poll-002-annotations/501/page-1.json").is_file())
                self.assertTrue((out / "poll-002-annotations/501/after.json").is_file())
                self.assertTrue((out / "analyses/1.sarif").is_file())

    def test_annotation_later_page_permission_failure_preserves_partial_evidence(self):
        current = check()
        current["output"]["annotations_count"] = 101
        server = Server(checks=[current])
        server.annotations[501] = [annotation(line) for line in range(1, 102)]
        server.annotation_forbidden_page = 2
        code, result, out = self.run_export(server)
        self.assertEqual(code, 1)
        self.assertIn("HTTP 403", result["error"])
        self.assertEqual(len(json.loads((out / "poll-002-annotations/501/page-1.json").read_text())), 100)
        self.assertFalse((out / "poll-002-annotations/501/page-2.json").exists())
        self.assertTrue((out / "analyses/1.sarif").is_file())

    def test_annotation_checks_keep_head_and_verified_merge_provenance_separate(self):
        server = Server([analysis(1), analysis(2, MERGE_REF, MERGE)])
        server.merge_checks = [check(ident=502, commit=MERGE)]
        code, result, _ = self.run_export(server)
        self.assertEqual(code, 0)
        self.assertEqual([(row["id"], row["head_sha"], row["source_kind"])
                          for row in result["check_annotations"]],
                         [(501, HEAD, "head"), (502, MERGE, "prospective-merge")])
        self.assertTrue(all(row["gate_alert_count_from_title"] is None
                            for row in result["check_annotations"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
