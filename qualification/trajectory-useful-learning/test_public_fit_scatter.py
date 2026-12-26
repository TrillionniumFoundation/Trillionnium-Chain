from fractions import Fraction
import json
import unittest
import numpy as np

import public_fit_scatter as s
from public_native_fit import HERE
from public_native_fit_run import sha


class Scatter(unittest.TestCase):
    def test_disjoint_observations(self):
        rng = np.random.default_rng(446381)
        x = rng.integers(-8,9,size=(25,11))/8
        names = np.array([str(i) for i in range(7)]*3+["1","3","3","2"])
        y = np.eye(3)[[int(k)%3 for k in names]]-1/3
        bank,meta = s.bank(x,y,names)
        self.assertLess(s.audit(x,y,names,bank,meta),1.e-10)
        double,_ = s.bank(np.repeat(x,2,axis=0),np.repeat(y,2,axis=0),np.repeat(names,2))
        self.assertTrue(np.array_equal(bank,double))
        rotated = rng.permutation(len(names))
        other,_ = s.bank(x[rotated],y[rotated],names[rotated])
        self.assertTrue(np.array_equal(bank,other))
        g,w,h,*_ = s.summaries(x,y,names)
        self.assertGreaterEqual(np.linalg.eigvalsh(w).min(),-1.e-12)
        for a in s.GAMMA:
            v = rng.standard_normal((x.shape[1],3))
            total = 0.
            for k in set(names):
                diff = x[names==k]@v-y[names==k]
                total += (diff.mean(0)**2).sum()+a*diff.var(0).sum()
            analytic = (v*((g+a*w)@v-2*h)).sum()+len(set(names))*2/3
            self.assertAlmostEqual(total,analytic,places=10)

    def test_manifests(self):
        p = HERE/"public_fit_scatter_lock.json"
        l = json.loads(p.read_bytes())
        for k,d in l["code"].items():
            self.assertEqual(sha(HERE/k),d)
        self.assertEqual(l["training"]["quantization_checks"],24)
        self.assertEqual(l["training"]["parameters"],3855)
        r = json.loads((HERE/"public_fit_scatter_results.json").read_bytes())
        self.assertEqual(r["lock"],sha(p))
        self.assertEqual(sum(x["files"] for x in r["outer"]),189)
        self.assertEqual(sum(x["rows"] for x in r["outer"]),1601)
        self.assertFalse(any(r[k] for k in ("authority","new_independent_files","payment","production")))
        self.assertEqual(l["chosen"],"best_single")

    def test_evidence(self):
        v = json.loads((HERE/"public_fit_scatter_results.json").read_bytes())
        for k,correct in [("evaluation_a",209),("evaluation_b",225),("consumer",272)]:
            panel = v["panels"][k]
            fixed = panel["fixed"]
            self.assertEqual(fixed["integer"]["correct"],correct)
            self.assertEqual(sum(fixed["usage"].values()),panel["prefix"]["labels_replaced"])
            self.assertEqual(fixed["ceiling"]["ceiling_correct"],correct+fixed["ceiling"]["avoidable_miss"])
            for m in panel["primary"]["modes"].values():
                self.assertFalse(m["versus_selected"]["cluster_gate"])
        b = v["panels"]["evaluation_b"]
        self.assertEqual(b["fixed"]["ceiling"]["ceiling_comparison"]["wins"],6)
        self.assertEqual(Fraction(b["fixed"]["ceiling"]["ceiling_comparison"]["sign_tail"]),Fraction(1,64))
        self.assertEqual(b["primary"]["modes"]["cold"]["versus_selected"]["wins"],4)
