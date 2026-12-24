"""Real native constructor ownership and retained-close recovery."""
import os
import tempfile
import unittest
from pathlib import Path
from hia.platform.generation_sqlite_readback_recoverable_owner_v20.qualify import qualify


class RecoverableGenerationOwnerV20Tests(unittest.TestCase):
    def test_reachable_cleanup_and_original_rejection_order(self):
        selected = os.environ.get('HIA_GENERATION_RECOVERABLE_OWNER_V20_EVIDENCE')
        output = Path(selected) if selected else Path(tempfile.mkdtemp(prefix='trnm-v20-')) / 'ownership'
        result = qualify(output)
        self.assertEqual(result['status'], 'OWNERSHIP_DOMAIN_PASS')
        self.assertEqual(set(result['backends']), {'selfhost', 'direct'})
        self.assertTrue(result['unchanged_predecessor_sources'])
        self.assertTrue(result['production_images_exclude_fault_wrapper'])
        self.assertTrue(result['constructor_error_priority_preserved'])
        self.assertTrue(result['retained_constructor_handle_recovered'])
        self.assertFalse(result['all_error_domains_qualified'])
        self.assertFalse(result['whole_chain_native'])


if __name__ == '__main__':
    unittest.main()
