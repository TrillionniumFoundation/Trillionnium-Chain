import unittest

import timing as t


class Timings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=t.report()

    def test_summary(self):
        self.assertEqual(t.json.loads(t.json.dumps(self.out)),t.json.loads((t.HERE/"timing.json").read_bytes()))
        self.assertEqual(self.out["timed_calls"],1008)

    def test_transitions(self):
        self.assertEqual(self.out["slower_than_first"],
                         [(k+"-16384-bundle",[5,6])for k in ("normal32","normal16")])
        self.assertEqual(self.out["rotations_faster"],[319,220])
        self.assertEqual(sum(r["device_faster"][1]for r in self.out["groups"].values()),38)

    def test_layout(self):
        for kind,best in (("normal32",1024),("normal16",16384)):
            rows={k:v for k,v in self.out["groups"].items()if k.startswith(kind)}
            self.assertEqual(min(rows,key=lambda k:rows[k]["medians_ns"][2]),f"{kind}-{best}-page")
            self.assertEqual(min(rows,key=lambda k:rows[k]["lane_bytes"][2]),f"{kind}-1024-page")
            for val in rows.values():
                self.assertEqual(val["lane_bytes"][1],val["lane_bytes"][2])
                self.assertLess(val["staged_bytes"][2],val["staged_bytes"][1])


if __name__=="__main__":
    unittest.main()
