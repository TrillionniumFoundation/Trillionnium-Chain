"""Independent fixture, ordering and evidence guards for complete index validation."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from hia.platform.worker_decisions import audit_index_validation_cli as cli


class AuditIndexValidationCli(unittest.TestCase):
    def test_all_previous_scenarios_are_retained_and_new_rosters_are_exact(self):
        self.assertEqual(cli.SUCCESS_SCENARIOS[:len(cli.query.SUCCESS_SCENARIOS)],
                         cli.query.SUCCESS_SCENARIOS)
        self.assertEqual(cli.REFUSAL_SCENARIOS[:len(cli.query.REFUSAL_SCENARIOS)],
                         cli.query.REFUSAL_SCENARIOS)
        self.assertEqual(len(set(cli.SUCCESS_SCENARIOS)), 21)
        self.assertEqual(len(set(cli.REFUSAL_SCENARIOS)), 41)
        self.assertEqual((cli.SUCCESS_INVOCATIONS, cli.REFUSAL_INVOCATIONS), (126, 82))
        self.assertEqual(cli.QUERY_NAMES, ("task-hit", "task-missing", "fingerprint-hit"))
        for name in cli.query.REFUSAL_SCENARIOS:
            self.assertEqual(cli.refusal_fixture(name), cli.query.refusal_fixture(name))

    def test_added_successes_preserve_artifacts_fields_and_all_three_queries(self):
        for name in cli.ADDED_SUCCESS_SCENARIOS:
            with self.subTest(name=name):
                fixture = cli.success_fixture(name)
                cli.admit_artifact(fixture["export"])
                cli.admit_artifact(fixture["index_raw"])
                parsed = json.loads(fixture["index_raw"])
                self.assertEqual(parsed, fixture["index"])
                self.assertIsNone(cli.original_index_error(parsed, len(fixture["rows"])))
                for spec in cli.spec_list(fixture):
                    result = cli.query_value(fixture["rows"], parsed, spec)
                    hits = parsed[spec[3]].get(spec[4], [])
                    self.assertEqual(result["hit_indexes"], hits)
                    self.assertEqual(len(result["records"]), len(hits))
                    for actual, offset in zip(result["records"], hits, strict=True):
                        self.assertEqual(tuple(actual), cli.QUERY_FIELDS)
                        self.assertEqual(tuple(actual)[:18], cli.FIELDS)
                        self.assertEqual({k: actual[k] for k in cli.FIELDS}, fixture["rows"][offset])
                        self.assertIsNone(actual["proof_type"])
                        self.assertIsNone(actual["timestamp_unix_ms"])
                        self.assertEqual(actual["settlement_status"], actual["status"])

    def test_empty_records_accept_nonempty_maps_and_arbitrary_empty_arrays(self):
        fixture = cli.success_fixture("index-empty-key-domain")
        self.assertEqual(fixture["rows"], [])
        for mapping in cli.MAPS:
            self.assertTrue(fixture["index"][mapping])
            self.assertTrue(set(cli.original_key_domain()).issubset(fixture["index"][mapping]))
            self.assertTrue(all(offsets == [] for offsets in fixture["index"][mapping].values()))
        self.assertIsNone(cli.original_index_error(fixture["index"], 0))

    def test_arbitrary_keys_and_duplicate_unsorted_offsets_remain_valid(self):
        fixture = cli.success_fixture("index-wide-key-domain")
        for mapping in cli.MAPS:
            entries = fixture["index"][mapping]
            self.assertIn("", entries)
            self.assertIn("\0", entries)
            self.assertIn("漢字", entries)
            self.assertIn("{index_path}", entries)
            self.assertIn([2, 0, 2, 1], entries.values())
            self.assertIn([], entries.values())
        self.assertIsNone(cli.original_index_error(fixture["index"], 3))

    def test_entry_counts_and_wide_keys_do_not_inherit_old_kernel_budgets(self):
        many = cli.success_fixture("index-more-entries-than-records")
        self.assertEqual(len(many["rows"]), 1)
        self.assertTrue(all(len(many["index"][name]) > 1024 for name in cli.MAPS))
        wide = cli.success_fixture("index-large-empty-key")
        for mapping in cli.MAPS:
            self.assertGreater(max(len(key.encode()) for key in wide["index"][mapping]), 65536)
        self.assertLess(len(wide["index_raw"]), cli.MAX_BYTES)
        self.assertLess(max(map(len, wide["index_raw"].splitlines())), cli.MAX_LINE_BYTES)

    def test_duplicate_json_map_key_keeps_original_serde_last_value(self):
        fixture = cli.success_fixture("index-duplicate-json-keys")
        self.assertIn(b'"7":[18446744073709551615],"7":[0]', fixture["index_raw"])
        parsed = json.loads(fixture["index_raw"])
        self.assertEqual(parsed["by_task_id"], {"7": [0]})
        self.assertIsNone(cli.original_index_error(parsed, 1))
        self.assertEqual(cli.query_value(fixture["rows"], parsed, cli.spec_list(fixture)[0])["hit_indexes"], [0])

    def test_full_usize_bounds_are_compared_without_narrowing(self):
        value = cli.generic_index(cli.U64_MAX, [cli.U64_MAX - 1, 0, cli.U64_MAX - 1])
        self.assertIsNone(cli.original_index_error(value, cli.U64_MAX))
        value["by_status"][""] = [cli.U64_MAX]
        self.assertEqual(cli.original_index_error(value, cli.U64_MAX),
            "audit index offset out of bounds: map=by_status key= "
            f"idx={cli.U64_MAX} total_records={cli.U64_MAX}")
        value["version"] = 255
        self.assertEqual(cli.original_index_error(value, 0),
                         "unsupported audit index version=255 (expected=1)")
        value["version"] = 1
        self.assertEqual(cli.original_index_error(value, 0),
                         f"audit index total_records mismatch: index={cli.U64_MAX} exports=0")

    def test_each_fixed_map_precedes_every_later_map_and_preserves_vec_order(self):
        for selected, mapping in enumerate(cli.MAPS):
            fixture = cli.refusal_fixture(f"index-map-priority-{selected}")
            value = fixture["semantic_index"]
            self.assertIn(f"map={mapping} key=", fixture["error"])
            self.assertIn(f"idx={cli.U64_MAX} total_records=1", fixture["error"])
            self.assertEqual(cli.original_index_error(value, 1), fixture["error"])
            if selected:
                changed = copy.deepcopy(value)
                changed[cli.MAPS[selected - 1]]["earlier-map"] = [1]
                self.assertIn(f"map={cli.MAPS[selected - 1]} key=earlier-map idx=1",
                              cli.original_index_error(changed, 1))
            for positions in value[mapping].values():
                if cli.U64_MAX in positions:
                    self.assertEqual(positions, [0, cli.U64_MAX, 1])

    def test_string_key_order_precedes_later_smaller_offsets(self):
        empty = cli.refusal_fixture("index-empty-key-first")
        self.assertIn("map=by_model key= idx=1", empty["error"])
        unicode = cli.refusal_fixture("index-unicode-key-first")
        self.assertIn("key=\u0085 idx=1", unicode["error"])
        lexical = cli.refusal_fixture("index-key-before-offset")
        self.assertIn(f"key=A idx={cli.U64_MAX}", lexical["error"])
        for fixture in (empty, unicode, lexical):
            self.assertEqual(cli.original_index_error(fixture["semantic_index"], 1), fixture["error"])
            self.assertNotEqual(list(fixture["semantic_index"]["by_model"]),
                                sorted(fixture["semantic_index"]["by_model"]))

    def test_raw_diagnostics_keep_braces_nul_newlines_unicode_and_full_width(self):
        paths = {"export": "/fixture/audit.jsonl", "index": "/fixture/audit.jsonl.index.json"}
        for name in (*[f"index-map-priority-{n}" for n in range(8)],
                     "index-wide-diagnostic", "index-offset-before-invalid-filter"):
            fixture = cli.refusal_fixture(name)
            raw = cli.refusal_diagnostic(fixture, paths)
            self.assertEqual(raw, ("Error: " + fixture["error"] + "\n").encode())
            if "{index_path}" in fixture["error"]:
                self.assertIn(b"{index_path}", raw)
                self.assertNotIn(paths["index"].encode(), raw)
            if "{export_path}" in fixture["error"]:
                self.assertIn(b"{export_path}", raw)
                self.assertNotIn(paths["export"].encode(), raw)
        nul = cli.refusal_diagnostic(cli.refusal_fixture("index-map-priority-1"), paths)
        self.assertIn(b"key=\0\n idx=", nul)
        self.assertNotIn(b"\\u0000", nul)
        wide = cli.refusal_diagnostic(cli.refusal_fixture("index-wide-diagnostic"), paths)
        self.assertGreater(len(wide), 65536)
        self.assertIn(b"\0\n idx=1", wide)

    def test_legacy_path_diagnostics_still_substitute_only_original_paths(self):
        paths = {"export": "/x/a.jsonl", "index": "/x/a.jsonl.index.json"}
        missing = cli.refusal_fixture("missing-index-first")
        self.assertEqual(cli.refusal_diagnostic(missing, paths),
                         b"Error: query-audit missing index file: /x/a.jsonl.index.json\n")
        output = cli.refusal_fixture("format-before-read")
        self.assertEqual(cli.refusal_diagnostic(output, paths),
                         b"Error: query-audit only supports JSONL audit exports: /x/a.jsonl\n")

    def test_semantic_error_keeps_precedence_over_invalid_filter(self):
        fixture = cli.refusal_fixture("index-offset-before-invalid-filter")
        self.assertEqual(fixture["args"], ["--provenance-fingerprint", "非ASCII"])
        self.assertEqual(cli.original_index_error(fixture["semantic_index"], 1), fixture["error"])
        self.assertTrue(fixture["error"].startswith("audit index offset out of bounds:"))

    def test_artifact_and_serde_refusals_remain_before_native_dispatch(self):
        parse = cli.refusal_fixture("index-serde-before-native")
        original = parse["index_raw"][:-2]
        value = json.loads(original)
        self.assertEqual(value["version"], 255)
        self.assertEqual(value["total_records"], cli.U64_MAX)
        self.assertEqual(parse["error"], f"trailing characters at line 1 column {len(original) + 2}")
        with self.assertRaises(json.JSONDecodeError):
            json.loads(parse["index_raw"])
        invalid = cli.refusal_fixture("index-utf8-before-native")
        with self.assertRaises(UnicodeDecodeError):
            invalid["index_raw"].decode()
        mode = cli.refusal_fixture("index-mode-before-native")
        self.assertEqual(mode["index_mode"], 0o666)
        directory = cli.refusal_fixture("index-nonregular-before-native")
        self.assertEqual(directory["index_kind"], "directory")
        self.assertEqual(directory["error"], "worker audit artifact requires a regular file")
        for name in cli.ADDED_REFUSAL_SCENARIOS:
            fixture = cli.refusal_fixture(name)
            self.assertTrue(fixture["error"])
            if "semantic_index" in fixture:
                self.assertEqual(cli.original_index_error(fixture["semantic_index"], 1), fixture["error"])

    def test_unreviewed_sources_and_old_projection_cannot_qualify(self):
        from hia.tests import worker_audit_original as original
        with patch.object(cli, "REVIEWED", {}), patch.object(original, "original_audit_binding") as binding:
            with self.assertRaisesRegex(ValueError, "exact reviewed current sources"):
                cli.strict_binding({})
            binding.assert_not_called()
        reviewed = {name: {"bytes": 1, "sha256": "0" * 64} for name in cli.REVIEWED_PATHS}
        reviewed.update(cli.FROZEN_HELPERS)
        current = {"active_file_bytes": 1, "active_file_sha256": "0" * 64,
                   "query_projection_applied": True}
        with patch.object(cli, "ROOT", cli.query.ROOT), patch.object(cli, "REVIEWED", reviewed), \
                patch.object(original, "original_audit_binding", return_value=current), \
                patch.object(cli.query, "qualify") as historical_run, \
                patch.object(cli.query, "strict_binding") as historical_binding:
            with self.assertRaisesRegex(ValueError, "strict current validator consumer inverse"):
                cli.strict_binding(reviewed)
            current["index_validation_projection_applied"] = True
            self.assertEqual(cli.strict_binding(reviewed), current)
            historical_run.assert_not_called()
            historical_binding.assert_not_called()
            for name in cli.FROZEN_HELPERS:
                changed = dict(reviewed)
                changed.pop(name)
                with self.assertRaisesRegex(ValueError, "exact reviewed current sources"):
                    cli.strict_binding(changed)


if __name__ == "__main__":
    unittest.main()
