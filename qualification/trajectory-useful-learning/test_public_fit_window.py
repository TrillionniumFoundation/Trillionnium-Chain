"""History, synthetic boundaries and negative controls. No live input is processed."""
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

import public_fit_window as w
import public_fit_window_run as run


class Window(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive,cls.plan,cls.items,cls.cut = run.fixture()

    def invoke(self,items=None,*,plan=None,point=None,archive=None):
        rows = self.items if items is None else items
        window = self.plan if plan is None else plan
        book = self.archive if archive is None else archive
        if point is None:
            point = replace(self.cut,plan=w.anchor(window),roster=w.roster(window,rows))
        return w.review(book,window,rows,point,registered=w.anchor(window),latest=w.live_root(point))

    def test_synthetic_only(self):
        result = self.invoke()
        self.assertTrue(result["structural_check"] and result["synthetic"])
        self.assertEqual(result["rows_per_part"],[20,20,20])
        self.assertFalse(any(result[k] for k in ("fresh_files","model_evaluations","independent",
                "qualification","production","authority","payment")))
        previous = replace(self.archive,synthetic=False)
        with self.assertRaisesRegex(ValueError,"real independent"):
            self.invoke(plan=replace(self.plan,blocked=previous.root()),archive=previous)
        incomplete = replace(self.archive,unknown_blobs=frozenset({"c"*40}))
        with self.assertRaisesRegex(ValueError,"incomplete content"):
            self.invoke(plan=replace(self.plan,blocked=incomplete.root()),archive=incomplete)

    def test_time_order_and_expiry(self):
        for kwargs in (dict(time=99),dict(time=200),dict(time=True),dict(sequence=True),
                       dict(sequence=2),dict(valid_until=220),dict(valid_until=False)):
            self.assertRaises(ValueError,self.invoke,(replace(self.items[0],**kwargs),*self.items[1:]))
        self.assertRaises(ValueError,self.invoke,point=replace(self.cut,checked_at=199))
        self.assertRaises(ValueError,self.invoke,point=replace(self.cut,generation=0))
        self.assertRaises(ValueError,self.invoke,point=replace(self.cut,revoked=(self.items[0].lineage[0],)))

    def test_coverage_and_caps(self):
        self.assertRaises(ValueError,self.invoke,self.items[:-1])
        self.assertRaises(ValueError,self.invoke,self.items[::-1])
        self.assertRaises(ValueError,self.invoke,plan=replace(self.plan,files_per_part=19))
        with patch.object(w.gate,"MAX_EXPOSURE_ROOTS",1):
            self.assertRaisesRegex(ValueError,"capacity",self.invoke)
        self.assertRaises(ValueError,self.invoke,(replace(self.items[0],body=b"x"*(w.MAX_BODY+1)),*self.items[1:]))
        self.assertRaises(ValueError,self.invoke,(replace(self.items[0],body=b"\xff"*100),*self.items[1:]))

    def test_paths_and_origin_aliases(self):
        for path in ("demo/sandbox/src/../sample.rs","demo/sandbox/src/tests.rs",
                     "demo/sandbox/src/tests/a.rs","unknown/demo/src/other.rs"):
            self.assertRaises(ValueError,self.invoke,(replace(self.items[0],path=path),*self.items[1:]))
        changed = replace(self.items[1],lineage=(self.items[0].unit,))
        self.assertRaisesRegex(ValueError,"reused origin",self.invoke,(self.items[0],changed,*self.items[2:]))
        prior = replace(self.archive,versions=(self.items[0].revision,))
        self.assertRaisesRegex(ValueError,"old revision",self.invoke,plan=replace(self.plan,blocked=prior.root()),
                               archive=prior)

    def test_reordered_manifest_and_external_clock(self):
        other = (replace(self.items[0],unit=w.digest("test","other")),*self.items[1:])
        self.assertRaisesRegex(ValueError,"unregistered or reordered",self.invoke,other,point=self.cut)
        later = replace(self.cut,generation=2,revoked=(self.items[0].unit,))
        self.assertRaisesRegex(ValueError,"stale checkpoint",w.review,self.archive,self.plan,self.items,self.cut,
                               registered=w.anchor(self.plan),latest=w.live_root(later))
        self.assertRaisesRegex(ValueError,"withdrawn",self.invoke,point=later)
        # A local verifier cannot tell a common rollback from the earlier observation.
        self.assertEqual(self.invoke(),self.invoke(point=self.cut))

    def test_exact_reuse_does_not_cover_semantic_aliases(self):
        item = self.items[0]
        record = w.file_marks(item.revision,item.path,item.body)
        marks = w.exclude(self.archive,set(),record)
        same = item.body.strip()+b"   \n"
        other = "demo/sandbox/src/other.rs"
        self.assertRaisesRegex(ValueError,"reused normalized",w.exclude,self.archive,marks,
                               w.file_marks(item.revision,other,same))
        # Identifier changes can preserve behavior while changing the model features.
        renamed = item.body.replace(b"feature_0",b"alternate_variable")
        changed = w.file_marks("b"*40,other,renamed)
        self.assertTrue(w.exclude(self.archive,marks,changed))
        origin = ("origin",item.unit)
        self.assertRaisesRegex(ValueError,"reused origin",w.exclude,self.archive,marks|{item.unit},
                               [origin,*changed])


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((run.HERE/"public_fit_window_results.json").read_bytes(),
                                object_pairs_hook=run.unique)

    def test_frozen_inventory(self):
        report = self.report
        self.assertEqual((report["plan"],report["protocol"],report["programs"]),(run.PLAN,run.PROTOCOL,run.pins()))
        self.assertFalse(any(report[k] for k in ("real_window_ready","observed_new_files","independent_owner",
           "prior_contents_complete","prospective_predictions","production","authority","payment","qualification")))
        self.assertNotIn("/src/",json.dumps(report))
        m = report["registry"]
        self.assertEqual((m["old_files"],m["active_files"],m["all_pieces"],m["selected"]),(324,320,2946,2829))
        self.assertEqual(m["before"]["task"]["extra_occurrences"],0)
        self.assertEqual(m["before"]["normalized"]["extra_occurrences"],117)
        self.assertEqual(m["before"]["normalized"]["multiple_paths"],102)
        self.assertEqual(m["after"]["normalized"]["extra_occurrences"],0)
        self.assertEqual(m["after"]["features"]["multiple_paths"],7)
        self.assertEqual(m["split_overlap"]["features"]["distinct_across_partitions"],6)
        self.assertEqual(m["split_overlap"]["features"]["rows_matching_train_or_calibration"],
                         dict(evaluation_a=9,evaluation_b=6,consumer=6))
        self.assertEqual(m["all_known"],sum(m["tags"].values())+m["public_encoded"]+m["public_raw"])
        self.assertEqual(m["unknown_content_objects"],22)
        self.assertEqual(m["tags"]["blob"]-m["tags"]["file"],22)

    def test_expected_refusals(self):
        self.assertEqual(self.report["alias_controls"],
                         dict(same_path="reused path",renamed="reused blob",changed_spacing="reused normalized",
                              same_words="reused tokens",same_counts="reused features",old_asset="prior catalogue"))
        r = self.report["simulation"]
        self.assertTrue(r["all_witnesses_rolled_back_undetectable"])
        self.assertEqual(len(r["rejections"]),20)
        self.assertEqual(r["rejections"]["withdrawal"],"withdrawn")
        self.assertEqual(r["rejections"]["real_inventory"],"incomplete content history")
        self.assertEqual(r["rejections"]["encoded_prior"],"prior catalogue")
