from pathlib import Path
import os
import unittest
import json
import numpy as np
import menu_graph as g


class GroupedGraph(unittest.TestCase):
    def test_choice(self):
        # Same full score. Losing one neighbor must determine the outcome before mask order.
        scores = {0:8,2:9,4:10,8:11,6:15,10:15,12:15}
        self.assertEqual(g.pick(scores,0),12)
        self.assertEqual(g.pick({k:8 for k in scores},0),0)
        self.assertEqual(g.keep(12,2),8)
        self.assertEqual(g.keep(12,0),12)

    def test_downdate(self):
        gen = np.random.default_rng(87)
        x = gen.normal(size=(20,5))
        cat = np.arange(60)%18
        y = gen.normal(size=(20,78))
        w,inv,gram,h = g.solve(x,y)
        at = np.array([1,2,3,4])
        choices,err = g.check_without(gram,h,w,inv,x,y,at,at,cat)
        self.assertLess(err,1e-10)
        rest = np.delete(np.arange(len(x)),at)
        goal = g.solve(x[rest],y[rest])[0]
        np.testing.assert_array_equal(choices,g.predict(x[at]@goal,cat))

    def test_history(self):
        d = json.loads(Path(__file__).with_name("menu_graph.json").read_bytes())
        self.assertTrue(d["passed"] and not d["production"] and not d["settlement"])
        self.assertEqual(d["replayed_actions"],41760)
        self.assertEqual(d["table"]["selected"],[12,12,9,5])
        self.assertEqual(d["table"]["leaked"],[6,12,9,5])
        paths = d["paths"]
        self.assertEqual(paths["learned"]["floor"],88)
        self.assertEqual(paths["learned"]["cases"]["0"]["novel_change"][2],-3)
        baseline = paths["local"]["cases"]["-1"]
        for v in paths.values():
            for key,r in v["cases"].items():
                self.assertEqual(r["new"]-r["lost"],r["total"]-baseline["total"])
                self.assertEqual(sum(r["by_owner"]),r["diff"])
                self.assertEqual(sum(r["novel_change"]),r["fresh"]-baseline["fresh"])
                self.assertEqual(r["packets"],28289*r["arcs"])

    @unittest.skipUnless(os.getenv("LABEL187"),"need published numeric inputs and test actions")
    def test_repeat(self):
        fresh = g.report(*(Path(os.environ[k]) for k in ("MENU183","CALC_BASE","LABEL187")))
        ref = json.loads(Path(__file__).with_name("menu_graph.json").read_bytes())
        self.assertLess(fresh["table"].pop("error"),1e-10)
        ref["table"].pop("error")
        self.assertEqual(g.encode(fresh),g.encode(ref))
