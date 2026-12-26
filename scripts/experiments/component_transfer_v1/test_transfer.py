import copy
import json
from pathlib import Path
import unittest

from transfer import CHANGES, WIDTHS, cost, expected, predict, product, verify


class Components(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(x) for x in Path(__file__).with_name("observed.jsonl").read_text().splitlines()]

    def test_omission_matrix(self):
        verify(self.rows)
        for a,b,k in product(WIDTHS,WIDTHS,CHANGES):
            old = expected(a,b,k,True)
            for gone in range(3):
                entry = predict(a,b,k,gone)
                self.assertEqual(entry["target"], old["target"])
                self.assertEqual(entry["tcp"],[2*k,1312*k,1028*k])
                self.assertEqual(entry["storage"][0]-old["storage"][0],1358*k if b>1 else 0)
                self.assertEqual(entry["contacts"][gone],0)
                self.assertEqual(sum(entry["holders"]),2*k)
                if k>1:
                    self.assertLess(max(entry["holders"]),k)
                    self.assertEqual(sum(n>0 for n in entry["contacts"]),2)

    def test_repeat(self):
        repeat = [json.loads(x) for x in Path(__file__).with_name("repeat.jsonl").read_text().splitlines()]
        verify(repeat)
        for a, b in zip(self.rows, repeat, strict=True):
            self.assertGreater(a.pop("elapsed_ns"), 0)
            self.assertGreater(b.pop("elapsed_ns"), 0)
            self.assertEqual(a,b)

    def test_boundaries(self):
        for b,k,d in product(WIDTHS,CHANGES,(0,1,2,3,4)):
            data = cost(b,k,d)
            n,m,p = map(data.get, ("threshold","margin","fixed"))
            if n is None:
                self.assertLessEqual(m,0)
            else:
                self.assertLessEqual((n-1)*m,p)
                self.assertGreater(n*m,p)
        self.assertEqual(cost(6,16,1)["threshold"],8)
        self.assertIsNone(cost(6,16,4)["threshold"])
        self.assertEqual(cost(3,4,4)["threshold"],13)

    def test_reject_inconsistent_records(self):
        for key in ("image","target","tcp","storage","ids","holders","contacts","omitted","elapsed_ns"):
            entries = copy.deepcopy(self.rows)
            row = entries[0]
            if isinstance(row[key],list):
                row[key].pop()
            else:
                row[key] = -1
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(entries)
        for dataset in (self.rows[-1:]+self.rows[:-1], self.rows[1:]):
            with self.assertRaises(ValueError):
                verify(dataset)


if __name__ == "__main__":
    unittest.main()
