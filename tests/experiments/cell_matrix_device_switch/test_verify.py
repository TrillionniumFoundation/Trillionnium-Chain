import unittest

import verify as v


class Measurements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=v.report()
        cls.rows=cls.raw["results"]

    def test_summary(self):
        self.assertEqual(self.raw,v.json.loads((v.HERE/"summary.json").read_bytes()))
        self.assertEqual(self.raw["timed_calls"],1836)

    def test_bytes(self):
        for r in self.rows:
            n=4 if r["kind"]=="normal32"else 2
            full,large,small=r["inputs_bytes"]
            self.assertEqual(full,n*393216)
            self.assertEqual(small,(32*n+8)*r["groups_32"])
            self.assertTrue(max(large,small)<full)
        self.assertEqual(len(set(x["probe"]for x in self.rows)),9)
        self.assertEqual(self.rows[6]["probe"],self.rows[8]["probe"])

    def test_times(self):
        for stage,slot in [("ready",1),("staged",0)]:
            self.assertEqual([r["versions"]for r in self.rows if r[stage]["saved_ns"][slot]<0],[[2,3],[5,6]])
        self.assertEqual(sum(r["staged"]["faster"][1]for r in self.rows),0)
        self.assertEqual(sum(r["staged"]["faster"][2]for r in self.rows),252)

    def test_crossover(self):
        self.assertEqual([x["conditional_identical_reuses_including_first"]for x in self.rows],
                         [28,13,12,28,12,13,None,123,73,None,100,130])


if __name__=="__main__":
    unittest.main()
