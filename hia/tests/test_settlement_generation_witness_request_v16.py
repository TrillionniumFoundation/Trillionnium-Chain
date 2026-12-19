"""Real native request, inherited deadlines and late receipts against original Rust."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from hia.platform.generation_witness_request_v16.qualify import qualify

class GenerationWitnessRequestV16Tests(unittest.TestCase):
    def test_real_request_and_original_deadline_rules(self):
        selected=os.environ.get('HIA_GENERATION_WITNESS_REQUEST_V16_EVIDENCE')
        output=Path(selected) if selected else Path(tempfile.mkdtemp(prefix='trnm-witness-request-v16-'))/'normal'
        if not output.is_absolute():
            raise ValueError('HIA_GENERATION_WITNESS_REQUEST_V16_EVIDENCE must be absolute')
        print('Retained Witness request v16 evidence: '+str(output),file=sys.stderr,flush=True)
        proof=qualify(output)
        self.assertEqual(proof['status'],'NORMAL_AND_DEADLINE_DOMAIN_PASS')
        self.assertEqual(set(proof['backends']),{'selfhost','direct'})
        actual=proof['actual']
        for name,want in (('cases_per_profile',26),('native_calls',52),
                          ('actual_service_exchanges',48),('actual_late_complete_receipts',6)):
            self.assertEqual(actual[name],want,name)
        for name in ('original_implementation_unchanged','forbid_unsafe_unchanged',
                     'original_and_native_separate_processes'):
            self.assertTrue(actual[name],name)
        self.assertTrue(proof['source_unchanged'])
        for name in ('whole_chain_native','all_error_domains_qualified','authenticated_constructor_retired',
                     'independent_administration_qualified','runtime_c_carrier','production_activation',
                     'unchanged_release_tree_claim'):
            self.assertFalse(proof[name],name)

if __name__=='__main__':unittest.main()
