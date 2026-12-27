"""Cross-check archived counters, dispositions, IDs and common-deadline schedules."""
import json
from fractions import Fraction
import unittest
from reconcile import HERE,sha
from slots import summarize,compare,limit,OFFSETS,D,S


class Campaign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        blob=(HERE/"record.json").read_bytes()
        cls.rows=json.loads(blob)
        cls.all_rows=[p for r in cls.rows for t in r["attempts"]for p in t["phases"]]
        cls.actual=summarize(cls.rows)

    def test_both_passes(self):
        blob=(HERE/"record.json").read_bytes()
        self.assertEqual(sha(blob),"2d7f8ae24c7599fbd593a1a322f8d134584c13e523da76d1f27643f7af0b0c52")
        raw=json.dumps(self.actual,sort_keys=True,separators=(",",":"))+"\n"
        self.assertEqual(raw.encode(),(HERE/"results.json").read_bytes())
        self.assertEqual([r["counts"]["selected"]for r in self.rows],[51,52,52,52])
        self.assertTrue(all(r["counts"]["total"]==1765 for r in self.rows))
        self.assertEqual(len({t["reader"]for r in self.rows for t in r["attempts"]}),12)
        self.assertEqual(len({r["reader"]for r in self.rows}),4)
        self.assertIsNone(self.actual["network_capacity"])
        self.assertFalse(self.actual["production"])

    def test_disposition(self):
        q=self.actual["all"]
        self.assertEqual([q[k]for k in ["planned","observed","confirmed","unknown","absent"]],
                         [108,45,9,36,63])
        self.assertEqual(self.actual["distinct_validated_ids"],1)
        self.assertEqual(q["submit"],[314,311])
        self.assertEqual(q["history"],[221,221])
        self.assertEqual(q["imports"],221)
        self.assertEqual(q["checkpoint_calls"],2079804)
        self.assertEqual(q["receiver"],59319)
        self.assertEqual(q["count_above_nominal"],24)
        self.assertEqual(q["elapsed"],[22587234241,27279850663])

    def test_baseline(self):
        for r in self.rows:
            for t in r["attempts"]:
                for i,p in enumerate(t["phases"]):
                    ok=i==0 and r!=self.rows[0]
                    self.assertEqual(len(p["times"]),2 if ok else 1)
                    self.assertEqual(p["times"][0][2], "validated" if ok else "unknown")
                    self.assertEqual(p["times"][-1][2],"unknown")
                    self.assertEqual(p["cpu"]-p["setup"]>15*S//2,i>0)

    def test_capacity(self):
        self.assertEqual(compare(),1353)
        self.assertEqual([limit(OFFSETS,D,m)for m in [1,2,3]],
                         [Fraction(29*S,3),Fraction(29*S,2),21*S])
        self.assertEqual(self.actual["within_equal_service"],[0,0,0])


if __name__=="__main__":
    unittest.main()
