"""Scoped single-process snapshot custody; mandatory full resource gates remain."""
import os
from pathlib import Path
import tempfile
import unittest
from hia.platform.state_import_snapshot.qualify import qualify

class StateImportSnapshotOwner(unittest.TestCase):
    def test_actual_original_complete_rows_and_opaque_snapshot_custody(self):
        supplied=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_OUTPUT')
        output=Path(supplied) if supplied else Path(tempfile.mkdtemp(prefix='trnm-native-snapshot-'))/'qualification'
        report=qualify(output,provider_directory=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_PROVIDER'))
        self.assertEqual(report['status'],'SEMANTIC_PASS',f"{output}: {report['failure']}")
        self.assertEqual(report['source_after']['status'],'PASS')
        self.assertEqual(len(report['public_custody']['controls']),12)
        self.assertEqual(report['public_custody']['native_public_calls'],132)
        self.assertEqual(len(report['public_custody']['original_calls']),21)
        self.assertEqual(report['strict_qualification']['status'],'FAIL')
        self.assertEqual(len(report['strict_qualification']['missing_required_controls']),7)
        for key in ('full_snapshot_qualification','full_qualification_passed','physical_qualified',
                    'production_node_qualified','rust_retirement_authorized','original_stream_full_gate_replaced',
                    'source_finality_verified','application_root_recomputed','full_100m_capacity_executed'):
            self.assertFalse(report[key],key)

if __name__=='__main__':unittest.main()
