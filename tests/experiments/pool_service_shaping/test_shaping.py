"""Finite examples at limits of the permitted policies."""
import copy
import json
import unittest
from replay import HERE, inputs
from service import dominates, fixture, send, serve
from verify import audit, compare


class Service(unittest.TestCase):
    def test_true_hard_caps_are_never_shifted(self):
        hard = fixture("hard")[1]
        self.assertEqual([x[2][0] for x in hard[:4]], [2, 0, 4, 2])
        self.assertEqual(hard[1][1], (4, 398))

    def test_previous_unused_allowance(self):
        carry = fixture("carry")[1]
        self.assertEqual([x[1][1] for x in carry[:3]], [796, 796, 398])
        self.assertEqual([x[2][0] for x in carry[:4]], [2, 4, 2, 0])
        # Even with a peak of 4, the next unreleased budget is unavailable.
        first = serve([(2, 2)], [1, 1], [(4, 4)]*2, [(1, 1)]*2, 2, (4, 4))
        self.assertEqual([x[0] for x in first], [0, 1])

    def test_rolling_limit(self):
        service = serve([(2, 2)]*2, [2]*3, [(2, 2)]*3, [(3, 3)]*3, 2, (2, 2))
        self.assertEqual([x[0] for x in service], [1, 1, 2])

    def test_static_average_can_delay_or_stall(self):
        def done(label, g):
            return [x[0] for x in fixture(label, g)[1]]
        groups = (3, 1, 2, 2)
        self.assertFalse(dominates(done("flat", groups), done("hard", groups)))
        self.assertEqual(done("flat", (4, 2, 2)), [0]*10)

    def test_authorization_and_request_limit(self):
        g = [(1, 1)]*4
        self.assertEqual(send(g, [0, 1, 4], 2, (4, 4)), [0, 1, 3])
        self.assertEqual(send(g, [4, 4, 4], 2, (4, 4)), [2, 4, 4])
        self.assertEqual(send([(2, 2), (1, 1)], [2, 2], 2, (1, 2)), [0, 0])

    def test_invalid_histories(self):
        with self.assertRaises(ValueError):
            send([(1, 1)], [1, 0], 1, (3, 3))
        with self.assertRaises(ValueError):
            serve([(1, 1)], [1], [(1, 1)], [], 1, (1, 1))
        with self.assertRaises(ValueError):
            serve([(1, 1)], [1, 0], [(1, 1)]*2, [(2, 2)]*2, 1, (3, 3))


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((HERE/"observed.json").read_bytes())

    def test_common_horizon(self):
        inputs()
        actual = compare(self.data)
        self.assertEqual(actual["fill"]["positive_h7_to_h10"], [2, 5, 8, 8])
        self.assertEqual(actual["one"]["positive_h7_to_h10"], [2, 5, 6, 8])

    def test_amount_and_maturity(self):
        for col in (8, 9):
            changed = copy.deepcopy(self.data[0])
            changed["rows"][1][col] += 1
            with self.assertRaises(ValueError):
                audit(changed)

    def test_accounts_and_observations(self):
        changed = copy.deepcopy(self.data[0])
        changed["rows"][4][7][0][0] += 1
        with self.assertRaises(ValueError):
            audit(changed)
        self.data[0]["first"][0] -= 1
        with self.assertRaises(ValueError):
            audit(self.data[0])


if __name__ == "__main__":
    unittest.main()
