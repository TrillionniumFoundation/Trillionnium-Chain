from fractions import Fraction as F
import json
from unittest import TestCase
from public_fit_order_run import HERE,ORDERS,METHODS,prior


def get(name):
    return json.loads((HERE/("public_fit_"+name+".json")).read_bytes())


class Ledger(TestCase):
    def test_archive(self):
        seen,old = get("order_results"),get("dispatch_results")
        self.assertEqual(seen["training"],old["training"])
        self.assertEqual(seen["seed"],(HERE/"public_fit_order_seed.txt").read_text().strip())
        self.assertEqual(set(seen["partitions"]),set(prior.PARTS))
        probe = bills = installs = 0
        for p,q in seen["partitions"].items():
            previous = old["panels"][p]
            self.assertEqual(set(q["observations"]),set(ORDERS))
            for which,variants in q["observations"].items():
                self.assertEqual(set(variants),set(METHODS))
                n = previous["candidate"]["requests"]
                for k,r in variants.items():
                    self.assertEqual(n,r["first"]+r["second"]+r["third"])
                    self.assertEqual(r["lookups"],sum(r["calls"]))
                    self.assertEqual(r["lookups"],n+r["second"]+2*r["third"])
                    self.assertEqual(r["receipt"],previous["candidate"]["receipt"])
                    self.assertEqual(r["period"],previous["full_index"]["lookup_bytes"]+41*(r["lookups"]-n))
                    self.assertEqual(r["cold"],r["period"]+r["delivery"])
                    probe += r["lookups"]
                    bills += r["cold"]
                    installs += r["delivery"]
            self.assertEqual(q["owner"]["matches"],n-3)
            self.assertFalse(q["candidate_gate"])
            for k,v in q["pairing"].items():
                self.assertEqual(v["observed"],previous["candidate"][k])
                self.assertEqual(v["shift"],previous["shift"][k])
                self.assertEqual(sum(v["cyclic"].values()),n)
                self.assertEqual(sum(int(x)*m for x,m in v["cyclic"].items()),n*F(v["mean"]))
                self.assertLess(F(v["cantelli"]),F(1,20))
            self.assertEqual(q["pairing"]["lookups"]["at_least_as_favorable"],1)
            self.assertLess(q["observations"]["original"]["last"]["lookups"],
                            q["observations"]["original"]["candidate"]["lookups"])
            self.assertGreater(F(q["last"]["lookups"]),q["observations"]["shuffle"]["candidate"]["lookups"])
        self.assertEqual((probe,bills+seen["archive"]+100),(26820,3748545))
        self.assertEqual((probe,installs),(seen["probes"],seen["deliveries"]))
        self.assertEqual(sum(b["tx"]+b["rx"]+b["close"] for b in seen["workers"]),seen["total_with_close"])
        self.assertFalse(seen["payment"] or seen["production"] or seen["candidate_gate"] or seen["external_consumers"])

    def test_both_orders(self):
        for i,key in enumerate(("order_times","order_repeat")):
            log = get(key)
            self.assertEqual(log["reverse"],bool(i))
            self.assertGreater(log["active"]["wall_ns"],0)
            for p in prior.PARTS:
                for kind in ORDERS:
                    for m in METHODS:
                        self.assertGreater(log["service"][p][kind][m]["wall_ns"],0)
