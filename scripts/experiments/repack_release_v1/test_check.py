import copy
import itertools
import json
from pathlib import Path
import unittest
from check import N, WIDTHS, expected, model, validate


class Layout(unittest.TestCase):
    def setUp(self):
        p = Path(__file__).with_name("observed.jsonl")
        self.rows = [json.loads(row) for row in p.read_text().splitlines()]

    def test_membership_and_coverage(self):
        validate(self.rows)
        for w, changes in itertools.product(WIDTHS, (0,1,16)):
            self.assertEqual(b"".join(model(w,changes)), b"".join(model(1,changes)))
            self.assertEqual(sum(map(len,model(w,changes))),N)
        self.assertEqual(N,124096)
        for i in (0, 1, 2):
            for a in WIDTHS:
                self.assertEqual(expected(a,WIDTHS[i],0,True)["tcp"][:3], [0,0,0])
                single = expected(a,WIDTHS[i],1,True)
                self.assertEqual(single["tcp"][:3], [2,(1312,8040,15796)[i],(1028,7756,15512)[i]])

    def test_whole_suite(self):
        path = Path(__file__).with_name("repeat.jsonl")
        other = [json.loads(x) for x in path.read_text().splitlines()]
        validate(other)
        for first, again in zip(self.rows, other, strict=True):
            self.assertEqual(first, dict(again, clock_ns=first["clock_ns"]))

    def test_counter_changes(self):
        for key in ("hits","target","previous","catalog","storage","tcp","first","clock_ns","local"):
            rows = copy.deepcopy(self.rows)
            one = rows[1]
            if key in ("storage","first","tcp"):
                one[key][1] += 1
            elif key in ("target","previous"):
                one[key] = "0"*64
            elif key == "clock_ns":
                one[key][1] = 0
            else:
                one[key] += 1
            with self.subTest(k=key), self.assertRaises(ValueError):
                validate(rows)
        for other in (self.rows[:-1],self.rows[::-1],self.rows[:2] *27):
            with self.assertRaises(ValueError):
                validate(other)

    def test_changed_group_budget(self):
        for a,b in itertools.product(WIDTHS,repeat=2):
            first=expected(a,b,16,False)
            reuse=expected(a,b,16,True)
            self.assertEqual(first["storage"],reuse["storage"])
            if a!=b:
                self.assertEqual(first["tcp"][2],N)
            self.assertEqual(reuse["tcp"][2],1028*16 if b == 1 else N)


if __name__ == "__main__":
    unittest.main()
