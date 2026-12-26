from copy import deepcopy
from fractions import Fraction as Q
import json
import os
from pathlib import Path
import unittest

from relay_game import DIRECT,CORNERS,SQUARE,audit,certify
from relay_menu import PIN,alternatives,area,clip,evaluate,menu,read,splits

REPORT = json.loads(Path(__file__).with_name("relay_game.json").read_bytes())
PANEL = os.environ.get("TALK_WIRE")


class Charges(unittest.TestCase):
    def test_structure(self):
        self.assertFalse(REPORT["activation"] or REPORT["settlement"])
        self.assertEqual(PIN,REPORT["input"])
        self.assertEqual([len(list(splits(0,n))) for n in (1,2,4,8,16)],[1,2,5,26,677])
        cut = clip(SQUARE,lambda p:p[0]-p[1])
        self.assertEqual(area(cut),Q(1,2))
        for which in ("uniform","worst"):
            a,b = [REPORT[which][k] for k in ("fixed","flexible")]
            self.assertEqual(a["weights"],b["weights"])
            self.assertEqual(set(a["weights"]),{"16",DIRECT})
            self.assertLess(Q(b["deterministic"][0]),Q(a["deterministic"][0]))
            self.assertLess(Q(b["randomized"]),Q(b["deterministic"][0]))

    @unittest.skipUnless(PANEL,"set TALK_WIRE")
    def test_bounds(self):
        data = read(PANEL)
        for case in ("uniform","worst"):
            options = alternatives(data,case)
            report = REPORT[case]["flexible"]
            q = {k:Q(v) for k,v in report["weights"].items()}
            d = list(map(Q,report["adversary"]))
            self.assertEqual(sum(d),1)
            self.assertEqual(sum(q.values()),1)
            self.assertGreaterEqual(min(d+list(q.values())),0)
            witness = Q(report["randomized"])
            # Independent check using both extrema plus their two endpoints of equality.
            a,b,c = options["16"]
            fixed = options[DIRECT][0]
            cuts = [((fixed-a-c*y)/b,y) for y in (0,1)]
            vertices = list(SQUARE)+cuts
            def gap(k,x,y):
                u,v,w = options[k]
                return u+x*v+y*w-min(fixed,a+b*x+c*y)
            lower = min(sum(p*gap(k,*t) for p,t in zip(d,CORNERS)) for k in options)
            upper = max(sum(p*gap(k,*t) for k,p in q.items()) for t in vertices)
            self.assertEqual(lower,witness)
            self.assertEqual(upper,witness)
            self.assertEqual(min(max(gap(k,*p) for p in SQUARE) for k in options),
                             Q(report["deterministic"][0]))
            self.assertEqual(min(gap(k,*p) for p in vertices for k in options if k not in q),
                             Q(report["separation"][0]))

    @unittest.skipUnless(PANEL,"set TALK_WIRE")
    def test_complete(self):
        data = read(PANEL)
        self.assertEqual(audit(data),REPORT)
        altered = deepcopy(data)
        altered["relay"]["8"]["replace"][0] += 1
        altered["relay"]["8"]["removal_sum"] += 1
        with self.assertRaises(ValueError):
            menu(altered)
