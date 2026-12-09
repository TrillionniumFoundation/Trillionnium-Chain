"""Execute the complete actual original View/native contribution gate."""
from __future__ import annotations
import os,shutil,tempfile,unittest
from pathlib import Path

class ModelContributionOwnerTests(unittest.TestCase):
    def test_complete_original_view_and_two_native_backends(self):
        from hia.platform.model_contribution_owner.qualify import qualify
        configured=os.environ.get("TRNM_HIA_MODEL_CONTRIBUTION_ARTIFACT_DIR")
        temporary=None
        if configured:output=Path(configured).absolute()
        else:
            temporary=Path(tempfile.mkdtemp(prefix="trnm-model-contribution-"))
            output=temporary/"qualification"
        target=output.parent/(output.name+"-cargo-target")
        passed=False
        try:
            report=qualify(output,target)
            self.assertEqual(report["status"],"PASS",report.get("primary_error"))
            self.assertEqual(report["source_after"]["status"],"PASS")
            self.assertEqual(report["histories"],528)
            self.assertEqual(report["model_queries"],327)
            self.assertEqual(report["model_admissions"],171)
            self.assertEqual(report["candidate_stages"],382)
            self.assertEqual(report["evidence_stages"],238)
            self.assertEqual(report["contribution_stages"],228)
            self.assertEqual(report["producer_cases"],21)
            self.assertEqual(report["evidence_producer_cases"],26)
            self.assertEqual(report["positive_gain_producers"],5)
            self.assertEqual(report["actual_original_private_probes"],92)
            controls=report["kernel_controls"]
            self.assertEqual(controls["cases_per_backend"],337)
            self.assertEqual(controls["prior_model_cases"],231)
            self.assertEqual(controls["actual_original_complete_contributions"],92)
            self.assertEqual(controls["new_shape_or_refusal_cases"],14)
            self.assertEqual({row["backend"] for row in controls["backends"]},{"direct","selfhost"})
            self.assertTrue(controls["complete_canonical_frozen_plans_compared"])
            self.assertTrue(controls["all_result_descriptor_bytes_compared"])
            self.assertTrue(controls["private_scratch_regions_checked"])
            self.assertEqual(report["integrity_controls"]["tests"],5)
            self.assertEqual(report["integrity_controls"]["status"],"PASS")
            self.assertEqual(report["projection_controls"]["unittest_count"],7)
            self.assertEqual(report["projection_controls"]["native_executions"],18)
            self.assertEqual(report["projection_controls"]["status"],"PASS")
            sha=report["shared_sha_controls"]
            self.assertEqual(sha["status"],"PASS")
            self.assertEqual(sha["native_modules"],20)
            self.assertEqual(sha["native_calls"],1444)
            self.assertEqual(len(sha["negative_controls"]),7)
            self.assertEqual(sha["source_after"],"PASS")
            self.assertTrue(sha["complete_backing_bytes_equal"])
            self.assertTrue(sha["partial_trap_writes_compared"])
            literals=report["literal_controls"]
            self.assertEqual(literals["status"],"PASS")
            self.assertEqual(literals["native_modules"],12)
            self.assertEqual(literals["native_calls"],1746)
            self.assertEqual(literals["private_domain_refusals"],30)
            self.assertEqual(literals["source_after"],"PASS")
            self.assertTrue(literals["full_backing_and_partial_trap_writes_equal"])
            self.assertTrue(literals["source_read_order_and_alias_side_effects_equal"])
            compression=report["compressor_controls"]
            self.assertEqual(compression["status"],"PASS")
            self.assertEqual(compression["native_cases"],928)
            self.assertTrue(compression["within_backend_original_complete_observations_equal"])
            self.assertEqual(compression["backend_trap_signals"],{"direct":6,"selfhost":4})
            self.assertEqual(report["image_controls"]["native_refusal_count"],10)
            self.assertEqual(report["image_controls"]["binding_refusal_count"],26)
            adapter=report["root_adapter_controls"]
            self.assertEqual(adapter["status"],"PASS")
            self.assertEqual(adapter["source_after"],"PASS")
            self.assertEqual(adapter["native_calls"],258)
            self.assertEqual(adapter["cases_per_variant"],129)
            self.assertEqual(adapter["short_span_cases"],96)
            self.assertEqual(adapter["expanded_output_cases"],21)
            self.assertEqual(adapter["workspace_boundary_cases"],12)
            self.assertTrue(adapter["complete_backing_bytes_compared"])
            self.assertTrue(adapter["complete_output_tail_unchanged"])
            self.assertTrue(adapter["short_spans_refused_without_memory_changes"])
            self.assertTrue(adapter["original_root_source_unchanged"])
            self.assertFalse(adapter["standalone_kernel_acceptance_changed"])
            self.assertTrue(adapter["actual_adapter_bytes_executed"])
            built=report["native_build"]
            self.assertTrue(built["all_runtime_sources_checked_in_and_regenerated"])
            self.assertEqual(len(built["runtime_sources"]),4)
            self.assertLessEqual(built["executable"]["bytes"],1048576)
            self.assertEqual(built["binding"]["code_graphs"],3)
            self.assertEqual(built["binding"]["immutable_tables"],3)
            for key in ("same_process_private_state_and_view","original_tag24_complete_body",
                        "final_contribution_inserted","actual_evaluation_exclusions_same_view",
                        "public_evaluation_freeze_executed","original_pin_evaluators_called"):
                self.assertTrue(report["scope"][key])
            for key in ("full_tag24_accepted","enabled_pq_evaluator_pinning_executed",
                        "outer_transactional_atomicity","installed_configuration_authority",
                        "whole_node_replacement","whole_ci_pass"):
                self.assertFalse(report["scope"][key])
            passed=True
        finally:
            if temporary is not None:
                if passed:shutil.rmtree(temporary)
                else:print("Retained failed contribution qualification: "+str(temporary),flush=True)
