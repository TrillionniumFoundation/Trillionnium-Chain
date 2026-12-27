"""Check the retained outputs, then optionally rerun every original evaluator."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import sys
import unittest

import controls
import observations
from finite_routes import sweep
from pinned import HERE, Inputs, compact, digest

REPO = None


class Arithmetic(unittest.TestCase):
    def test_exhaustive(self):
        self.assertEqual(sweep(), dict(routers=39366,selection={"0":4512,"1":2648,"2":1690,"varies":30516},
                         tied_winner_rows=908,classifiers=19683,contrasts=6859,extra_classifiers=12824))

    def test_router_ties(self):
        self.assertEqual(controls.uniform([[0,0],[1,1],[-1,1]]),None)
        self.assertEqual(controls.uniform([[1,1],[0,0],[-1,-1]]),0)
        self.assertEqual(controls.uniform([[0,0],[1,1],[0,0]]),None)
        self.assertEqual(controls.uniform([[0,0],[1,2],[0,0]]),1)
        with self.assertRaises(ValueError):
            controls.uniform([[1,2],[0]])

    def test_common_map(self):
        def model(base,router):
            return dict(router=router,base=base,deltas=[[[0,0]]*3]*3)
        one = model([[2,1],[3,2],[4,1]],[[0,0]]*3)
        two = model([[3,2],[4,3],[5,2]],[[0,0],[1,2],[0,0]])
        self.assertTrue(controls.equivalent(one,two))
        two["base"][0][1] += 1
        self.assertFalse(controls.equivalent(one,two))

    def test_preliminary_filter(self):
        def panel(scores, primary):
            return dict(primary=[primary],experts=[[z] for z in scores])
        example = dict(evaluation_a=panel([1,0,0],1),evaluation_b=panel([0,1,0],1))
        self.assertFalse(controls.filter_ab(example)["eligible"])
        example["evaluation_b"]=panel([1,1,0],1)
        self.assertTrue(controls.filter_ab(example)["eligible"])
        example["evaluation_b"]=panel([1,1,0],0)
        self.assertFalse(controls.filter_ab(example)["eligible"])


class Ledger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.u = json.loads((HERE/"observations.json").read_bytes())
        cls.c = json.loads((HERE/"controls.json").read_bytes())
        cls.arms = cls.c["variants"]

    def test_costs(self):
        rows = self.u["cases"]
        self.assertEqual(sum(x["adoption"] for x in rows),4)
        self.assertEqual(sum(x["rows"] for x in rows if x["adoption"]),694)
        self.assertEqual(len({x["output_key"] for x in rows}),2)
        self.assertEqual(len({x["artifact"] for x in rows}),1)
        self.assertEqual(self.u["timeline"],[[9,1,1,1,6],[19,2,2,2,13],[29,3,2,2,20],
                                             [39,3,2,0,27],[48,4,2,1,33]])
        self.assertEqual(self.u["producer_example_steps"],200040)
        self.assertEqual(self.u["summary"]["cost_records_with_unknown_gpu"],34)
        costs = observations.total([x["cost"] for x in rows])
        self.assertEqual(costs,self.u["summary"]["cost_totals"])
        self.assertEqual(costs,observations.total(list(self.u["per_stage"].values())))
        self.assertEqual((costs["operations"],costs["cpu_ns"],costs["wall_ns"]),
                         (19822410,1162286925,1268957948))
        self.assertEqual(sum(i["cost"]["cpu_ns"] for i in rows[2:]),631702938)
        self.assertEqual(sum(i["cost"]["operations"] for i in rows[2:]),11541870)
        for row in rows:
            self.assertEqual(sum(row["operations"].values()),row["cost"]["operations"])

    def test_archived_identity(self):
        for row in self.u["cases"]:
            self.assertEqual(row["mask"],6)
            arm = self.arms[row["mask"]]
            panel = arm["panels"][row["panel"]]
            self.assertEqual(arm["artifact"],row["artifact"])
            self.assertNotEqual(arm["artifact"],self.c["original"]["artifact"])
            self.assertEqual(panel["predictions"],row["predictions"])
            self.assertEqual(panel["experts"][0][2],row["gain"])
            for mask, value in row["levels"].items():
                self.assertEqual(self.arms[int(mask)]["panels"][row["panel"]]["accuracy"],value)

    def test_evaluation(self):
        self.assertEqual([v["mask"] for v in self.arms],list(range(8)))
        self.assertEqual([v["mask"] for v in self.arms if v["same_active_map"]],[5,6])
        self.assertEqual([v["selected"] for v in self.arms],
                         ["pooled"]*3+["mean_merge","pooled","best_single","best_single","mean_merge"])
        self.assertEqual(len({v["artifact"] for v in self.arms}),8)
        self.assertEqual(len({v["bundle"] for v in self.arms}|{self.u["bundle"]}),9)
        self.assertEqual(sum(v["evaluator_rows"] for v in self.arms),67104)
        self.assertEqual(self.c["original"]["selected"],"mean_merge")
        self.assertFalse(self.c["original"]["preliminary"]["eligible"])
        for v in self.arms:
            self.assertEqual(v["preliminary"],dict(primary_minimum=0,common_experts=[],eligible=False))
            for panel in v["panels"].values():
                self.assertEqual(panel["primary"][-1],0)
                self.assertEqual([x[-1] for x in panel["experts"]],[0,0,0])
                if v["same_active_map"]:
                    self.assertNotEqual(v["artifact"],v["control_artifact"])
                    self.assertEqual(panel["primary"],[0,0,[0,1],0])
        for k in controls.PANELS:
            z = self.arms[6]["panels"][k]
            self.assertGreater(Fraction(*z["archived_control"][2]),0)
            self.assertGreater(Fraction(*z["experts"][0][2]),0)

    def test_stored_bytes(self):
        pins = json.loads((HERE/"receipts.json").read_bytes())
        for k in ("observations","controls"):
            self.assertEqual(digest((HERE/(k+".json")).read_bytes()),pins[k])


class Original(unittest.TestCase):
    def test_receipts(self):
        if REPO is None:
            self.skipTest("original replay requires --repo")
        data = Inputs(REPO)
        source = data.scope()
        archive = json.loads((HERE/"receipts.json").read_bytes())
        self.assertIn(source,archive["scope"])
        actual = observations.observe(data)
        self.assertEqual(compact(actual),(HERE/"observations.json").read_bytes())
        current = controls.run(data)
        self.assertEqual(compact(current),(HERE/"controls.json").read_bytes())
        self.assertEqual(data.catalog(),archive["files"])
        # Confirm that all eight masks name the same group set across panels.
        plans = [data.read(k+"-plan") for k in controls.PANELS[:2]]
        for k in ("submissions","admitted_sources","source_caps","contract","parent","groups"):
            self.assertEqual(plans[0][k],plans[1][k])
        for item in actual["cases"]:
            self.assertEqual(data.read(item["name"]+"-result")["candidate_mask"],7)


if __name__=="__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--repo",type=Path)
    args, tail = parser.parse_known_args()
    if args.repo is not None:
        REPO = args.repo.resolve()
    unittest.main(argv=[sys.argv[0]]+tail)
