import unittest

import compare as c


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=c.compare()

    def test_records(self):
        self.assertEqual(self.raw,c.read(c.HERE/"summary.json"))
        self.assertTrue(self.raw["same_database_bytes"])
        self.assertTrue(self.raw["same_manifest"])

    def test_generation(self):
        heights=list(range(258))
        counts=list(map(c.m.accounts,heights))
        self.assertEqual([counts[i]for i in [0,255,256,257]],[4,65284,65536,65537])
        self.assertEqual(sum(counts[1:]),8487933)
        self.assertEqual(sum(r["state_sum"]for r in c.m.plan())+counts[-1],sum(counts[1:]))
        self.assertEqual(self.raw["terminal_balance"]+self.raw["terminal_reward"],40257000)

    def test_limits(self):
        for k in ("disk","tmpfs"):
            u=self.raw[k]
            self.assertLessEqual(abs(u["cpu_fraction"]-.25),.001)
            self.assertLess(u["peak_bytes"],2**31)
            self.assertGreater(u["excess_vs_180min_ns"],0)
            self.assertLess(u["elapsed_ns"],17200*10**9)
        self.assertEqual(self.raw["disk"]["elapsed_ns"]-self.raw["tmpfs"]["elapsed_ns"],47312122574)

    def test_accounting(self):
        self.assertEqual([row["height"]for row in self.raw["change_by_16_heights"]],list(range(16,257,16)))
        for medium in ("tmpfs","disk"):
            a=c.read(c.HERE/f"result_{medium}.json")
            for key,tail,all_ in (("cpu_us","after_256_cpu_us","cpu_us"),("wall_ns","after_256_wall_ns","elapsed_ns")):
                self.assertEqual(sum(r[key]for r in a["segments"])+a[tail],self.raw[medium][all_])


if __name__=="__main__":
    unittest.main()
