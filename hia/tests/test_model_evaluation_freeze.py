"""General discovery executes the complete original/direct/selfhost freeze gate."""
from __future__ import annotations
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from hia.platform.model_evaluation_freeze.qualify import qualify


class ModelEvaluationFreeze(unittest.TestCase):
    def check_complete_gate(self, output):
        # A fresh output owns its own Cargo target by default. No previously
        # produced report, cached oracle result or mocked function is admitted.
        report = qualify(output)
        self.assertEqual(report['status'], 'PASS', report.get('primary_error'))
        self.assertEqual(report['source_after'], {'status': 'PASS', 'errors': []})
        self.assertEqual(report['original_cases'], 210)
        self.assertEqual(report['native_comparisons'], 420)
        self.assertEqual(set(report['native_builds']), {'direct', 'selfhost'})
        original = report['original']
        self.assertEqual(original['status'], 'PASS')
        self.assertEqual(original['source_after'], {'status': 'PASS', 'errors': []})
        self.assertEqual(len(original['observations']), 210)
        self.assertTrue(all(row['actual_original_public_freeze'] for row in original['observations']))
        controls = [row for row in report['comparisons']
                    if row['name'] == 'framing-and-capacity-controls']
        self.assertEqual({row['backend'] for row in controls}, {'direct', 'selfhost'})
        self.assertEqual(len(controls), 2)
        self.assertTrue(all(row['status'] == 'PASS' and row['cases'] == 21 for row in controls))

    def test_complete_original_public_freeze_and_both_native_emitters(self):
        retained = os.environ.get('HIA_MODEL_EVALUATION_FREEZE_EVIDENCE')
        if retained:
            output = Path(retained)
            self.assertTrue(output.is_absolute() and output.resolve() == output,
                            'Evidence path must be absolute, real and fresh')
            self.check_complete_gate(output)
            return
        with tempfile.TemporaryDirectory(prefix='trnm-model-evaluation-freeze-') as directory:
            output = Path(directory)/'evidence'
            try:
                self.check_complete_gate(output)
            except BaseException:
                # Preserve actual failed streams/reports and retained native and
                # original reference binaries, without copying the reconstructible
                # full original source and Cargo cache before temp cleanup.
                retained_failure = Path(tempfile.mkdtemp(prefix='trnm-model-freeze-failure-'))
                if output.exists():
                    shutil.copytree(output, retained_failure/'evidence',
                        ignore=shutil.ignore_patterns('original-src', 'cargo-target'))
                print('Preserved failed model freeze evidence: '+str(retained_failure), file=sys.stderr)
                raise


if __name__ == '__main__': unittest.main()
