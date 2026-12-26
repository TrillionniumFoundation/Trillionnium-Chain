"""Exact current v3 source-envelope controls; no private raw or native claim."""
from copy import deepcopy
from pathlib import Path
import unittest

import check_pq_current_source_successor_v3 as s

ROOT = Path(__file__).resolve().parents[2]


class CurrentV3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predecessor = s.strict_json((ROOT / s.original.REL_MANIFEST).read_bytes())
        cls.prior_manifest_raw=(ROOT/s.v2.MANIFEST).read_bytes()
        cls.prior_review_raw=(ROOT/s.v2.REVIEW_LEDGER).read_bytes()
        cls.prior=s.strict_json(cls.prior_manifest_raw)
        cls.manifest=s.strict_json((ROOT/s.MANIFEST).read_bytes())
        cls.review=s.strict_json((ROOT/s.REVIEW_LEDGER).read_bytes())

    def setUp(self):
        self.m=deepcopy(self.manifest)
        self.r=deepcopy(self.review)
        self.digest=self.m["current_delta_sha256"]

    def checked(self, expected=None):
        return s.validate_successor(self.predecessor,self.prior_manifest_raw,
                                    self.prior_review_raw,self.m,self.r,expected or self.digest)

    def refuse(self, reason, expected=None):
        with self.assertRaisesRegex(s.SuccessorError,reason):
            self.checked(expected)

    def rebind(self, path, blob):
        category="source_advancements" if path in self.m["source_advancements"] else "new_coverage_paths"
        self.r["rows"][path]["new_blob"]=blob
        self.m[category][path]["new_blob"]=blob
        self.m[category][path]["review_row_sha256"]=s.sha(s.canonical(self.r["rows"][path]))

    def remove(self,path):
        category="source_advancements" if path in self.m["source_advancements"] else "new_coverage_paths"
        del self.m[category][path]
        del self.r["rows"][path]
        used={x["sha256"] for row in self.r["rows"].values() for x in row["validation_receipts"]}
        self.r["receipt_index"]={k:v for k,v in self.r["receipt_index"].items() if k in used}

    def replace_new_path(self,path,replacement):
        old=self.m["new_coverage_paths"].pop(path)
        row=self.r["rows"].pop(path)
        row["path"]=replacement
        old["review_row_sha256"]=s.sha(s.canonical(row))
        self.m["new_coverage_paths"][replacement]=old
        self.r["rows"][replacement]=row

    def rehash_delta(self):
        expected=s.sha(s.canonical(s.delta_map(self.prior,self.m)))
        self.m["current_delta_sha256"]=expected
        return expected

    def test_actual_current_complete_structure_holds(self):
        effective=self.checked()
        self.assertEqual(len(s.path_blob_roster(self.m)),s.MAX_ADVANCEMENTS)
        self.assertEqual(set(s.delta_map(self.prior,self.m)),s.CURRENT_DELTA_PATHS)
        self.assertEqual(effective["assertions"],self.predecessor["assertions"])
        self.assertTrue(all(effective["pinned_blobs"][p]==b for p,b in self.predecessor["pinned_blobs"].items()
                            if p.startswith(("formal/","qualification/","evidence/"))))
        self.assertTrue(all(v is False for v in self.m["qualification"].values()))
        self.assertEqual(s.v2.MAX_ADVANCEMENTS,512)
        self.assertGreater(s.MAX_ADVANCEMENTS,s.v2.MAX_ADVANCEMENTS)

    def test_previous_v2_exact_bytes_refuse_changed_manifest_and_review(self):
        for manifest_raw,review_raw in ((self.prior_manifest_raw+b" ",self.prior_review_raw),
                                        (self.prior_manifest_raw,self.prior_review_raw+b" ")):
            with self.subTest(field="manifest" if manifest_raw!=self.prior_manifest_raw else "review"),                  self.assertRaisesRegex(s.SuccessorError,"previous v2 frozen"):
                s.validate_successor(self.predecessor,manifest_raw,review_raw,self.m,self.r,self.digest)

    def test_previous_v2_original_bound_remains_fail_closed(self):
        m=deepcopy(self.prior);r=s.strict_json(self.prior_review_raw)
        for i in range(s.v2.MAX_ADVANCEMENTS-len(s.path_blob_roster(m))+1):
            m["new_coverage_paths"][f"scripts/ci/unreviewed_v2_overflow_{i}.py"]={}
        with self.assertRaisesRegex(s.SuccessorError,"invalid successor path roster"):
            s.v2.validate_successor(self.predecessor,m,r)

    def test_previous_identity_refused_even_with_structurally_valid_current(self):
        self.m["previous_v2"]["maximum_advancements"]+=1
        self.refuse("previous v2 identity differs")

    def test_lost_exact_current_path_refused(self):
        path=next(p for p in sorted(s.CURRENT_DELTA_PATHS) if p in self.m["new_coverage_paths"] and p.startswith("scripts/"))
        self.remove(path)
        self.refuse("invalid successor path roster")

    def test_extra_path_refused_even_at_exact_count(self):
        prior_paths=s.path_blob_roster(self.prior)
        path=next(p for p in sorted(s.CURRENT_DELTA_PATHS) if p in self.m["new_coverage_paths"] and p not in prior_paths and p.startswith("scripts/"))
        self.replace_new_path(path,"scripts/ci/unreviewed_current_extra.py")
        self.refuse("partial, extra, or substituted current v3 delta roster",self.rehash_delta())

    def test_previous_v2_reviewed_path_cannot_be_omitted_at_same_count(self):
        prior_paths=s.path_blob_roster(self.prior)
        path=next(p for p in sorted(s.CURRENT_DELTA_PATHS) if p in self.m["new_coverage_paths"] and p in prior_paths and p.startswith("scripts/"))
        self.replace_new_path(path,"scripts/ci/unreviewed_replacement_for_prior.py")
        self.refuse("previous v2 reviewed path omitted")

    def test_revocation_and_mm3_complete_new_only_groups(self):
        for group in (s.NEW_REVOCATION_FORMAL_BLOBS,s.NEW_MM3_QUALIFICATION_BLOBS):
            with self.subTest(group=sorted(group)[0]):
                self.setUp()
                path=sorted(group)[0]
                self.replace_new_path(path,"scripts/ci/unreviewed_replacement_for_formal.py")
                self.refuse("incomplete exact new-only reviewed source group",self.rehash_delta())

    def test_revocation_and_mm3_blob_substitution_even_after_full_rehash(self):
        for group in (s.NEW_REVOCATION_FORMAL_BLOBS,s.NEW_MM3_QUALIFICATION_BLOBS):
            with self.subTest(group=sorted(group)[0]):
                self.setUp();self.rebind(sorted(group)[0],"f"*40)
                self.refuse("exact new-only reviewed source blob differs",self.rehash_delta())

    def test_ordinary_donor_exact_blob_substitution_even_after_full_rehash(self):
        path=next(p for p in sorted(s.EXACT_DONOR_CURRENT_BLOBS) if p.startswith("scripts/"))
        self.rebind(path,"f"*40)
        self.refuse("explicit current donor blob differs",self.rehash_delta())

    def test_externally_pinned_delta_refuses_self_source_rebind(self):
        path="scripts/ci/check_pq_current_source_successor_v3.py"
        self.rebind(path,"f"*40)
        self.refuse("exact current v3 path/blob delta differs")

    def test_review_tamper_refused_without_path_blob_substitution(self):
        path=next(iter(self.r["rows"]))
        self.r["rows"][path]["review_notes"]+=" Undeclared replacement review."
        self.refuse("review row not bound")

    def test_unchanged_previous_review_row_cannot_be_rebound(self):
        path=next(p for p in s.path_blob_roster(self.prior) if p not in s.CURRENT_DELTA_PATHS)
        self.r["rows"][path]["review_notes"]+=" Rebound historical review not authorized."
        category="source_advancements" if path in self.m["source_advancements"] else "new_coverage_paths"
        self.m[category][path]["review_row_sha256"]=s.sha(s.canonical(self.r["rows"][path]))
        self.refuse("unchanged prior v2 review row substituted")

    def test_no_qualification_promotion(self):
        self.m["qualification"]["production_activation"]=True
        self.refuse("qualification promotion")

    def test_no_provider_fallback(self):
        self.m["provider_contract"]["current_version"]="=0.1.1"
        self.refuse("unreviewed current canonical provider")

    def test_historical_frozen_pin_replacement_refused(self):
        # Replace an existing changed source by an unchanged original formal
        # path, keeping the exact roster count. Neither v3 nor v2 grants a
        # historic pin exception.
        source=next(p for p in self.m["source_advancements"] if p.startswith("scripts/"))
        old=self.m["source_advancements"].pop(source);row=self.r["rows"].pop(source)
        path=next(p for p in self.predecessor["pinned_blobs"] if p.startswith("formal/"))
        row.update(path=path,old_blob=self.predecessor["pinned_blobs"][path],new_blob="f"*40)
        old.update(old_blob=row["old_blob"],new_blob=row["new_blob"],review_row_sha256=s.sha(s.canonical(row)))
        self.m["source_advancements"][path]=old;self.r["rows"][path]=row
        self.refuse("non-current-source/evidence advancement refused")


if __name__=="__main__":
    unittest.main()
