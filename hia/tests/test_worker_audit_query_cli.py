"""Pure query expectations and evidence guards; no Worker executions are synthesized."""
from __future__ import annotations
import ast, copy, json, os, tempfile, unittest
from pathlib import Path
from hia.platform.worker_decisions import audit_query_cli as cli


class WorkerAuditQueryCliTests(unittest.TestCase):
    def test_original_twenty_one_fields_and_decorators(self):
        case = cli.success_fixture("all-none")
        value = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[0])
        self.assertEqual(tuple(value), ("hit_indexes", "records"))
        self.assertEqual(value["hit_indexes"], [0])
        record = value["records"][0]
        self.assertEqual(tuple(record), (
            "request_id", "task_id", "status", "provider_request_id",
            "provenance_schema_version", "provenance_fingerprint", "provider", "model",
            "adapter", "agent_protocol", "compliance_profile", "reputation_label",
            "reputation_delta", "reputation_tier", "reputation_weight_bps",
            "reputation_score_bps", "reputation_rank_ordinal",
            "reputation_gap_bps_from_best", "proof_type", "settlement_status",
            "timestamp_unix_ms"))
        self.assertEqual(record["settlement_status"], "")
        self.assertIsNone(record["proof_type"])
        self.assertIsNone(record["timestamp_unix_ms"])
        encoded = cli.pretty(value)
        self.assertIn(b'    {\n      "request_id": "query-0",\n', encoded)
        self.assertIn(b'      "settlement_status": "",\n      "timestamp_unix_ms": null\n    }', encoded)

    def test_empty_task_and_fingerprint_have_distinct_exact_output(self):
        case = cli.success_fixture("empty")
        task, _, fingerprint = cli.spec_list(case)
        self.assertEqual(cli.pretty(cli.query_value(case["rows"], case["index"], task)),
                         b'{\n  "hit_indexes": [],\n  "records": []\n}')
        self.assertEqual(cli.pretty(cli.query_value(case["rows"], case["index"], fingerprint)),
                         b'{\n  "hit_indexes": [],\n  "records": [],\n  "provenance_fingerprint": "opaque.key_7"\n}')
        self.assertEqual(fingerprint[1:3], ("--provenance-fingerprint", ' "OPAQUE.KEY_7" '))

    def test_unsorted_duplicate_hits_and_inconsistent_maps_are_preserved(self):
        case = cli.success_fixture("repeated-unsorted")
        output = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[0])
        self.assertEqual(output["hit_indexes"], [3, 0, 3, 1, 2, 0, 3])
        self.assertEqual([r["request_id"] for r in output["records"]],
                         ["query-3", "query-0", "query-3", "query-1", "query-2", "query-0", "query-3"])
        case = cli.success_fixture("inconsistent-maps")
        self.assertTrue(all(r["task_id"] != 7 for r in case["rows"]))
        self.assertEqual(case["index"]["by_task_id"]["0007"], [1, 0])
        self.assertIn(" unnormalized|\0鏈 ", case["index"]["by_model"])
        self.assertEqual(cli.query_value(case["rows"], case["index"], cli.spec_list(case)[0])["hit_indexes"],
                         [2, 0, 2])

    def test_full_integer_widths_and_present_empty_are_preserved(self):
        case = cli.success_fixture("full-integers")
        self.assertEqual([r["task_id"] for r in case["rows"]],
                         [0, 1, 4294967295, 4294967296, 18446744073709551615])
        output = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[0])
        self.assertEqual(len(output["records"]), 6)
        self.assertIn(b"18446744073709551615", cli.pretty(output))
        self.assertEqual({r["reputation_delta"] for r in output["records"]}, {-2147483648, 2147483647})
        self.assertEqual({r["reputation_tier"] for r in output["records"]}, {0, 255})
        self.assertEqual({r["reputation_weight_bps"] for r in output["records"]}, {0, 65535})
        none = cli.success_fixture("all-none")["rows"][0]
        present = cli.success_fixture("present-empty")["rows"][0]
        for key in cli.FIELDS[3:12]:
            self.assertIsNone(none[key])
            self.assertEqual(present[key], "")
        for key in cli.FIELDS[12:]:
            self.assertIsNone(none[key])
            self.assertEqual(present[key], 0)

    def test_option_patterns_and_query_raw_labels_remain_unmodified(self):
        case = cli.success_fixture("option-masks")
        self.assertEqual(len(case["rows"]), 128)
        for key in cli.FIELDS[3:]:
            self.assertTrue(any(row[key] is None for row in case["rows"]))
            self.assertTrue(any(row[key] is not None for row in case["rows"]))
        case = cli.success_fixture("raw-labels")
        self.assertEqual(case["key"], "***")
        self.assertEqual(cli.spec_list(case)[2][4], "***")
        output = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[0])
        self.assertEqual(output["records"][0]["provider_request_id"], "  not admitted by the exporter  ")
        self.assertEqual(output["records"][0]["agent_protocol"], "NOT-A-KNOWN-PROTOCOL")
        self.assertEqual(output["records"][0]["compliance_profile"], "  arbitrary\t ")
        self.assertEqual(output["records"][0]["provenance_fingerprint"], "unvalidated|鏈")

    def test_unicode_controls_and_raw_status_decoration(self):
        case = cli.success_fixture("escaped-unicode")
        self.assertEqual(len(case["rows"]), 131)
        output = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[0])
        encoded = cli.pretty(output)
        for fragment in (b'\\u0000', b'\\b', b'\\f', b'\\n', b'\\r', b'\\t', b'\\"',
                         "鏈🧾".encode(), "\u2028\u2029\u007f\u0085".encode()):
            self.assertIn(fragment, encoded)
        self.assertTrue(all(record["status"] == record["settlement_status"]
                            for record in output["records"]))
        self.assertEqual(json.loads(encoded), output)


    def test_unknown_fields_missing_options_and_blank_crlf_rows(self):
        case = cli.success_fixture("unknown-fields-blank-lines")
        raw_rows = [json.loads(line) for line in case["export"].splitlines() if line.strip()]
        self.assertEqual(len(raw_rows), 7)
        self.assertTrue(all("ignored_extra" in item for item in raw_rows))
        self.assertTrue(all(set(item) == {"request_id", "task_id", "status", "ignored_extra"} for item in raw_rows))
        for raw, expected in zip(raw_rows, case["rows"]):
            self.assertEqual({k: raw.get(k) for k in cli.FIELDS}, expected)
        output = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[0])
        self.assertEqual(output["hit_indexes"], [6, 0, 3, 6])
        self.assertTrue(all("ignored_extra" not in item for item in output["records"]))

    def test_exact_line_boundary_and_rust_crlf_counting(self):
        case = cli.success_fixture("exact-line-boundary")
        self.assertEqual(len(case["export"]), 1048577)
        self.assertEqual(len(case["export"].rstrip(b"\n")), 1048576)
        output = cli.pretty(cli.query_value(case["rows"], case["index"], cli.spec_list(case)[0]))
        self.assertGreater(len(output), 1 << 20)
        cli.admit_artifact(b"x" * (1 << 20) + b"\r\n")
        with self.assertRaisesRegex(ValueError, "line capacity"):
            cli.admit_artifact(b"x" * (1 << 20) + b"\r")
        with self.assertRaisesRegex(ValueError, "line capacity"):
            cli.admit_artifact(b"x" * ((1 << 20) + 1) + b"\n")

    def test_duplicate_row_amplification_exceeds_seventeen_mib(self):
        case = cli.success_fixture("repeated-large-rows")
        self.assertLess(len(case["export"]), 1 << 20)
        output = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[0])
        self.assertEqual(output["hit_indexes"], [0] * 19)
        self.assertEqual(len(output["records"]), 19)
        self.assertGreater(len(cli.pretty(output)), 17 << 20)

    def test_query_accepts_more_than_exporter_record_budget(self):
        case = cli.success_fixture("more-than-100000")
        self.assertEqual(len(case["rows"]), 100001)
        self.assertEqual(case["index"]["total_records"], 100001)
        self.assertEqual(len(case["index"]["by_task_id"]["7"]), 100001)
        self.assertEqual(case["index"]["by_task_id"]["7"][-1], 100000)
        self.assertEqual(case["export"].count(b"\n"), 100001)
        self.assertLess(len(case["export"]), 64 << 20)
        self.assertLess(len(case["index_raw"]), 64 << 20)

    def test_opaque_normalized_key_is_not_required_to_be_hex_or_row_fingerprint(self):
        case = cli.success_fixture("opaque-128-key")
        self.assertEqual(len(case["key"].encode()), 128)
        self.assertIn("z", case["key"])
        self.assertTrue(all(item["provenance_fingerprint"] is None for item in case["rows"]))
        spec = cli.spec_list(case)[2]
        output = cli.query_value(case["rows"], case["index"], spec)
        self.assertEqual(output["provenance_fingerprint"], case["key"])
        self.assertEqual(output["hit_indexes"], [0, 2, 1, 2])
        self.assertTrue(all(item["provenance_fingerprint"] is None for item in output["records"]))

    def test_near_artifact_limit_uses_bounded_blank_lines(self):
        case = cli.success_fixture("near-artifact-limit")
        self.assertEqual(len(case["export"]), (64 << 20) - 4096)
        self.assertEqual(len([line for line in case["export"].split(b"\n") if line.strip()]), 3)
        self.assertLessEqual(max(map(len, case["export"].split(b"\n"))), 1 << 20)
        self.assertEqual(case["index"]["total_records"], 3)

    def test_refusal_roster_and_diagnostic_precedence(self):
        self.assertEqual(len(cli.REFUSAL_SCENARIOS), 20)
        cases = {name: cli.refusal_fixture(name) for name in cli.REFUSAL_SCENARIOS}
        self.assertTrue(all(value["error"] for value in cases.values()))
        for name in ("neither-filter-first", "both-filters-first"):
            self.assertEqual(cases[name]["error"],
                "query-audit requires exactly one filter: --task-id or --provenance-fingerprint")
            self.assertEqual(cases[name]["index_kind"], "missing")
        self.assertEqual(cases["missing-index-first"]["extension"], "md")
        self.assertEqual(cases["format-before-read"]["index_raw"], b"{")
        self.assertEqual(cases["index-version-first"]["error"], "unsupported audit index version=2 (expected=1)")
        self.assertEqual(cases["index-total-first"]["error"], "audit index total_records mismatch: index=2 exports=1")
        self.assertEqual(cases["unselected-map-offset"]["error"],
            "audit index offset out of bounds: map=by_model key=a idx=1 total_records=1")
        self.assertEqual(cases["index-before-invalid-filter"]["args"], ["--provenance-fingerprint", "非ASCII"])
        self.assertEqual(cases["index-before-invalid-filter"]["error"], cases["index-version-first"]["error"])
        self.assertEqual(cases["invalid-filter"]["error"], "invalid provenance fingerprint filter")


    def test_fixture_content_metadata_and_directory_changes_are_detected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for change in ("content", "mode", "extra-name"):
                with self.subTest(change=change):
                    fixture = cli.prepare_fixture(root / change, cli.success_fixture("all-none"))
                    cli.validate_fixture(fixture)
                    if change == "content":
                        Path(fixture["export"]).write_bytes(b"{}\n")
                    elif change == "mode":
                        Path(fixture["export"]).chmod(0o640)
                    else:
                        (Path(fixture["directory"]) / "extra").write_bytes(b"")
                    with self.assertRaisesRegex(ValueError, "artifacts or their metadata changed"):
                        cli.validate_fixture(fixture)
            link = root / "link"
            link.symlink_to(root / "content" / "audit.jsonl")
            with self.assertRaisesRegex(ValueError, "symlink"):
                cli.state(link)

    def test_fixed_invocation_roster_survives_sorted_json_and_rejects_omissions(self):
        # Structural guard fixtures are not observations of Worker executions.
        specs = [list(spec) for spec in cli.spec_list({"key": "opaque.key_7", "primary_task": 7})]
        report = {"schema": cli.SCHEMA, "success_invocations": 96, "refusal_invocations": 40,
            "successes": {name: {"specs": copy.deepcopy(specs), "observations": {
                mode: {query: {} for query in cli.QUERY_NAMES} for mode in cli.MODES}}
                for name in cli.SUCCESS_SCENARIOS},
            "refusals": {name: {"observations": {mode: {} for mode in cli.MODES}}
                for name in cli.REFUSAL_SCENARIOS}}
        self.assertEqual(cli.SUCCESS_INVOCATIONS, 96)
        self.assertEqual(cli.REFUSAL_INVOCATIONS, 40)
        cli.validate_roster(json.loads(json.dumps(report, sort_keys=True)))
        for change in ("count", "scenario", "filter", "order", "profile"):
            broken = copy.deepcopy(report)
            if change == "count":
                broken["success_invocations"] -= 1
            elif change == "scenario":
                broken["refusals"].pop(cli.REFUSAL_SCENARIOS[-1])
            elif change == "filter":
                broken["successes"]["empty"]["observations"]["default"].pop("task-missing")
            elif change == "order":
                broken["successes"]["empty"]["specs"].reverse()
            else:
                broken["refusals"]["invalid-filter"]["observations"].pop("selfhost")
            with self.assertRaises(ValueError):
                cli.validate_roster(broken)

    def test_current_source_pins_and_no_historical_qualification_calls(self):
        self.assertEqual(len(cli.REVIEWED_PATHS), 9)
        self.assertTrue(cli.REVIEWED_PATHS.issubset(cli.SOURCE_PATHS))
        for name in ("row", "row_measure", "layout", "layout_measure"):
            self.assertIn("hia/src/worker_agent/audit_query_" + name + ".hepta", cli.SOURCE_PATHS)
        self.assertIn("hia/tests/worker_audit_ninth_parent_original.py", cli.SOURCE_PATHS)
        self.assertIn("hia/tests/worker_audit_verified_ninth_parent.py", cli.SOURCE_PATHS)
        self.assertIn("hia/tests/test_worker_audit_query_original.py", cli.SOURCE_PATHS)
        self.assertEqual(len(cli.FROZEN_HELPERS), 4)
        with self.assertRaisesRegex(ValueError, "exact reviewed current sources"):
            cli.validate_reviewed({})
        if cli.REVIEWED:
            cli.validate_reviewed(dict(cli.REVIEWED))
            broken = copy.deepcopy(cli.REVIEWED)
            broken[cli.AUDIT_PATH]["bytes"] += 1
            with self.assertRaises(ValueError):
                cli.validate_reviewed(broken)
        tree = ast.parse(Path(cli.__file__).read_text())
        forbidden = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in ("qualify", "strict_binding", "original_audit_binding")
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in ("previous", "index", "display", "transport")]
        self.assertEqual(forbidden, [])

    def test_raw_process_guard_rejects_timeout_launch_nonzero_and_changed_streams(self):
        # These local byte/metadata fixtures test validation only; no child is reported as run.
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli.transport.write_new(root / "stdout.raw", b"")
            cli.transport.write_new(root / "stderr.raw", b"expected failure\n")
            receipt = {"directory": str(root), "launched": True, "timed_out": False,
                       "returncode": 1, "stdout": cli.transport.identity(b""),
                       "stderr": cli.transport.identity(b"expected failure\n")}
            cli.transport.validate_process(receipt, returncode=1, stdout=b"", stderr=b"expected failure\n")
            for key, value in (("returncode", 0), ("timed_out", True), ("launched", False)):
                broken = dict(receipt); broken[key] = value
                with self.assertRaises(ValueError):
                    cli.transport.validate_process(broken, returncode=1, stdout=b"", stderr=b"expected failure\n")
            (root / "stderr.raw").write_bytes(b"changed\n")
            with self.assertRaisesRegex(ValueError, "exact target stderr"):
                cli.transport.validate_process(receipt, returncode=1, stdout=b"", stderr=b"expected failure\n")


if __name__ == "__main__":
    unittest.main()
