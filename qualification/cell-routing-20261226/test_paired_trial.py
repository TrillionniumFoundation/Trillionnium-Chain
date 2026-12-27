"""Paired audit from immutable decisions, including an independent endpoint calculation."""
import json
from math import factorial
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from paired_public import READOUT,locked,verified
from paired_trial import output
from paired_review import benefit

ROOT = Path(__file__).resolve().parent


def independent(a,b,g,known):
    choices = [i for i in range(1,16) if not known or i.bit_count()==g.bit_count()]
    scores = []
    for item in choices:
        def price(p):
            return (100*int(p==item)-p.bit_count())*24//factorial(item.bit_count())
        scores.append(price(a)-price(b))
    return min(scores),max(scores)


class Tests(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["PAIR_DATA"])

    def test_endpoint_decisions(self):
        y,models,_,flags = verified(self.root)
        self.assertEqual(sum(bool(v) for v in flags[:128]),83)
        fixed = json.loads((ROOT/"paired_decisions.json").read_bytes())
        for case,disclosed in (("visible",True),("hidden",False)):
            unique = [set(),set()]
            for name in READOUT:
                new = models["7"][name]
                self.assertEqual(new,models["6"][name])
                for peer in range(1,7):
                    old = models[str(peer)][name]
                    spans = [independent(a,b,g,disclosed) for a,b,g in zip(new,old,y,strict=True)]
                    values = [benefit(a,b,g) for a,b,g in zip(new,old,y,strict=True)]
                    report = fixed[case]["review"][name][str(peer)]
                    self.assertEqual(report["truth"],sum(values))
                    self.assertEqual(report["start"],[sum(z) for z in zip(*spans)])
                    options = [i for i,(a,b) in enumerate(spans) if a<b]
                    for j,o in enumerate(("row","largest")):
                        order = options if not j else sorted(options,key=lambda i:spans[i][0]-spans[i][1])
                        used = report[o]
                        selected = set(order[:used])
                        unique[j].update(selected)
                        for prev in (False,True) if used else (False,):
                            ix = set(order[:used-int(prev)])
                            possible = [(v,v) if i in ix else s for i,(s,v) in
                                        enumerate(zip(spans,values,strict=True))]
                            low,high = [sum(t) for t in zip(*possible)]
                            self.assertEqual(low<=0<high,prev)
                            if not prev:
                                self.assertEqual(low>0,sum(values)>0)
            self.assertEqual([len(v) for v in unique],[fixed[case]["unique"][o] for o in ("row","largest")])

    def test_mismatch(self):
        with TemporaryDirectory() as tmp:
            manifest = json.loads((ROOT/"paired_sources.json").read_bytes())
            for k in manifest["files"]:
                path = self.root/("three_"+k+".json")
                shutil.copyfile(path,Path(tmp)/path.name)
            locked(tmp)
            f = Path(tmp)/"three_outputs.json"
            f.write_bytes(f.read_bytes()+b"\n")
            with self.assertRaises(ValueError):
                locked(tmp)

    def test_trials(self):
        self.assertEqual(output(self.root),json.loads((ROOT/"paired_decisions.json").read_bytes()))
