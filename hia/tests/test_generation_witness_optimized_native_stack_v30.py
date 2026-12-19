"""Reject authority substitution and any change to the frozen observer scenarios."""
import copy
import unittest
from hia.platform.generation_witness_optimized_native_stack_v30 import contract
from hia.platform.generation_witness_optimized_native_stack_v30.authoring import derive_reference
from hia.tools import toolchain


class OptimizedWitnessSourceControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = toolchain.checked_source(contract.ROOT / contract.AUTH_SOURCE)[0].as_dict()
        cls.reference, cls.record = derive_reference.derive()

    def test_complete_optimized_authority_is_admitted(self):
        self.assertEqual(contract.authority_profile(self.program)['core_counts'], contract.AUTH_COUNTS)

    def test_frozen_cached_auth_cannot_impersonate_optimized_auth(self):
        old = toolchain.checked_source(
            contract.ROOT / 'hia/platform/pq_sign_matrix_cache_v24/auth.hepta')[0].as_dict()
        with self.assertRaises(ValueError):
            contract.authority_profile(old)

    def test_omitted_core_operation_is_rejected(self):
        candidate = copy.deepcopy(self.program)
        block = next(block for fn in candidate['functions'] for block in fn['blocks'] if block['ops'])
        block['ops'].pop()
        with self.assertRaises(ValueError):
            contract.authority_profile(candidate)

    def test_actual_reference_is_metadata_only_derived(self):
        self.assertEqual(derive_reference.check(), self.record)

    def test_old_authority_label_is_rejected(self):
        altered = self.reference.replace(b'"cached_signing_profile":"v28"',
                                         b'"cached_signing_profile":"v24"', 1)
        self.assertNotEqual(altered, self.reference)
        with self.assertRaises(ValueError):
            derive_reference.check(altered, self.record)

    def test_relaxed_deadline_is_rejected(self):
        altered = self.reference.replace(b'250_000_000', b'500_000_000', 1)
        self.assertNotEqual(altered, self.reference)
        with self.assertRaises(ValueError):
            derive_reference.check(altered, self.record)

    def test_changed_frozen_observer_is_rejected(self):
        with self.assertRaises(ValueError):
            derive_reference.derive(derive_reference.FROZEN.read_bytes() + b'\n')


if __name__ == '__main__':
    unittest.main()
