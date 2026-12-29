"""Finite data refusals for the explicit M6/V source relation."""
import copy
from pathlib import Path
import unittest
from hia.platform.worker_subreaper_merged_profile_source_v1 import source_history as h

class SourceRelationDataTests(unittest.TestCase):
    def setUp(self):
        self.raw = (h.ROOT / h.CONTRACT).read_bytes()
        self.value = h.validate_manifest(self.raw)

    def test_complete_real_domains_and_source_denominator(self):
        self.assertEqual(len(self.value["source_delta"]), 31)
        self.assertEqual(len(self.value["incoming_sources"]), 82)
        self.assertEqual(set(self.value["roots"]), {
            "baseline", "source_parent", "incoming", "publication_parent", "subreaper"})
        self.assertEqual(h.encoded(self.value), self.raw)

    def test_missing_imported_source_is_rejected(self):
        value = copy.deepcopy(self.value)
        del value["source_delta"][next(iter(value["source_delta"]))]
        with self.assertRaises(ValueError): h.validate_structure(value)

    def test_unreviewed_source_is_rejected(self):
        value = copy.deepcopy(self.value)
        value["source_delta"]["hia/unreviewed.py"] = copy.deepcopy(next(iter(value["source_delta"].values())))
        with self.assertRaises(ValueError): h.validate_structure(value)

    def test_boolean_byte_count_is_rejected(self):
        value = copy.deepcopy(self.value)
        next(iter(value["source_delta"].values()))["current"]["bytes"] = True
        with self.assertRaises(ValueError): h.validate_structure(value)

    def test_boolean_mode_is_rejected(self):
        value = copy.deepcopy(self.value)
        next(iter(value["source_delta"].values()))["current"]["mode"] = False
        with self.assertRaises(ValueError): h.validate_structure(value)

    def test_forged_historical_commit_is_rejected(self):
        value = copy.deepcopy(self.value)
        value["roots"]["publication_parent"]["commit"] = "0" * 40
        with self.assertRaises(ValueError): h.validate_structure(value)

    def test_scope_integer_alias_is_rejected(self):
        value = copy.deepcopy(self.value)
        value["scope"]["native_execution_qualified"] = 0
        with self.assertRaises(ValueError): h.validate_structure(value)

    def test_generated_domain_omission_is_rejected(self):
        value = copy.deepcopy(self.value)
        del value["incoming_sources"][h.DEFERRED_PIDFD[0]]
        with self.assertRaises(ValueError): h.validate_structure(value)

    def test_executable_class_change_is_rejected(self):
        value = copy.deepcopy(self.value)
        row = next(iter(value["incoming_sources"].values()))
        row["git_mode"] = "100755"; row["mode"] = 0o644
        with self.assertRaises(ValueError): h.validate_structure(value)

    def test_unknown_merge_mechanism_is_rejected(self):
        value = copy.deepcopy(self.value)
        value["source_delta"][h.PLAN]["kind"] = "REPLACE_PARENT"
        with self.assertRaises(ValueError): h.validate_structure(value)

    def test_exact_incoming_merge_rejects_competing_parent(self):
        name = next(n for n in h.SOURCE_NAMES if n not in (h.PLAN, h.CORPUS))
        row = self.value["source_delta"][name]
        with self.assertRaises(ValueError):
            h.merged_body(name, row, b"base", b"changed-parent", b"incoming",
                          b"incoming", {}, "")

    def test_plan_merge_preserves_both_complete_suffixes(self):
        row = self.value["source_delta"][h.PLAN]
        wanted = b"base-parent-incoming-new"
        self.assertEqual(h.merged_body(h.PLAN, row, b"base", b"base-parent",
                                      b"base-incoming", wanted, {}, "-new"), wanted)
        with self.assertRaises(ValueError):
            h.merged_body(h.PLAN, row, b"base", b"base-parent", b"base-incoming",
                          b"base-incoming-new", {}, "-new")

    def test_frozen_relation_rejects_reencoding_or_new_content(self):
        with self.assertRaises(ValueError): h.validate_manifest(self.raw + b"\n")
        value = copy.deepcopy(self.value); value["plan_suffix"] += "\nextra"
        with self.assertRaises(ValueError): h.validate_manifest(h.encoded(value))

    def test_upstream_names_do_not_consume_downstream_products(self):
        names = set(h.source_names(h.ROOT))
        self.assertFalse(names.intersection(h.DEFERRED_PIDFD))
        self.assertFalse(names.intersection(h.incoming_publication.OUTPUTS))
        self.assertTrue(set(h.OWN) <= names)

if __name__ == "__main__":
    unittest.main()
