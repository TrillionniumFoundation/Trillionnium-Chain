from collections import Counter
import json
from pathlib import Path
import unittest

from scope import HEAD, TREE, LEDGER_SHA, MANIFEST_SHA, LIMITS, digest, group, LOG, OBS, STATIC


class TestScope(unittest.TestCase):
    def test_disjoint_best_links_and_reuse(self):
        index = {}
        rows = {}
        trees = {"at": {"a": "current"}, "other": {"a": "old", "b": "current", "c": "old"}}
        for key, kind, commit in [("a", LOG, "at"), ("b", LOG, "other"), ("c", LOG, None),
                                   ("d", OBS, None), ("e", STATIC, None)]:
            index[key] = dict(scope=key, kind=kind, tested_source_commit=commit,
                              log_sha256="same_log" if kind == LOG else None)
        for path, keys in zip("abcdefg", ("abc", "bc", "bc", "bc", "cd", "de", "e")):
            rows[path] = dict(validation_receipts=[dict(sha256=x, scope=x) for x in keys],
                              new_blob="current", origin_commit="at")
        result = group(rows, index, trees)
        self.assertEqual(result["distinct_log_digests"], 1)
        self.assertEqual(result["named_log_commits"], 2)
        self.assertEqual(result["references"], 14)
        self.assertEqual(result["strongest_source_link_per_path"], {k: 1 for k in
                         ("same_origin", "same_blob_other_commit", "absent_path", "different_blob",
                          "other_observation", "static_only", "unnamed_log")})
        self.assertEqual(result["log_reference_counts"]["different_blob"], 2)

    def test_regular_record(self):
        with self.assertRaisesRegex(ValueError, "scope"):
            group({"a": {"validation_receipts": [{"sha256": "r", "scope": "one"}]}},
                  {"r": dict(scope="another")}, {})

    def test_saved_inventory(self):
        raw = Path(__file__).with_name("results.json").read_bytes()
        self.assertEqual(digest(raw), "8dbb3cab1abc670d1c8ddea3539302e32356674dc34be1b68bc83096c764b4b7")
        results = json.loads(raw)
        for name, value in dict(commit=HEAD, tree=TREE, review=LEDGER_SHA, manifest=MANIFEST_SHA, **LIMITS).items():
            self.assertEqual(results[name], value)
        for scope, paths in (("all_rows", 642), ("current_delta", 18)):
            row = results[scope]
            self.assertEqual(sum(row["strongest_source_link_per_path"].values()), paths)
            self.assertEqual(row["paths"], paths)
            self.assertEqual(sum(row["kinds"].values()), row["distinct_receipts"])
            self.assertGreaterEqual(row["kinds"][LOG], row["distinct_log_digests"])
            self.assertGreaterEqual(row["references"], sum(row["log_reference_counts"].values()))
        self.assertEqual(results["current_delta"]["named_log_commits"], 0)
        self.assertEqual(len(results["log_source_trees"]), 111)
        self.assertEqual(results["all_rows"]["named_log_commits"], 111)
        totals = Counter(results["all_rows"]["strongest_source_link_per_path"])
        self.assertEqual(totals["same_origin"]+totals["same_blob_other_commit"], 488)


if __name__ == "__main__":
    unittest.main()
