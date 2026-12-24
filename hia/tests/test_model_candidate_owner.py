"""General discovery runs the full original/native candidate State/View gate."""
from __future__ import annotations
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from hia.platform.model_candidate_owner.qualify import qualify


class ModelCandidateOwner(unittest.TestCase):
    def complete_gate(self, output):
        report=qualify(output)
        self.assertEqual(report['status'],'PASS',report.get('primary_error'))
        self.assertEqual(report['source_after'],{'status':'PASS','errors':[]})
        self.assertEqual(report['histories'],280)
        self.assertEqual(report['commands'],10530)
        self.assertEqual(report['model_queries'],327)
        self.assertEqual(report['model_admissions'],171)
        self.assertEqual(report['candidate_stages'],382)
        self.assertEqual(report['producer_cases'],21)
        self.assertEqual(report['original_build']['status'],'PASS')
        self.assertEqual(report['original_execution']['status'],'PASS')
        self.assertLessEqual(report['native_build']['executable']['bytes'],1048576)
        self.assertEqual(report['emitter_controls']['cases'],5)
        self.assertEqual(report['emitter_controls']['status'],'PASS')
        controls=report['kernel_controls']['backends']
        self.assertEqual({r['backend'] for r in controls},{'direct','selfhost'})
        self.assertTrue(all(r['status']=='PASS' and r['cases']==12 and r['unknown_span_refusals']==8 for r in controls))
        self.assertFalse(report['scope']['full_tag24_accepted'])
        self.assertFalse(report['scope']['outer_transactional_atomicity'])

    def test_complete_original_and_same_private_owner(self):
        retained=os.environ.get('HIA_MODEL_CANDIDATE_OWNER_EVIDENCE')
        if retained:
            output=Path(retained)
            self.assertTrue(output.is_absolute() and output.resolve()==output)
            self.complete_gate(output);return
        with tempfile.TemporaryDirectory(prefix='trnm-model-candidate-') as directory:
            output=Path(directory)/'evidence'
            try:self.complete_gate(output)
            except BaseException:
                failure=Path(tempfile.mkdtemp(prefix='trnm-model-candidate-failure-'))
                if output.exists():
                    shutil.copytree(output,failure/'evidence',ignore=shutil.ignore_patterns('original-src','cargo-target'))
                print('Preserved failed candidate-owner evidence: '+str(failure),file=sys.stderr)
                raise


if __name__=='__main__':unittest.main()
