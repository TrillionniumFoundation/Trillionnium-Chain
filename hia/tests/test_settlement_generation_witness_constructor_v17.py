"""Fresh owned HIA construction and actual Current/advance service comparison."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from hia.platform.generation_witness_constructor_v17.qualify import qualify

class GenerationWitnessConstructorV17Tests(unittest.TestCase):
    def test_actual_owned_native_constructor_and_service(self):
        selected=os.environ.get('HIA_GENERATION_WITNESS_CONSTRUCTOR_V17_EVIDENCE')
        runner=os.environ.get('RUNNER_TEMP')
        output=(Path(selected) if selected else
                Path(runner)/'hia-observations/generation-witness-constructor-v17' if runner else
                Path(tempfile.mkdtemp(prefix='trnm-witness-constructor-v17-'))/'normal')
        if not output.is_absolute():raise ValueError('Owned-constructor evidence must be absolute')
        print('Retained owned-constructor evidence: '+str(output),file=sys.stderr,flush=True)
        result=qualify(output)
        self.assertEqual(result['status'],'NORMAL_DOMAIN_PASS')
        self.assertEqual(result['source_layout'],'repository')
        for group in ('builds','backends','comparisons'):self.assertEqual(set(result[group]),{'selfhost','direct'})
        for key,wanted in (
            ('actual_native_current_calls',14),('actual_native_advance_calls',6),
            ('actual_native_hia_calls',174),('actual_native_crypto_effects',40),
            ('actual_native_physical_callback_calls',114),('actual_native_owner_context_closes',6),
            ('actual_original_public_current_calls',7),('actual_original_public_advance_calls',3),
            ('actual_service_exchanges',33),('actual_cold_witness_reopens',3)):
            self.assertEqual(result[key],wanted,key)
        for key in ('fresh_native_builds','qualified_hia_programs_preserved',
                    'actual_native_constructor_and_provider_composition','qualified_service_observer_unchanged',
                    'all_native_calls_before_original_acceptance','complete_checkpoint_and_durable_state_equal',
                    'native_pq_calls_bound_inside_same_image','source_interval_unchanged',
                    'original_source_interval_unchanged'):
            self.assertTrue(result[key],key)
        self.assertTrue(result['source_pair']['original_guard_loaded_from_its_actual_root'])
        self.assertFalse(result['source_pair']['original_root_globals_overridden'])
        for key in ('previous_native_images_reused','previous_results_reused',
                    'original_reference_or_test_policy_modified','original_oracle_results_supplied_to_native',
                    'runtime_c_carrier','host_business_decision_proxy','host_crypto_callback_used',
                    'whole_chain_native','full_original_constructor_retired','production_activation',
                    'external_independent_administration_qualified','all_error_equivalence',
                    'inherited_deadline_profile_qualified','late_receipt_timing_experiment','production_authority_pins'):
            self.assertFalse(result[key],key)

if __name__=='__main__':unittest.main()
