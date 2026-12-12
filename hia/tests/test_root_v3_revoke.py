"""Actual original/native Revoke state transitions and required final-clock controls."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class RootV3Revoke(unittest.TestCase):
    def test_original_revoke_actual_quorum_retained_intents_and_atomic_refusal(self):
        supplied = os.environ.get('TRNM_HIA_ROOT_V3_REVOKE_OUTPUT')
        output = (Path(tempfile.mkdtemp(prefix='trnm-hia-root-v3-revoke-')) / 'observations'
                  if supplied is None else Path(supplied))
        self.assertTrue(output.is_absolute(), 'Revoke evidence output must be absolute')
        output.mkdir(mode=0o700)
        repository = Path(__file__).resolve().parents[2]
        with (output / 'qualification.stdout.raw').open('xb') as stdout, (output / 'qualification.stderr.raw').open('xb') as stderr:
            result = subprocess.run(
                [sys.executable, '-B', '-m', 'hia.platform.root_v3.qualify_revoke', '--output', str(output / 'qualification')],
                cwd=repository, stdout=stdout, stderr=stderr, timeout=900, check=False)
        self.assertEqual(result.returncode, 0, f'Revoke comparison: complete evidence retained in {output}')
        report = json.loads((output / 'qualification/report.json').read_text())
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['semantic_status'], 'PASS')
        self.assertEqual(report['physical_control_status'], 'PASS')
        self.assertEqual(report['source_after']['status'], 'PASS')
        self.assertFalse(report['mechanical_carrier']['runtime_assembler_or_loader'])
        result = report['revoke']
        self.assertEqual(result['successful_original_native_revoke_applies'], 4)
        self.assertEqual(result['successful_original_native_normal_applies'], 3)
        self.assertEqual(result['actual_original_signatures'], 28)
        self.assertEqual(result['maximum_actual_revoke_batch'], 6)
        self.assertEqual(result['final_revoked_key_count'], 6)
        self.assertEqual(result['revocation_insertion_positions'], ['first', 'last', 'middle'])
        self.assertFalse(result['private_keys_retained'])
        self.assertTrue(result['comparison']['all_equal'])
        self.assertFalse(result['comparison']['cleanup_errors'])
        self.assertTrue(report['independent_stream_readback']['semantic_fields_equal'])
        self.assertEqual(report['independent_stream_readback']['excluded_comparison_fields'], ['live_blocks'])
        self.assertEqual(report['independent_stream_readback']['native_terminal_live_blocks'], 0)
        self.assertEqual(len(report['final_checkpoint_controls']), 2)
        self.assertTrue(all(row['status'] == 'PASS' and row['actual_monotonic_calls'] == 12
                            and row['actual_readonly_arithmetic_frames'] == 4
                            for row in report['final_checkpoint_controls']))
        self.assertTrue(report['original_build']['actual_original_root_state_revoke_apply'])
        self.assertTrue(report['original_build']['actual_original_root_state_normal_apply'])
        self.assertTrue(report['original_build']['actual_original_root_state_check_current'])
        self.assertTrue(report['normal_and_revoke_implemented'])
        self.assertFalse(report['successor_actions_exercised'])
        self.assertFalse(report['caller_supplied_state_or_crypto_result'])
        self.assertFalse(report['trusted_current_root_authority'])
        self.assertFalse(report['production_activation'])


if __name__ == '__main__':
    unittest.main()
