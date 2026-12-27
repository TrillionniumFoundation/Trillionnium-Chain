import json
from pathlib import Path
from dataclasses import replace
from itertools import product
from random import Random
import os
import unittest
import admission_exit as a
from test_admission import event

R = json.loads(Path(__file__).with_name("admission_exit.json").read_bytes())
SOURCE = os.getenv("ADMISSION_EVENTS")


class Exit(unittest.TestCase):
    def test_brute(self):
        rng = Random(390)
        for _ in range(100):
            blocks = [{0:a.ZERO,**{k:tuple(rng.randrange(-3,4) for _ in range(5))
                                   for k in (1,2)}} for _ in range(rng.randrange(1,6))]
            values = {}
            for seq in product(range(3),repeat=len(blocks)):
                v = tuple(map(sum,zip(*(r[k] for r,k in zip(blocks,seq,strict=True)),strict=True)))
                values.setdefault(v,list(seq))
            best = max(values,key=lambda v:(min(v),v))
            actual = a.best(blocks)
            self.assertEqual(actual["ids"],values[best])
            self.assertEqual(actual["vector"],list(best))
            self.assertEqual(actual["separate"],list(map(max,zip(*values,strict=True))))

    def test_compensation(self):
        x = [{0:a.ZERO,1:(2,0,2,2,2)},{0:a.ZERO,1:(2,2,0,2,2)}]
        self.assertEqual(a.best(x)["limits"],[0,2,2,4])
        y = [{0:a.ZERO,1:(2,0,2,2,2),2:(2,2,0,2,2)}]
        self.assertEqual(a.best(y)["limits"],[0,0,2,2])

    def test_causal(self):
        data = [event(0,2),event(0,2),event(1,1),event(2,2)]
        rule = lambda z:a.forward(z,"domain","five")
        self.assertEqual(rule(data),[0,0,1,0])
        self.assertEqual(rule(data[::-1])[::-1],rule(data))
        change = [replace(e,hits=(2,)*5) if e.tick else e for e in data]
        self.assertEqual(rule(change),[0,0,1,1])

    def test_frozen(self):
        key = R["rows"]["domain/five"]
        self.assertEqual(key["fixed"]["limits"],[5,7,7,13])
        self.assertEqual(key["protect"]["limits"],[5,6,6,13])
        self.assertEqual(key["forward"][2],[-6,-5,-4,-6,-7])
        self.assertEqual([k for k,r in R["rows"].items() if r["passed"]],["local/full"])
        self.assertFalse(R["primary"] or R["settlement"])

    @unittest.skipUnless(SOURCE,"original score bits")
    def test_input(self):
        self.assertEqual(a.report(SOURCE),R)
        events = a.a.parse(json.loads(Path(SOURCE).read_bytes()))
        ids = a.forward(events,"local","full")
        winners = [(r.domain,r.kind,[a.a.gain(r,i,j) for j in a.ROSTERS])
                   for r,i in zip(events,ids,strict=True) if any(a.a.gain(r,i,j) for j in a.ROSTERS)]
        self.assertEqual(winners,[("retail",1,[1]*5)])
        self.assertEqual(a.a.evaluate(events,ids),[756,123,124,1,0,1,4,4])
        self.assertEqual(a.a.evaluate(events,a.forward(events,"domain","five")),[756,123,122,4,5,-6,38,37])


if __name__=="__main__":
    unittest.main()
