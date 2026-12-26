import json
from pathlib import Path
import unittest
from public_fit_dispatch import ASK,COUNT,MISS,MODES,ORDER,QUERY,break_even

HERE = Path(__file__).parent


class LiveLedger(unittest.TestCase):
    def test_wires(self):
        r = json.loads((HERE/"public_fit_dispatch_results.json").read_bytes())
        self.assertEqual(r["stale_rejections"],13)
        self.assertEqual((r["independent_files"],r["external_consumers"]),(0,0))
        self.assertFalse(r["payment"] or r["production"] or r["all_pass"] or any(r["comparison"].values()))
        self.assertEqual(sum(x["tx"]+x["rx"]+x["close"] for x in r["workers"]),r["total_with_close"])
        total = r["archive"]+r["retirement_and_tests"]+sum(x["close"] for x in r["workers"])
        self.assertEqual(len(r["workers"]),4)
        lookups = 0
        fees = {}
        for group in r["panels"].values():
            self.assertEqual(set(group),set(MODES))
            self.assertEqual(len({x["receipt"] for x in group.values()}),1)
            size = group["full_index"]["requests"]
            self.assertEqual(group["full_index"]["first"],size)
            for key,q in group.items():
                n = q["lookups"]
                self.assertEqual(n,q["first"]+2*q["second"]+3*q["third"])
                self.assertEqual(size,q["first"]+q["second"]+q["third"])
                self.assertEqual(size*(1+ORDER.size+QUERY.size),q["router_bytes"])
                self.assertEqual(q["lookup_bytes"]-group["full_index"]["lookup_bytes"],
                                 (n-size)*(ASK.size+MISS.size))
                self.assertEqual(q["cold"],q["period"]+fees.setdefault(key,q["install"]))
                self.assertEqual(q["period"],sum(q["bytes"]))
                self.assertEqual(q["period"],q["router_bytes"]+q["lookup_bytes"])
                self.assertEqual(n,sum(q["calls"][1:]))
                for other,cycle in q["break_even"].items():
                    p = group[other]
                    self.assertEqual(cycle,break_even(q["install"],q["period"],p["install"],p["period"]))
                lookups += n
                total += q["period"]
        self.assertEqual(total+sum(fees.values()),r["total_with_close"])
        self.assertEqual(lookups,r["probes"])
        self.assertEqual([w["close"] for w in r["workers"]],[1+COUNT.size]*4)

    def test_repeat(self):
        for file,rev in [("times",False),("repeat",True)]:
            z = json.loads((HERE/("public_fit_dispatch_"+file+".json")).read_bytes())
            self.assertIs(z["reverse"],rev)
            for m in MODES:
                for part in ("consumer","evaluation_a","evaluation_b"):
                    for key in ("reference","encode","service","verify"):
                        self.assertGreater(z["runs"][m][part][key]["wall_ns"],0)
