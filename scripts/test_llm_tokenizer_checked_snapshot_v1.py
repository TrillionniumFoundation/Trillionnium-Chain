"""Six new opt-in controls; old test methods are never added to this suite."""
from dataclasses import FrozenInstanceError
import hashlib
import os
from pathlib import Path
import unittest

import llm_base_material as base
import llm_tokenizer_contract_v3 as v3
import llm_tokenizer_checked_snapshot_v1 as snapshot_api
import test_llm_tokenizer_contract_v3 as original_fixture


@unittest.skipUnless(os.environ.get('TRNM_TOKENIZER_SNAPSHOT_V1_TESTS') == '1',
                     'explicit snapshot-v1 control opt-in absent; NOT_RUN')
class CheckedSnapshotV1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Reuse only the original fixture lifecycle, never its eight test methods.
        original_fixture.TokenizerContractV3Tests.setUpClass()
        cls.observations = {
            'schema': 'trnm-tokenizer-checked-snapshot-v1-controls-observations-v1',
            'profile': snapshot_api.PROFILE,
            'tokenizer_profile': v3.PROFILE,
            'fixture_module_sha256': hashlib.sha256(
                Path(original_fixture.__file__).read_bytes()).hexdigest(),
            'legacy_42_reexecuted': False,
            'prior_v2_fourteen_reexecuted': False,
            'prior_v3_eight_reexecuted': False,
            'model_forward_or_training_executed': False,
            'production_qualified': False,
        }

    @classmethod
    def tearDownClass(cls):
        try:
            output = os.environ.get('TRNM_TOKENIZER_SNAPSHOT_V1_OBSERVATIONS')
            if output:
                with Path(output).open('xb') as stream:
                    stream.write(base.canonical(cls.observations) + b'\n')
        finally:
            original_fixture.TokenizerContractV3Tests.tearDownClass()

    def setUp(self):
        self.fixture = original_fixture.TokenizerContractV3Tests(methodName='runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.map_objects(('content',))
        self.tokenizer = self.fixture.load()

    def test_snapshot_matches_all_original_readbacks(self):
        old = (self.tokenizer.contract(), self.tokenizer.contract_hash(),
               self.tokenizer.check())
        observed = snapshot_api.checked_snapshot(self.tokenizer)
        self.assertEqual((observed.contract(), observed.contract_hash,
                          observed.state_hash), old)
        self.assertEqual(observed.profile, snapshot_api.PROFILE)
        self.observations['equivalence'] = {
            'contract': observed.contract(), 'contract_hash': observed.contract_hash,
            'state_hash': observed.state_hash, 'matches_original_triple': True}

    def test_new_snapshot_rejects_backend_drift(self):
        from tokenizers import normalizers
        old = snapshot_api.checked_snapshot(self.tokenizer)
        self.tokenizer._tokenizer.backend_tokenizer.normalizer = normalizers.Lowercase()
        with self.assertRaisesRegex(ValueError, 'TOKENIZER_V3_STATE_CHANGED'):
            snapshot_api.checked_snapshot(self.tokenizer)
        # The past record still exists; its existence never grants future use.
        self.assertIsInstance(old.contract_raw, bytes)
        self.observations['fresh_check_rejected_actual_drift'] = True

    def test_contract_copy_has_no_mutable_alias(self):
        observed = snapshot_api.checked_snapshot(self.tokenizer)
        expected = observed.contract()
        changed = observed.contract()
        changed.clear()
        self.assertEqual(observed.contract(), expected)
        fresh = snapshot_api.checked_snapshot(self.tokenizer)
        self.assertEqual(fresh.contract(), expected)
        self.assertEqual(fresh.contract_raw, observed.contract_raw)

    def test_exact_type_rejects_unrelated_and_subclass(self):
        class Derived(v3.CapturedTokenizerV3):
            pass
        for candidate in (None, object(), object.__new__(Derived)):
            with self.subTest(kind=type(candidate).__name__):
                with self.assertRaisesRegex(ValueError, 'TOKENIZER_SNAPSHOT_V1_EXACT_V3_TYPE'):
                    snapshot_api.checked_snapshot(candidate)

    def test_snapshot_fields_are_frozen(self):
        observed = snapshot_api.checked_snapshot(self.tokenizer)
        with self.assertRaises(FrozenInstanceError):
            observed.state_hash = 'changed'
        with self.assertRaises(FrozenInstanceError):
            observed.contract_raw = b'{}'

    def test_fixed_encoding_and_complete_state_stay_equal(self):
        before = self.tokenizer.state()
        first = snapshot_api.checked_snapshot(self.tokenizer)
        ids = self.tokenizer.encode('alpha beta gamma alpha')
        self.assertEqual(ids, [3, 4, 5, 3])
        decoded = self.tokenizer.decode(ids)
        self.assertEqual(decoded, 'alpha beta gamma alpha')
        self.assertEqual(self.tokenizer.render_chat([
            {'role': 'user', 'content': 'alpha beta'}]), 'alpha beta')
        second = snapshot_api.checked_snapshot(self.tokenizer)
        self.assertEqual(self.tokenizer.state(), before)
        self.assertEqual(second, first)
        self.observations['fixed_encoding'] = {'ids': ids, 'decoded': decoded,
            'complete_state_equal': True, 'snapshots_equal': True}


if __name__ == '__main__':
    unittest.main(verbosity=2)
