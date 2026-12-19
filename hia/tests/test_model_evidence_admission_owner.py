"""Run the complete sameheap evidence stage gate, including its native fixtures."""
from __future__ import annotations
import os,shutil,tempfile,unittest
from pathlib import Path

class ModelEvidenceAdmissionOwnerTests(unittest.TestCase):
    def test_complete_original_state_view_and_two_native_backends(self):
        from hia.platform.model_evidence_admission_owner.qualify import qualify
        configured=os.environ.get('TRNM_HIA_MODEL_EVIDENCE_ADMISSION_ARTIFACT_DIR')
        temporary=None
        if configured:output=Path(configured).absolute()
        else:
            temporary=Path(tempfile.mkdtemp(prefix='trnm-model-evidence-admission-'))
            output=temporary/'qualification'
        target=output.parent/(output.name+'-cargo-target')
        passed=False
        try:
            report=qualify(output,target)
            self.assertEqual(report['status'],'PASS',report.get('primary_error'))
            self.assertEqual(report['source_after']['status'],'PASS')
            self.assertEqual(report['histories'],396)
            self.assertEqual(report['model_queries'],327)
            self.assertEqual(report['model_admissions'],171)
            self.assertEqual(report['candidate_stages'],382)
            self.assertEqual(report['evidence_stages'],238)
            self.assertEqual(report['producer_cases'],21)
            self.assertEqual(report['evidence_producer_cases'],26)
            self.assertEqual(report['positive_gain_producers'],5)
            self.assertEqual(report['kernel_controls']['cases_per_backend'],232)
            self.assertEqual({row['backend'] for row in report['kernel_controls']['backends']},{'direct','selfhost'})
            self.assertEqual(report['integrity_controls']['status'],'PASS')
            self.assertEqual(report['integrity_controls']['tests'],5)
            self.assertEqual(report['projection_controls']['status'],'PASS')
            self.assertEqual(report['projection_controls']['unittest_count'],7)
            self.assertEqual(report['projection_controls']['native_executions'],18)
            self.assertTrue(report['native_build']['all_runtime_sources_checked_in_and_regenerated'])
            self.assertEqual(len(report['native_build']['runtime_sources']),5)
            self.assertEqual(report['compressor_controls']['status'],'PASS')
            self.assertEqual(report['compressor_controls']['native_cases'],928)
            self.assertTrue(report['compressor_controls']['direct_selfhost_common_domain_complete_memory_and_status_equal'])
            self.assertEqual(report['compressor_controls']['backend_trap_signals'],{'direct':6,'selfhost':4})
            self.assertTrue(report['compressor_controls']['within_backend_original_complete_observations_equal'])
            self.assertEqual(report['compressor_controls']['direct_alias_refusal_calls'],56)
            self.assertEqual(report['compressor_controls']['selfhost_overlap_core_calls'],56)
            self.assertEqual(report['image_controls']['native_refusal_count'],8)
            self.assertEqual(report['image_controls']['binding_refusal_count'],22)
            self.assertLessEqual(report['native_build']['executable']['bytes'],1048576)
            self.assertFalse(report['scope']['full_tag24_accepted'])
            self.assertFalse(report['scope']['final_contribution_inserted'])
            passed=True
        finally:
            if temporary is not None:
                if passed:shutil.rmtree(temporary)
                else:print('Retained failed evidence-stage qualification: '+str(temporary),flush=True)
