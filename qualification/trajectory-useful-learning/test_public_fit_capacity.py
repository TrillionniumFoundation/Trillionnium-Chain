"""Reconcile exact panel calculations, fold isolation and cached inventory."""
from fractions import Fraction as F
import json
from math import comb
import unittest

import numpy as np

import public_fit_capacity as study
import public_fit_capacity_power as power
import public_fit_capacity_run as run
import public_fit_capacity_sources as sources
from test_public_fit_quality import sample


class Exact(unittest.TestCase):
    def test_all_decisive_counts(self):
        for a,b in ((3,5),(7,10),(4,5)):
            for n,(k,y) in enumerate(power.decisive_series(a,b,100)):
                self.assertTrue(80*study.q.tail(n,k)<=1<80*study.q.tail(n,k-1))
                self.assertEqual(y,sum(comb(n,w)*a**w*(b-a)**(n-w) for w in range(k,n+1)))
        self.assertRaises(ValueError,list,power.decisive_series(1,1,20))
        self.assertRaises(ValueError,list,power.powers(4,5,False,20))
        self.assertRaises(ValueError,power.first_panels,3,5,4,100)

    def test_multinomial_direct_sum(self):
        for s in (4,2,1):
            for n,x,d in power.powers(4,5,s,32):
                alt = 0
                if n>=20:
                    for m in range(n+1):
                        for w in range(m+1):
                            if w>m-w and 80*study.q.tail(m,w)<=1:
                                alt += comb(n,m)*comb(m,w)*4**w*(5*(s-1))**(n-m)
                self.assertEqual((x,d),(alt,(5*s)**n))
        series = [F(x,d) for n,x,d in power.powers(4,5,1,25)]
        self.assertTrue(series[24]>F(4,5)>series[25])

    def test_maximum_and_sensitivity(self):
        rows = [dict(sample(i),label=0,file=str(i)) for i in range(31)]
        reference = [1]*7+[0]*24
        perfect = study.bound(rows,[0]*31,reference)
        self.assertEqual(perfect["minimum_extra_perfect_wins"],0)
        self.assertEqual(perfect["gate"]["wins"],7)
        for i in range(31):
            labels = [int(j==i) for j in range(31)]
            reduced = study.bound(rows,labels,reference)
            self.assertFalse(reduced["gate"]["cluster_gate"])
            self.assertEqual(reduced["minimum_extra_perfect_wins"],1 if i<7 else 2)
        small = study.bound(rows[:4],[0]*4,reference[:4])
        self.assertEqual(small["minimum_extra_perfect_wins"],16)


class FoldsAndInventory(unittest.TestCase):
    def test_weights_and_split(self):
        files = ["a","a","b","c","d","d","d"]
        labels = np.asarray([0,0,1,1,2,2,2])
        f,r,c = study.heterogeneous_weights(files,labels)
        for w in (f,r,c):
            self.assertAlmostEqual(w.sum(),4)
        self.assertEqual(f.tolist()[:4],[.5,.5,1,1])
        self.assertTrue(np.allclose(r,4/7))
        self.assertTrue(all(np.isclose(c[labels==k].sum(),4/3) for k in range(3)))
        self.assertRaises(ValueError,study.heterogeneous_weights,files[:4],labels[:4])
        rows = [sample(i) for i in range(200)]
        held = []
        for k in range(5):
            learn,test = study.split(rows,k)
            held.extend(test)
            self.assertFalse({r["file"] for r in learn}&{r["file"] for r in test})
            changed = [dict(r,label=(r["label"]+1)%3) if r in test else r for r in rows]
            self.assertEqual(learn,study.split(changed,k)[0])
        self.assertEqual(sorted(r["id"] for r in held),sorted(r["id"] for r in rows))
        self.assertRaises(ValueError,study.split,[dict(rows[0],split="consumer"),*rows[1:]],0)
        self.assertRaises(ValueError,study.split,rows,5)

    def test_inventory_keeps_old_blobs_and_renames_separate(self):
        rules = {"packages":[dict(path=k,module=k) for k in ("M00","M04","M10")]}
        old = sources.classify(rules,[("M00/src/a.rs","A"),("M04/src/z.rs","Z"),("M10/src/x.rs","X"),
                                      ("M10/src/tests/f.rs","T"),("M10/src/tests.rs","U")])
        new = sources.classify(rules,[("M00/src/b.rs","A"),("M04/src/z.rs","B"),("M10/src/x.rs","X"),
                                      ("M10/src/c.rs","C"),("M10/src/notes.txt","D")])
        result = sources.compare(old,new)
        self.assertEqual(result["new_paths"],2)
        self.assertEqual(result["new_paths_unseen_blob"],1)
        self.assertEqual((result["unchanged"],result["modified"],result["removed"]),(1,1,1))
        self.assertEqual(result["verified_new_independent_sources"],0)
        self.assertRaises(ValueError,sources.classify,{"packages":[]},[])


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def read(name):
            return json.loads((run.HERE/name).read_bytes(),object_pairs_hook=run.unique)
        cls.report = read("public_fit_capacity_results.json")
        cls.timing = read("public_fit_capacity_times.json")

    def test_receipt(self):
        r = self.report
        self.assertEqual(r["pins"],run.scope()[1])
        self.assertEqual((r["plan"],r["protocol"],r["lock"]),(run.PLAN,run.PROTOCOL,run.previous.SEALED))
        self.assertFalse(any(r[k] for k in ("new_independent_files","qualification","authority","production","payment")))
        self.assertTrue(all(v>0 for f in self.timing for t in f.values() for v in t.values()))
        self.assertEqual(len(self.timing),5)
        self.assertNotIn("/src/",json.dumps(r))
        self.assertEqual(r["inventory"]["union"]["new_paths"],4)
        self.assertEqual(r["inventory"]["union"]["new_path_blobs"],4)
        self.assertEqual(r["inventory"]["current"]["metrics"]["new_paths"],0)
        self.assertEqual(r["inventory"]["union"]["verified_new_independent_sources"],0)
        self.assertEqual({k:v["commit"] for k,v in r["inventory"]["cached"].items()},sources.CACHED)

    def test_caps(self):
        panels = self.report["already_exposed"]
        for name,wins in zip(run.seal.PARTS,[12,7,10],strict=True):
            actual = panels[name]["ridge"]
            self.assertEqual(actual["perfect"]["gate"]["wins"],wins)
            self.assertFalse(actual["ridge"]["actual"]["gate"]["cluster_gate"])
        hard = panels["evaluation_b"]["ridge"]
        self.assertEqual(hard["ridge"]["oracle"]["gate"]["wins"],6)
        self.assertEqual(hard["combined_oracle"]["gate"]["wins"],7)
        self.assertTrue(hard["combined_oracle"]["gate"]["cluster_gate"])
        self.assertEqual(hard["perfect"]["gate"]["draws"],24)
        folds = self.report["nested"]
        self.assertEqual([f["fold"] for f in folds],list(range(5)))
        self.assertEqual(sum(f["holdout_files"] for f in folds),189)
        self.assertEqual(sum(f["holdout_rows"] for f in folds),1601)
        for f in folds:
            self.assertEqual(sum(g["files"] for g in f["inner"]),f["training_files"])
            self.assertEqual(sum(g["rows"] for g in f["inner"]),f["training_rows"])
            self.assertEqual(f["solves_per_bank"],19)
            for name,v in f["by_reference"].items():
                self.assertFalse(v[name]["actual"]["gate"]["cluster_gate"])
                self.assertLessEqual(v[name]["oracle"]["correct"],v["combined_oracle"]["correct"])
                self.assertLessEqual(v["combined_oracle"]["correct"],f["holdout_rows"])

    def test_sizing(self):
        table = self.report["power"]
        self.assertEqual(len(table),9)
        self.assertEqual([r["single"]["files"] for r in table],[981,490,240,246,123,58,108,54,24])
        self.assertEqual([r["six_sufficient"]["files"] for r in table],[1682,840,415,416,207,102,177,88,42])
        for row in table:
            for name,goal in (("single",F(4,5)),("six_sufficient",F(29,30))):
                point = row[name]
                self.assertLessEqual(point["earlier_max_ppm"][1],goal*10**6)
                self.assertGreaterEqual(point["power_ppm"][0],goal*10**6)
