"""Check the copy-count construction independently via every allowed outage."""
import json
import unittest
from itertools import combinations
from pathlib import Path

from domain_plan import plan_release, rows_per_chunk
from fault_domains import audit_release

ROOT = Path(__file__).resolve().parents[2]


class DomainPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((ROOT / "formal/pon-nakamoto-v1/vectors"
                           / "cell-version-content-v2.json").read_bytes())
        cls.wire = bytes.fromhex(data["wire_hex"])
        cls.pin = bytes.fromhex(data["commitment_sha512"])

    def test_all_counts_and_maximal_outages(self):
        inputs = 0
        for n in range(1, 17):
            for losses in range(min(2, n - 1) + 1):
                parts = rows_per_chunk(n, losses)
                size = {(2, 1): 8, (3, 2): 12, (4, 2): 9, (5, 2): 8}.get((n, losses), 6)
                self.assertEqual(len(parts), n)
                self.assertEqual(set().union(*parts), set(range(6)))
                self.assertEqual(sum(map(len, parts)), size)
                self.assertEqual(max(map(len, parts)), (size + n - 1) // n)
                self.assertEqual(list(map(len, parts)), sorted(map(len, parts), reverse=True))
                for alive in combinations(parts, n - losses):
                    self.assertGreaterEqual(len(set().union(*alive)), 4)
                inputs += 1
        self.assertEqual(inputs, 45)

    def test_crs1_wire_and_load_range(self):
        for n, copies in ((3, 12), (4, 9), (5, 8), (6, 6), (7, 6), (16, 6)):
            names = tuple(f"zone-{i}" for i in range(n))
            placements = plan_release(self.wire, self.pin, names, 2)
            caps = dict.fromkeys(names, 10**6)
            r = audit_release(self.wire, self.pin, placements, caps, 2)
            self.assertTrue(r.plan_fits)
            self.assertEqual({c.copies for c in r.chunks}, {copies})
            loads = dict(r.wire_by_domain).values()
            self.assertEqual(sum(loads), 33744 * copies)
            self.assertLessEqual(max(loads) - min(loads), 81 + 16384 // 4)

    def test_exact_capacity_and_shortfall(self):
        names = ("east", "north", "west", "south", "central")
        plan = plan_release(self.wire, self.pin, names, 2)
        r = audit_release(self.wire, self.pin, plan, dict.fromkeys(names, 10**6), 2)
        caps = dict(r.wire_by_domain)
        self.assertTrue(audit_release(self.wire, self.pin, plan, caps, 2).plan_fits)
        caps["west"] -= 1
        low = audit_release(self.wire, self.pin, plan, caps, 2)
        self.assertTrue(low.recoverable)
        self.assertFalse(low.plan_fits)
        self.assertEqual(low.over_budget, ("west",))

    def test_canonical_assignment(self):
        names = tuple("ABCDEFG")
        for losses in range(3):
            plan = plan_release(self.wire, self.pin, names, losses)
            self.assertEqual(plan, plan_release(self.wire, self.pin, names[::-1], losses))
            self.assertTrue(audit_release(
                self.wire, self.pin, plan, dict.fromkeys(names, 10**6), losses).plan_fits)

    def test_declared_domain_bounds(self):
        for count, loss in ((False, 0), (0, 0), (17, 1), (2, True), (2, 2), (5, 3)):
            with self.assertRaises(ValueError):
                rows_per_chunk(count, loss)
        for names in (("a", "b", "b"), ("", "b"), ("a", 1), ["a", "b"]):
            with self.assertRaises(ValueError):
                plan_release(self.wire, self.pin, names, 1)
