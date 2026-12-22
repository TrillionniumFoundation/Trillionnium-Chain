"""Pure fixture/oracle checks only; these tests do not qualify any Worker."""
from __future__ import annotations

import copy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_decisions import audit_index_cli as subject


class AuditIndexCliExpectations(unittest.TestCase):
    def sample(self):
        return subject.expectations(subject.success_rows("canonical-eight-maps"))

    def test_empty_index_has_original_ten_fields_and_exact_pretty_bytes(self):
        value = subject.expected_index([])
        self.assertEqual(tuple(value), subject.display.INDEX_FIELDS)
        raw = subject.pretty(value)
        self.assertEqual(len(raw), 236)
        self.assertFalse(raw.endswith(b"\n"))
        self.assertEqual(subject.validate_index(raw, []), value)

    def test_finite_projection_preserves_original_labels_and_provenance_material(self):
        row = subject.record(1)
        row.update(provenance_schema_version="LLM.v2", llm_provenance={
            "provider": ' Alpha "A" ', "model": " Model\\X ", "adapter": " Adapter ",
            "agent_protocol": "MCP", "compliance_profile": "CN.PII.Restricted"})
        value = subject.projection(row)
        material = 'schema=llm.v2;provider=Alpha "A";model=Model\\X;adapter=Adapter;agent_protocol=mcp;compliance_profile=cn-pii-restricted'
        self.assertEqual(value["provider"], 'Alpha "A"')
        self.assertEqual(value["model"], "Model\\X")
        self.assertEqual(value["agent_protocol"], "mcp")
        self.assertEqual(value["compliance_profile"], "cn-pii-restricted")
        self.assertEqual(value["provenance_fingerprint"], sha256(material.encode()).hexdigest())

    def test_schema_gate_and_absent_provenance_are_preserved(self):
        row = subject.record(2)
        row["provenance_schema_version"] = "LLM.v1"
        first = subject.projection(row)
        self.assertIsNone(first["agent_protocol"])
        self.assertIsNone(first["compliance_profile"])
        row["llm_provenance"] = None
        value = subject.projection(row)
        for field in ("provider", "model", "adapter", "agent_protocol",
                      "compliance_profile", "provenance_fingerprint"):
            self.assertIsNone(value[field])

    def test_unreviewed_projection_values_are_rejected(self):
        row = subject.record(1)
        row["llm_provenance"]["agent_protocol"] = "invented"
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            subject.projection(row)
        row = subject.record(1)
        row["llm_provenance"]["compliance_profile"] = "invented"
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            subject.projection(row)

    def test_global_maps_keep_string_task_order_and_cross_leaf_ordinals(self):
        rows = subject.success_rows("merge-129")
        expected = subject.expectations(rows)
        value = subject.expected_index(expected)
        self.assertEqual(tuple(value["by_task_id"]), ("0", "1", "10", "18446744073709551615", "2"))
        self.assertEqual(value["by_task_id"]["1"], list(range(0, 129, 5)))
        self.assertEqual(value["by_status_phase"]["terminal"], list(range(1, 129, 4)))
        self.assertEqual(value["by_status_phase"]["active"],
                         [i for i in range(129) if i % 4 != 1])
        self.assertIn(65, value["by_task_id"]["1"])
        self.assertIn(125, value["by_task_id"]["1"])
        self.assertEqual(tuple(name for name, _ in subject.MAP_FIELDS), subject.display.INDEX_FIELDS[2:])

    def test_exact_all_eight_map_bytes_refuse_mutation_omission_and_key_order(self):
        expected = self.sample()
        original = subject.expected_index(expected)
        for name, _ in subject.MAP_FIELDS:
            with self.subTest(map=name):
                self.assertTrue(original[name])
                changed = copy.deepcopy(original)
                key = next(iter(changed[name]))
                changed[name][key] = list(reversed(changed[name][key])) + [0]
                with self.assertRaisesRegex(ValueError, "eight-map"):
                    subject.validate_index(subject.pretty(changed), expected)
                omitted = copy.deepcopy(original)
                del omitted[name][key]
                with self.assertRaisesRegex(ValueError, "eight-map"):
                    subject.validate_index(subject.pretty(omitted), expected)
        reordered = dict(reversed(list(original.items())))
        with self.assertRaisesRegex(ValueError, "field order"):
            subject.validate_index(subject.pretty(reordered), expected)
        with self.assertRaisesRegex(ValueError, "eight-map"):
            subject.validate_index(subject.pretty(original) + b"\n", expected)

    def test_duplicate_nonfinite_and_incomplete_json_are_refused(self):
        for raw in (b'{"version":1,"version":1}', b'{"a":NaN}', b'{"a":', b"\xff"):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    subject.validate_index(raw, [])

    def test_selection_and_duplicate_rows_do_not_collapse_global_ordinals(self):
        rows = subject.success_rows("canonical-eight-maps")
        expected = subject.expectations(rows)
        self.assertEqual(len(rows), 521)
        self.assertEqual(len(expected), 518)
        self.assertEqual(expected[0], expected[-1])
        index = subject.expected_index(expected)
        key = str(expected[0]["task_id"])
        self.assertIn(0, index["by_task_id"][key])
        self.assertIn(len(expected) - 1, index["by_task_id"][key])
        self.assertEqual(subject.expectations(subject.success_rows("all-excluded")), [])

    def test_all_leaf_boundaries_are_exact_and_many_groups_cross_global_runs(self):
        for count in (63, 64, 65, 127, 128, 129):
            scenario = f"merge-{count}"
            rows = subject.success_rows(scenario)
            expected = subject.expectations(rows)
            summary = subject.fixture_summary(scenario, rows, subject.transport.encode(rows), expected)
            self.assertEqual(summary["selected_records"], count)
            self.assertEqual(summary["input_records"], count)
        rows = subject.success_rows("many-groups-1025")
        index = subject.expected_index(subject.expectations(rows))
        self.assertEqual(len(index["by_task_id"]), 1025)
        self.assertEqual(len(index["by_provider"]), 1025)
        self.assertEqual(len(index["by_model"]), 1025)
        self.assertEqual(index["by_task_id"]["1024"], [1024])

    def test_complete_100000_fixture_stays_in_original_journal_domain(self):
        rows = subject.success_rows("full-100000")
        source = subject.transport.encode(rows)
        expected = subject.expectations(rows)
        summary = subject.fixture_summary("full-100000", rows, source, expected)
        self.assertEqual(summary["input_records"], 100000)
        self.assertEqual(summary["selected_records"], 100000)
        self.assertGreater(summary["journal_bytes"], 17 << 20)
        self.assertLessEqual(summary["journal_bytes"], 64 << 20)
        self.assertTrue(all(summary["map_key_counts"].values()))

    def test_near_limit_uses_nonindexed_text_and_keeps_full_129_records(self):
        rows = subject.success_rows("near-journal-limit")
        source = subject.transport.encode(rows)
        expected = subject.expectations(rows)
        summary = subject.fixture_summary("near-journal-limit", rows, source, expected)
        self.assertEqual(summary["journal_bytes"], (64 << 20) - 4096)
        self.assertGreater(summary["maximum_nonindexed_text_bytes"], 63 << 20)
        self.assertEqual(summary["selected_records"], 129)
        self.assertEqual(subject.pretty(subject.expected_index(expected)),
                         subject.pretty(subject.expected_index(subject.expectations(
                             subject.success_rows("merge-129")))))

    def test_expectation_artifacts_are_rechecked_before_reuse(self):
        expected = self.sample()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            files = subject.expectation_files(directory, expected)
            summary = {"selected_records": len(expected), "expectation_files": files}
            self.assertEqual(subject.read_expectation(summary), expected)
            path = Path(files["index"]["path"])
            path.write_bytes(path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "expectation artifact"):
                subject.read_expectation(summary)

    def test_query_original_record_shape_and_order_keep_twenty_one_fields(self):
        expected = self.sample()
        exports = []
        for row in expected:
            full = {key: row.get(key) for key in subject.display.EXPORT_FIELDS}
            exports.append(full)
        for spec in subject.query_specs(expected):
            value = subject.query_value(exports, expected, spec)
            hits = subject.expected_index(expected)[spec[3]].get(spec[4], [])
            self.assertEqual(value["hit_indexes"], hits)
            self.assertEqual(len(value["records"]), len(hits))
            for ordinal, record in zip(hits, value["records"]):
                self.assertEqual(tuple(record), subject.display.EXPORT_FIELDS +
                                 ("proof_type", "settlement_status", "timestamp_unix_ms"))
                self.assertEqual({k: record[k] for k in subject.display.EXPORT_FIELDS}, exports[ordinal])
                self.assertEqual(record["settlement_status"], expected[ordinal]["status"])
                self.assertIsNone(record["proof_type"])
                self.assertIsNone(record["timestamp_unix_ms"])
            self.assertEqual("provenance_fingerprint" in value, spec[3] == "by_provenance_fingerprint")

    def test_query_missing_task_and_empty_index_return_real_empty_shape(self):
        specs = subject.query_specs([])
        for spec in specs:
            value = subject.query_value([], [], spec)
            self.assertEqual(value["hit_indexes"], [])
            self.assertEqual(value["records"], [])
        expected = self.sample()
        spec = subject.query_specs(expected)[1]
        self.assertEqual(subject.query_value([], expected, spec), {"hit_indexes": [], "records": []})

    def test_roster_requires_every_real_export_query_profile_and_format(self):
        report = {"schema": subject.SCHEMA, "success_invocations": 48,
                  "query_invocations": 30, "successes": {}}
        for scenario in subject.SCENARIOS:
            report["successes"][scenario] = {
                "observations": {mode: {fmt: {} for fmt in subject.FORMATS} for mode in subject.MODES},
                "queries": {mode: [{"name": name} for name in subject.QUERY_NAMES]
                    if scenario in subject.QUERY_SCENARIOS else [] for mode in subject.MODES}}
        subject.validate_roster(report)
        for mutation in ("format", "profile", "query", "count", "unexpected-query-profile"):
            changed = copy.deepcopy(report)
            row = changed["successes"]["empty"]
            if mutation == "format":
                del row["observations"]["selfhost"]["md"]
            elif mutation == "profile":
                del row["observations"]["default"]
            elif mutation == "query":
                row["queries"]["default"].pop()
            elif mutation == "count":
                changed["query_invocations"] -= 1
            else:
                row["queries"]["unexpected"] = []
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                subject.validate_roster(changed)

    def test_fixture_summary_rejects_excess_records_bytes_and_wrong_scenario_extent(self):
        rows = [subject.record(1)]
        expected = subject.expectations(rows)
        with self.assertRaisesRegex(ValueError, "merge-boundary"):
            subject.fixture_summary("merge-63", rows, subject.transport.encode(rows), expected)
        with self.assertRaisesRegex(ValueError, "journal domain"):
            subject.fixture_summary("empty", rows * 100001, b"", [])
        with self.assertRaisesRegex(ValueError, "complete-domain"):
            subject.fixture_summary("full-100000", rows, subject.transport.encode(rows), expected)
        with self.assertRaisesRegex(ValueError, "nonindexed"):
            subject.fixture_summary("near-journal-limit", rows, subject.transport.encode(rows), expected)

    def test_transport_display_and_consumer_roster_is_exact_and_separate(self):
        self.assertEqual(subject.EXPORT_INVOCATIONS, 48)
        self.assertEqual(subject.QUERY_INVOCATIONS, 30)
        self.assertEqual(subject.REVIEWED[subject.AUDIT_PATH]["bytes"], 71752)
        self.assertEqual(subject.REVIEWED[subject.DISPLAY_PATH]["bytes"], 26144)
        self.assertTrue(set(subject.REVIEWED).issubset(subject.SOURCE_PATHS))
        self.assertNotEqual(subject.REVIEWED[subject.AUDIT_PATH], subject.display.REVIEWED[subject.AUDIT_PATH])


if __name__ == "__main__":
    unittest.main()
