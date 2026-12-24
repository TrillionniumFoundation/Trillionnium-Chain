"""Offline synthetic contracts and the aggregate receipt. Native replay runs separately."""
from copy import deepcopy
from fractions import Fraction as F
import json
import unittest

import public_native_fit as fit
import public_native_fit_run as run
from model_contract import FAMILY


def model():
    m = [[0]*257 for _ in range(3)]
    return deepcopy(dict(schema="hepta-source-owner-linear-256-v1",family=FAMILY.hex(),
               feature=fit.FEATURE,source=fit.SOURCE,scale=1024,classes=fit.CLASSES.copy(),
               base=deepcopy(m),router=deepcopy(m),deltas=[deepcopy(m) for _ in range(3)]))


def prepare(item):
    raw = fit.canonical(item)
    return fit.represent(raw,fit.H("artifact",raw))


def example(value):
    return (dict(id="12"*32,file="example.rs",x=[value]+[0]*255+[8],label=0),b"example")


class Fit(unittest.TestCase):
    def test_inventory_and_lossless_handoff(self):
        new = model()
        new["base"][0][0] = -32767
        new["deltas"][2][1][202] = 32767
        original,native = prepare(new)
        self.assertEqual(original,new)
        self.assertEqual(set(native),{"base","router","deltas","schema"})
        for key in ("base","router","deltas"):
            self.assertEqual(native[key],new[key])
        self.assertNotEqual(fit.native_id(native),fit.H("artifact",fit.canonical(original)).hex())
        native["base"][0][0] = 123
        self.assertEqual(original["base"][0][0],-32767)

    def test_strict_representation(self):
        controls = [dict(model(),classes=["M00","M10","M04"]),dict(model(),scale=1023),
                    dict(model(),source="e"*40),dict(model(),feature="different")]
        for field in (True,32768,-32768):
            changed = model()
            changed["base"][2][5] = field
            controls.append(changed)
        wrong = model()
        wrong["base"][0].pop()
        controls.append(wrong)
        for item in controls:
            with self.assertRaises(ValueError):
                prepare(item)
        self.assertRaises(ValueError,fit.represent,fit.canonical(model()),bytes(32))

    def test_memory_and_independent_reset(self):
        m = model()
        m["base"][1][0] = 1
        pos,neg = example(1),example(-1)
        self.assertEqual(fit.expected(m,[pos])[0][0][2],1)
        self.assertEqual(fit.expected(m,[neg])[0][0][2],0)
        joined,memory = fit.expected(m,[pos,neg])
        self.assertEqual(joined[1],(0,[0,2047,0],1))
        self.assertEqual(memory,[0,3584,0])
        self.assertEqual(fit.expected(m,[neg])[1],[0,-2048,0])

    def test_no_tools_or_training(self):
        source = fit.fixture()
        before = deepcopy(source)
        req = fit.admission(source,prepare(model())[1],[example(0)])
        self.assertEqual(source,before)
        self.assertEqual(req["policy"]["allowed_actions"],["emit"])
        self.assertIsNone(req["policy"]["training"])
        self.assertEqual(req["policy"]["tool_names"],[None]*3)
        self.assertEqual(req["before"]["memory"],[0]*3)
        self.assertEqual(req["work_target"],before["work_target"])
        self.assertRaises(ValueError,fit.admission,source,prepare(model())[1],[example(1)]*13)


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((fit.HERE/"public_native_fit_results.json").read_bytes())

    def test_scope_and_pins(self):
        r = self.report
        self.assertEqual(r["pins"],run.pins())
        self.assertEqual(r["sampled_by_class"],[4,4,4])
        self.assertEqual(r["sampled_files"],8)
        self.assertFalse(any(r[k] for k in ("authority","deployment","qualification","reward")))
        self.assertFalse(r["builds"]["current"]["original_lock"])
        self.assertEqual(r["independent_groups_added"],0)
        self.assertNotIn("/src/",json.dumps(r["controlled_training"]))

    def test_frozen_evaluations(self):
        d = self.report["controlled_training"]
        self.assertEqual(d["artifact"],run.ARTIFACT)
        self.assertEqual(d["bundle"],run.BUNDLE)
        self.assertEqual(d["reference"],"best_single")
        self.assertEqual(d["integer_parameters"],3855)
        self.assertEqual(d["groups"]["train"],dict(rows=1601,files=189))
        for name,n,correct,ref in (("evaluation_a",371,231,233),("evaluation_b",302,178,184),
                                   ("consumer",430,277,287)):
            item = d["assessments"][name]
            self.assertEqual((item["rows"],item["correct"],item["controls"]["best_single"]),(n,correct,ref))
            gate = item["original_test"]
            change = F(*map(int,item["group_accuracy"]))-F(*map(int,item["reference_accuracy"]))
            self.assertEqual(change,F(gate["mean_gain_numerator"],gate["mean_gain_denominator"]))
            self.assertFalse(gate["cluster_gate"])
            self.assertFalse(gate["public_reward_eligible"])
            self.assertEqual(gate["clusters"],d["groups"][name]["files"])

    def test_predefined_native_observations(self):
        data = self.report["observations"]
        x = data["current"]
        self.assertEqual(x,data["historical"])
        self.assertEqual((x["requests"],x["historical_verifications"],x["proofs_per_check"]),(13,26,5))
        self.assertEqual(x["inputs_checked"],x["integer_trace_matches"])
        self.assertEqual(x["integer_trace_matches"],24)
        self.assertEqual((x["isolated_correct"],x["sequence_correct"],x["changed_with_memory"]),(6,7,5))
        self.assertEqual(len(x["negative"]),7)
        self.assertTrue(x["repeat_identical"] and x["status_unchanged"])
        self.assertFalse(any(x[k] for k in ("authority","reward","production","execution")))
