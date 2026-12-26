import unittest
from growth_audit import contacts, inspect, assess, CONDITIONS, METHODS


def small():
    return dict(history=[[0, [0], [1]], [2, [0, 1], [2]]],
                rounds=[[3, 2, 1], [1, 0, 0], [1, 1, 1], [0, 0, 0]],
                candidates=5, parts=[[0, 1, 2]], cross=1, cross_leaves=3,
                start="1/4", end="3/4", gain="1/2")


def table():
    data = {k: {m: dict(positions="4", full="1/4", tools="1/4", hits="1") for m in METHODS}
            for k in CONDITIONS}
    return dict(scores=data, monotone=dict(fixed=True, more=True),
                wins={k: False for k in METHODS[:-1]})


class Growth(unittest.TestCase):
    def test_coverage(self):
        for n in range(1, 25):
            roster = [(k,) for k in range(n)]
            for t in range(10):
                edges = contacts(roster, 3, t)
                self.assertEqual(len(edges), n*min(n-1, 4)//2)
                self.assertEqual(contacts(roster[::-1], 3, t), edges)
                for member in roster:
                    self.assertEqual(sum(member in e for e in edges), min(n-1, 4))

    def test_membership(self):
        result = inspect(small(), 1, 0)
        self.assertEqual((result["contacts"], result["distinct"], result["depth"]), (5, 4, 2))
        for key, value in (("parts", [[0, 1], [2]]), ("cross", 0), ("gain", 0),
                           ("history", [[0, [0], [1]], [2, [1], [2]]]), ("candidates", 4)):
            with self.assertRaises(ValueError):
                inspect({**small(), key: value}, 1, 0)

    def test_simultaneous(self):
        v = small()
        v["history"].append([0, [1], [2]])
        v["rounds"][0][2] = 2
        with self.assertRaisesRegex(ValueError, "overlap"):
            inspect(v, 1, 0)

    def test_recount(self):
        self.assertFalse(assess(table())["all_controls"])
        for change in ({"positions": "8"}, {"hits": "1/49"}, {"full": "0"}):
            v = table()
            v["scores"]["fixed_8"]["random"].update(change)
            with self.assertRaises(ValueError):
                assess(v)
        v = table()
        v["scores"]["fixed_4"]["source"]["full"] = "1/3"
        with self.assertRaisesRegex(ValueError, "fixed data"):
            assess(v)
