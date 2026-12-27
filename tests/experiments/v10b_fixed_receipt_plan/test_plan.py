"""Independent finite oracles, inherited declarations and two result reproductions."""
from pathlib import Path
import sys
import unittest

import finite
import replay as r
from reserve import dispatch_grades, measured, slack
from schedule import Record, causal, expand, hindsight, offline


source = r.old.DEFAULT_SOURCE


class Scheduling(unittest.TestCase):
    def test_independent_domains(self):
        self.assertEqual(finite.run(), dict(
            fifo=dict(cases=20000, slower_than_hindsight=10228, streams=5000),
            reserve=dict(cases=6000, paired=3000, more_reports_for_same_lag=990),
            spacing=dict(cases=10368, benefit_from_retargeting=1800, further_gain_ignoring_rules=4793)))

    def test_tied_arrival_and_overdue(self):
        rows = [Record(1, (0,4)), Record(4, (3,)), Record(5, (1,2))]
        self.assertEqual(causal(rows, 9, 3), [(0,2,4),(2,3,9)])
        self.assertEqual(offline(rows,9,3), (2,1,[(0,1,1),(1,3,5)]))
        self.assertEqual(causal(rows,9,1), [(0,1,1),(1,2,4),(2,3,5)])

    def test_same_prefix_different_best_wait(self):
        prefix = Record(1,(4,))
        early = [prefix, Record(4,(5,))]
        late = [prefix, Record(5,(6,))]
        self.assertEqual(offline(early,6,2)[:2], (1,3))
        self.assertEqual(offline(late,6,2)[:2], (2,0))
        self.assertEqual(causal(late,6,2), [(0,1,4),(1,2,6)])

    def test_same_lag_requires_earlier_send(self):
        rows = [Record(10,(11,)),Record(11,(21,))]
        weak = dispatch_grades(rows, 2)
        strong = dispatch_grades(rows, 2, pointwise=True)
        self.assertEqual(causal(weak,12,2), [(0,2,11)])
        self.assertEqual(causal(strong,12,2), [(0,1,10),(1,2,12)])
        self.assertTrue(rows[0].labels(10+1)[0])
        self.assertFalse(rows[0].labels(11+1)[0])

    def test_invalid_records_and_partitions(self):
        rows = [Record(1,(2,)),Record(3,(5,))]
        for groups in [[(0,1,1)], [(0,2,3)], [(0,2,1)], [(0,1,1),(0,2,3)],
                       [(0,1,1),(1,2,6)]]:
            with self.assertRaises(ValueError):
                expand(rows, 5, 2, groups)
        for fn in [lambda:causal(rows,5,0), lambda:causal(rows,2,2),
                   lambda:causal(rows[::-1],7,2), lambda:hindsight([1,3],2,[1,1],2),
                   lambda:dispatch_grades(rows,2,1), lambda:Record(1,(-1,))]:
            with self.assertRaises(ValueError):
                fn()


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        checker, cls.items = r.old.restore(source)
        cls.result = r.assemble(checker, cls.items)
        cls.extra = measured(cls.items)
        cls.rows = {z["name"]:z for z in cls.result["rows"]}

    def test_bytes_and_scope(self):
        self.assertEqual(r.old.compact(self.result), (r.HERE/"result.json").read_bytes())
        self.assertEqual(r.old.compact(self.extra), (r.HERE/"reserve.json").read_bytes())
        self.assertEqual(self.result["qualification"], "HOLD_NO_GO")
        self.assertIs(self.result["production"], False)

    def test_no_missing_trials(self):
        total = self.result["overall"]
        self.assertEqual(total["decisions"], dict(binding_exceeded=8, opening_or_floor_deficit=5,
                                                  finite_floor_only=7))
        self.assertEqual(total["prospective"], ["s1","s2","s5","s6","s9","s10","turn-0"])
        self.assertEqual([total[x] for x in ("prestart","ready_in_gap","original_due_in_gap")],
                         [363,40,54])
        for row in self.rows.values():
            a = row["anchor"]
            if a["decision"] == "opening_or_floor_deficit":
                self.assertEqual(a["reasons"], ["BOOTSTRAP_BELOW_CURRENT_FLOOR"])
            if a["decision"] != "finite_floor_only":
                self.assertNotIn("coverage", a)
            self.assertEqual(a["decision"] == "binding_exceeded", a["binding_ns"] > r.GAMMA)

    def test_eligible_original_clock_witnesses(self):
        # Use the raw marks directly. A reader in the model is present on [qualify,leave).
        gap_due = []
        selected_tail = []
        missing = []
        late_all = []
        late_six = []
        retained = []
        for name, x, _ in self.items:
            a = self.rows[name]["anchor"]
            if "coverage" not in a:
                continue
            raw = x["tail"]["trace"]
            cuts = [q["times"] for q in x["tail"]["switches"]] if "switches" in x["tail"] else [
                x["tail"]["progress"]["times"]]
            retained += list(slack(name,r.inputs(x)[0]))
            for z in raw:
                h, ready, end = z[0], z[8], z[14]
                paced = h in a["selected"]
                due = ready+8*10**9
                self.assertGreaterEqual(due, x["rows"][-1][-1])
                if due > raw[-1][14]:
                    if paced:
                        selected_tail.append((name,h))
                elif any(times[1]<=due<times[4] for times in cuts):
                    gap_due.append((name,h))
                    if paced:
                        missing.append((name,h))
                else:
                    if end > due:
                        late_all.append((name,h))
                    if paced and end-ready > 6*10**9:
                        late_six.append((name,h))
        self.assertEqual(missing, [("turn-0",177)])
        self.assertEqual(selected_tail, [("s1",202),("s2",139),("s9",139),("s10",202),("turn-0",205)])
        self.assertEqual(gap_due, [("turn-0",h) for h in (145,161,177,193)])
        self.assertEqual(late_all, [("s6",h) for h in range(203,209)])
        self.assertEqual(late_six, [("s5",205),("s6",196)])
        self.assertEqual(min(retained)[:4], (596722,"turn-0",158,6))

    def test_fixed_vs_reassigned(self):
        a = self.result["overall"]
        self.assertEqual(a["slot_presence"], dict(present=17,owner_gap=1,after_window=5))
        self.assertEqual(a["all_presence"], dict(present=341,owner_gap=4,after_window=87))
        self.assertEqual(a["coverage"], [[15,16,23,252],[17,18,23,335]])
        self.assertEqual(self.rows["turn-0"]["anchor"]["coverage"], [[7,8,9,69]]*2)
        self.assertEqual(self.rows["s6"]["anchor"]["coverage"], [[1,1,2,38],[2,2,2,74]])

    def test_original_cohorts_and_capacity(self):
        a = self.result["overall"]
        self.assertEqual(a["claims"], 215040)
        self.assertEqual(a["achieved"], [524,547,553,668,33792,57088,41728,71168])
        self.assertEqual(a["count_only"], [299,391,345,457,21504,32512,25856,34304])
        self.assertEqual([a["totals"][k] for k in ("immediate","timer","count_only")],
                         [1344,272,104])
        for name,x,_ in self.items:
            seen = []
            for generation,first,last,t in self.rows[name]["plan"]:
                self.assertLessEqual(last-first+1,16)
                for h in range(first,last+1):
                    z = x["tail"]["trace"][h-129]
                    seen.append(z[0])
                    self.assertLessEqual(z[14],t)
                    for origin in [h]+[ans[0] for ans in z[16] if ans[3]]:
                        rel = origin-129
                        for start in (10*10**9+rel*x["cadence"], x["tail"]["trace"][rel][8]):
                            for delta in (6,8):
                                self.assertEqual(z[14]-start <= delta*10**9, t-start <= delta*10**9)
            self.assertEqual(seen, [z[0] for z in x["tail"]["trace"]])

    def test_lag(self):
        s = self.extra
        self.assertEqual(s["immediate"], self.result["overall"]["achieved"])
        self.assertEqual(s["tight"]["lag_ns"], 252649)
        self.assertEqual(s["tight"]["name"], "turn-7")
        self.assertEqual(s["tight_retrospective"]["lost"], [0]*8)
        self.assertEqual(s["unprotected_ns"]["lost"], [77,16,6,26,8960,12544,5376,7168])
        for variant,n in (("reserve",272),("reserve_age",741),("pointwise_age",741)):
            v = s[variant]
            self.assertEqual(v["lost"], [0]*6+[512,0])
            self.assertEqual(v["count"], n)
            self.assertEqual([item["name"] for item in v["rows"]
                if item["achieved"] != self.rows[item["name"]]["achieved"]], ["turn-0","turn-7"])
        self.assertEqual(s["pointwise_age"]["latest_ns"], 10**9)
        self.assertEqual(s["pointwise_age"]["after_window"], 34)


if __name__ == "__main__":
    if len(sys.argv)>1 and sys.argv[1] == "--source":
        source = Path(sys.argv[2]).resolve()
        del sys.argv[1:3]
    unittest.main()
