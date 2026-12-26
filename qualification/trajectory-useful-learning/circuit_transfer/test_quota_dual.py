from copy import deepcopy
from pathlib import Path
import os
import json
import unittest
import quota_dual as u


class CheckQuota(unittest.TestCase):
    def test_nontrivial_matching(self):
        x = u.matching([1,1],[1,1,1],[[0,1],[0]],[1,3,0])
        self.assertEqual(x,[{1:1},{0:1}])
        self.assertRaises(ValueError,u.matching,[1,1],[1,1,1],[[0,1],[0]],[1,1,1])
        self.assertRaises(ValueError,u.matching,[1,1],[1,1],[[0],[0]],[0,0])

    def test_wrong_gap(self):
        self.assertRaises(ValueError,u.coverage,{-199:0,250:0,0:0},1,False)
        self.assertRaises(ValueError,u.coverage,{-199:0,250:1},1,False)
        self.assertEqual(u.coverage({0:100},1,True),1)

    def test_correct_dual_cannot_be_attained(self):
        # A feasible dual alone does not show that an exact optimum was reported.
        self.assertRaises(ValueError,u.point,[2],[1]*11,[{0:5,1:4}],[0]*11,40,0,1)
        self.assertEqual(u.point([2],[1]*11,[{0:5,1:4}],[1]+[0]*10,36,0,1),9)

    @unittest.skipUnless(os.getenv("QPACK"),"frozen tables")
    def test_replay(self):
        answer = u.run(*[os.environ[k] for k in ("DMETA","MATRIX","QPACK")])
        self.assertEqual(json.loads(json.dumps(answer,default=str)),
                         json.loads(Path(__file__).with_name("quota_dual.json").read_bytes()))
        self.assertEqual(sum(r["points"] for t in answer.values() for r in t["rebuilt"].values()),352)

    @unittest.skipUnless(os.getenv("QPACK"),"frozen tables")
    def test_tamper(self):
        _,training,view,plans,s,_ = next(u.cases(*[os.environ[k] for k in ("DMETA","MATRIX","QPACK")]))
        weights = u.weights(training,view,32)
        d = list(map(len,view.values()))
        for field in ("bound","price","table","threshold","demand"):
            a = deepcopy(plans["mean"])
            if field=="bound":
                a["bounds"][0][1] += 1
            if field=="price":
                a["bounds"][0][2][10] += 1
            if field=="table":
                a["flow"][0][0][0] = next(iter(view))[0]
            if field=="threshold":
                a["t"] = 3
            if field=="demand":
                a["flow"][0][0][1] += 1
            self.assertRaises(ValueError,u.verify,a,weights,d,s,"mean")
