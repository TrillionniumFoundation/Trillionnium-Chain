import itertools
from hashlib import sha256
from pathlib import Path
from random import Random
import unittest

import numpy as np

from build import standalone
from cpu import READERS, STEPS, epoch, simulate
from episodes import PANELS, TRIALS, generate, stamp
from online import EXPERTS, INDEX, SPANS, bounds, fee, layout, selection, shortest, table, trial


class Online(unittest.TestCase):
    def test_frozen(self):
        self.assertEqual(sha256(standalone()).hexdigest(),
                         "4b6a7f98b4b2667825af678f2a41c43c1103f0cc5b767a16ea4bec13ff643b4e")
        self.assertEqual(sha256(Path(__file__).with_name("design.md").read_bytes()).hexdigest(),
                         "ac8288e9978277b50fd87e25617648e192a3a0aeb4655bd97af8e5f82ab70c97")
        self.assertEqual(len(SPANS), 258)
        self.assertNotIn((23,25), INDEX)
        self.assertNotIn((0,7), INDEX)

    def test_scalar_hits(self):
        for panel in PANELS:
            data = list(itertools.islice(generate(TRIALS[-1], panel, epoch), 2))
            spans = [(0,1), (2,5), (21,24), (24,30), (45,48)]
            actual = simulate(data, spans)
            for i, record in enumerate(data):
                for j, (a,b) in enumerate(spans):
                    mask = sum(1 << v for v in range(a,b))
                    r = m = 0
                    p = sum(bool(mask & w) for w in record[0])
                    for n, stream in enumerate(record[1:], 1):
                        last = None
                        version = 0
                        for w, ask in zip(record[0], stream, strict=True):
                            version += bool(w & mask)
                            if ask & mask:
                                r += 1
                                m += last != version
                                last = version
                        if n in READERS:
                            self.assertEqual(actual[i,READERS.index(n),j].tolist(), [r,p,m])
            one, two = sha256(), sha256()
            stamp(one, actual.tolist())
            for row in actual.tolist():
                stamp(two, [row])
            self.assertEqual(one.digest(), two.digest())

    def test_path_against_enumeration(self):
        # All 256 boundary sets in the first nine components. Force
        # singleton groups in the remaining suffix via a dominant cost.
        rng = Random(1845)
        for __ in range(12):
            cost = [rng.randrange(-30,31) if b <= 9 else (0 if b-a == 1 else 10000) for a,b in SPANS]
            values = []
            for mask in range(256):
                cuts = [0] + [i for i in range(1,9) if mask & (1 << (i-1))] + [9]
                parts = list(zip(cuts, cuts[1:]))
                if all(z in INDEX for z in parts):
                    values.append(sum(cost[INDEX[z]] for z in parts))
            price, path = shortest(cost)
            self.assertEqual(price, min(values))
            self.assertEqual(price, fee(cost, path))
            self.assertEqual(bounds([0]*len(cost)), 0)
        # For all ties the last edge uses the smallest allowed predecessor.
        self.assertEqual(shortest([0]*len(cost))[1], layout("fixed6"))

    def test_uses_completed_history(self):
        first = [3]*len(SPANS)
        second = [1 if b-a == 1 else 100 for a,b in SPANS]
        saved = [shortest(x)[1] for x in [first, second]]
        paid = dict.fromkeys(EXPERTS, 0)
        init, leader = selection(0, [], [], [0]*len(first), 1, paid)
        self.assertEqual(leader, "fit")
        self.assertEqual(init["leader"], init["lag1"])
        paths, _ = selection(2, [first,second], saved, [x+3 for x in second], 1, paid)
        self.assertEqual(paths["lag1"], saved[1])
        self.assertEqual(paths["lag2"], saved[0])
        self.assertNotEqual(*saved)
        for length in range(1,9):
            result = trial(([first,second]*4)[:length], 1)
            self.assertEqual(sum(result["leaders"].values()), length)
            self.assertLessEqual(result["paid"]["leader"] - min(result["paid"][k] for k in EXPERTS),
                                 result["stability"])
            self.assertLessEqual(result["paid"]["lag1"] - result["dynamic"], result["lag_bound"])

    def test_bad_counts(self):
        for triple in [(0,0,0),(1,2,2),(STEPS+1,2,1),(3,1,3),(0.,1,0)]:
            with self.assertRaises(ValueError):
                table([triple]*len(SPANS), 1, 1)
        with self.assertRaises(ValueError):
            table([(3,2,1)]*257, 1, 1)
        broken = [epoch(TRIALS[0], 0, 0)]
        broken[0][0][0] = 1
        with self.assertRaises(ValueError):
            simulate(broken, SPANS)


if __name__ == "__main__":
    unittest.main()
