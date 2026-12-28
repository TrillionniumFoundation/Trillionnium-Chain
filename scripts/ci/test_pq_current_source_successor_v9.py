"""Exact current V9 finite structural source controls, no historical raw or native claim."""
from copy import deepcopy
from pathlib import Path
import unittest

import check_pq_current_source_successor_v9 as s

ROOT=Path(__file__).resolve().parents[2]


class CurrentV9Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.predecessor=s.strict_json((ROOT/s.original.REL_MANIFEST).read_bytes())
        cls.raw2m=(ROOT/s.v2.MANIFEST).read_bytes()
        cls.raw2r=(ROOT/s.v2.REVIEW_LEDGER).read_bytes()
        cls.raw3m=(ROOT/s.v3.MANIFEST).read_bytes()
        cls.raw3r=(ROOT/s.v3.REVIEW_LEDGER).read_bytes()
        cls.raw4m=(ROOT/s.v4.MANIFEST).read_bytes()
        cls.raw4r=(ROOT/s.v4.REVIEW_LEDGER).read_bytes()
        cls.raw5m=(ROOT/s.v5.MANIFEST).read_bytes()
        cls.raw5r=(ROOT/s.v5.REVIEW_LEDGER).read_bytes()
        cls.raw6m=(ROOT/s.v6.MANIFEST).read_bytes()
        cls.raw6r=(ROOT/s.v6.REVIEW_LEDGER).read_bytes()
        cls.raw7m=(ROOT/s.v7.MANIFEST).read_bytes()
        cls.raw7r=(ROOT/s.v7.REVIEW_LEDGER).read_bytes()
        cls.raw8m=(ROOT/s.v8.MANIFEST).read_bytes()
        cls.raw8r=(ROOT/s.v8.REVIEW_LEDGER).read_bytes()
        cls.prior=s.strict_json(cls.raw8m)
        cls.manifest=s.strict_json((ROOT/s.MANIFEST).read_bytes())
        cls.review=s.strict_json((ROOT/s.REVIEW_LEDGER).read_bytes())

    def setUp(self):
        self.m=deepcopy(self.manifest)
        self.r=deepcopy(self.review)
        self.digest=self.m["current_delta_sha256"]

    def checked(self,expected=None,raw=None):
        p=raw or (self.raw2m,self.raw2r,self.raw3m,self.raw3r,self.raw4m,self.raw4r,self.raw5m,self.raw5r,self.raw6m,self.raw6r,self.raw7m,self.raw7r,self.raw8m,self.raw8r)
        return s.validate_successor(self.predecessor,*p,self.m,self.r,expected or self.digest)

    def refuse(self,reason,expected=None,raw=None):
        with self.assertRaisesRegex(s.SuccessorError,reason):
            self.checked(expected,raw)

    def category(self,path):
        return "source_advancements" if path in self.m["source_advancements"] else "new_coverage_paths"

    def rebind(self,path,blob):
        cat=self.category(path)
        self.r["rows"][path]["new_blob"]=blob
        self.m[cat][path]["new_blob"]=blob
        self.m[cat][path]["review_row_sha256"]=s.sha(s.canonical(self.r["rows"][path]))

    def remove(self,path):
        del self.m[self.category(path)][path];del self.r["rows"][path]
        used={r["sha256"] for row in self.r["rows"].values() for r in row["validation_receipts"]}
        self.r["receipt_index"]={k:v for k,v in self.r["receipt_index"].items() if k in used}

    def replace_new_path(self,path,replacement):
        old=self.m["new_coverage_paths"].pop(path);row=self.r["rows"].pop(path)
        row["path"]=replacement
        old["review_row_sha256"]=s.sha(s.canonical(row))
        self.m["new_coverage_paths"][replacement]=old;self.r["rows"][replacement]=row

    def rehash_delta(self):
        expected=s.sha(s.canonical(s.delta_map(self.prior,self.m)))
        self.m["current_delta_sha256"]=expected
        return expected

    def new_script_path(self):
        prior=s.path_blob_roster(self.prior)
        return next(p for p in sorted(s.CURRENT_DELTA_PATHS)
                    if p in self.m["new_coverage_paths"] and p not in prior and p.startswith("scripts/"))

    def test_actual_current_complete_structure_holds(self):
        effective=self.checked()
        self.assertEqual(len(s.path_blob_roster(self.m)),s.MAX_ADVANCEMENTS)
        self.assertEqual(set(s.delta_map(self.prior,self.m)),s.CURRENT_DELTA_PATHS)
        self.assertEqual(effective["assertions"],self.predecessor["assertions"])
        self.assertTrue(all(effective["pinned_blobs"][p]==b for p,b in self.predecessor["pinned_blobs"].items()
                            if p.startswith(("formal/","qualification/","evidence/"))))
        self.assertTrue(all(v is False for v in self.m["qualification"].values()))
        self.assertEqual(s.v2.MAX_ADVANCEMENTS,512)
        self.assertEqual(s.v3.MAX_ADVANCEMENTS,539)
        self.assertEqual(s.v4.MAX_ADVANCEMENTS,603)
        self.assertEqual(s.v5.MAX_ADVANCEMENTS,606)
        self.assertEqual(s.v6.MAX_ADVANCEMENTS,608)
        self.assertEqual(s.v7.MAX_ADVANCEMENTS,611)
        self.assertEqual(s.v8.MAX_ADVANCEMENTS,616)
        self.assertGreater(s.MAX_ADVANCEMENTS,s.v8.MAX_ADVANCEMENTS)

    def test_previous_v2_v3_v4_v5_v6_v7_v8_exact_raw_manifest_review_refuse(self):
        before=[self.raw2m,self.raw2r,self.raw3m,self.raw3r,self.raw4m,self.raw4r,self.raw5m,self.raw5r,self.raw6m,self.raw6r,self.raw7m,self.raw7r,self.raw8m,self.raw8r]
        for i in range(14):
            with self.subTest(index=i):
                raw=before[:];raw[i]+=b" "
                expected="previous v2 frozen" if i<2 else ("previous v3 frozen" if i<4 else ("previous v4 frozen" if i<6 else ("previous v5 frozen" if i<8 else ("previous v6 frozen" if i<10 else ("previous v7 frozen" if i<12 else "previous v8 frozen")))))
                self.refuse(expected,raw=raw)

    def test_previous_v8_original_exact_bound_remains_strict(self):
        m=deepcopy(self.prior);r=s.strict_json(self.raw8r)
        m["new_coverage_paths"]["scripts/ci/unreviewed_prior_v3_overflow.py"]={}
        with self.assertRaisesRegex(s.SuccessorError,"invalid successor path roster"):
            s.v8.validate_successor(self.predecessor,self.raw2m,self.raw2r,self.raw3m,self.raw3r,self.raw4m,self.raw4r,self.raw5m,self.raw5r,self.raw6m,self.raw6r,self.raw7m,self.raw7r,m,r,s.PREVIOUS_V8["current_delta_sha256"])

    def test_previous_frozen_identity_cannot_be_rebound(self):
        self.m["previous_v8"]["exact_entry_count"]+=1
        self.refuse("previous frozen envelope identity differs")

    def test_lost_exact_current_path_refused(self):
        self.remove(self.new_script_path())
        self.refuse("invalid successor path roster")

    def test_extra_path_refused_even_at_exact_count(self):
        self.replace_new_path(self.new_script_path(),"scripts/ci/unreviewed_current_v4_extra.py")
        self.refuse("partial, extra, or substituted current v9 delta roster",self.rehash_delta())

    def test_previous_v8_reviewed_path_cannot_be_omitted_at_same_count(self):
        prior=s.path_blob_roster(self.prior)
        path=next(p for p in self.m["new_coverage_paths"] if p in prior and p.startswith("scripts/"))
        self.replace_new_path(path,"scripts/ci/unreviewed_current_v4_prior_replacement.py")
        self.refuse("previous v8 reviewed path omitted")

    def test_new_mm3_replay_group_complete(self):
        self.replace_new_path(sorted(s.NEW_MM3_REPLAY_QUALIFICATION_BLOBS)[0],"scripts/ci/unreviewed_mm3_replacement.py")
        # In V9 this is an already frozen V4 group, not a new V9 path.
        with self.assertRaisesRegex(s.SuccessorError,"previous v8 reviewed path omitted"):
            self.rehash_delta()
        self.refuse("incomplete exact new-only reviewed source group")

    def test_new_mm3_replay_group_blob_bound_even_after_rehash(self):
        self.rebind(sorted(s.NEW_MM3_REPLAY_QUALIFICATION_BLOBS)[0],"f"*40)
        self.refuse("exact new-only reviewed source blob differs",self.rehash_delta())

    def test_prior_mm3_and_revocation_exact_groups_do_not_advance(self):
        for group in (s.NEW_MM3_QUALIFICATION_BLOBS,s.NEW_REVOCATION_FORMAL_BLOBS):
            with self.subTest(group=sorted(group)[0]):
                self.setUp();self.rebind(sorted(group)[0],"f"*40)
                self.refuse("exact new-only reviewed source blob differs",self.rehash_delta())

    def test_ordinary_exact_donor_cannot_rebind_after_rehash(self):
        path=next(p for p in sorted(s.EXACT_DONOR_CURRENT_BLOBS) if p.startswith("scripts/"))
        self.rebind(path,"f"*40)
        self.refuse("explicit current donor blob differs",self.rehash_delta())

    def test_externally_pinned_delta_refuses_self_source_rebind(self):
        self.rebind("scripts/ci/check_pq_current_source_successor_v9.py","f"*40)
        self.refuse("exact current v9 path/blob delta differs")

    def test_review_row_tamper_without_new_path_blob(self):
        self.r["rows"][next(iter(self.r["rows"]))]["review_notes"]+=" Undeclared changed review."
        self.refuse("review row not bound")

    def test_unchanged_previous_v8_review_row_cannot_be_rebound(self):
        path=next(p for p in s.path_blob_roster(self.prior) if p not in s.CURRENT_DELTA_PATHS)
        self.r["rows"][path]["review_notes"]+=" Rebound historical review not authorized."
        self.m[self.category(path)][path]["review_row_sha256"]=s.sha(s.canonical(self.r["rows"][path]))
        self.refuse("unchanged prior v8 review row substituted")

    def test_no_qualification_promotion(self):
        self.m["qualification"]["production_activation"]=True
        self.refuse("qualification promotion")

    def test_no_provider_fallback(self):
        self.m["provider_contract"]["current_version"]="=0.1.1"
        self.refuse("unreviewed current canonical provider")

    def test_no_frozen_original_formal_pin_replacement(self):
        source=next(p for p in self.m["source_advancements"] if p.startswith("scripts/"))
        old=self.m["source_advancements"].pop(source);row=self.r["rows"].pop(source)
        path=next(p for p in self.predecessor["pinned_blobs"] if p.startswith("formal/"))
        row.update(path=path,old_blob=self.predecessor["pinned_blobs"][path],new_blob="f"*40)
        old.update(old_blob=row["old_blob"],new_blob=row["new_blob"],review_row_sha256=s.sha(s.canonical(row)))
        self.m["source_advancements"][path]=old;self.r["rows"][path]=row
        self.refuse("non-current-source/evidence advancement refused")


if __name__=="__main__":
    unittest.main()
