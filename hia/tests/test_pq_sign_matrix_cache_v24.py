"""Source-derivation and evidence-contract controls for the V24 owner."""
from copy import deepcopy
import json
import lzma
from pathlib import Path
import unittest

from hia.platform.pq_sign_matrix_cache_v24.authoring.derive_owned import (
    FROZEN, derive, literal_object)
from hia.platform.pq_sign_matrix_cache_v24.contract import compare, json_lines, requests

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / 'hia/platform/pq_sign_matrix_cache_v24'


class MatrixCacheSourceControls(unittest.TestCase):
    def test_owned_carrier_only_changes_the_reviewed_capacity_bytes(self):
        frozen = FROZEN.read_bytes()
        source, emitted = derive(frozen)
        self.assertEqual(source, (HERE / 'owned_emitter.hepta').read_bytes())
        original = literal_object(frozen.decode())
        self.assertEqual([i for i, (a, b) in enumerate(zip(original, emitted)) if a != b], [0x41f, 0x420])
        self.assertEqual(int.from_bytes(emitted[0x41f:0x427], 'little'), 162056)
        self.assertEqual(len(original), len(emitted))

    def test_changed_predecessor_is_not_a_new_derivation_anchor(self):
        frozen = FROZEN.read_bytes()
        with self.assertRaisesRegex(ValueError, 'Frozen owner emitter changed'):
            derive(frozen + b'\n')

    def test_complete_frozen_signing_inputs_are_required(self):
        raw = (HERE / 'requests.jsonl').read_bytes()
        self.assertEqual(len(requests(raw)), 50)
        for changed in (raw[:-1], raw + b'\n', raw.replace(b'4a', b'4b', 1)):
            with self.subTest(length=len(changed)), self.assertRaisesRegex(ValueError, 'complete fixed'):
                requests(changed)

    def test_duplicate_json_fields_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'Repeated JSON key'):
            json_lines(b'{"seed":"a","seed":"b"}\n')

    def test_original_stream_operation_numbers_are_not_reversed(self):
        corpus = json.loads(lzma.decompress((ROOT / 'hia/platform/pq_auth/qualification/cases.json.xz').read_bytes()))
        operations = {row['label']: row['original']['op'] for row in corpus
                      if row['label'] in ('maximum-8', 'maximum-7')}
        self.assertEqual(operations, {'maximum-8': 'seed_statement', 'maximum-7': 'native_frame'})


class MatrixCacheComparisonControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        corpus = json.loads(lzma.decompress((ROOT / 'hia/platform/pq_auth/qualification/cases.json.xz').read_bytes()))
        fixture = next(row['native'] for row in corpus if row['family'] == 'auth'
                       and row['native'].get('code') == 0 and 'signature' in row['native'])
        # Real retained bytes are only parser fixtures here; these tests do not
        # claim a native invocation or substitute for the fresh differential.
        cls.original = [{key: fixture[key] for key in ('code', 'spki', 'key_id', 'signature')}
                        | {'bad_signature_rejected': True, 'wrong_message_rejected': True}
                        for _ in range(50)]
        cls.native = [dict(row, case=index, second_signature_equal=True,
                           sign_and_selfverify_wall_ns=[1, 1], sign_and_selfverify_cpu_ns=[1, 1])
                      for index, row in enumerate(cls.original)]

    def test_complete_bytes_match_and_truncation_is_refused(self):
        self.assertEqual(compare(self.native, self.original)['complete_signature_pairs'], 50)
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            compare(self.native[:-1], self.original)

    def test_signature_mismatch_cannot_be_hidden_by_success_counts(self):
        altered = deepcopy(self.native)
        raw = bytes.fromhex(altered[17]['signature'])
        altered[17]['signature'] = (bytes([raw[0] ^ 1]) + raw[1:]).hex()
        with self.assertRaisesRegex(ValueError, 'signature differs at case 17'):
            compare(altered, self.original)

    def test_missing_refusal_and_repeated_signing_observations_are_refused(self):
        for field in ('bad_signature_rejected', 'wrong_message_rejected', 'second_signature_equal'):
            altered = deepcopy(self.native)
            altered[0][field] = False
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(altered, self.original)


class MatrixCacheRetentionControls(unittest.TestCase):
    def test_original_library_mapping_preserves_the_recorded_relative_location(self):
        from hia.platform.pq_sign_matrix_cache_v24.readback import retained_original_library
        actual = retained_original_library(Path('/retained/qualification'), '/observed/qualification',
            '/observed/qualification/original-target/debug/deps/libtrnm_crypto_primitives-example.rlib')
        self.assertEqual(actual, Path('/retained/qualification/original-target/debug/deps/libtrnm_crypto_primitives-example.rlib'))

    def test_actual_production_crate_layout_is_retained_without_rewriting_the_receipt(self):
        from hia.platform.pq_sign_matrix_cache_v24.readback import retained_original_library
        actual = retained_original_library(Path('/retained/qualification'), '/observed/qualification',
            '/observed/qualification/original-target/debug/libtrnm_crypto_primitives.rlib')
        self.assertEqual(actual, Path('/retained/qualification/original-target/debug/libtrnm_crypto_primitives.rlib'))

    def test_relocated_library_paths_cannot_escape_the_retained_target(self):
        from hia.platform.pq_sign_matrix_cache_v24.readback import retained_original_library
        paths = ('/observed/elsewhere/debug/deps/libexample.rlib',
                 '/observed/qualification/original-target/../libexample.rlib',
                 '/observed/qualification/original-target/debug/deps/nested/libexample.rlib',
                 '/observed/qualification/original-target/debug/deps/libexample.so')
        for path in paths:
            with self.subTest(path=path), self.assertRaises(ValueError):
                retained_original_library(Path('/retained/qualification'), '/observed/qualification', path)


if __name__ == '__main__':
    unittest.main()
