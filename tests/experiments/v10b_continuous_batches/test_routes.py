import unittest

import routes as x


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=x.report(x.HERE/"observations")
        cls.rows=cls.raw["trials"]

    def test_complete_replay(self):
        self.assertEqual(self.raw,x.json.loads((x.HERE/"summary.json").read_bytes()))
        self.assertEqual([r["counts"]["fresh"]for r in self.rows],[294,531,531,531])
        self.assertEqual(sum(r["counts"]["calls_to_admit_or_activate"]for r in self.rows),1088)
        self.assertEqual(sum(r["handoffs"]for r in self.rows),17)

    def test_calendar(self):
        self.assertEqual([r["combined"]for r in self.rows],[False,True,False,True])
        self.assertEqual([r["ideal_misses"]for r in self.rows],[17,0,65,0])
        for r in self.rows:
            self.assertEqual(r["ideal_misses"],r["phases"]["planned"]["misses"])
            self.assertEqual(r["unique_transfers"],256*(r["blocks"]-6))

    def test_brackets(self):
        for r in self.rows:
            self.assertEqual(r["counts"]["over_6s_from_creation"],r["batches"])
            if r["period_ms"]==10000:
                self.assertEqual(r["counts"]["over_60s_from_creation"],74)
                self.assertLess(r["clocks_ns"]["max_from_creation"]["maximum"],62*x.S)
                self.assertLess(r["phases"]["planned"]["peak"],4*x.S)
                self.assertLess(r["phases"]["binding"]["peak"],x.S)
            self.assertGreater(r["tx_per_second"]["live"],r["tx_per_second"]["with_reopens"])
            self.assertGreater(r["tx_per_second"]["with_reopens"],r["tx_per_second"]["whole_run"])

    def test_horizon_bound(self):
        for h in range(7,81):
            self.assertEqual(sum(j+6<=h for j in range(1,h+1)),h-6)
        for r in self.raw["comparisons"]:
            self.assertEqual(r["extra"],6144)
            self.assertEqual(r["relative"]["planned"],1.48)
            self.assertEqual(r["change_in_fresh_response_bytes"],24797664)


if __name__=="__main__":
    unittest.main()
