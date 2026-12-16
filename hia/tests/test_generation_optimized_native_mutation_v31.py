"""Bounded source and interface checks; the separate V31 gate runs the real Node matrix."""
import hashlib
import json
from pathlib import Path
import unittest

from hia.platform.generation_optimized_native_mutation_v31 import contract

ROOT = Path(__file__).resolve().parents[2]


class GenerationOptimizedNativeMutationV31(unittest.TestCase):
    def test_complete_final_graph_preserves_persistence_and_selects_optimized_auth(self):
        retained, witness = Path('/retained'), Path('/optimized')
        actual = {name: contract.object_origin(name, retained, witness)
                  for name in contract.NATIVE_OBJECTS}
        self.assertEqual(len(actual), 33)
        self.assertEqual(len(set(contract.PROVIDER_OBJECTS)), 3)
        self.assertEqual(sum(role == 'optimized_witness' for role, path in actual.values()), 13)
        self.assertEqual(actual['v30-optimized-auth-private.o'],
                         ('optimized_witness', witness / 'optimized-auth-private.o'))
        for name in ('v20-carrier.o', 'v21-carrier.o', 'coordinator-private.o',
                     'checkpoint-private.o', 'checkpoint-carrier.o',
                     'mutation-carrier.o', 'factory-carrier.o'):
            self.assertEqual(actual[name], ('retained_mutation', retained / name))
        self.assertFalse(set(contract.REMOVED_OBJECTS).intersection(actual))

    def test_unadmitted_source_objects_and_paths_are_rejected(self):
        names = ('', '../coordinator-private.o', '/coordinator-private.o',
                 'v30-cached-auth-private.o', 'v30-unknown-private.o',
                 *contract.REMOVED_OBJECTS, *contract.PROVIDER_OBJECTS)
        for name in names:
            with self.subTest(name=name), self.assertRaises(ValueError):
                contract.object_origin(name, Path('/retained'), Path('/optimized'))

    def test_actual_predecessor_exports_share_the_complete_pq_abi(self):
        mutation = json.loads((ROOT / contract.MUTATION_PROFILE / 'exports.json').read_bytes())
        witness = json.loads((ROOT / contract.WITNESS_PROFILE / 'exports.json').read_bytes())
        self.assertEqual(mutation['pq_auth'], witness['pq_auth'])
        all_mutation = set(mutation['pq_auth']) | set(mutation['composition'])
        self.assertEqual(len(all_mutation), 62)
        for name in ('new', 'prepare', 'close', 'checkpoint', 'is_quarantined',
                     'is_witness_unavailable', 'construction_error'):
            self.assertIn('trnm_generation_native_mutation_v29_' + name, all_mutation)
        self.assertNotIn('trnm_generation_native_mutation_v31_new', all_mutation)

    def test_authority_is_the_actual_complete_v28_source_with_original_budget(self):
        selected = contract.profile()
        authority = selected['signing_authority']
        source = ROOT / authority['source']
        raw = source.read_bytes()
        self.assertEqual(authority['source_identity'],
                         {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        self.assertEqual(authority['source'], 'hia/platform/pq_sign_optimized_v28/auth.hepta')
        self.assertEqual(authority['core_counts'],
                         {'functions': 127, 'blocks': 1408, 'operations': 7596,
                          'max_blocks_per_function': 114})
        self.assertEqual(selected['original_exchange_budget_ns'], 250_000_000)
        self.assertEqual(authority['original_exchange_budget_ns'], 250_000_000)
        self.assertEqual(selected['mutation_abi_version'], 'v29')
        for field in ('mutation_program_bytes_changed', 'stored_schema_changed',
                      'signed_domain_changed', 'predecessor_qualification_inherited'):
            self.assertIs(selected[field], False)

    def test_retained_mutation_program_matches_its_existing_byte_derivation(self):
        directory = ROOT / contract.MUTATION_PROFILE
        original = json.loads((directory / 'reused-source.json').read_bytes())
        self.assertTrue(original['reused_program_bytes_unchanged'])
        self.assertFalse(original['historical_execution_recovered'])
        for name, expected in original['files'].items():
            raw = (directory / name).read_bytes()
            with self.subTest(source=name):
                self.assertEqual(len(raw), expected['bytes'])
                self.assertEqual(hashlib.sha256(raw).hexdigest(), expected['sha256'])
                self.assertEqual(hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest(),
                                 expected['git_blob'])


if __name__ == '__main__':
    unittest.main()
