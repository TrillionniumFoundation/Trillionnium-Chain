"""Exact-source controls for the genuine numeric configuration reference."""
from pathlib import Path
import unittest
from hia.tests.worker_numeric_config_original import MAIN, ROOT, FUNCTIONS, declarations


class WorkerNumericConfigOriginal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / MAIN).read_bytes()

    def test_admitted_current_main_preserves_all_eight_declarations(self):
        self.assertEqual(set(declarations(self.raw)), set(FUNCTIONS))

    def test_changed_normalization_is_refused(self):
        old = "'＋' => '+'".encode()
        self.assertEqual(self.raw.count(old), 1)
        with self.assertRaisesRegex(ValueError, "original numeric declaration differs"):
            declarations(self.raw.replace(old, "'＋' => '-'".encode(), 1))

    def test_native_sibling_substitution_is_refused(self):
        old = b"normalize_config_numeric_value(s).parse::<u32>()"
        self.assertEqual(self.raw.count(old), 1)
        with self.assertRaisesRegex(ValueError, "original numeric declaration differs"):
            declarations(self.raw.replace(old, b"normalize_config_numeric_value_hia(s).parse::<u32>()", 1))

    def test_duplicate_reference_declaration_is_refused(self):
        original = declarations(self.raw)["resolve_u64"]
        with self.assertRaisesRegex(ValueError, "absent or duplicated"):
            declarations(self.raw + b"\n" + original)

    def test_unrelated_unadmitted_complete_main_drift_is_refused(self):
        with self.assertRaisesRegex(ValueError, "Complete current Worker main differs"):
            declarations(self.raw + b"\n")


if __name__ == "__main__":
    unittest.main()
