"""Controls for the explicit combined authority and its independent reader."""
from __future__ import annotations
import copy
from pathlib import Path
import tempfile
import unittest

from hia.platform.pq_sign_optimized_v28 import readback
from hia.platform.pq_sign_optimized_v28.authoring import derive
from hia.tools import toolchain

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / 'hia/platform/pq_sign_optimized_v28'


class OptimizedAuthorityControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        toolchain.pinned_toolchain()
        from hepta.hia_agent_assembly import assemble_program
        cls.base = assemble_program((ROOT / 'hia/platform/pq_sign_matrix_cache_v24/auth.hepta').read_bytes()).as_dict()
        cls.actual = assemble_program((HERE / 'auth.hepta').read_bytes()).as_dict()
        lookup, cls.lookup_receipt = derive.twiddle.transform(cls.base)
        cls.transformed, cls.inline_receipt = derive.scalar.inline(lookup)

    def test_exact_composition_and_fixed_native_budget(self):
        expected = copy.deepcopy(self.transformed)
        expected['module'] = self.actual['module']
        self.assertEqual(expected, self.actual)
        self.assertEqual(derive.twiddle.admit(self.actual),
                         {'functions': 127, 'blocks': 1408, 'operations': 7596,
                          'blocks_per_function': 114})
        self.assertEqual(self.inline_receipt['call_sites_expanded'], 35)
        self.assertEqual(len(self.lookup_receipt['original_core_comparisons']), 300)

    def test_actual_authority_matches_independent_reader_pin(self):
        self.assertEqual(readback.identity((HERE / 'auth.hepta').read_bytes()), readback.AUTH_IDENTITY)

    def test_old_matrix_cache_qualification_is_not_optimized_qualification(self):
        build = {'schema': 'trnm.pq-sign-matrix-cache-owned-qualification.v24', 'units': {}}
        with self.assertRaisesRegex(ValueError, 'V28 native unit roster'):
            readback.validate_optimized_auth(Path('/unused'), build)

    def test_old_census_is_refused_before_reading_any_object(self):
        build = {'schema': 'trnm.pq-sign-optimized-owned-qualification.v28',
                 'units': {'auth': {'functions': 127, 'ops': 7435, 'blocks': 1352,
                                    'max_function_blocks': 114}, 'verify': {}, 'profile': {}}}
        with self.assertRaisesRegex(ValueError, 'authority census'):
            readback.validate_optimized_auth(Path('/unused'), build)

    def test_full_original_library_path_is_preserved(self):
        actual = readback.retained_original_library(Path('/retained'), '/observed',
                    '/observed/original-target/debug/libtrnm_crypto_primitives.rlib')
        self.assertEqual(actual, Path('/retained/original-target/debug/libtrnm_crypto_primitives.rlib'))
        with self.assertRaisesRegex(ValueError, 'escaped'):
            readback.retained_original_library(Path('/retained'), '/observed',
                    '/observed/original-target/../libtrnm_crypto_primitives.rlib')


if __name__ == '__main__':
    unittest.main()
