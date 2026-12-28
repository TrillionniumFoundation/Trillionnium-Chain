"""Verify the complete design before reading any model scores."""
from collections import Counter
from hashlib import sha256
import unittest

import corpus as c

DATA = "89224bf0650930b02634a4092681b9428046002285cda071b92437668399606e"
SPLIT = "1325d7743679c72785c3266997645b542be7424904d24066d6a4e82c7270b5ce"


def pinned():
    rows, dropped = c.collect()
    folds = list(c.splits(rows))
    c.require(not dropped and c.digest(c.canonical(rows))==DATA, "input rows")
    c.require(c.digest(c.canonical(folds))==SPLIT, "split index")
    return rows, folds


class Design(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.folds = pinned()

    def test_feature_identity(self):
        for key in ("file","raw","text","vector"):
            self.assertEqual(len({r[key] for r in self.rows}),159)
        self.assertTrue(all(len(r["x"])==257 and
                        all(type(x) is int and abs(x)<=8 for x in r["x"]) for r in self.rows))

    def test_packages(self):
        self.assertEqual(Counter(r["label"] for r in self.rows), {0:76,1:28,2:55})
        self.assertEqual(Counter(r["package"] for r in self.rows), {
            "trnm-types":40,"trnm-protocol":36,"trnm-peer-lease":25,"trnm-transport":3,
            "trnm-research-protocol":11,"trnm-task-kernel":13,"trnm-worker-agent":31})
        self.assertEqual(len(set(held for held, _ in self.folds)),12)

    def test_held_out_packages(self):
        counts=Counter()
        for held, (a,b,v,e) in self.folds:
            self.assertEqual(sorted(a+b+v+e), list(range(159)))
            self.assertEqual({self.rows[i]["package"] for i in e},set(held))
            self.assertTrue({self.rows[i]["package"] for i in a+b+v}.isdisjoint(held))
            counts.update(e)
        for i,row in enumerate(self.rows):
            self.assertEqual(counts[i], [6,6,4][row["label"]])

    def test_inner_assignment(self):
        for held, (a,b,v,_) in self.folds:
            for cls in (0,1,2):
                names = [r["file"] for r in self.rows if r["label"]==cls and r["package"] not in held]
                names.sort(key=lambda s:(sha256(s.encode()).digest(),s))
                for k,indices in enumerate((a,b,v)):
                    self.assertEqual([self.rows[i]["file"] for i in indices if self.rows[i]["label"]==cls],
                                     names[k::3])

    def test_no_missing_class(self):
        for _,parts in self.folds:
            for batch in parts:
                self.assertEqual({self.rows[i]["label"] for i in batch},{0,1,2})

    def test_reject_missing_package_or_class_support(self):
        with self.assertRaises(ValueError):
            list(c.splits([r for r in self.rows if r["package"]!="trnm-transport"]))
        with self.assertRaises(ValueError):
            reduced = [r for r in self.rows if r["package"]!="trnm-transport"]
            reduced.append(next(r for r in self.rows if r["package"]=="trnm-transport"))
            list(c.splits(reduced))


if __name__=="__main__":
    unittest.main()
