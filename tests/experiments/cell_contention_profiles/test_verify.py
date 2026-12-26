"""Replay and regression checks using only local measurement records."""
import copy
import unittest

from bound import allocations
import verify


class RecordedBursts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main = verify.read()
        cls.capacity = verify.read(capacity=True)

    def test_complete_schedules_and_totals(self):
        for rows, mode, count in [(self.main, False, 864), (self.capacity, True, 576)]:
            groups = list(verify.aggregate(rows, mode))
            self.assertEqual(sum(g["attempted"] for g in groups), count)
            for g in groups:
                self.assertEqual(sum(g["bursts_by_publications"].values()), 12)
                self.assertEqual(g["published"] + sum(g["failures"].values()), 48)
                self.assertEqual(g["cached_chunks"], g["failed_cached_chunks"] + 16*g["published"])

    def test_missing_client_or_wrong_order_is_rejected(self):
        start = next(verify.schedule())
        for field, value in (("clients", self.main[0]["clients"][:3]), ("round", 1)):
            with self.assertRaises(ValueError):
                verify.check({**self.main[0], field: value}, start)

    def test_ledger_mismatches_are_rejected(self):
        row = self.main[0]
        start = next(verify.schedule())
        for field, value in (("sent", row["budget"] + 1), ("completed", row["read_slots"] + 1),
                             ("peak", row["workers"] + 1), ("overloaded", row["accepted"] + 1)):
            with self.assertRaises(ValueError):
                verify.check({**row, field: value}, start)

    def test_incomplete_cache_cannot_count_as_published(self):
        index = next(i for i, r in enumerate(self.main)
                     if any(c["result"] == "published" for c in r["clients"]))
        row = copy.deepcopy(self.main[index])
        client = next(c for c in row["clients"] if c["result"] == "published")
        client["chunks"] = 15
        with self.assertRaises(ValueError):
            verify.check(row, list(verify.schedule())[index])

    def test_bound_for_limited_bursts(self):
        for m, limit in [(3, 48), (4, 47)]:
            for inventories in (0, m):
                self.assertEqual(allocations(m, inventories)["max_blocks"], limit)
        for row in self.main + self.capacity:
            if row["budget"] != verify.LIMITED:
                continue
            clients = row["clients"]
            manifests = sum(c["manifest"] for c in clients)
            if manifests in (3, 4):
                # Ignore inventory to get an upper bound valid for both profiles.
                bounds = allocations(manifests, 0)
                self.assertLessEqual(sum(c["chunks"] for c in clients), bounds["max_blocks"])
                self.assertLessEqual(sum(c["result"] == "published" for c in clients),
                                     bounds["max_complete_upper_bound"])


if __name__ == "__main__":
    unittest.main()
