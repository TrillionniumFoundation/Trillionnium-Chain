"""Actual complete-journal checkpoint equivalence; no successful dependency skip."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.generation_owned_mutation_v22.checkpoint_qualify import qualify


class GenerationCheckpointV22(unittest.TestCase):
    def test_real_original_checkpoints_after_physical_history_changes(self):
        original = os.environ.get('TRNM_V22_ORIGINAL_ROOT')
        if not original:
            raise RuntimeError('TRNM_V22_ORIGINAL_ROOT must name the genuine clean original44741f8 checkout')
        selected = os.environ.get('TRNM_V22_CHECKPOINT_EVIDENCE')
        output = (Path(selected).absolute() if selected else
                  Path(tempfile.mkdtemp(prefix='generation-checkpoint-v22-')) / 'qualification')
        result = qualify(Path(original), output)
        self.assertEqual(result['status'], 'CHECKPOINT_DOMAIN_PASS')
        self.assertEqual(result['actual_native_checkpoint_reads'], 12)
        self.assertEqual(result['actual_valid_checkpoints'], 8)
        self.assertEqual(result['actual_invalid_history_refusals'], 4)
        self.assertEqual(result['actual_same_path_history_changes_observed'], 6)
        self.assertEqual(result['actual_original_checkpoint_calls'], 6)
        self.assertTrue(result['all_native_calls_before_original'])
        self.assertTrue(result['source_interval_unchanged'])
        self.assertTrue(result['original_source_interval_unchanged'])
        self.assertFalse(result['oracle_result_supplied_to_native'])
        self.assertFalse(result['witness_callback_used'])
        self.assertFalse(result['mutation_coordinator_qualified'])


if __name__ == '__main__':
    unittest.main()
