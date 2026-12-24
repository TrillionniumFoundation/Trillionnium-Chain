"""Independent lookup oracle and two-call actual-query fixture guards."""
from __future__ import annotations
import copy
import unittest
from unittest.mock import patch
from hia.platform.worker_decisions import audit_lookup_cli as cli


class AuditLookupCli(unittest.TestCase):
    def test_exact_original_character_classes_and_printable_ascii_domain(self):
        self.assertEqual(len(cli.RUST_WHITESPACE), 25)
        self.assertEqual(len(cli.INVISIBLE_FILLERS), 21)
        self.assertEqual(len(cli.CONTROLS), 65)
        self.assertNotIn(0x202A, cli.INVISIBLE_FILLERS)
        self.assertNotIn(0x2065, cli.INVISIBLE_FILLERS)
        self.assertNotIn(0x1C, cli.RUST_WHITESPACE)
        value = "A" + "".join(map(chr, range(0x20, 0x7F))) + "Z"
        self.assertEqual(cli.original_lookup(cli.wrapped(value, cli.DOUBLE)), value.lower())
        self.assertEqual(cli.original_lookup("***"), "***")

    def test_explicit_first_and_second_expectations_cover_the_complete_added_roster(self):
        cases = cli.success_cases()
        self.assertEqual(len(cases), 30)
        self.assertEqual(tuple(cases), cli.ADDED_SUCCESS_SCENARIOS)
        for name, (raw, first, second) in cases.items():
            with self.subTest(name=name):
                self.assertEqual(cli.original_lookup(raw), first)
                self.assertEqual(cli.original_lookup(first), second)
                self.assertNotIn("\0", raw)
                self.assertLess(len(raw.encode()), 65536)

    def test_plain_and_escaped_quotes_preserve_original_priority_and_sixteen_limit(self):
        for quote in cli.QUOTES:
            for escaped in (False, True):
                self.assertEqual(cli.original_lookup(cli.wrapped("AbC", quote, 16, escaped)), "abc")
                remaining = cli.wrapped("abc", quote, 1, escaped)
                self.assertEqual(cli.original_lookup(cli.wrapped("AbC", quote, 17, escaped)), remaining)
                self.assertEqual(cli.original_lookup(remaining), "abc")
        for depth, first_layers, second_layers in ((15, 0, 0), (16, 0, 0), (17, 1, 0),
                                                   (32, 16, 0), (33, 17, 1), (63, 47, 31)):
            first = cli.original_lookup(cli.wrapped("AbC", cli.SINGLE, depth))
            self.assertEqual(first, cli.wrapped("abc", cli.SINGLE, first_layers))
            self.assertEqual(cli.original_lookup(first), cli.wrapped("abc", cli.SINGLE, second_layers))

    def test_boundaries_are_removed_and_internal_fillers_controls_and_unicode_are_rejected(self):
        for point in cli.BOUNDARY:
            char = chr(point)
            self.assertEqual(cli.original_lookup(char + "AbC" + char), "abc")
            if point != 0x20:
                self.assertIsNone(cli.original_lookup("a" + char + "b"))
        self.assertEqual(cli.original_lookup("a  b"), "a  b")
        for char in ("\u202a", "\u2065", "é", "漢", "🧾"):
            self.assertIsNone(cli.original_lookup(char + "AbC"))
            self.assertIsNone(cli.original_lookup("AbC" + char))

    def test_length_is_checked_after_trimming_and_includes_unpeeled_quote_bytes(self):
        self.assertEqual(cli.original_lookup("A" * 128), "a" * 128)
        self.assertIsNone(cli.original_lookup("A" * 129))
        self.assertEqual(cli.original_lookup(cli.wrapped("A" * 126, cli.SINGLE, 17)),
                         cli.wrapped("a" * 126, cli.SINGLE))
        self.assertIsNone(cli.original_lookup(cli.wrapped("A" * 127, cli.SINGLE, 17)))
        for name in ("lookup-large-trimmable-whitespace", "lookup-large-trimmable-fillers"):
            raw, first, second = cli.success_cases()[name]
            self.assertGreater(len(raw.encode()), 32768)
            self.assertEqual((first, second), ("abc", "abc"))

    def test_mismatched_quotes_backslashes_and_internal_spaces_are_literal_keys(self):
        values = (cli.SINGLE + "AbC" + cli.DOUBLE, cli.SLASH + "AbC" + cli.SLASH,
                  "a  b/c:d[]{}|***", "AbC" + cli.SINGLE, cli.DOUBLE + "AbC")
        for raw in values:
            self.assertEqual(cli.original_lookup(raw), raw.lower())
            self.assertEqual(cli.original_lookup(cli.original_lookup(raw)), raw.lower())

    def test_first_key_hits_and_second_key_records_are_independent(self):
        case = cli.success_fixture("lookup-depth-17")
        result = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[2])
        self.assertEqual(result["provenance_fingerprint"], cli.wrapped("abc", cli.SINGLE))
        self.assertEqual(result["hit_indexes"], [0, 2, 0])
        self.assertEqual([row["request_id"] for row in result["records"]],
                         [case["rows"][1]["request_id"]] * 2)
        self.assertNotEqual(len(result["hit_indexes"]), len(result["records"]))

    def test_second_normalization_none_keeps_first_hits_and_returns_empty_records(self):
        for name in ("lookup-second-single-empty", "lookup-second-double-empty", "lookup-second-space-empty"):
            case = cli.success_fixture(name)
            self.assertIsNotNone(case["first_lookup"])
            self.assertIsNone(case["second_lookup"])
            result = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[2])
            self.assertEqual(result["hit_indexes"], [0, 2, 0])
            self.assertEqual(result["records"], [])
            self.assertEqual(result["provenance_fingerprint"], case["first_lookup"])

    def test_third_normalization_must_not_replace_the_second_lookup(self):
        for name in ("lookup-depth-33", "lookup-sixty-three-layers"):
            case = cli.success_fixture(name)
            second = case["second_lookup"]
            third = cli.original_lookup(second)
            self.assertNotEqual(second, third)
            mapping = case["index"]["by_provenance_fingerprint"]
            self.assertEqual(mapping[second], [1, 1])
            self.assertEqual(mapping[third], [2])
            result = cli.query_value(case["rows"], case["index"], cli.spec_list(case)[2])
            self.assertEqual([row["request_id"] for row in result["records"]],
                             [case["rows"][1]["request_id"]] * 2)

    def test_all_added_fixtures_keep_complete_index_validation_and_original_record_fields(self):
        for name in cli.ADDED_SUCCESS_SCENARIOS:
            case = cli.success_fixture(name)
            cli.validate_index(case["index"], len(case["rows"]))
            self.assertIsNone(cli.validation.original_index_error(case["index"], len(case["rows"])))
            cli.admit_artifact(case["export"]); cli.admit_artifact(case["index_raw"])
            for spec in cli.spec_list(case):
                result = cli.query_value(case["rows"], case["index"], spec)
                for record in result["records"]:
                    self.assertEqual(tuple(record), cli.QUERY_FIELDS)
                    self.assertEqual(tuple(record)[:18], cli.FIELDS)
                    self.assertIsNone(record["proof_type"])
                    self.assertIsNone(record["timestamp_unix_ms"])
                    self.assertEqual(record["settlement_status"], record["status"])

    def test_all_historical_scenarios_and_three_filter_names_are_retained(self):
        self.assertEqual(cli.SUCCESS_SCENARIOS[:21], cli.validation.SUCCESS_SCENARIOS)
        self.assertEqual(cli.REFUSAL_SCENARIOS[:41], cli.validation.REFUSAL_SCENARIOS)
        self.assertEqual((len(cli.SUCCESS_SCENARIOS), len(cli.REFUSAL_SCENARIOS)), (51, 65))
        self.assertEqual((cli.SUCCESS_INVOCATIONS, cli.REFUSAL_INVOCATIONS), (306, 130))
        self.assertEqual(cli.QUERY_NAMES, ("task-hit", "task-missing", "fingerprint-hit"))
        for name in cli.validation.REFUSAL_SCENARIOS:
            self.assertEqual(cli.refusal_fixture(name), cli.validation.refusal_fixture(name))

    def test_new_filter_refusals_use_valid_artifacts_and_exact_original_diagnostics(self):
        cases = cli.refused_cases()
        self.assertEqual(len(cases), 24)
        for name, raw in cases.items():
            case = cli.refusal_fixture(name)
            self.assertEqual(case["args"], ["--provenance-fingerprint", raw])
            self.assertIsNone(cli.original_lookup(raw))
            self.assertEqual(cli.refusal_diagnostic(case, {"export": "/x/a.jsonl", "index": "/x/i.json"}),
                             b"Error: invalid provenance fingerprint filter\n")
            self.assertEqual(case["export"], cli.validation.refusal_fixture("invalid-filter")["export"])
            self.assertEqual(case["index_raw"], cli.validation.refusal_fixture("invalid-filter")["index_raw"])

    def test_current_lookup_binding_cannot_be_replaced_by_the_prior_index_validator(self):
        from hia.tests import worker_audit_original as original
        with patch.object(cli, "REVIEWED", {}), patch.object(original, "original_audit_binding") as binding:
            with self.assertRaisesRegex(ValueError, "exact reviewed current sources"):
                cli.strict_binding({})
            binding.assert_not_called()
        reviewed = {name: {"bytes": 1, "sha256": "0" * 64} for name in cli.REVIEWED_PATHS}
        reviewed.update(cli.FROZEN_HELPERS)
        current = {"active_file_bytes": 1, "active_file_sha256": "0" * 64,
                   "query_projection_applied": True, "index_validation_projection_applied": True}
        real_root = cli.query.ROOT
        with patch.object(cli, "ROOT", real_root), patch.object(cli, "REVIEWED", reviewed), \
                patch.object(cli.validation, "__file__", str(real_root / "hia/platform/worker_decisions/audit_index_validation_cli.py")), \
                patch.object(original, "original_audit_binding", return_value=current), \
                patch.object(cli.validation, "qualify") as historical_run, \
                patch.object(cli.validation, "strict_binding") as historical_binding:
            with self.assertRaisesRegex(ValueError, "strict current lookup consumer inverse"):
                cli.strict_binding(reviewed)
            current["lookup_projection_applied"] = True
            self.assertEqual(cli.strict_binding(reviewed), current)
            historical_run.assert_not_called()
            historical_binding.assert_not_called()

    def test_every_frozen_helper_and_seventeen_reviewed_sources_remain_required(self):
        self.assertEqual(len(cli.REVIEWED_PATHS), 17)
        self.assertEqual(len(cli.FROZEN_HELPERS), 6)
        reviewed = {name: {"bytes": 1, "sha256": "0" * 64} for name in cli.REVIEWED_PATHS}
        reviewed.update(cli.FROZEN_HELPERS)
        with patch.object(cli, "REVIEWED", reviewed):
            cli.validate_reviewed(reviewed)
            for name in cli.REVIEWED_PATHS:
                changed = copy.deepcopy(reviewed)
                changed[name]["sha256"] = "1" * 64
                with self.assertRaisesRegex(ValueError, "exact reviewed current sources"):
                    cli.validate_reviewed(changed)


    def test_actual_qualifier_captures_current_sources_before_worker_execution(self):
        import tempfile
        from pathlib import Path
        from hia.tests import worker_audit_original as original
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            expected = {}
            for name in cli.SOURCE_PATHS:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                raw = ("unreviewed-source-fixture:" + name + "\n").encode()
                path.write_bytes(raw)
                expected[name] = cli.transport.identity(raw)
            workers = {}
            for mode in cli.MODES:
                path = root / ("unused-" + mode + "-worker")
                path.write_bytes(("must-not-execute:" + mode).encode())
                path.chmod(0o500)
                workers[mode] = path
            output = root / "rejected-before-execution"
            with patch.object(cli, "ROOT", root), patch.object(cli, "invoke") as invoke, \
                    patch.object(original, "original_audit_binding") as binding:
                self.assertEqual(cli.source_snapshot(), expected)
                with self.assertRaisesRegex(ValueError, "exact reviewed current sources"):
                    cli.qualify(output, workers)
                invoke.assert_not_called()
                binding.assert_not_called()
            self.assertFalse(output.exists())



if __name__ == "__main__":
    unittest.main()
