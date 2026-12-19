"""Required complete original/native successor-policy qualification."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class RootV3Policy(unittest.TestCase):
    def test_original_all_successor_policies_shared_budget_and_atomic_commit(self):
        supplied = os.environ.get('TRNM_HIA_ROOT_V3_POLICY_OUTPUT')
        output = (Path(tempfile.mkdtemp(prefix='trnm-hia-root-v3-policy-')) / 'observations'
                  if supplied is None else Path(supplied))
        self.assertTrue(output.is_absolute(), 'Policy evidence output must be absolute')
        output.mkdir(mode=0o700)
        repository = Path(__file__).resolve().parents[2]
        with (output / 'qualification.stdout.raw').open('xb') as stdout, (output / 'qualification.stderr.raw').open('xb') as stderr:
            result = subprocess.run(
                [sys.executable, '-B', '-m', 'hia.platform.root_v3.qualify_policy', '--output', str(output / 'qualification')],
                cwd=repository, stdout=stdout, stderr=stderr, timeout=1200, check=False)
        self.assertEqual(result.returncode, 0, f'Policy comparison: complete evidence retained in {output}')
        report = json.loads((output / 'qualification/report.json').read_text())
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['semantic_status'], 'PASS')
        self.assertEqual(report['physical_control_status'], 'PASS')
        self.assertEqual(report['source_after']['status'], 'PASS')
        self.assertFalse(report['mechanical_carrier']['runtime_assembler_or_loader'])
        result = report['policy']
        self.assertEqual(result['successful_original_native_policy_applies'],
                         ['Rotate', 'Rotate', 'PolicyChange', 'Recover'])
        self.assertEqual(result['successful_original_native_normal_applies'], 3)
        self.assertEqual(result['successful_original_native_revoke_applies'], 1)
        self.assertEqual(result['actual_original_signatures'], 56)
        self.assertEqual(result['final_generation'], 4)
        self.assertEqual(result['final_revocation_count'], 1)
        self.assertEqual(result['scope'], 'functional-and-boundaries')
        self.assertGreater(result['boundary_cases'], 0)
        self.assertFalse(result['private_keys_retained'])
        self.assertTrue(result['comparison']['all_equal'])
        self.assertFalse(result['comparison']['cleanup_errors'])
        self.assertTrue(report['independent_stream_readback']['semantic_fields_equal'])
        self.assertEqual(report['independent_stream_readback']['excluded_comparison_fields'], ['live_blocks'])
        self.assertEqual(report['independent_stream_readback']['native_terminal_live_blocks'], 0)
        self.assertEqual(len(report['final_checkpoint_controls']), 2)
        self.assertTrue(all(row['status'] == 'PASS' and row['actual_monotonic_calls'] == 25
                            and row['actual_readonly_arithmetic_frames'] == 10
                            for row in report['final_checkpoint_controls']))
        self.assertTrue(report['original_build']['actual_original_root_state_policy_apply'])
        self.assertTrue(report['original_build']['actual_original_root_state_normal_apply'])
        self.assertTrue(report['original_build']['actual_original_root_state_revoke_apply'])
        self.assertTrue(report['original_build']['actual_original_root_state_check_current'])
        self.assertEqual(set(report['actions_exercised']), {'Normal', 'Revoke', 'Rotate', 'Recover', 'PolicyChange'})
        self.assertFalse(report['caller_supplied_state_or_crypto_result'])
        self.assertFalse(report['trusted_current_root_authority'])
        self.assertFalse(report['production_activation'])


if __name__ == '__main__':
    unittest.main()
