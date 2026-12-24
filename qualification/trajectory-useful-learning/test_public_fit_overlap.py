"""Checks for deletion, transitive connections and read-only public metadata."""
from fractions import Fraction as F
import json
import unittest

import public_fit_overlap as study
import public_fit_overlap_inventory as branches
import public_fit_overlap_run as run


def row(i,path,x):
    return dict(id=str(i),label=0,file=path,x=[x])


class Components(unittest.TestCase):
    def test_second_hop_and_cross_partition(self):
        groups = {"train":[row(1,"t",1)],"evaluation_a":[row(2,"a",1),row(3,"a",2),row(4,"b",2),
                                        row(5,"c",3),row(6,"d",4)],"evaluation_b":[row(7,"e",3)]}
        graph = study.components(groups)
        index,roles,counts = graph
        self.assertEqual(index["t"],index["b"])
        self.assertEqual(roles[index["b"]],"training_or_calibration")
        self.assertEqual(roles[index["e"]],"multiple_evaluation_partitions")
        self.assertEqual(counts["retained"],dict(rows=1,files=1,components=1))
        effect = study.aggregate(groups["evaluation_a"],[0]*5,[1]*5,graph)
        self.assertEqual(effect["statistics"]["groups"],1)
        self.assertEqual(effect["composition"]["training_or_calibration"]["rows"],3)
        self.assertRaises(ValueError,study.components,{**groups,"consumer":[row(8,"d",9)]})

    def test_equally_weight_files_then_components(self):
        rows = [row(1,"a",1),row(2,"a",1),row(3,"a",1),row(4,"b",1),row(5,"c",2)]
        graph = study.components({"evaluation_a":rows})
        result = study.aggregate(rows,[0,0,0,1,0],[1,1,1,0,1],graph)
        self.assertEqual(result["statistics"]["mean"],"1/2")
        self.assertEqual(result["statistics"]["groups"],2)
        self.assertEqual(result["statistics"]["wins"],1)

    def test_deletion_empty_and_alignment(self):
        rows = [row(1,"f",1),row(2,"g",1)]
        measured = study.deletions(rows,[0,1],[1,0],{(1,)})
        self.assertEqual(measured["subsets"],4)
        self.assertEqual(measured["empty"],1)
        self.assertIsNone(measured["remove_all"]["mean"])
        self.assertEqual(measured["ranges"]["mean"],["-1","1"])
        self.assertFalse(measured["remove_all"]["cluster_gate"])
        self.assertRaises(ValueError,study.deletions,rows,[0],[1,0],set())
        many = [row(i,str(i),1) for i in range(13)]
        self.assertRaises(ValueError,study.deletions,many,[0]*13,[1]*13,{(1,)})

    def test_unregistered_branch_set(self):
        self.assertRaisesRegex(ValueError,"archived snapshot",branches.registered_heads,
                               b"unrelated aa bb\n"+branches.STUDY+b" ab cd\n")

    def test_object_aliases(self):
        old = {"a":("A","M00")}
        seen = {("b","A","M00"),("c","B","M04"),("c","C","M04"),("d","C","M10"),
                ("a","D","M00")}
        report = branches.additions(old,{"A"},seen)
        self.assertEqual(report["new_paths"],3)
        self.assertEqual(report["paths_with_multiple_versions"],1)
        self.assertEqual(report["same_blob_multiple_new_paths"],1)
        self.assertEqual(report["blobs_already_in_old_tree"],1)
        self.assertEqual(report["new_path_blob_distinct_upper"],2)


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((run.HERE/"public_fit_overlap_results.json").read_bytes())
        cls.inventory,_,_,pins = run.history()
        if cls.report["pins"]!=pins:
            raise AssertionError("program drift")

    def test_public_fixture_coverage(self):
        r = self.report
        data = r["public"]
        self.assertEqual((r["plan"],r["protocol"],r["inventory"]),(run.PLAN,run.PROTOCOL,run.INVENTORY))
        self.assertFalse(any(r[k] for k in ("production","payment","authority","qualification","new_independent_files")))
        self.assertEqual(data["historical"]["matched"],
                         dict(source_path=25,source_group=25,source_content_sha256=24,id=0))
        self.assertEqual(data["historical"]["features_and_label"],24)
        self.assertEqual(data["historical"]["same_path_content_features_label"],24)
        self.assertEqual(data["historical"]["content_and_label"],24)
        self.assertEqual(len(data["controlled"]),2)
        for sample in data["controlled"]:
            self.assertEqual((sample["distinct_groups"],sample["rows"],sample["features_in_old"]),(6,6,0))
            self.assertFalse(any(sample["matched"].values()))
        self.assertFalse(data["accepted_independent"])
        self.assertNotIn("/src/",json.dumps(r))

    def test_all_known_heads(self):
        r = self.inventory
        self.assertEqual((r["refs"],r["trees"],r["crate_trees"]),(243,241,121))
        self.assertEqual(sum(r["inventory_versions"].values()),243)
        self.assertEqual(sum(r["new_paths_per_ref"].values()),243)
        self.assertEqual(max(map(int,r["new_paths_per_ref"])),19)
        self.assertEqual(r["union"]["new_paths"],33)
        self.assertEqual(r["union"]["new_pairs"],43)
        self.assertEqual(r["union"]["paths_with_only_old_blobs"],4)
        self.assertEqual(r["union"]["new_path_blob_distinct_upper"],29)
        self.assertFalse(r["opened_candidate_rust_files"])
        for entry in r["official"].values():
            self.assertEqual(list(entry["object_counts"].values()),[243])

    def test_conditional_hard_limit(self):
        panel = self.report["observations"]
        self.assertEqual(self.report["components"]["retained"],dict(rows=888,files=85,components=85))
        for key,risks,groups in zip(run.seal.PARTS,[9,6,6],[28,27,30],strict=True):
            for trial in panel[key].values():
                d = trial["deletions"]
                self.assertEqual((d["uncertain"],d["subsets"],d["gate_count"]),(risks,2**risks,0))
                for field in ("net_rows","wins","losses"):
                    self.assertEqual(d["ranges"][field],[str(d["complete"][field])]*2)
                self.assertEqual(trial["components"]["statistics"]["groups"],groups)
                self.assertFalse(trial["components"]["statistics"]["cluster_gate"])
        cap = panel["evaluation_b"]["ridge"]["perfect"]
        self.assertEqual((cap["wins"],cap["losses"],cap["groups"]),(6,0,27))
        self.assertEqual(F(cap["sign_tail"]),F(1,64))
        self.assertFalse(cap["cluster_gate"])
