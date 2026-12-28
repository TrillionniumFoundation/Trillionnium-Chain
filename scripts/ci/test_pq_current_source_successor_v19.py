"""Finite source/review controls; synthetic fixtures confer no qualification."""
from copy import deepcopy
from pathlib import Path
import unittest

import check_pq_current_source_successor_v19 as s

ROOT = Path(__file__).resolve().parents[2]


def fixture():
    predecessor = s.strict_json((ROOT / s.original.REL_MANIFEST).read_bytes())
    raw = []
    for _, module in s.PRIOR_VERSIONS:
        raw.extend(((ROOT / module.MANIFEST).read_bytes(), (ROOT / module.REVIEW_LEDGER).read_bytes()))
    prior = s.strict_json(raw[-2])
    manifest, review = deepcopy(prior), s.strict_json(raw[-1])
    manifest["schema"] = s.SCHEMA
    manifest["previous_v18"] = deepcopy(s.PREVIOUS_V18)
    review["schema"] = s.REVIEW_SCHEMA
    for value in (manifest, review):
        value["reviewed_source_commit"] = "1" * 40
        value["reviewed_source_tree"] = "2" * 40
    receipt = {
        "kind": "manual-static-delta-review",
        "scope": "Synthetic V19 ordinary source correspondence fixture",
        "tested_source_commit": None,
        "log_sha256": None,
        "observation": "Fixture binds eight current ordinary source paths to frozen V18 metadata.",
        "limitations": "No real Git checkpoint, native execution, historic acceptance or reward is claimed.",
    }
    identity = s.sha(s.canonical(receipt))
    review["receipt_index"][identity] = receipt
    for path in sorted(s.CURRENT_DELTA_PATHS):
        oid = s.original._git_blob((ROOT / path).read_bytes())
        old = predecessor["pinned_blobs"].get(path)
        row = {
            "path": path, "old_blob": old, "new_blob": oid,
            "origin_commit": "1" * 40, "source_diff_sha256": "3" * 64,
            "review_scope": "current-source-identity-and-bounded-review",
            "review_notes": "Synthetic identity fixture retains all original failures and false authority.",
            "validation_receipts": [{"scope": receipt["scope"], "sha256": identity}],
        }
        review["rows"][path] = row
        category = "source_advancements" if path in predecessor["pinned_blobs"] else "new_coverage_paths"
        manifest[category][path] = {
            "old_blob": old, "new_blob": oid, "review_row_sha256": s.sha(s.canonical(row))}
    used = {item["sha256"] for row in review["rows"].values() for item in row["validation_receipts"]}
    review["receipt_index"] = {k: v for k, v in review["receipt_index"].items() if k in used}
    manifest["review_ledger_sha256"] = s.sha(s.canonical(review))
    manifest["current_delta_sha256"] = s.sha(s.canonical(s.delta_map(prior, manifest)))
    return predecessor, raw, prior, manifest, review


class CurrentV19Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = fixture()

    def setUp(self):
        self.predecessor, self.raw, self.prior, self.m, self.r = deepcopy(self.base)
        self.expected = self.m["current_delta_sha256"]

    def checked(self):
        return s.validate_successor(self.predecessor, *self.raw, self.m, self.r, self.expected)

    def refuse(self, reason):
        with self.assertRaisesRegex(s.SuccessorError, reason):
            self.checked()

    def binding(self, path):
        category = "source_advancements" if path in self.m["source_advancements"] else "new_coverage_paths"
        return self.m[category][path]

    def refresh_review(self):
        self.m["review_ledger_sha256"] = s.sha(s.canonical(self.r))

    def refresh_row(self, path):
        self.binding(path)["review_row_sha256"] = s.sha(s.canonical(self.r["rows"][path]))
        self.refresh_review()

    def rebind(self, path, oid):
        self.binding(path)["new_blob"] = oid
        self.r["rows"][path]["new_blob"] = oid
        self.refresh_row(path)

    def rehash(self):
        self.expected = s.sha(s.canonical(s.delta_map(self.prior, self.m)))
        self.m["current_delta_sha256"] = self.expected
        self.refresh_review()

    def replace_coverage(self, path, replacement):
        category = "source_advancements" if path in self.m["source_advancements"] else "new_coverage_paths"
        binding = self.m[category].pop(path)
        row = self.r["rows"].pop(path)
        row["path"] = replacement
        original_pin = self.predecessor["pinned_blobs"].get(replacement)
        binding["old_blob"] = row["old_blob"] = original_pin
        target = "source_advancements" if original_pin is not None else "new_coverage_paths"
        self.m[target][replacement] = binding
        self.r["rows"][replacement] = row
        self.refresh_row(replacement)

    def test_exact_finite_extension_preserves_historical_bytes_and_false_flags(self):
        effective = self.checked()
        self.assertEqual(s.v18.MAX_ADVANCEMENTS, 683)
        self.assertEqual(len(s.path_blob_roster(self.m)), 685)
        self.assertEqual(len(s.CURRENT_DELTA_PATHS), 8)
        self.assertEqual(set(s.path_blob_roster(self.m)) - set(s.path_blob_roster(self.prior)),
                         s.ADDED_SOURCE_PATHS)
        self.assertTrue(all(v is False for v in self.m["qualification"].values()))
        for path, oid in self.predecessor["pinned_blobs"].items():
            if path.startswith(("formal/", "qualification/", "evidence/")):
                self.assertEqual(effective["pinned_blobs"][path], oid)
        self.assertEqual(effective["required_paths"],
                         self.predecessor["required_paths"] + sorted(self.m["new_coverage_paths"]))

    def test_all_thirty_four_previous_raw_envelopes_are_byte_immutable(self):
        self.assertEqual(len(self.raw), 34)
        for index in range(34):
            with self.subTest(index=index):
                self.setUp()
                self.raw[index] += b" "
                self.refuse("previous v" + str(2 + index // 2) + " frozen")

    def test_previous_envelopes_cannot_be_rebound(self):
        for version in range(2, 19):
            with self.subTest(version=version):
                self.setUp()
                self.m["previous_v" + str(version)]["commit"] = "f" * 40
                self.refuse("previous frozen envelope")

    def test_history_provider_and_qualification_are_not_promoted(self):
        for field in ("status", "historical_corpus_commit", "historical_corpus_blob",
                      "predecessor_corpus_blob", "provider_contract"):
            with self.subTest(field=field):
                self.setUp()
                self.m[field] = "unreviewed replacement"
                self.refuse("previous frozen envelope or contract")
        for key in self.m["qualification"]:
            for value in (True, 0, None):
                with self.subTest(flag=key, value=value):
                    self.setUp()
                    self.m["qualification"][key] = value
                    self.refuse("previous frozen envelope or contract|qualification promotion")

    def test_unknown_or_old_schema_is_refused(self):
        for value in (s.v18.SCHEMA, "trnm-current-unreviewed"):
            with self.subTest(schema=value):
                self.setUp()
                self.m["schema"] = value
                self.refuse("unsupported current successor schema")
        self.setUp()
        self.m["native_execution_qualified"] = True
        self.refuse("successor")

    def test_wrong_reviewed_source_identity_refused(self):
        for field in ("reviewed_source_commit", "reviewed_source_tree"):
            with self.subTest(field=field):
                self.setUp()
                self.m[field] = "f" * 39
                self.refuse(field)

    def test_missing_added_source_refused(self):
        for path in s.ADDED_SOURCE_PATHS:
            with self.subTest(path=path):
                self.setUp()
                category = "source_advancements" if path in self.m["source_advancements"] else "new_coverage_paths"
                del self.m[category][path]
                del self.r["rows"][path]
                self.refuse("invalid successor path roster")

    def test_same_count_substitution_cannot_replace_any_newly_covered_path(self):
        for path in s.ADDED_SOURCE_PATHS:
            with self.subTest(path=path):
                self.setUp()
                self.replace_coverage(path, "scripts/ci/unreviewed.py")
                self.rehash()
                self.refuse("exact two-path extension")

    def test_prior_reviewed_path_cannot_be_omitted(self):
        path = next(p for p in self.prior["new_coverage_paths"]
                    if p.startswith("scripts/") and p not in s.CURRENT_DELTA_PATHS)
        self.replace_coverage(path, "scripts/ci/old_replacement.py")
        self.refuse("previous v18 reviewed path omitted")

    def test_advanced_plan_cannot_be_reclassified_as_new_coverage(self):
        path = "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
        self.m["new_coverage_paths"][path] = self.m["source_advancements"].pop(path)
        self.refuse("old pin omitted or replaced by new-path declaration")

    def test_overlapping_source_categories_refused(self):
        path = "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
        self.m["new_coverage_paths"][path] = deepcopy(self.m["source_advancements"][path])
        self.refuse("invalid successor path roster")

    def test_every_fixed_donor_refuses_changes_even_with_recomputed_digests(self):
        for path in s.EXACT_DONOR_CURRENT_BLOBS:
            with self.subTest(path=path):
                self.setUp()
                self.rebind(path, "f" * 40)
                self.rehash()
                self.refuse("explicit current donor blob differs")

    def test_unchanged_path_cannot_expand_eight_path_delta(self):
        self.rebind("README.md", "f" * 40)
        self.rehash()
        self.refuse("partial, extra, or substituted current v19 delta roster")

    def test_current_source_omission_refused_at_same_cumulative_count(self):
        path = "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
        self.rebind(path, s.path_blob_roster(self.prior)[path])
        self.rehash()
        self.refuse("partial, extra, or substituted current v19 delta roster")

    def test_self_source_rebind_requires_independent_delta_digest(self):
        self.rebind("scripts/ci/check_pq_current_source_successor_v19.py", "f" * 40)
        self.refuse("exact current v19 path/blob delta differs")

    def test_stale_external_delta_refused(self):
        self.expected = "f" * 64
        self.refuse("external exact current v19 delta identity differs")

    def test_review_ledger_digest_is_required_even_in_metadata_validation(self):
        self.r["rows"]["scripts/ci/test_from_zero_host_ci.py"]["review_notes"] += " Undeclared edit."
        self.refuse("review ledger bytes differ from bound identity")

    def test_review_source_identity_must_match_manifest(self):
        self.r["reviewed_source_commit"] = "f" * 40
        self.refresh_review()
        self.refuse("review/source identity mismatch")

    def test_changed_review_row_requires_its_exact_binding(self):
        self.r["rows"]["scripts/ci/test_from_zero_host_ci.py"]["review_notes"] += " Undeclared edit."
        self.refresh_review()
        self.refuse("review row not bound")

    def test_unchanged_review_row_cannot_be_rebound(self):
        path = next(p for p in s.path_blob_roster(self.prior) if p not in s.CURRENT_DELTA_PATHS)
        self.r["rows"][path]["review_notes"] += " Undeclared edit."
        self.refresh_row(path)
        self.refuse("unchanged prior v18 review row substituted")

    def test_receipt_contents_require_exact_identity(self):
        identity = next(iter(self.r["receipt_index"]))
        self.r["receipt_index"][identity]["observation"] += " Undeclared edit."
        self.refresh_review()
        self.refuse("receipt contents differ from bound identity")

    def test_unbound_current_receipt_refused(self):
        path = "scripts/ci/test_from_zero_host_ci.py"
        self.r["rows"][path]["validation_receipts"][0]["sha256"] = "f" * 64
        self.refresh_row(path)
        self.refuse("unbound or mismatched validation receipt")

    def test_unused_valid_receipt_is_not_an_evidence_claim(self):
        record = deepcopy(next(iter(self.r["receipt_index"].values())))
        record["scope"] = "Unused synthetic receipt cannot be promoted"
        identity = s.sha(s.canonical(record))
        self.r["receipt_index"][identity] = record
        self.refresh_review()
        self.refuse("unused review receipt")

    def test_current_row_origin_and_diff_require_exact_digest_types(self):
        path = "scripts/ci/test_from_zero_host_ci.py"
        for field, value, reason in (
            ("origin_commit", "x" * 40, "review origin"),
            ("source_diff_sha256", "x" * 64, "exact source delta"),
            ("review_scope", "production-approval", "unsupported review scope"),
        ):
            with self.subTest(field=field):
                self.setUp()
                self.r["rows"][path][field] = value
                self.refresh_row(path)
                self.refuse(reason)

    def test_original_pin_cannot_be_rewritten(self):
        path = "scripts/ci/test_from_zero_host_ci.py"
        self.binding(path)["old_blob"] = "f" * 40
        self.r["rows"][path]["old_blob"] = "f" * 40
        self.refresh_row(path)
        self.refuse("wrong original pin")

    def test_previous_raw_pairs_cannot_be_removed_or_given_as_decoded_objects(self):
        with self.assertRaisesRegex(s.SuccessorError, "exact V2-through-V18 raw metadata pairs"):
            s.validate_successor(self.predecessor, *self.raw[:-2], self.m, self.r, self.expected)
        self.raw[-1] = s.strict_json(self.raw[-1])
        self.refuse("previous v18 raw identity required")


if __name__ == "__main__":
    unittest.main()
