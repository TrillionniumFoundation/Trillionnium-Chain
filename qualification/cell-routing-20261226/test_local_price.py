from fractions import Fraction as F
import os
from pathlib import Path
import unittest

from local_market import B,auction,certificate,clearing,graphs,market,offers,total
from local_price import body,build


class TestPrice(unittest.TestCase):
    def test_quota(self):
        self.assertEqual(len(graphs()),240)
        for g in graphs():
            external = [m^b for m,b in zip(g,B,strict=True)]
            self.assertEqual(offers(g),sum(external))
            self.assertTrue(all(m.bit_count()<=2 for m in external))
            self.assertEqual(sum(m.bit_count() for m in external),offers(g).bit_count())

    def test_uncleared(self):
        # Three buyers require overlapping pairs of offers.
        # Under these valuations it can be impossible to clear at linear prices.
        v = [{m:0 for m in range(1,16) if m&b and m.bit_count()<=3} for b in B]
        v[0][7] = 1
        v[1][7] = 1
        v[2][7] = 1
        self.assertEqual(market(v)[0],1)
        self.assertEqual(clearing(v,[0]*4)[2],[])
        self.assertFalse(auction(v)["clears"])

    def test_dual(self):
        # Three pairs want a unit each. Their averaged demand is 3/2.
        w = [int((m&7).bit_count()>=2) for m in range(16)]
        c = certificate(w)
        self.assertEqual(F(c["amount"]),F(3,2))
        x = list(map(F,c["payout"]))
        self.assertTrue(all(total(x,m)>=w[m] for m in range(16)))
        self.assertEqual(F(certificate([0]*16)["amount"]),0)

    def test_complete(self):
        data = build(Path(os.environ["MASSIVE_DATA"]))
        self.assertEqual(body(data)+b"\n",Path("local_price.json").read_bytes())
        dev = data["prices"]["development"]
        self.assertEqual(dev["optimum"],16)
        self.assertEqual([r["graph"] for r in dev["best"]],dev["auction"]["clears"])
        self.assertTrue(all(r["passed"] for r in dev["best"]))
        self.assertEqual(len(dev["auction"]["rounds"]),5)
        for key in ("v","t"):
            for group in ("seen","new"):
                a = data["prices"]["tests"][key][group]
                self.assertFalse(a["cases"][0]["passed"])
                self.assertGreater(F(a["gap"]),0)
