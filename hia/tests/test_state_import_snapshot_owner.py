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


class SnapshotCheckedDelegateBinding(unittest.TestCase):
    def test_current_checked_entry_is_an_exact_renamed_delegate(self):
        from hia.platform.state_import_snapshot import build
        build.Build.bind_checked_entry(object.__new__(build.Build))

    def test_stale_source_pin_and_changed_delegate_are_refused(self):
        import json
        from unittest import mock
        from hia.platform.state_import_snapshot import build
        with tempfile.TemporaryDirectory(prefix='trnm-snapshot-binding-') as directory:
            root=Path(directory)
            here=root/'hia/platform/state_import_snapshot'
            source=root/'hia/platform/state_import_sqlite/checked_digest_scan.hepta'
            here.mkdir(parents=True)
            source.parent.mkdir(parents=True)
            source.write_bytes((build.ROOT/'hia/platform/state_import_sqlite/checked_digest_scan.hepta').read_bytes())
            for name in ('checked_scan.hepta','checked_scan_binding.json'):
                (here/name).write_bytes((build.HERE/name).read_bytes())
            old_pin=json.loads((here/'checked_scan_binding.json').read_text())
            old_pin.update(original_bytes=3758,
                original_sha256='4342098143c5531d8951ea330ea7f3886db8d1133552fd4e5677879e4dc1cecb')
            changes=(
                (source,source.read_bytes()+b'\n','Original checked SQLite entry changed'),
                (here/'checked_scan_binding.json',json.dumps(old_pin).encode(),
                 'Original checked SQLite entry changed'),
                (here/'checked_scan.hepta',(here/'checked_scan.hepta').read_bytes().replace(
                    b'branch enough_input classify_request(sr,sm,skip) refuse()',
                    b'branch enough_input check_first(sr,sm,skip) refuse()',1),
                 'Checked SQLite body differs beyond helper declaration'),
            )
            with mock.patch.multiple(build,ROOT=root,HERE=here):
                witness=object.__new__(build.Build)
                build.Build.bind_checked_entry(witness)
                for path,changed,message in changes:
                    original=path.read_bytes()
                    self.assertNotEqual(changed,original)
                    try:
                        path.write_bytes(changed)
                        with self.subTest(path=path.name),self.assertRaisesRegex(ValueError,message):
                            build.Build.bind_checked_entry(witness)
                    finally:
                        path.write_bytes(original)
                    build.Build.bind_checked_entry(witness)

if __name__=='__main__':unittest.main()
