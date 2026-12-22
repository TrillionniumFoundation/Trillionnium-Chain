"""Pure complete-original JSONL oracle checks; no Worker is qualified here."""
from __future__ import annotations
import copy
import json
import unittest
from hia.platform.worker_decisions import audit_jsonl_cli as subject

class CompleteJsonlOracleTests(unittest.TestCase):
    def test_complete_original_reputation_and_field_order(self):
        expected = {
            3: ("accepted", 3, 3, 10000, 10000, 0, 0),
            -1: ("adapter_retry_exhausted", -1, 2, 6666, -3333, 1, 13333),
            -2: ("verifier_rejected", -2, 1, 3333, -6666, 2, 16666),
            -3: ("adapter_non_retriable", -3, 0, 0, -10000, 3, 20000)}
        row = subject.record(1)
        for delta, values in expected.items():
            row["reputation_delta"] = delta
            result = subject.complete_projection(row)
            self.assertEqual(tuple(result), subject.display.EXPORT_FIELDS)
            self.assertEqual(tuple(result[k] for k in subject.REPUTATION_FIELDS), values)
        for delta in (None, 0, 1, -2147483648, 2147483647):
            row["reputation_delta"] = delta
            result = subject.complete_projection(row)
            self.assertTrue(all(result[k] is None for k in subject.REPUTATION_FIELDS))

    def test_full_integer_and_null_serialization_is_exact(self):
        row = subject.record(1)
        row.update(task_id=(1 << 64) - 1, reputation_delta=None)
        expected = subject.complete_projection(row)
        payload = subject.jsonl_bytes([expected])
        self.assertIn(b'"task_id":18446744073709551615,', payload)
        for field in subject.REPUTATION_FIELDS:
            self.assertIn(('"' + field + '":null').encode(), payload)
        self.assertEqual(subject.validate_complete_jsonl(payload, [expected]), [expected])
        self.assertNotIn(b"\r", payload)
        self.assertTrue(payload.endswith(b"}\n"))

    def test_string_escaping_and_unicode_are_exact(self):
        row = subject.record(1)
        row["request_id"] = '"\\/\b\f\n\r\t\0\x01\x1f|鏈🧾\u2028\u2029'
        expected = subject.complete_projection(row)
        payload = subject.jsonl_bytes([expected])
        prefix = ('{"request_id":"\\"\\\\/\\b\\f\\n\\r\\t\\u0000\\u0001\\u001f|'
                  '鏈🧾\u2028\u2029","task_id":').encode()
        self.assertTrue(payload.startswith(prefix), payload[:180])
        self.assertEqual(payload.count(b"\n"), 1)
        self.assertEqual(subject.validate_complete_jsonl(payload, [expected]), [expected])

    def test_missing_reordered_duplicate_or_changed_fields_refuse(self):
        expected = subject.complete_projection(subject.record(1))
        payload = subject.jsonl_bytes([expected])
        self.assertEqual(subject.validate_complete_jsonl(payload, [expected]), [expected])
        missing = dict(expected)
        del missing["adapter"]
        reversed_fields = dict(reversed(list(expected.items())))
        changed = dict(expected, reputation_delta=999)
        duplicate = payload.replace(b'{"request_id":', b'{"request_id":"duplicate","request_id":', 1)
        for bad in (subject.jsonl_bytes([missing]), subject.jsonl_bytes([reversed_fields]),
                    subject.jsonl_bytes([changed]), duplicate, payload[:-1], payload + b"\n"):
            with self.subTest(bad=bad[:60]):
                with self.assertRaises(ValueError):
                    subject.validate_complete_jsonl(bad, [expected])

    def test_empty_and_excluded_inputs_have_no_export_bytes(self):
        for scenario in ("empty", "all-excluded"):
            rows = subject.success_rows(scenario)
            expected = subject.expectations(rows)
            self.assertEqual(expected, [])
            self.assertEqual(subject.jsonl_bytes(expected), b"")
            self.assertEqual(subject.validate_complete_jsonl(b"", expected), [])
            summary = subject.fixture_summary(scenario, rows, subject.transport.encode(rows), expected)
            self.assertEqual(summary["selected_records"], 0)
        with self.assertRaises(ValueError):
            subject.validate_complete_jsonl(b"\n", [])

    def test_small_scenarios_preserve_order_duplicates_and_complete_fields(self):
        counts = {"complete-eighteen-fields": 513, "escaped-unicode": 256, "many-rows-1025": 1025}
        for scenario, count in counts.items():
            rows = subject.success_rows(scenario)
            original = copy.deepcopy(rows)
            expected = subject.expectations(rows)
            self.assertEqual(len(expected), count)
            self.assertEqual(rows, original)
            self.assertEqual([r["request_id"] for r in expected], [r["request_id"] for r in rows])
            self.assertTrue(all(tuple(r) == subject.display.EXPORT_FIELDS for r in expected))
            source = subject.transport.encode(rows)
            summary = subject.fixture_summary(scenario, rows, source, expected)
            payload = subject.jsonl_bytes(expected)
            self.assertEqual(summary["expected_complete_jsonl"], subject.transport.identity(payload))
            self.assertEqual(subject.validate_complete_jsonl(payload, expected), expected)

    def test_wide_ascii_and_utf8_inputs_exceed_old_fixed_capacity(self):
        for scenario in ("wide-request", "wide-utf8-request"):
            rows = subject.success_rows(scenario)
            source = subject.transport.encode(rows)
            expected = subject.expectations(rows)
            summary = subject.fixture_summary(scenario, rows, source, expected)
            self.assertEqual(summary["maximum_raw_request_bytes"], (17 << 20) + 4097)
            self.assertGreater(summary["expected_complete_jsonl"]["bytes"], 17 << 20)
            self.assertFalse(summary["actual_queries_expected"])
        self.assertIn("鏈🧾", rows[1]["request_id"])

    def test_output_expansion_uses_measured_complete_json_not_raw_length(self):
        rows = subject.success_rows("wide-escaped-request")
        expected = subject.expectations(rows)
        source = subject.transport.encode(rows)
        summary = subject.fixture_summary("wide-escaped-request", rows, source, expected)
        self.assertEqual(summary["maximum_raw_request_bytes"], (3 << 20) + 8193)
        self.assertGreater(summary["expected_complete_jsonl"]["bytes"], 18 << 20)
        self.assertLess(len(source), 64 << 20)

    def test_near_journal_limit_keeps_selected_request_wide(self):
        rows = subject.success_rows("near-journal-limit")
        expected = subject.expectations(rows)
        source = subject.transport.encode(rows)
        summary = subject.fixture_summary("near-journal-limit", rows, source, expected)
        self.assertEqual(len(source), (64 << 20) - 4096)
        self.assertGreater(summary["maximum_raw_request_bytes"], 63 << 20)
        self.assertGreater(summary["expected_complete_jsonl"]["bytes"], 63 << 20)
        self.assertEqual(len(expected), 3)
        self.assertFalse(summary["actual_queries_expected"])

    def test_full_original_record_domain_still_fits_original_query_guards(self):
        rows = subject.success_rows("full-100000")
        expected = subject.expectations(rows)
        source = subject.transport.encode(rows)
        summary = subject.fixture_summary("full-100000", rows, source, expected)
        self.assertEqual(len(rows), 100000)
        self.assertEqual(len(expected), 100000)
        self.assertLessEqual(summary["expected_complete_jsonl"]["bytes"], 64 << 20)
        self.assertTrue(summary["actual_queries_expected"])

    def test_unreviewed_provider_projection_and_unknown_scenario_refuse(self):
        row = subject.record(1)
        row["provider_request_id"] = "unreviewed"
        with self.assertRaises(ValueError):
            subject.complete_projection(row)
        with self.assertRaises(ValueError):
            subject.success_rows("unknown")

    def test_invocation_roster_excludes_oversized_queries(self):
        self.assertEqual(subject.EXPORT_INVOCATIONS, 40)
        self.assertEqual(subject.QUERY_INVOCATIONS, 30)
        self.assertEqual(len(subject.SCENARIOS), 10)
        self.assertEqual(len(subject.QUERY_SCENARIOS), 5)
        self.assertTrue(set(subject.QUERY_SCENARIOS).issubset(subject.SCENARIOS))
        self.assertTrue(all(not name.startswith("wide-") for name in subject.QUERY_SCENARIOS))
        self.assertNotIn("near-journal-limit", subject.QUERY_SCENARIOS)
        self.assertTrue(subject.REVIEWED_PATHS.issubset(subject.SOURCE_PATHS))

if __name__ == "__main__":
    unittest.main()
