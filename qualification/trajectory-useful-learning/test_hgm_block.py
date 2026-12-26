import json
from statistics import median
from unittest import TestCase
from hgm import ROOT,panel,digest
from hgm_block import generate
from hgm_bench import WIDTHS,max_new


class Blocked(TestCase):
    def test_lock(self):
        results=json.loads((ROOT/"hgm_block.json").read_bytes())
        for k in WIDTHS[1:]:
            module=results["modules"][str(k)]
            self.assertEqual(module["source"],digest(generate(k)))
            self.assertFalse(module["build"]["fallback_used"])
        self.assertEqual(len(results["outputs"]),26)
        for key,x,n,status,body in panel()+[max_new()]:
            self.assertEqual(results["outputs"][key],[status,digest(body+b"\xa5"*(n-len(body)))])
        for k in (0,1,3,9):
            with self.assertRaises(ValueError):
                generate(k)

    def test_coverage(self):
        for k in WIDTHS[1:]:
            seen=[]
            for i in range(49):
                j=i
                while j+k<=49:
                    seen.extend((i,l) for l in range(j,j+k))
                    j+=k
                seen.extend((i,l) for l in range(j,49))
                seen.extend((i,l) for l in range(49,59))
            self.assertEqual(seen,[(i,j) for i in range(49) for j in range(i,59)])

    def test_select(self):
        r=json.loads((ROOT/"hgm_block_cost.json").read_bytes())
        for i,trial in enumerate(r["trials"]):
            self.assertEqual(tuple(trial["order"]),WIDTHS[i:]+WIDTHS[:i])
            for x in trial["times"].values():
                self.assertEqual(x["native"],sum(x["calls"].values()))
                self.assertEqual(set(x["calls"]),{"maximum","cancellation","mixed"})
        m={str(k):median(t["times"][str(k)]["native"] for t in r["trials"]) for k in WIDTHS}
        self.assertEqual(m,r["median"])
        self.assertEqual(min(WIDTHS,key=lambda k:(m[str(k)],k)),r["winner"])
