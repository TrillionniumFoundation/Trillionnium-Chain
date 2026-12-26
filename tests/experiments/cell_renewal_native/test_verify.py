"""Positive comparisons and one-field consistency checks on copied JSON data."""
from collections import Counter
import json
import unittest

from verify import HERE, check, schedule, snapshots, verify


class RenewalTests(unittest.TestCase):
    def setUp(self):
        self.row = json.loads((HERE/"records/authenticated-1.json").read_bytes())
        self.events = self.row["service"]

    def expect(self, field):
        with self.assertRaisesRegex(ValueError, field):
            check(self.row, "authenticated", 1)

    def test_full_matrix(self):
        out = verify(HERE/"records")
        self.assertEqual((json.dumps(out, sort_keys=True, indent=2)+"\n").encode(),
                         (HERE/"summary.json").read_bytes())
        self.assertEqual(out["total"]["beneficiary_credits"], 64)
        self.assertEqual(out["total"]["read_checks"], 8*18)
        self.assertEqual(out["provider_block_end_deficit"], {1:400, 2:57, 4:38, 8:0})

    def test_escrow_and_immature_fees(self):
        for w in (1, 2, 4, 8):
            calendar = list(schedule(w))
            self.assertEqual(Counter(t for h, t, i in calendar), {2:8, 4:8, 5:8})
            cash = list(snapshots(calendar))
            self.assertEqual(cash[9], [9993904, 10000000, 10000000])
            self.assertEqual(cash[19][2], 10000000)
            self.assertEqual(cash[20][2], 10002676)
            self.assertEqual(cash[-1], [9991160, 10000000, 10040840])
            self.assertEqual(sum(cash[-1])-30_000_000, 32_000)

    def test_service_boundary(self):
        self.events["tips"][15][2] = None
        self.expect("consecutive service")

    def test_old_root_not_retired(self):
        self.events["retired"][0][6] = 1
        self.expect("expired root")

    def test_early_confirmation(self):
        self.events["checkpoint"][4][0][4] = True
        self.expect("intermediate reopen")

    def test_work_requirement(self):
        self.events["tips"][15][3][2][0][2] = 10
        self.expect("depth and work")

    def test_maturity_timing(self):
        self.events["tips"][19][1][2] += 2676
        self.expect("accounts")

    def test_incorrect_payment_tip(self):
        self.events["paid"][0][5] -= 1
        self.expect("payment anchor")

    def test_reopen_payment_count(self):
        self.row["reopened"]["paid"].pop()
        self.expect("payment reread")

    def test_second_version_member_cost(self):
        self.events["journal"]["budgets"][4]["resource_charge"][1] += 1
        self.expect("per-task storage accounting")


if __name__ == "__main__":
    unittest.main()
