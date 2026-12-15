"""Fresh actual owned readback, persistent requests and genuine original comparison."""
import os,sys,tempfile,unittest
from pathlib import Path
from hia.platform.generation_sqlite_readback_owned_witness_v18.qualify import qualify,COUNTS
class GenerationOwnedWitnessReadbackV18Tests(unittest.TestCase):
    def test_actual_owned_readback_and_persistent_requests(self):
        selected=os.environ.get('HIA_GENERATION_OWNED_WITNESS_V18_EVIDENCE')
        runner=os.environ.get('RUNNER_TEMP')
        output=(Path(selected) if selected else
            Path(runner)/'hia-observations/generation-owned-witness-v18' if runner else
            Path(tempfile.mkdtemp(prefix='trnm-owned-readback-v18-'))/'normal')
        if not output.is_absolute():raise ValueError('Owned-readback evidence must be absolute')
        print('Retained owned readback evidence: '+str(output),file=sys.stderr,flush=True)
        result=qualify(output)
        self.assertEqual(result['status'],'NORMAL_DOMAIN_PASS')
        for group in ('builds','backends','comparisons'):self.assertEqual(set(result[group]),{'selfhost','direct'})
        for key,value in COUNTS.items():self.assertEqual(result[key],value,key)
        mapping=result['predecessor_normal_case_mapping']
        self.assertEqual(len(mapping['actual_original_v11_cases']),7)
        self.assertEqual(len(mapping['actual_current_v14_counterparts']),14)
        self.assertEqual(mapping['unobserved_predecessor_normal_cases'],[])
        self.assertFalse(mapping['count_only_correspondence_used'])
        for flag in ('fresh_native_builds','actual_native_owned_composition',
            'predecessor_hia_sources_preserved','all_native_readbacks_before_original_readback_oracle',
            'native_request_pair_before_its_original_comparison','complete_checkpoint_and_readback_fields_equal',
            'explicit_predecessor_normal_case_mapping_verified','raw_execution_streams_unchanged',
            'native_pq_calls_bound_inside_same_image','source_interval_unchanged','original_source_interval_unchanged'):
            self.assertTrue(result[flag],flag)
        self.assertTrue(result['source_pair']['original_guard_loaded_from_its_actual_root'])
        self.assertFalse(result['source_pair']['original_root_globals_overridden'])
        for flag in ('previous_native_images_reused','previous_results_reused','inaccessible_cloud_draft_recovered',
            'original_reference_or_test_policy_modified','original_oracle_results_supplied_to_native',
            'runtime_c_carrier','host_business_decision_proxy','host_crypto_callback_used',
            'external_authenticated_current_provider','production_activation','whole_chain_native',
            'full_original_constructor_retired','external_independent_administration_qualified',
            'all_error_equivalence','inherited_deadline_profile_qualified','late_receipt_timing_experiment',
            'new_durable_successor_created_by_native_composition','original_mutation_or_creation_retired',
            'production_authority_pins','cold_historical_cas_retry_accepted'):
            self.assertFalse(result[flag],flag)
if __name__=='__main__':unittest.main()
