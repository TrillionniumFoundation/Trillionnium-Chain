"""Sharpness, counterexamples, schedule and aggregate receipt. No private inputs required."""
from fractions import Fraction as F
from itertools import combinations, product
import json
from random import Random
import unittest

import public_prefix as rules
import public_prefix_run as run


def extrema(samples):
    return tuple((min(v),max(v)) for v in zip(*samples))


def completions(air,bounds):
    m = rules.oracle.width(air)
    values = [rules.oracle.minimum(air,choices)[m:]
              for choices in product(*(set(x) for x in bounds))]
    gaps = [tuple(a-b for a,b in combinations(row,2)) for row in values]
    return extrema(values),extrema(gaps)


class Sharp(unittest.TestCase):
    def test_all_binary_intervals(self):
        for air in product((0,1),repeat=4):
            for intervals in product(((0,0),(0,1),(1,1)),repeat=4):
                expected = completions(air,intervals)
                self.assertEqual(rules.project(air,*zip(*intervals)),expected)

    def test_signed_unequal_and_flats(self):
        stream = Random(1944)
        for _ in range(30):
            air = tuple(stream.randint(-7,9) for _ in range(8))
            bounds = [sorted(stream.choices(range(-10,11),k=2)) for _ in range(8)]
            predicted = rules.project(air,*zip(*bounds))
            self.assertEqual(predicted,completions(air,bounds))
            y = [stream.randint(a,b) for a,b in bounds]
            exact = rules.oracle.minimum(air,y)[3:]
            rules.audit(predicted,exact,40)
            rules.nested(predicted,rules.project(air,y,y))

    def test_cancellation_in_order(self):
        air = [0,0,0,1]
        singles,diff = rules.project(air,[0,0,1,0],[1,0,1,1])
        self.assertEqual(singles,((F(-1,3),0),(0,F(1,3))))
        self.assertEqual(diff,((F(-1,3),F(-1,3)),))
        self.assertIsNone(rules.orientation(rules.disjoint(singles)[0]))
        self.assertEqual(rules.orientation(diff[0]),-1)

    def test_restricted_completion_not_sharp(self):
        # Common unknown y makes the retail game flat despite non-degenerate box projections.
        air = (1,1)
        self.assertEqual(rules.project(air,[0,0],[1,1]),(((-1,1),),()))
        for y in range(2):
            self.assertEqual(rules.oracle.minimum(air,(y,y))[1],0)

    def test_unknown_airline_not_allowed_as_a_point(self):
        estimated = rules.project([0,0],[0,1],[0,1])
        self.assertRaises(ValueError,rules.audit,estimated,(F(1),),1)

    def test_inclusive_threshold_and_near_zero(self):
        for t in rules.targets(10000).values():
            self.assertEqual(rules.magnitude((-t,t),t),"within")
            self.assertEqual(rules.magnitude((-t-2,-t-1),t),"above")
            self.assertEqual(rules.magnitude((t,t+1),t),"unknown")
            self.assertEqual(rules.magnitude((-t-1,t+1),t),"unknown")
        result = rules.summary((((F(-1,10**18),F(1,10**18)),),()),1)
        self.assertEqual(result["max_width_ppm_ceiling"],0.000001)
        self.assertEqual(result["signs"]["undecided"],1)
        self.assertEqual(result["magnitude_ppm"]["0.1"]["within"],1)

    def test_early_zero_invalid(self):
        x,y = [1,1],[0,0]
        wide = rules.project(x,y,[0,1])
        self.assertIsNone(rules.orientation(wide[0][0]))
        for v in (0,1):
            exact = rules.oracle.minimum(x,[0,v])[1:]
            rules.audit(wide,exact,1)
            self.assertEqual(exact,(v,))
        self.assertRaises(ValueError,rules.nested,rules.project(x,y,y),wide)

    def test_invalid_arguments(self):
        for args in (([0],[1],[1]),([0,0],[2,1],[0,2]),([1,0],[1],[2]),
                     ([0,1],[0,0],[1,True])):
            self.assertRaises(ValueError,rules.project,*args)
        self.assertRaises(ValueError,rules.orientation,(1,0))
        self.assertRaises(ValueError,rules.targets,1.0)
        self.assertRaises(ValueError,rules.first,{})
        self.assertRaises(ValueError,rules.magnitude,(1,0),1)


class Schedule(unittest.TestCase):
    def test_suffix_does_not_consume_or_restart(self):
        s = run.game.Prefix.initial(1,[1]*33,0)
        calls = []
        def fake(role,ids,st,en):
            calls.append((role,ids,st,en))
            return [en-st if i == 1 else 0 for i in ids]
        for k in (0,16,32,33):
            run.advance(s,fake,0,k,9)
        self.assertEqual(s.offsets,[33,16])
        self.assertEqual(s.rows,49)
        self.assertEqual(calls,[(0,[0,1],0,16),(0,[0],16,32),(0,[0],32,33)])
        self.assertRaises(ValueError,run.advance,s,fake,0,32,9)
        self.assertRaises(ValueError,run.advance,s,fake,0,34,9)

    def test_missing_prefix(self):
        self.assertRaises(ValueError,run.budget,None,None,None,None,None,(911,),1)
        self.assertRaises(ValueError,run.compare_budget,
                          dict(scored=2,coordinates=30,bytes_if_stopped=17),
                          dict(scored=2,coordinates=30,pipe_bytes=18))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = run.HERE/"public_prefix_results.json"
        cls.record = json.loads(path.read_bytes())
        cls.digest = run.cpu.digest(path)

    def test_scope_and_totals(self):
        doc = self.record
        self.assertEqual(self.digest,"538dbc8e95759af3a939f4c322163c1adf68d68df7596fc1106b783ce73e6db0")
        self.assertEqual(doc["sources"],run.pins())
        self.assertEqual(doc["plan"],rules.PLAN)
        self.assertEqual(doc["previous_plan"],run.game.PLAN)
        self.assertEqual(doc["previous_decision"],"Aborted")
        self.assertEqual(doc["new_independent_groups"],0)
        for key in ("admission","credit","reward","consensus","production"):
            self.assertIs(doc[key],False)
        w = doc["work"]
        self.assertEqual(w["verification"]["retail_masks"],4096*2*len(rules.LEVELS))
        self.assertEqual(w["verification"]["magnitude_checks"],12*2*len(rules.LEVELS)*3)
        self.assertEqual(w["shared_fit"]["regional_masks"],8192)
        self.assertEqual(w["legacy_spots"]["direct_heads"],42)

    def test_decision_trace(self):
        doc = self.record
        for model in run.bench.ROLES:
            grid = {q:doc["trace"][str(q)]["models"][model] for q in rules.LEVELS}
            self.assertEqual(rules.first(grid),doc["first"][model])
            for k in ("signs","order","subtraction"):
                counts = [s[k]["undecided"] for s in grid.values()]
                self.assertEqual(sorted(counts,reverse=True),counts)
                self.assertEqual(counts[-1],0)
            for s in grid.values():
                self.assertLessEqual(s["order"]["undecided"],s["subtraction"]["undecided"])
                self.assertEqual(sum(s["order"].values()),66)
                for result in s["magnitude_ppm"].values():
                    self.assertEqual(sum(result.values()),12)
        single = doc["trace"]["912"]["models"]["reference"]
        self.assertEqual((single["order"]["strict"],single["subtraction"]["strict"]),(19,1))
        self.assertEqual(doc["first"]["candidate"]["0.1"],800)
        self.assertEqual(doc["first"]["candidate"]["signs"],832)

    def test_meter(self):
        w = self.record["work"]
        expected = sum(t.get("pipe_bytes",0) for t in w.values())
        for q in rules.STANDALONE:
            independent = w["fixed_caps"][str(q)]
            run.compare_budget(self.record["trace"][str(q)],independent)
            expected += independent["pipe_bytes"]
        self.assertEqual(w["program"]["model_pipe_bytes"],expected)
        self.assertEqual(w["grid"]["scored"],w["fixed_caps"]["923"]["scored"])
        self.assertEqual(w["full"]["scored"],11108352)
        parts = [t for k,t in w.items() if k!="program"]+list(w["fixed_caps"].values())
        self.assertGreaterEqual(w["program"]["cpu_ns"],sum(v.get("cpu_ns",0) for v in parts))


if __name__ == "__main__":
    unittest.main()
