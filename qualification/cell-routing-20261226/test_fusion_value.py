from copy import deepcopy
from fractions import Fraction as F
from itertools import permutations
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fusion_value import (ALL, N, certify, least_core, load,
                          process, shares, validate)


class Coalitions(unittest.TestCase):
    def test_explicit_orders(self):
        # Independent enumeration including two registrations mapped to the same member role.
        for v in ([((k*43)%17)-3*k.bit_count() for k in range(ALL+1)],
                  [int(k>0) for k in range(ALL+1)],list(range(ALL+1))):
            for i in range(N):
                for dup,q in enumerate(shares(v,i)):
                    samples = []
                    for perm in permutations(range(N+dup)):
                        s = 0
                        for a in perm:
                            if a in (i,N):
                                samples.append(v[s|1<<i]-v[s])
                                break
                            s |= 1<<a
                    self.assertEqual(q,F(sum(samples),len(samples)))

    def test_exact_certificate(self):
        v = [int(k>0) for k in range(ALL+1)]
        q = least_core(v)
        self.assertEqual(F(q["epsilon"]),F(4,5))
        self.assertEqual(least_core(list(range(ALL+1)))["epsilon"],"0")
        self.assertEqual(least_core([0]*(1<<N))["epsilon"],"0")
        with self.assertRaises(ValueError):
            certify(v,[F(1,N)]*N,F(4,5),{1:F(1)})
        with self.assertRaises(ValueError):
            certify(v,[F(1,N)]*N,F(3,5),{1<<i:F(1,N) for i in range(N)})

    @unittest.skipUnless(os.environ.get("PUBLIC_FUSION"),"set PUBLIC_FUSION for upstream evidence")
    def test_frozen_games(self):
        data = process(load(Path(os.environ["PUBLIC_FUSION"])))
        self.assertEqual(data,json.loads(Path(__file__).with_name("fusion_value.json").read_text()))
        for g in data["games"].values():
            v = g["forced"]["values"]
            opt = g["optional"]["values"]
            self.assertEqual(opt,[max(v[s] for s in range(ALL+1) if k|s==k) for k in range(ALL+1)])
            for kind in ("forced","optional"):
                t = g[kind]
                x = t["optimum"]
                eps = F(x["epsilon"])
                self.assertGreater(eps,0)
                certify(t["values"],list(map(F,x["allocation"])),eps,
                        {int(k):F(w) for k,w in x["dual"].items()})
        sample = data["games"]["limited/perfect"]
        self.assertEqual(sample["optional"]["optimum"]["epsilon"],"217/5")
        self.assertEqual(sample["forced"]["optimum"]["epsilon"],"57")

    @unittest.skipUnless(os.environ.get("PUBLIC_FUSION"),"set PUBLIC_FUSION for upstream evidence")
    def test_reject_changes(self):
        sample = load(Path(os.environ["PUBLIC_FUSION"]))
        for path in (("rows","32","vote",1),("summary","closed","opposite"),("wire","base","second")):
            t = deepcopy(sample)
            part = t
            for k in path[:-1]:
                part = part[k]
            part[path[-1]] += 1
            with self.assertRaises(ValueError):
                validate(t)
        with TemporaryDirectory() as temp:
            (Path(temp)/"fusion_results.json").write_text(json.dumps(sample,default=str))
            with self.assertRaises(ValueError):
                load(Path(temp))


if __name__=="__main__":
    unittest.main()
