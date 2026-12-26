"""Finite structural successor controls; no real owner-reviewed current source claims."""
from copy import deepcopy
import unittest

import check_pq_current_source_successor as s


class TestSuccessor(unittest.TestCase):
    def setUp(self):
        self.path="trillionnium/crates/c/src/owner.rs"
        self.new="trillionnium/crates/c/src/new.rs"
        self.evidence="evidence/raw"
        self.old={"schema":"trnm-pq-cross-branch-corpus-v1","status":"research-only-hold-no-go",
                  "pinned_blobs":{self.path:"1"*40,self.evidence:"2"*40},
                  "required_paths":[self.path,self.evidence],"assertions":{"production":False},
                  "native_network_owner_slice_v2":{"canonical_provider":s.PROVIDER_PROFILE["historical_provider"],"production":False}}
        self.review={"schema":s.REVIEW_SCHEMA,"reviewed_source_commit":"3"*40,
                     "reviewed_source_tree":"4"*40,"rows":{},"receipt_index":{}}
        self.m={"schema":s.SCHEMA,"status":"research-only-hold-no-go",
                "historical_corpus_commit":s.HISTORICAL_CORPUS_COMMIT,
                "historical_corpus_blob":s.HISTORICAL_CORPUS_BLOB,
                "predecessor_corpus_blob":s.REVIEWED_PREDECESSOR_BLOB,
                "reviewed_source_commit":"3"*40,"reviewed_source_tree":"4"*40,
                "source_advancements":{},"new_coverage_paths":{},"review_ledger_sha256":"5"*64,
                "provider_contract":deepcopy(s.PROVIDER_PROFILE),
                "qualification":{"historical_corpus_qualified":False,"whole_chain_pq_qualified":False,
                                 "cryptographic_acceptance":False,"production_activation":False,
                                 "public_projection_substitutes_original":False}}
        self.add(self.path,"1"*40,"6"*40,"source_advancements")
        self.add(self.new,None,"7"*40,"new_coverage_paths")

    def add(self,path,old,new,category):
        evidence={"kind":"manual-static-delta-review","scope":"synthetic finite control",
                  "tested_source_commit":None,"log_sha256":None,
                  "observation":"Only a synthetic test fixture, never a real reviewed source.",
                  "limitations":"No historical, native or production qualification."}
        identity=s.sha(s.canonical(evidence)); self.review["receipt_index"][identity]=evidence
        row={"path":path,"old_blob":old,"new_blob":new,"origin_commit":"8"*40,
             "source_diff_sha256":"9"*64,"review_scope":"current-source-identity-and-bounded-review",
             "review_notes":"Synthetic test only, never a real review.",
             "validation_receipts":[{"scope":"synthetic finite control","sha256":identity}]}
        self.review["rows"][path]=row
        self.m[category][path]={"old_blob":old,"new_blob":new,
                                "review_row_sha256":s.sha(s.canonical(row))}

    def checked(self):
        return s.validate_successor(self.old,self.m,self.review)

    def refuse(self):
        with self.assertRaises(s.SuccessorError): self.checked()

    def test_exact_current_advancement_and_new_coverage(self):
        p=self.checked()
        self.assertEqual(p["pinned_blobs"][self.evidence],self.old["pinned_blobs"][self.evidence])
        self.assertEqual(p["pinned_blobs"][self.path],"6"*40)
        self.assertIn(self.new,p["required_paths"])
        self.assertEqual(p["assertions"],self.old["assertions"])
        self.assertEqual(self.old["pinned_blobs"][self.path],"1"*40)

    def test_historical_raw_evidence_repin_refused(self):
        self.add(self.evidence,"2"*40,"b"*40,"source_advancements")
        self.refuse()

    def add_formal_scope(self):
        for path in sorted(s.NEW_FORMAL_SOURCE_PATHS):
            self.add(path,None,"a"*40,"new_coverage_paths")
        self.add(s.NEW_FORMAL_CONFIG_PATH,None,"b"*40,"new_coverage_paths")

    def test_exact_new_formal_scope_and_frozen_old_formal_pin(self):
        historical="formal/pon-nakamoto-v1/old-relation.rs"
        self.old["pinned_blobs"][historical]="c"*40
        self.old["required_paths"].append(historical)
        self.add_formal_scope()
        effective=self.checked()
        self.assertEqual(effective["pinned_blobs"][historical],"c"*40)
        self.assertEqual(set(s.NEW_FORMAL_SOURCE_PATHS) & set(effective["required_paths"]),
                         s.NEW_FORMAL_SOURCE_PATHS)
        self.assertIn(s.NEW_FORMAL_CONFIG_PATH,effective["required_paths"])
        self.assertFalse(effective["assertions"]["production"])

    def test_incomplete_new_formal_scope_refused(self):
        self.add(next(iter(s.NEW_FORMAL_SOURCE_PATHS)),None,"a"*40,"new_coverage_paths")
        self.add(s.NEW_FORMAL_CONFIG_PATH,None,"b"*40,"new_coverage_paths")
        self.refuse()

    def test_new_formal_configuration_without_source_refused(self):
        self.add(s.NEW_FORMAL_CONFIG_PATH,None,"b"*40,"new_coverage_paths")
        self.refuse()

    def test_extra_new_formal_path_refused(self):
        self.add_formal_scope()
        self.add("formal/pon-nakamoto-v1/w1_current_v3/src/additional.rs",None,"c"*40,
                 "new_coverage_paths")
        self.refuse()

    def test_other_new_formal_scope_refused(self):
        self.add("formal/pon-nakamoto-v1/other/src/main.rs",None,"a"*40,"new_coverage_paths")
        self.refuse()

    def test_old_formal_pin_even_in_named_new_scope_remains_frozen(self):
        path=next(iter(s.NEW_FORMAL_SOURCE_PATHS))
        self.old["pinned_blobs"][path]="c"*40
        self.old["required_paths"].append(path)
        self.add(path,"c"*40,"a"*40,"source_advancements")
        self.refuse()

    def test_new_formal_review_pin_tamper_refused(self):
        self.add_formal_scope()
        path=next(iter(s.NEW_FORMAL_SOURCE_PATHS))
        self.m["new_coverage_paths"][path]["new_blob"]="c"*40
        self.refuse()

    def add_retained_host_scope(self):
        for path in sorted(s.NEW_RETAINED_HOST_SOURCE_PATHS):
            self.add(path,None,"d"*40,"new_coverage_paths")

    def test_distinct_new_retained_host_scope_keeps_original_lock(self):
        historical="formal/pon-nakamoto-v1/w1_zkvm/Cargo.lock"
        self.old["pinned_blobs"][historical]="c"*40
        self.old["required_paths"].append(historical)
        self.add_retained_host_scope()
        effective=self.checked()
        self.assertEqual(effective["pinned_blobs"][historical],"c"*40)
        self.assertEqual(set(s.NEW_RETAINED_HOST_SOURCE_PATHS) & set(effective["required_paths"]),
                         s.NEW_RETAINED_HOST_SOURCE_PATHS)
        self.assertFalse(effective["assertions"]["production"])

    def test_partial_retained_host_scope_refused(self):
        self.add(next(iter(s.NEW_RETAINED_HOST_SOURCE_PATHS)),None,"d"*40,"new_coverage_paths")
        self.refuse()

    def test_other_retained_host_path_refused(self):
        self.add_retained_host_scope()
        self.add("formal/pon-nakamoto-v1/w1_zkvm/Cargo.other.lock",None,"c"*40,"new_coverage_paths")
        self.refuse()

    def test_historical_original_host_lock_replacement_refused(self):
        historical="formal/pon-nakamoto-v1/w1_zkvm/Cargo.lock"
        self.old["pinned_blobs"][historical]="c"*40
        self.old["required_paths"].append(historical)
        self.add_retained_host_scope()
        self.add(historical,"c"*40,"d"*40,"source_advancements")
        self.refuse()

    def add_exact_new_group(self, group):
        for path, blob in sorted(group.items()):
            self.add(path, None, blob, "new_coverage_paths")

    def test_exact_current_host_group_new_only(self):
        self.add_exact_new_group(s.NEW_CURRENT_HOST_LOCK_BLOBS)
        effective = self.checked()
        self.assertEqual({p: effective["pinned_blobs"][p] for p in s.NEW_CURRENT_HOST_LOCK_BLOBS},
                         s.NEW_CURRENT_HOST_LOCK_BLOBS)
        self.assertFalse(effective["assertions"]["production"])

    def test_exact_utility_group_new_only(self):
        self.add_exact_new_group(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
        self.add_exact_new_group(s.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)
        effective = self.checked()
        self.assertEqual({p: effective["pinned_blobs"][p] for p in s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS},
                         s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
        self.assertFalse(effective["assertions"]["production"])

    def test_partial_current_host_group_refused(self):
        p, b = next(iter(s.NEW_CURRENT_HOST_LOCK_BLOBS.items()))
        self.add(p, None, b, "new_coverage_paths")
        self.refuse()

    def test_partial_utility_group_refused(self):
        p, b = next(iter(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS.items()))
        self.add(p, None, b, "new_coverage_paths")
        self.refuse()

    def test_extra_current_host_path_refused(self):
        self.add_exact_new_group(s.NEW_CURRENT_HOST_LOCK_BLOBS)
        self.add("formal/pon-nakamoto-v1/w1_native_cost/other.lock", None, "c"*40,
                 "new_coverage_paths")
        self.refuse()

    def test_extra_utility_path_refused(self):
        self.add_exact_new_group(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
        self.add_exact_new_group(s.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)
        self.add("qualification/trajectory-useful-learning/extra.py", None, "c"*40,
                 "new_coverage_paths")
        self.refuse()

    def test_current_host_blob_even_with_review_rebound_refused(self):
        self.add_exact_new_group(s.NEW_CURRENT_HOST_LOCK_BLOBS)
        p = next(iter(s.NEW_CURRENT_HOST_LOCK_BLOBS))
        self.add(p, None, "c"*40, "new_coverage_paths")
        self.refuse()

    def test_utility_blob_even_with_review_rebound_refused(self):
        self.add_exact_new_group(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
        self.add_exact_new_group(s.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)
        p = next(iter(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS))
        self.add(p, None, "c"*40, "new_coverage_paths")
        self.refuse()

    def test_current_host_historical_pin_never_advances(self):
        p, b = next(iter(s.NEW_CURRENT_HOST_LOCK_BLOBS.items()))
        self.old["pinned_blobs"][p] = "c"*40
        self.old["required_paths"].append(p)
        self.add(p, "c"*40, b, "source_advancements")
        self.refuse()

    def test_utility_historical_pin_never_advances(self):
        p, b = next(iter(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS.items()))
        self.old["pinned_blobs"][p] = "c"*40
        self.old["required_paths"].append(p)
        self.add(p, "c"*40, b, "source_advancements")
        self.refuse()

    def test_utility_and_attribution_groups_cannot_separate(self):
        self.add_exact_new_group(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
        self.refuse()

    def test_attribution_group_without_utility_refused(self):
        self.add_exact_new_group(s.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)
        self.refuse()

    def test_previous_utility_current_blobs_cannot_be_rebound(self):
        self.add_exact_new_group(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
        self.add_exact_new_group(s.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)
        p = "qualification/trajectory-useful-learning/useful_learning_gate.py"
        self.add(p, None, s.PREVIOUS_ORDINARY_UTILITY_QUALIFICATION_BLOBS[p], "new_coverage_paths")
        self.refuse()

    def test_extra_attribution_formal_path_refused(self):
        self.add_exact_new_group(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
        self.add_exact_new_group(s.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)
        self.add("formal/pon-nakamoto-v1/adopted_attribution_extra.py", None, "c"*40,
                 "new_coverage_paths")
        self.refuse()

    def test_attribution_wrong_blob_even_with_review_rebound_refused(self):
        self.add_exact_new_group(s.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
        self.add_exact_new_group(s.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)
        p = next(iter(s.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS))
        self.add(p, None, "c"*40, "new_coverage_paths")
        self.refuse()

    def test_exact_tail_confidence_new_group(self):
        self.add_exact_new_group(s.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS)
        effective = self.checked()
        self.assertEqual({p: effective["pinned_blobs"][p] for p in s.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS},
                         s.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS)
        self.assertFalse(effective["assertions"]["production"])

    def test_partial_tail_confidence_refused(self):
        p, b = next(iter(s.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS.items()))
        self.add(p, None, b, "new_coverage_paths")
        self.refuse()

    def test_extra_tail_confidence_formal_path_refused(self):
        self.add_exact_new_group(s.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS)
        self.add("formal/throughput-v1/extra_tail.py", None, "c"*40, "new_coverage_paths")
        self.refuse()

    def test_tail_confidence_wrong_blob_even_with_review_rebound_refused(self):
        self.add_exact_new_group(s.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS)
        p = next(iter(s.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS))
        self.add(p, None, "c"*40, "new_coverage_paths")
        self.refuse()

    def test_tail_confidence_old_pin_remains_frozen(self):
        p, b = next(iter(s.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS.items()))
        self.old["pinned_blobs"][p] = "c"*40
        self.old["required_paths"].append(p)
        self.add(p, "c"*40, b, "source_advancements")
        self.refuse()

    def test_exact_original_research_groups(self):
        for group in (s.NEW_W1_RECEIPT_FORMAL_BLOBS, s.NEW_JOINT_LIFETIME_FORMAL_BLOBS):
            self.add_exact_new_group(group)
        effective = self.checked()
        for group in (s.NEW_W1_RECEIPT_FORMAL_BLOBS, s.NEW_JOINT_LIFETIME_FORMAL_BLOBS):
            self.assertEqual({p: effective["pinned_blobs"][p] for p in group}, group)
        self.assertFalse(effective["assertions"]["production"])

    def test_partial_original_receipt_group_refused(self):
        p, b = next(iter(s.NEW_W1_RECEIPT_FORMAL_BLOBS.items()))
        self.add(p, None, b, "new_coverage_paths")
        self.refuse()

    def test_partial_original_joint_group_refused(self):
        p, b = next(iter(s.NEW_JOINT_LIFETIME_FORMAL_BLOBS.items()))
        self.add(p, None, b, "new_coverage_paths")
        self.refuse()

    def test_original_joint_wrong_bytes_refused(self):
        self.add_exact_new_group(s.NEW_JOINT_LIFETIME_FORMAL_BLOBS)
        p = next(iter(s.NEW_JOINT_LIFETIME_FORMAL_BLOBS))
        self.add(p, None, "c"*40, "new_coverage_paths")
        self.refuse()

    def test_original_receipt_frozen_pin_refused(self):
        p, b = next(iter(s.NEW_W1_RECEIPT_FORMAL_BLOBS.items()))
        self.old["pinned_blobs"][p] = "c"*40
        self.old["required_paths"].append(p)
        self.add(p, "c"*40, b, "source_advancements")
        self.refuse()

    def test_owner_cleared_root_readme_cannot_enter_current_source_coverage(self):
        for blob in ("e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
                     "1022ee00f68f2dc4f4164e1381f9b1b4681f2666", "c"*40):
            with self.subTest(blob=blob):
                self.add("README.md", None, blob, "new_coverage_paths")
                self.refuse()

    def test_owner_cleared_root_readme_cannot_advance_historical_pin(self):
        old = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"
        self.old["pinned_blobs"]["README.md"] = old
        self.old["required_paths"].append("README.md")
        self.add("README.md", old, "1022ee00f68f2dc4f4164e1381f9b1b4681f2666", "source_advancements")
        self.refuse()

    def test_exact_native_credit_research_group(self):
        self.add_exact_new_group(s.NEW_NATIVE_CREDIT_FORMAL_BLOBS)
        effective = self.checked()
        self.assertEqual({p: effective["pinned_blobs"][p]
                          for p in s.NEW_NATIVE_CREDIT_FORMAL_BLOBS},
                         s.NEW_NATIVE_CREDIT_FORMAL_BLOBS)
        self.assertFalse(effective["assertions"]["production"])

    def test_partial_native_credit_research_group_refused(self):
        p, b = next(iter(s.NEW_NATIVE_CREDIT_FORMAL_BLOBS.items()))
        self.add(p, None, b, "new_coverage_paths")
        self.refuse()

    def test_wrong_native_credit_research_source_refused(self):
        self.add_exact_new_group(s.NEW_NATIVE_CREDIT_FORMAL_BLOBS)
        p = next(iter(s.NEW_NATIVE_CREDIT_FORMAL_BLOBS))
        self.add(p, None, "c"*40, "new_coverage_paths")
        self.refuse()

    def test_frozen_native_credit_research_pin_cannot_advance(self):
        p, b = next(iter(s.NEW_NATIVE_CREDIT_FORMAL_BLOBS.items()))
        self.old["pinned_blobs"][p] = "c"*40
        self.old["required_paths"].append(p)
        self.add(p, "c"*40, b, "source_advancements")
        self.refuse()

    def test_retained_host_new_lock_tamper_refused(self):
        self.add_retained_host_scope()
        path=next(iter(s.NEW_RETAINED_HOST_SOURCE_PATHS))
        self.m["new_coverage_paths"][path]["new_blob"]="c"*40
        self.refuse()

    def test_missing_review_row(self):
        del self.review["rows"][self.path]
        self.refuse()

    def test_unreviewed_changed_pin(self):
        self.m["source_advancements"][self.path]["new_blob"]="b"*40
        self.refuse()

    def test_old_blob_mismatch(self):
        self.m["source_advancements"][self.path]["old_blob"]="b"*40
        self.refuse()

    def test_same_blob_not_advancement(self):
        self.m["source_advancements"][self.path]["new_blob"]="1"*40
        self.refuse()

    def test_new_path_already_in_old_roster(self):
        self.old["pinned_blobs"][self.new]="b"*40
        self.refuse()

    def test_review_receipt_mutation_even_if_pin_same(self):
        self.review["rows"][self.path]["validation_receipts"][0]["sha256"]="b"*64
        self.refuse()

    def test_missing_validation_receipts(self):
        self.review["rows"][self.path]["validation_receipts"]=[]
        self.m["source_advancements"][self.path]["review_row_sha256"]=s.sha(s.canonical(self.review["rows"][self.path]))
        self.refuse()

    def test_report_scope_is_not_proof(self):
        self.review["rows"][self.path]["review_scope"]="complete-pq-proof"
        self.m["source_advancements"][self.path]["review_row_sha256"]=s.sha(s.canonical(self.review["rows"][self.path]))
        self.refuse()

    def test_no_qualification_promotion(self):
        self.m["qualification"]["production_activation"]=True
        self.refuse()

    def test_predecessor_identity_cannot_change(self):
        self.m["predecessor_corpus_blob"]="b"*40
        self.refuse()

    def test_path_traversal(self):
        self.add("scripts/ci/../../escape",None,"b"*40,"new_coverage_paths")
        self.refuse()

    def test_explicit_provider_source_only_preserves_historical_profile(self):
        effective=self.checked()
        self.assertEqual(effective["native_network_owner_slice_v2"]["canonical_provider"],s.PROVIDER_PROFILE["current_provider"])
        self.assertEqual(self.old["native_network_owner_slice_v2"]["canonical_provider"],s.PROVIDER_PROFILE["historical_provider"])
        self.assertIs(effective["native_network_owner_slice_v2"]["production"],False)

    def test_unreviewed_provider_version_refused(self):
        self.m["provider_contract"]["current_version"]="=0.1.2"
        self.refuse()

    def test_historical_provider_version_cannot_be_relabeled(self):
        self.old["native_network_owner_slice_v2"]["canonical_provider"]=s.PROVIDER_PROFILE["current_provider"]
        self.refuse()

    def test_provider_feature_or_fallback_change_refused(self):
        self.m["provider_contract"]["default_features"]=True
        self.refuse()

    def test_bound_receipt_contents_mutation_rejected(self):
        row=next(iter(self.review["receipt_index"].values()))
        row["observation"]="different synthetic observation"
        self.refuse()

    def test_nonlog_cannot_claim_raw_digest(self):
        row=next(iter(self.review["receipt_index"].values()))
        row["log_sha256"]="f"*64
        self.refuse()

    def test_extra_manifest_field_cannot_narrow_original(self):
        self.m["required_paths"]=[]
        self.refuse()


if __name__=="__main__":unittest.main()
