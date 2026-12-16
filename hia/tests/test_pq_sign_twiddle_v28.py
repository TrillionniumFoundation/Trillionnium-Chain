"""Original-Core equivalence and admission controls for public NTT twiddles."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from hia.platform.pq_sign_twiddle_v28.authoring import derive
from hia.tools import toolchain

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "hia/platform/pq_sign_twiddle_v28"


class TwiddleControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        toolchain.pinned_toolchain()
        from hepta.hia_agent_assembly import assemble_program
        cls.original = assemble_program(
            (ROOT / "hia/platform/pq_sign_matrix_cache_v24/auth.hepta").read_bytes()).as_dict()
        cls.actual = assemble_program((HERE / "auth.hepta").read_bytes()).as_dict()
        cls.candidate, cls.record = derive.transform(cls.original)

    def test_all_low_bytes_and_representative_high_bits_match_original_core(self):
        rows = self.record["original_core_comparisons"]
        self.assertEqual([row["index"] for row in rows[:256]], list(range(256)))
        self.assertEqual(len(rows), 300)
        self.assertIn((1 << 64) - 1, [row["index"] for row in rows])
        self.assertTrue(all(row["original"] == row["candidate"] for row in rows))
        low_values = {row["index"]: row["original"] for row in rows[:256]}
        for row in rows[256:]:
            self.assertEqual(row["candidate"], low_values[row["index"] & 255])

    def test_only_twiddle_body_changes_and_actual_callers_stay_bound(self):
        generated = copy.deepcopy(self.candidate)
        generated["module"] = self.actual["module"]
        self.assertEqual(generated, self.actual)
        for before, after in zip(self.original["functions"], self.actual["functions"]):
            if before["name"] != "mp_twiddle":
                self.assertEqual(before, after)
            else:
                self.assertEqual({k: v for k, v in before.items() if k != "blocks"},
                                 {k: v for k, v in after.items() if k != "blocks"})
        self.assertEqual([(r["function"], r["block"]) for r in self.record["actual_callers"]],
                         [("mp_forward", "twiddle"), ("mp_inverse", "twiddle")])
        self.assertEqual(self.record["counts_after"],
                         {"functions": 127, "blocks": 1408, "operations": 7510,
                          "blocks_per_function": 114})

    def test_one_changed_public_constant_is_rejected(self):
        real = derive.lookup_function

        def corrupted(low, high):
            function = real(low, high)
            leaf = next(b for b in function["blocks"] if b["id"] == "low_0_1")
            leaf["ops"][0]["attrs"]["value"] += 1
            return function

        with patch.object(derive, "lookup_function", corrupted):
            with self.assertRaisesRegex(ValueError, "Core differ at index"):
                derive.transform(self.original)

    def test_original_usize_contract_cannot_be_narrowed(self):
        changed = copy.deepcopy(self.original)
        function = next(f for f in changed["functions"] if f["name"] == "mp_twiddle")
        function["params"][0]["type"] = "u8"
        with self.assertRaisesRegex(ValueError, "typed twiddle contract"):
            derive.transform(changed)

    def test_native_limits_remain_fixed_and_excess_is_refused(self):
        self.assertEqual(derive.BUDGETS,
                         {"functions": 128, "blocks": 1536, "operations": 8192,
                          "blocks_per_function": 256})
        for key in derive.BUDGETS:
            changed = copy.deepcopy(self.candidate)
            with self.subTest(limit=key):
                if key == "operations":
                    extra = 8193 - derive.census(changed)[key]
                    changed["functions"][0]["blocks"][0]["ops"] += [
                        {"op": "const", "args": [], "out": [], "attrs": {"value": 0}}] * extra
                elif key == "functions":
                    changed["functions"] += [copy.deepcopy(changed["functions"][-1])] * 2
                elif key == "blocks_per_function":
                    changed["functions"][-1]["blocks"] *= 257
                else:
                    extra = 1537 - derive.census(changed)[key]
                    changed["functions"][0]["blocks"] += [
                        {"id": "budget_only", "params": [], "ops": [], "term": {}}] * extra
                with self.assertRaisesRegex(ValueError, "fixed native compiler budget"):
                    derive.admit(changed)

    def test_derived_receipt_contains_actual_original_comparisons(self):
        retained = json.loads((HERE / "source-derivation.json").read_bytes())["sources"]["auth.hepta"]
        for key in self.record:
            self.assertEqual(retained[key], self.record[key])
        self.assertLess(self.record["maximum_checked_product"], 1 << 64)
        self.assertEqual(len(self.record["low_nibble_factors_from_original_core"]), 16)
        self.assertEqual(len(self.record["high_nibble_factors_from_original_core"]), 16)


if __name__ == "__main__":
    unittest.main()
