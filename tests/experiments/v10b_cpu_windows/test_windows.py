"""Exhaustive small integer clocks and independent counters from the stored observations."""
from hashlib import sha256
from itertools import combinations_with_replacement, product
import json
from pathlib import Path
import unittest

from window_math import bounds, idle_threshold
import reporting


def objectives(x):
    """Brute-force each interval and simulate a single serial queue with periodic requests."""
    widths = [max(x[i+w]-x[i] for i in range(len(x)-w)) for w in range(1,len(x))]
    delays = []
    for p in range(4):
        finish = high = 0
        for i in range(len(x)-1):
            finish = max(i*p, finish)+x[i+1]-x[i]
            high = max(high, finish-i*p)
        delays.append(high)
    return widths+delays


def mask_indices(n):
    for bits in product((0,1),repeat=n-1):
        yield [0]+[i for i,v in enumerate(bits,1) if v]+[n]


def argument(n,j):
    return {"width":j+1} if j<n else {"period":j-n}


class Enumeration(unittest.TestCase):
    def test_extrema(self):
        for n in range(1,7):
            choices = [(0,)+v for v in combinations_with_replacement(range(6),n)]
            points = [(x,objectives(x)) for x in choices]
            for selected in mask_indices(n):
                table = {}
                for x,val in points:
                    subset = tuple(x[i] for i in selected)
                    table.setdefault(subset,[]).append(val)
                for subset,group in table.items():
                    anchors = dict(zip(selected,subset))
                    for j,items in enumerate(zip(*group)):
                        self.assertEqual(bounds(anchors,**argument(n,j))["peak"],[min(items),max(items)])

    def test_reporting_lag(self):
        for n in range(1,5):
            choices = [(0,)+v for v in combinations_with_replacement(range(4),n)]
            points = [(x,objectives(x)) for x in choices]
            for selected in mask_indices(n):
                for visible in set(tuple(x[i] for i in selected) for x in choices):
                    marks = dict(zip(selected,visible))
                    feasible = [(max(marks[i]-h[i] for i in marks),stats) for h,stats in points
                                if all(h[i]<=marks[i] for i in marks)]
                    for j in range(n+4):
                        for m in range(4):
                            oracle = min(lag for lag,v in feasible if v[j]<=m)
                            got = reporting.least_delay(marks,m,**argument(n,j))
                            self.assertEqual(got["least_ns"],oracle)

    def test_refill_bound(self):
        for updates in range(1,5):
            for deficit in range(1,5):
                t = idle_threshold(deficit,updates)
                for end in (t-1,t,t+1):
                    worst = deficit
                    for samples in combinations_with_replacement(range(end+1),updates-1):
                        credit = last = 0
                        for now in (*samples,end):
                            credit = min(deficit,credit+(now-last)//4)
                            last = now
                        worst = min(worst,credit)
                    self.assertEqual(worst==deficit,end>=t)

    def test_partial_history(self):
        self.assertRaises(ValueError,bounds,{0:0,5:9,7:8},width=1)
        self.assertRaises(ValueError,bounds,{2:1,5:9},width=1)
        self.assertRaises(ValueError,bounds,{0:0,2:10},width=3)


class Records(unittest.TestCase):
    folder = Path(__file__).resolve().parent/"records"

    def read(self,name):
        return json.loads((self.folder/name).read_bytes())

    def test_identity(self):
        for name,stamp in {
            "matrix.json":"f039baf47f6921b2c3424806b2b212986f0dc5ccbf6133b769deb2474513f50c",
            "receipts.json":"f60e8263b609c4b10969ca1b0c4a15d281ac67a027edf919769998598597c82c",
            "windows.json":"f59f8e561e530520ecea8e69a7488401d67663e9a28715614be8f19be0c31ef9",
            "reporting.json":"a41ca9cc792c78d684bdca484dbd73a22b307b19b4d4f7a0c91791de6f309664"}.items():
            self.assertEqual(sha256((self.folder/name).read_bytes()).hexdigest(),stamp)
        matrix = self.read("matrix.json")
        self.assertEqual(sorted((len(x["cells"]),x["minutes"]) for x in matrix["matrices"].values()),
                         [(4,180),(8,60)])
        self.assertEqual(self.read("reporting.json"),reporting.collect())

    def test_accounting(self):
        data = self.read("receipts.json")
        rows = data["owner_rows"]
        self.assertEqual((len(rows),len(data["service_rows"])),(48,52))
        for row in rows:
            _,_,_,_,auth,paid,earned,lost,left,duration,beyond,recover,both = row
            self.assertEqual(2_000_000_000+earned, left+paid)
            self.assertEqual((beyond+duration)//4,earned+lost)
            self.assertGreater(beyond,0)
            self.assertEqual(left+recover//4,2_000_000_000)
            self.assertEqual(both,duration+recover)
            self.assertLess(both,10**10)
        for item in data["service_rows"]:
            receipts = [r[5] for r in rows if r[:4]==item[:4]]
            self.assertEqual([len(receipts),sum(receipts)], item[6:])
            self.assertLessEqual(sum(receipts),1000*item[4])

    def test_tails(self):
        data = self.read("windows.json")
        for name,units,exit_codes in [("growth",256,[0,0]),("interrupted",192,[101,1])]:
            case = data[name]
            self.assertEqual(case["status"], exit_codes)
            self.assertEqual(case["samples"][-1][0],units)
            for j,key in enumerate(["wall_ns","cpu_us"],1):
                self.assertEqual(case["samples"][-1][j]+case["after_last_marker"][key],
                                 case["enclosing_service"][key])
        cap = data["capacity"]
        self.assertEqual(len(cap["after_genesis_ns"]),21)
        for k,v in cap["exact"].items():
            self.assertEqual(v["peak"][0],v["peak"][1])
            a,b = cap["hypothetical_coarsening_0_16_20"][k]["peak"]
            self.assertTrue(a<=v["peak"][0]<=b)


if __name__=="__main__":
    unittest.main(verbosity=2)
