"""Accounting checks against retained observations. No Rust build is needed."""
import copy
import unittest

from verify import HERE, check_case, expected_cases, load, tariffs, verify


class TestAccounts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = load(HERE / "records/case-01.json")
        cls.args = next(expected_cases())
        cls.fees = tariffs()

    def reject(self, edit):
        data = copy.deepcopy(self.base)
        edit(data)
        with self.assertRaises(ValueError):
            check_case(data, self.args, self.fees)

    def test_all(self):
        result = verify(HERE / "records")
        self.assertEqual(result, load(HERE / "summary.json"))
        self.assertEqual(result["confirmed_payments"], 144)
        self.assertEqual(result["service_checks"], 356)

    def test_prices(self):
        result = load(HERE / "summary.json")
        self.assertEqual(result["net_by_member_price"], {
            "200": -372, "323": -3, "324": 0, "325": 3, "343": 57, "344": 60, "400": 228})
        self.assertEqual(result["first_complete_height_by_width"], {"1": 29, "2": 25, "4": 23, "8": 22})

    def test_account_path(self):
        self.reject(lambda d: d["service"]["settlement"]["steps"][0]["now"].__setitem__(1, 10_000_000))

    def test_coverage(self):
        self.reject(lambda d: d["service"]["reads"].pop())

    def test_money_after_reopen(self):
        self.reject(lambda d: d["reopened"]["payments"][0].__setitem__(1, 199))

    def test_confirmation_eligibility(self):
        self.reject(lambda d: d["funding"]["observations"][5]["items"][0].__setitem__(4, True))

    def test_inclusion(self):
        self.reject(lambda d: d["service"]["settlement"]["ids"][0].__setitem__(1, "00" * 32))

    def test_unpaid_with_gap(self):
        case = load(HERE / "records/case-19.json")
        args = tuple(expected_cases())[18]
        self.assertIsNone(check_case(case, args, self.fees))
        case["reopened"] = self.base["reopened"]
        with self.assertRaises(ValueError):
            check_case(case, args, self.fees)

    def test_after_effect_credit(self):
        self.reject(lambda d: d["service"]["charged"]["budgets"][0].update(
            historically_observed_beneficiary_credit=200))

    def test_post_observation_history(self):
        self.reject(lambda d: d["reopened"]["journal"].update(sequence=25))

    def test_logical_reservation(self):
        self.reject(lambda d: d["service"]["charged"]["budgets"][-1]["resource_charge"].__setitem__(1, 0))

    def test_scope(self):
        self.reject(lambda d: d["service"]["settlement"]["journal"].update(current_branch_payment_finality=True))


if __name__ == "__main__":
    unittest.main()
