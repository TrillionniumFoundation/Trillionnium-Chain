import unittest

from analyze import check_review, observe, summary, wire_bytes


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.items = tuple(observe(n) for n in ("pool", "renew", "eval"))
        self.p, self.r, self.e = self.items
        self.a = self.e["archived_observation"]
        self.scan = observe("packets")

    def test_clocks(self):
        d = summary(*self.items)
        self.assertAlmostEqual(d["pool_admissions_per_logical_second"], 450 / 563)
        self.assertAlmostEqual(d["local_pool_admissions_per_elapsed_second"], 4500 / 18.342108563)
        self.assertIsNone(d["measured_public_tps"])
        self.assertIsNone(d["measured_model_gain"])
        check_review(self.scan, *self.items)

    def test_frame_budget(self):
        self.assertEqual(wire_bytes(4500, 8), self.p["packet_bytes"])
        self.assertEqual(wire_bytes(1, 1), 49709)
        self.assertEqual(wire_bytes(9, 8), 2 * 49508 + 9 * 201)
        for n, batch in [(0, 1), (1, 0), (4, 257), (True, 8)]:
            with self.assertRaises(ValueError):
                wire_bytes(n, batch)

    def test_admission_is_not_adoption(self):
        for k in ("adoption_authority", "reward_authority", "execution_authority", "finalized",
                  "objective_model_quality", "global_confirmed_prefix"):
            with self.subTest(k=k), self.assertRaises(ValueError):
                summary(self.p, self.r, dict(self.e, archived_observation=dict(self.a, **{k: True})))

    def test_partial_receipts(self):
        self.p["final_status"]["gc"]["evicted_records"] -= 1
        with self.assertRaises(ValueError):
            summary(*self.items)

    def test_fork_identity(self):
        self.e["fork_tip"] = self.a["observed_tip"]
        with self.assertRaises(ValueError):
            summary(*self.items)

    def test_renewal_is_one_command(self):
        self.r["same_raw_valid_containing_heights"].pop()
        with self.assertRaises(ValueError):
            summary(*self.items)

    def test_timer_scope(self):
        self.scan["pool"]["stage_ns"] = self.p["actual_elapsed_ns"] + 1
        with self.assertRaises(ValueError):
            check_review(self.scan, *self.items)

    def test_prefix_order(self):
        self.scan["evaluation"]["timeline"][2][3] = 4144
        with self.assertRaises(ValueError):
            check_review(self.scan, *self.items)

    def test_inventory_counts(self):
        self.scan["renewal"]["transaction_positions"] = 1
        with self.assertRaises(ValueError):
            check_review(self.scan, *self.items)


if __name__ == "__main__":
    unittest.main()
