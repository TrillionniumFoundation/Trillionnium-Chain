"""Synthetic ridge, grouping, causality and frozen aggregate checks."""
from fractions import Fraction as F
import json
import unittest
from unittest.mock import patch

import numpy as np

import public_fit_quality as q
import public_fit_quality_run as trial
import public_fit_quality_seal as seal
import public_native_fit as fit
from test_public_native_fit import model


def shape(i):
    x = [0]*256+[8]
    x[i%17] = 1+i%7
    return x


def sample(i):
    return dict(id=f"{i:064x}",file=f"file-{i//2}",source_content_sha256=f"{i+1:064x}",
                split="train",label=(i//2)%3,x=shape(i))


class Training(unittest.TestCase):
    def test_weighted_closed_form_and_limits(self):
        w = q.weights(["a","a","b"])
        self.assertEqual(w.tolist(),[.5,.5,1])
        r = q.solve(np.ones((3,1)),np.asarray([[1.],[1.],[4.]]),w,2)
        self.assertEqual(r.tolist(),[[1280]])
        self.assertEqual(q.quantize(np.array([0.5,1.5,-0.5,-1.5])/1024).tolist(),[0,2,0,-2])
        for v in (32.,-32.,np.inf,np.nan):
            self.assertRaises(ValueError,q.quantize,np.array([v]))

    def test_cross_fit_file_isolation_and_base_cancellation(self):
        rows = [sample(i) for i in range(70)]
        self.assertEqual({q.fold(r["file"]) for r in rows},set(range(5)))
        seed = model()["base"]
        with patch.object(q,"solve",wraps=q.solve) as solve:
            learned,middle,stats = q.fit(rows,seed)
            self.assertEqual(solve.call_count,19)
            for k in range(5):
                retained = [r["x"] for r in rows if q.fold(r["file"])!=k]
                for expert in range(3):
                    z,target,w,penalty = solve.call_args_list[3*k+expert].args
                    self.assertEqual((z*8).tolist(),retained)
                    self.assertEqual(penalty,q.LAMBDAS[expert])
                    self.assertTrue(np.all(w==.5))
                self.assertEqual(stats["folds"][k]["rows"],len(rows)-len(retained))
        moved = model()["base"]
        moved[2][16] = 123
        alternative,middle2,details = q.fit(rows,moved)
        self.assertEqual(middle,middle2)
        self.assertEqual(learned["router"],alternative["router"])
        for a,b in zip(learned["deltas"],alternative["deltas"],strict=True):
            self.assertTrue(np.array_equal(np.array(a)+seed,np.array(b)+moved))
        self.assertEqual(stats["solves"],details["solves"])
        for split in ("consumer","evaluation_a","calibration"):
            self.assertRaises(ValueError,q.fit,[dict(rows[0],split=split),*rows[1:]],seed)
        self.assertRaises(ValueError,q.fit,rows[:2],seed)
        self.assertRaises(ValueError,q.fit,[*rows,rows[0]],seed)

    def test_causal_recursion_and_isolation(self):
        m = model()
        m["base"][1][0] = 1
        x = lambda i:[i]+[0]*255+[8]
        values = [x(1),x(-1),x(-1)]
        traces = q.observe(m,values,q.positions(["f","g","f"]))
        self.assertEqual([r["cold"] for r in traces],[1,0,0])
        self.assertEqual([r["native"] for r in traces],[1,0,1])
        self.assertEqual([r["prefix"] for r in traces],[1,0,0])
        for wrong in ([[0],[2,2]],[[0],[1]],[[0,2,1]]):
            self.assertRaises(ValueError,q.observe,m,values,wrong)
        stream = q.Stream(m)
        self.assertRaises(ValueError,stream.observe,x(True))
        for _ in range(12):
            stream.observe(x(1))
        self.assertRaises(ValueError,stream.observe,x(1))
        rows = [sample(i) for i in range(6)]
        check = trial.future_control(rows,m,trial.run_predictions(m,rows))
        self.assertEqual(check,dict(labels_replaced=6,suffixes_changed=3,unchanged_checks=3))


class Gates(unittest.TestCase):
    def test_fixed_paired_bound(self):
        rows = [dict(sample(i),file=str(i),label=0) for i in range(20)]
        reference = [1]*20
        for n in range(8):
            outcome = q.comparison(rows,[0]*n+[1]*(20-n),reference)
            self.assertEqual(F(outcome["sign_tail"]),F(1,2**n))
            self.assertEqual(outcome["cluster_gate"],n>=7)
        for n in range(11):
            for k in range(n+1):
                self.assertLessEqual(q.tail(n+1,k+1),q.tail(n,k))
                self.assertLessEqual(q.tail(n,k),q.tail(n+1,k))
        self.assertRaises(ValueError,q.comparison,rows,[0]*20,reference,{})

    def test_oracle_does_not_supply_unavailable_labels(self):
        rows = [dict(sample(i),file=str(i),label=0) for i in range(20)]
        trace = [dict(cold=1,route=0,experts=[1,0 if i<6 else 1,2]) for i in range(20)]
        stats = q.oracle(rows,trace,[1]*20)
        self.assertEqual((stats["avoidable_miss"],stats["none_correct"]),(6,14))
        self.assertFalse(stats["ceiling_comparison"]["cluster_gate"])
        trace[6]["experts"][1] = 0
        self.assertTrue(q.oracle(rows,trace,[1]*20)["ceiling_comparison"]["cluster_gate"])
        trace[3]["cold"] = 2
        self.assertRaises(ValueError,q.oracle,rows,trace,[1]*20)


class Aggregate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def read(file):
            return json.loads((fit.HERE/file).read_bytes(),object_pairs_hook=fit.unique)
        cls.lock = read("public_fit_quality_lock.json")
        cls.report = read("public_fit_quality_results.json")
        cls.timing = read("public_fit_quality_times.json")

    def test_bindings(self):
        self.assertEqual(trial.first.sha(trial.LOCK),trial.SEALED)
        self.assertEqual(self.report["lock"],trial.SEALED)
        self.assertEqual(self.report["runner"],trial.first.sha(fit.HERE/"public_fit_quality_run.py"))
        self.assertEqual(self.lock["pins"]["plan"],seal.PLAN)
        self.assertEqual(self.lock["pins"]["protocol"],trial.first.sha(fit.HERE/"public_fit_quality_protocol.md"))
        for name,digest in self.lock["pins"]["programs"].items():
            self.assertEqual(digest,trial.first.sha(fit.HERE/name))
        self.assertEqual(self.lock["training"]["solves"],19)
        self.assertEqual(self.lock["training"]["integer_parameters"],3855)
        self.assertEqual(self.lock["chosen"],"best_single")
        self.assertEqual(self.lock["calibration_scores"]["best_single"],self.lock["calibration_scores"]["pooled"])
        self.assertEqual(self.lock["original_chosen"],"best_single")
        self.assertTrue(self.report["training_repeated"] and self.report["old_consumer_memory_reconciled"])
        self.assertEqual(set(self.timing),{"cpu_ns","wall_ns"})
        self.assertTrue(all(type(x) is int and x>0 for x in self.timing.values()))
        self.assertFalse(any(self.report[k] for k in ("quality_admission","production","payment","authority",
                                                       "new_independent_files","external_execution")))
        self.assertFalse(self.report["joint_gate_all_partitions"])

    def test_metrics_and_unchanged_criteria(self):
        for part,size,old,new,wins,losses in (("evaluation_a",371,231,214,4,2),
                                              ("evaluation_b",302,178,227,3,2),
                                              ("consumer",430,277,269,2,2)):
            panel = self.report["observations"][part]
            self.assertFalse(panel["cold_joint_gate"])
            ctrl = panel["prediction_controls"]
            self.assertEqual(ctrl["labels_replaced"],size)
            self.assertEqual(ctrl["suffixes_changed"]+ctrl["unchanged_checks"],size)
            for branch,correct in (("original",old),("ridge",new)):
                item = panel[branch]
                best = item["chosen"]
                self.assertEqual(item["modes"]["cold"]["metrics"]["candidate"]["correct"],correct)
                oracle = item["oracle"]
                self.assertEqual(oracle["routed_correct"],correct)
                self.assertEqual(oracle["ceiling_correct"],correct+oracle["avoidable_miss"])
                self.assertEqual(oracle["none_correct"]+oracle["ceiling_correct"],size)
                for mode in q.MODES:
                    values = item["modes"][mode]
                    gate = values["versus_selected"]
                    scores = values["metrics"]
                    self.assertEqual(F(gate["macro_delta"]),
                                     F(scores["candidate"]["file_accuracy"])-F(scores[best]["file_accuracy"]))
                    self.assertEqual(gate["draws"]+gate["wins"]+gate["losses"],self.lock["partitions"][part]["files"])
                    self.assertEqual(F(gate["sign_tail"]),q.tail(gate["wins"]+gate["losses"],gate["wins"]))
                    self.assertFalse(gate["cluster_gate"])
            cold = panel["ridge"]["modes"]["cold"]["versus_selected"]
            self.assertEqual((cold["wins"],cold["losses"]),(wins,losses))
            self.assertIsNone(cold["required_wins_at_fixed_decisive"])
            self.assertGreater(F(panel["ridge"]["modes"]["prefix"]["versus_selected"]["macro_delta"]),0)
        bound = self.report["observations"]["evaluation_b"]["ridge"]["oracle"]["ceiling_comparison"]
        self.assertEqual((bound["wins"],bound["losses"],bound["sign_tail"]),(6,0,"1/64"))
        self.assertFalse(bound["cluster_gate"])
