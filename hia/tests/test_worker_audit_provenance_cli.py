"""Pure provenance fixture/validator tests; no Worker or native entry is run."""
from __future__ import annotations

import copy
from hashlib import sha256
import inspect
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from hia.platform.worker_decisions import audit_provenance_cli as subject


class ProvenanceCliTests(unittest.TestCase):
    def refuse(self, message, operation):
        with self.assertRaises(ValueError) as caught:
            operation()
        self.assertEqual(str(caught.exception), message)

    def test_all_alias_cases_bind_original_main_match_arms(self):
        path = subject.jsonl.ROOT / subject.MAIN_PATH
        source = path.read_text()
        start = source.index("pub(crate) fn normalized_agent_protocol(")
        original = source[start:source.index("\n}\n", start) + 3]
        self.assertEqual(sha256(original.encode()).hexdigest(), subject.ORIGINAL_PROTOCOL_SHA256)
        arms = re.search(r'match alias_key \{([\s\S]*?)=> Some\("mcp"\.to_string\(\)\),([\s\S]*?)=> Some\("a2a"\.to_string\(\)\),', original)
        self.assertIsNotNone(arms)
        self.assertEqual(tuple(re.findall(r'"([a-z0-9]+)"', arms[1])), subject.MCP_ALIASES)
        self.assertEqual(tuple(re.findall(r'"([a-z0-9]+)"', arms[2])), subject.A2A_ALIASES)
        self.assertEqual(len(set(subject.MCP_ALIASES + subject.A2A_ALIASES)), 380)
        cases = subject.success_cases("protocol-aliases")
        self.assertEqual(len(cases), 1140)
        self.assertEqual({subject.project_case(c)["agent_protocol"] for c in cases}, {"mcp", "a2a"})
        self.assertTrue(all(len(c["row"]["llm_provenance"]["agent_protocol"].strip("\u2003\u3000").encode()) <= 128 for c in cases))

    def test_none_empty_and_request_profile_cases_are_explicit(self):
        requests = {tag: (raw, wanted) for tag, raw, wanted in subject.REQUEST_CASES}
        self.assertEqual(requests["request-none"], (None, None))
        self.assertEqual(requests["request-empty"], ("", None))
        self.assertEqual(requests["request-edges"], (" \0\ufeffReq_123-ab.C\u200b\u007f ", "Req_123-ab.C"))
        self.assertEqual(requests["request-interior-control"], ("Req\0A", None))
        profiles = {tag: (raw, wanted) for tag, raw, wanted in subject.PROFILE_CASES}
        self.assertEqual(profiles["profile-separators"], ("CN.PII/RESTRICTED_V1", "cn-pii-restricted-v1"))
        self.assertEqual(profiles["profile-space"], ("EU AUDIT", "eu-audit"))
        self.assertEqual(profiles["profile-adjacent"], ("EU  AUDIT", None))
        self.assertEqual(profiles["profile-tab"], ("EU\tAUDIT", None))

    def test_exact_unicode_whitespace_and_filler_membership(self):
        self.assertEqual(subject.RUST_WHITESPACE, (9, 10, 11, 12, 13, 32, 133, 160, 5760,
            8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202,
            8232, 8233, 8239, 8287, 12288))
        self.assertEqual(len(set(subject.FILLERS)), 21)
        self.assertNotIn(28, subject.RUST_WHITESPACE)
        self.assertNotIn(0xfeff, subject.RUST_WHITESPACE)
        cases = subject.success_cases("unicode-boundaries")
        by_tag = {tag: c for c in cases for tag in c["tags"] if tag.startswith(("white-", "filler-", "control-"))}
        for cp in subject.RUST_WHITESPACE:
            for field, expected in enumerate(("Req_1.X", "mcp", "cn-pii")):
                c = by_tag[f"white-{cp:x}-{field}-edge"]
                self.assertEqual(c["canonical"][field], expected)
            self.assertEqual(by_tag[f"white-{cp:x}-1-inside"]["canonical"][1], "mcp" if cp == 32 else None)
            self.assertEqual(by_tag[f"white-{cp:x}-2-inside"]["canonical"][2], "a-b" if cp == 32 else None)
        for cp in subject.FILLERS:
            self.assertEqual(by_tag[f"filler-{cp:x}-0-edge"]["canonical"][0], "Req_1.X")
            self.assertIsNone(by_tag[f"filler-{cp:x}-1-edge"]["canonical"][1])
            self.assertIsNone(by_tag[f"filler-{cp:x}-2-edge"]["canonical"][2])
        for cp in (28, 29, 30, 31, 127, 128, 159):
            self.assertEqual(by_tag[f"control-{cp:x}-0-edge"]["canonical"][0], "Req_1.X")
            self.assertIsNone(by_tag[f"control-{cp:x}-1-edge"]["canonical"][1])
            self.assertIsNone(by_tag[f"control-{cp:x}-2-edge"]["canonical"][2])

    def test_v2_gating_and_unchanged_fingerprint_material(self):
        case = subject.tagged(1)
        expected_material = b"schema=llm.v2;provider=P;model=M;adapter=A;agent_protocol=mcp;compliance_profile=cn-pii-restricted-v1"
        row = subject.project_case(case)
        self.assertEqual(row["provenance_fingerprint"], sha256(expected_material).hexdigest())
        self.assertEqual(row["provider_request_id"], "Req_123-ab.C")
        alternate = subject.tagged(1, (("different-request", "Other", "Other"), *subject.DEFAULT_CASES[1:]))
        self.assertEqual(subject.project_case(alternate)["provenance_fingerprint"], row["provenance_fingerprint"])
        for schema in (None, "", "LLM/v1", "unknown"):
            changed = subject.tagged(1, schema=schema)
            actual = subject.project_case(changed)
            self.assertIsNone(actual["agent_protocol"])
            self.assertIsNone(actual["compliance_profile"])
            self.assertEqual(actual["provider_request_id"], "Req_123-ab.C")
        self.assertEqual(subject.project_case(subject.tagged(1, schema="L-L_M/v.2")), row)

    def test_post_trim_length_edges_have_explicit_opposite_results(self):
        cases = subject.success_cases("post-trim-limits")
        by_tag = {tag: c for c in cases for tag in c["tags"] if tag.startswith("limit-")}
        for edge in ("False", "True"):
            self.assertEqual(by_tag[f"limit-0-128-{edge}"]["canonical"][0], "R" * 128)
            self.assertIsNone(by_tag[f"limit-0-129-{edge}"]["canonical"][0])
            self.assertEqual(by_tag[f"limit-1-128-{edge}"]["canonical"][1], "mcp")
            self.assertIsNone(by_tag[f"limit-1-129-{edge}"]["canonical"][1])
            self.assertEqual(by_tag[f"limit-2-64-{edge}"]["canonical"][2], "a-" + "b" * 62)
            self.assertIsNone(by_tag[f"limit-2-65-{edge}"]["canonical"][2])

    def test_all_eighteen_fields_reputation_and_full_integer_domain(self):
        cases = subject.success_cases("options-and-v2")
        for case in cases:
            self.assertEqual(tuple(subject.project_case(case)), subject.display.EXPORT_FIELDS)
        values = {
            3: ("accepted", 3, 3, 10000, 10000, 0, 0),
            -1: ("adapter_retry_exhausted", -1, 2, 6666, -3333, 1, 13333),
            -2: ("verifier_rejected", -2, 1, 3333, -6666, 2, 16666),
            -3: ("adapter_non_retriable", -3, 0, 0, -10000, 3, 20000)}
        case = subject.tagged(1)
        for delta in (None, 3, -1, -2, -3, 0, 1, -(1 << 31), (1 << 31) - 1):
            case["row"].update(task_id=(1 << 64) - 1, reputation_delta=delta)
            projected = subject.project_case(case)
            self.assertEqual(tuple(projected[k] for k in subject.jsonl.REPUTATION_FIELDS), values.get(delta, (None,) * 7))
            payload = subject.jsonl_bytes([projected])
            self.assertIn(b'"task_id":18446744073709551615,', payload)
            self.assertEqual(subject.validate_complete_jsonl(payload, [projected]), [projected])

    def test_small_fixtures_preserve_selected_order_and_duplicate_rows(self):
        cases = subject.success_cases("complete-pipeline-1025")
        original = copy.deepcopy(cases)
        expected = subject.expectations(cases)
        self.assertEqual(cases, original)
        self.assertEqual(len(cases), 1028)
        self.assertEqual(len(expected), 1026)
        self.assertEqual(expected[-1], expected[1])
        self.assertEqual(expected[-3], expected[1])
        self.assertEqual(expected[-2], subject.project_case(cases[64]))
        for scenario in ("empty", "all-excluded"):
            fixture = subject.success_cases(scenario)
            self.assertEqual(subject.expectations(fixture), [])
            source = subject.transport.encode([c["row"] for c in fixture])
            summary = subject.fixture_summary(scenario, fixture, source, [])
            self.assertTrue(summary["actual_queries_expected"])
            self.assertEqual(summary["expected_complete_jsonl"]["bytes"], 0)

    def test_each_wide_field_has_valid_and_none_cases_and_remains_queryable(self):
        for scenario, field in zip(("wide-request-id", "wide-protocol", "wide-compliance"), subject.FIELDS):
            cases = subject.success_cases(scenario)
            source = subject.transport.encode([c["row"] for c in cases])
            expected = subject.expectations(cases)
            summary = subject.fixture_summary(scenario, cases, source, expected)
            self.assertEqual(summary["maximum_raw_field_bytes"][field], (17 << 20) + 4097)
            self.assertLess(len(source), 64 << 20)
            self.assertLess(summary["expected_complete_jsonl"]["bytes"], 4096)
            self.assertIsNotNone(expected[1][field])
            self.assertIsNone(expected[2][field])
            self.assertTrue(summary["actual_queries_expected"])

    def test_near_journal_limit_retains_one_wide_normalized_request(self):
        cases = subject.success_cases("near-journal-limit")
        source = subject.transport.encode([c["row"] for c in cases])
        expected = subject.expectations(cases)
        summary = subject.fixture_summary("near-journal-limit", cases, source, expected)
        self.assertEqual(len(source), (64 << 20) - 4096)
        self.assertGreater(summary["maximum_raw_field_bytes"]["provider_request_id"], 63 << 20)
        self.assertEqual(expected[1]["provider_request_id"], "Near_Req-1")
        self.assertLess(summary["expected_complete_jsonl"]["bytes"], 4096)
        self.assertTrue(summary["actual_queries_expected"])

    def test_100000_rows_keep_global_profile_groups_and_fit_query_bounds(self):
        cases = subject.success_cases("full-100000")
        source = subject.transport.encode([c["row"] for c in cases])
        expected = subject.expectations(cases)
        summary = subject.fixture_summary("full-100000", cases, source, expected)
        self.assertEqual(len(cases), 100000)
        self.assertEqual(summary["selected_records"], 100000)
        self.assertLessEqual(len(source), 64 << 20)
        self.assertLessEqual(summary["expected_complete_jsonl"]["bytes"], 64 << 20)
        self.assertLessEqual(summary["expected_index"]["bytes"], 64 << 20)
        self.assertEqual(expected[0]["compliance_profile"], "p-000000")
        self.assertEqual(expected[-1]["compliance_profile"], "p-099999")
        groups = subject.index.expected_index(expected)
        self.assertEqual(len(groups["by_compliance_profile"]), 100000)
        self.assertEqual(groups["by_compliance_profile"]["p-099999"], [99999])
        self.assertEqual(len(groups["by_provenance_fingerprint"]), 100000)
        self.assertEqual(len(groups["by_task_id"]["0"]), 12500)

    def test_jsonl_and_markdown_use_complete_independent_projection(self):
        case = subject.tagged(1)
        case["row"]["request_id"] = 'request|"\\\n\r\0鏈'
        expected = [subject.project_case(case)]
        payload = subject.jsonl_bytes(expected)
        self.assertEqual(subject.validate_complete_jsonl(payload, expected), expected)
        markdown = subject.display.markdown_bytes(expected)
        self.assertIn(b"request\\|", markdown)
        self.assertIn(b"Req_123-ab.C", markdown)
        self.assertIn(b"cn-pii-restricted-v1", markdown)
        self.assertEqual(len(markdown.split(b"\n")), 4)
        changed = dict(expected[0], provider_request_id="wrong")
        with self.assertRaises(ValueError):
            subject.validate_complete_jsonl(subject.jsonl_bytes([changed]), expected)
        with self.assertRaises(ValueError):
            subject.validate_complete_jsonl(subject.jsonl_bytes([dict(reversed(list(expected[0].items())))]), expected)

    def test_query_bytes_cover_all_twenty_one_fields_and_exact_order(self):
        expected = [subject.project_case(subject.tagged(1))]
        spec = subject.index.query_specs(expected)[0]
        row = dict(expected[0], proof_type=None,
                   settlement_status=expected[0]["status"], timestamp_unix_ms=None)
        wanted = {"hit_indexes": [0], "records": [row]}
        payload = subject.index.pretty(wanted) + b"\n"
        self.assertEqual(subject.validate_query_payload(payload, expected, spec), wanted)
        self.assertEqual(len(row), 21)
        missing = copy.deepcopy(wanted); del missing["records"][0]["proof_type"]
        self.refuse("Provenance query requires all twenty-one original record fields",
                    lambda: subject.validate_query_payload(subject.index.pretty(missing) + b"\n", expected, spec))
        wrong = copy.deepcopy(wanted); wrong["records"][0]["settlement_status"] = "wrong"
        self.refuse("Provenance query differs from complete independent original bytes",
                    lambda: subject.validate_query_payload(subject.index.pretty(wrong) + b"\n", expected, spec))
        self.refuse("Provenance query differs from complete independent original bytes",
                    lambda: subject.validate_query_payload(payload[:-1], expected, spec))

    def test_process_validation_preserves_nonzero_timeout_launch_and_raw_stream_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "stdout.raw").write_bytes(b"expected\n")
            (root / "stderr.raw").write_bytes(b"")
            receipt = {"directory": str(root), "launched": True, "timed_out": False,
                "returncode": 0, "stdout": subject.transport.identity(b"expected\n"),
                "stderr": subject.transport.identity(b"")}
            check = lambda value: subject.transport.validate_process(value, returncode=0, stdout=b"expected\n", stderr=b"")
            check(receipt)
            for field, value in (("returncode", 1), ("timed_out", True), ("launched", False)):
                changed = dict(receipt, **{field: value})
                self.refuse("Actual selection CLI child returned an unexpected process result", lambda: check(changed))
            (root / "stdout.raw").write_bytes(b"changed\n")
            self.refuse("Actual selection CLI child differs from the exact target stdout", lambda: check(receipt))

    def test_source_binding_requires_complete_ninth_pins_and_frozen_transport(self):
        message = "Provenance CLI requires the exact reviewed ninth consumer and immutable helpers"
        self.refuse(message, lambda: subject.validate_reviewed({}))
        self.refuse(message, lambda: subject.strict_binding({}))
        self.assertTrue(subject.REVIEWED_PATHS.issubset(subject.SOURCE_PATHS))
        for suffix in ("worker_audit_eighth_parent_original.py",
                       "worker_audit_verified_eighth_parent.py",
                       "test_worker_audit_provenance_original.py"):
            self.assertIn("hia/tests/" + suffix, subject.SOURCE_PATHS)
        reviewed = {name: {"bytes": 1, "sha256": "1" * 64} for name in subject.REVIEWED_PATHS}
        reviewed.update(copy.deepcopy(subject.FROZEN_HELPERS))
        with patch.object(subject, "REVIEWED", reviewed):
            subject.validate_reviewed(reviewed)
            missing = dict(reviewed); del missing[subject.AUDIT_PATH]
            self.refuse(message, lambda: subject.validate_reviewed(missing))
        changed = copy.deepcopy(reviewed)
        changed[subject.JSONL_PATH]["sha256"] = "2" * 64
        with patch.object(subject, "REVIEWED", changed):
            self.refuse(message, lambda: subject.validate_reviewed(changed))
        for relative, identity in subject.FROZEN_HELPERS.items():
            self.assertEqual(subject.transport.file_identity(subject.jsonl.ROOT / relative), identity)

    def test_fixed_roster_requires_all_exports_and_all_queryable_scenarios(self):
        self.assertEqual(subject.EXPORT_INVOCATIONS, 48)
        self.assertEqual(subject.QUERY_INVOCATIONS, 72)
        self.assertEqual(subject.QUERY_SCENARIOS, subject.SCENARIOS)
        report = {"schema": subject.SCHEMA, "success_invocations": 48, "query_invocations": 72,
            "successes": {name: {"observations": {mode: {fmt: {} for fmt in subject.FORMATS}
                for mode in subject.MODES}, "queries": {mode: [{"name": q} for q in subject.QUERY_NAMES]
                for mode in subject.MODES}} for name in subject.SCENARIOS}}
        subject.validate_roster(report)
        for mutate, message in (
            (lambda r: r.update(schema="old-schema"), "Provenance actual invocation roster differs"),
            (lambda r: r["successes"].pop("wide-request-id"), "Provenance actual invocation roster differs"),
            (lambda r: r.update(query_invocations=71), "Provenance actual invocation roster differs"),
            (lambda r: r["successes"]["empty"]["observations"].pop("selfhost"),
             "Provenance Worker profile or query roster differs"),
            (lambda r: r["successes"]["empty"]["observations"]["default"].pop("md"),
             "Provenance actual format roster differs"),
            (lambda r: r["successes"]["empty"]["queries"]["default"][0].update(name="wrong"),
             "Provenance actual query roster differs")):
            changed = copy.deepcopy(report); mutate(changed)
            self.refuse(message, lambda: subject.validate_roster(changed))

    def test_case_capacity_and_unknown_scenario_refuse_before_real_execution(self):
        self.refuse("Unknown provenance scenario", lambda: subject.success_cases("unknown"))
        case = subject.tagged(1)
        self.refuse("Provenance fixture exceeds the original journal domain",
                    lambda: subject.fixture_summary("options-and-v2", [case] * 100001, b"", []))
        expected = subject.project_case(case)
        expected["request_id"] = "x" * ((1 << 20) + 1)
        self.refuse("Normalized provenance output exceeds original query artifact limits",
                    lambda: subject.fixture_summary("options-and-v2", [case],
                        subject.transport.encode([case["row"]]), [expected]))

    def test_complete_query_cross_profile_comparison_rereads_actual_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            observed = {mode: [] for mode in subject.MODES}
            for mode in subject.MODES:
                for name in subject.QUERY_NAMES:
                    directory = root / f"{mode}-{name}"; directory.mkdir()
                    (directory / "stdout.raw").write_bytes(name.encode())
                    observed[mode].append({"name": name, "process": {"directory": str(directory)}})
            result = subject.compare_queries(observed)
            self.assertEqual(set(result), set(subject.QUERY_NAMES))
            path = Path(observed["selfhost"][1]["process"]["directory"]) / "stdout.raw"
            path.write_bytes(b"changed")
            self.refuse("Default/selected complete query bytes differ",
                        lambda: subject.compare_queries(observed))

    def test_historical_qualification_and_binding_entrypoints_are_not_called(self):
        import ast
        source = inspect.getsource(subject)
        tree = ast.parse(source)
        banned = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in ("qualify", "strict_binding"):
                    banned.append(ast.unparse(node.func))
        self.assertEqual(banned, [])
        self.assertIn('binding.get("provenance_projection_applied") is True', source)
        self.assertIn("compare_queries(summary[\"queries\"])", source)
        self.assertIn("for summary in report[\"successes\"].values()", source)


if __name__ == "__main__":
    unittest.main()
