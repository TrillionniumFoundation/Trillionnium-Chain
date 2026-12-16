"""Execute both native persistent mutations and the independent original Node."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.generation_native_mutation_v29.qualify import qualify
from hia.platform.generation_native_mutation_v29.readback import validate


class GenerationNativeMutationV29(unittest.TestCase):
    def test_native_prepare_replay_factory_ownership_and_observed_errors(self):
        original = Path(os.environ['TRNM_V29_ORIGINAL_ROOT']).resolve(strict=True)
        with tempfile.TemporaryDirectory(prefix='trnm-v29-native-') as temporary:
            gate = Path(temporary) / 'qualification'
            result = qualify(original, gate)
            evidence = validate(gate, result, original)
            self.assertEqual(result['status'], 'NATIVE_MUTATION_DOMAIN_PASS')
            self.assertTrue(result['source_interval_unchanged'])
            self.assertTrue(result['original_source_interval_unchanged'])
            self.assertTrue(result['all_native_calls_before_original'])
            self.assertTrue(result['factory_ownership_qualified'])
            self.assertTrue(result['native_mutation_error_cases_qualified'])
            self.assertTrue(result['original_error_differential_qualified'])
            self.assertEqual(evidence['error_census'], result['error_census'])
            self.assertEqual(evidence['all_actual_native_objects_rechecked'], 66)
            self.assertEqual(evidence['all_actual_provider_objects_rechecked'], 6)
            self.assertEqual(evidence['new_native_calls_in_readback'], 0)
            self.assertFalse(result['host_physical_callback_used'])
            self.assertFalse(result['all_error_domains_qualified'])
            self.assertFalse(result['whole_chain_native'])


if __name__ == '__main__':
    unittest.main()
