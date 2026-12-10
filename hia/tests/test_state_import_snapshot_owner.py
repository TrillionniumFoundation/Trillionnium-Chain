"""Actual custody, held-WAL and full streamed-row gates; five controls remain."""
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
        self.assertEqual(report['status'],'SCOPED_CONTROLS_PASS',f"{output}: {report['failure']}")
        self.assertEqual(report['schema'],'trnm.snapshot-private-custody-qualification.v3')
        self.assertEqual(report['semantic_status'],'PASS')
        self.assertEqual(report['held_wal_status'],'PASS')
        self.assertEqual(report['existing_stream_status'],'PASS')
        self.assertEqual(report['source_after']['status'],'PASS')
        self.assertEqual(len(report['public_custody']['controls']),12)
        self.assertEqual(report['public_custody']['native_public_calls'],132)
        self.assertEqual(len(report['public_custody']['original_calls']),21)
        self.assertEqual(report['strict_qualification']['status'],'FAIL')
        self.assertEqual(report['strict_qualification']['missing_required_controls'],[
            'native-arena-relocation','native-allocation-failure','late-sqlite-failure',
            'guarded-carrier-lifetimes','negative-source-integrity'])
        controls={row['id']:row['status'] for row in report['strict_qualification']['controls']}
        self.assertEqual(controls['public-custody'],'PASS')
        self.assertEqual(controls['held-wal-interleave'],'PASS')
        self.assertEqual(controls['existing-stream-full-gate'],'PASS')
        stream=report['existing_stream_full_gate']
        self.assertEqual(stream['status'],'PASS')
        self.assertEqual(stream['semantic_status'],'PASS')
        self.assertEqual(stream['physical_status'],'PASS')
        self.assertEqual(stream['source_after']['status'],'PASS')
        self.assertEqual(stream['controls_total'],10)
        self.assertEqual(len(stream['oracle_cases']),22)
        self.assertEqual(len(stream['sqlite_cases']),3)
        self.assertEqual(report['stream_source_after'],stream['build']['source_inputs'])
        self.assertEqual(report['stream_artifacts_after']['owner.elf'],stream['build']['executable'])
        for case in stream['sqlite_cases']:
            self.assertEqual(case['provider_artifact'],report['native_build']['artifacts']['provider.so']['sha256'])
        self.assertFalse(stream['single_production_snapshot_owner'])
        self.assertFalse(stream['full_100m_capacity_executed'])
        wal=report['held_wal'];worker=wal['worker'];process=wal['worker_process']
        self.assertEqual(wal['status'],'HELD_WAL_PASS')
        self.assertIsNone(wal['failure'])
        self.assertIsNone(wal['source_error'])
        self.assertEqual(process['leader_exit_code'],0)
        self.assertTrue(process['owned_group_absent'])
        self.assertFalse(process['timed_out'])
        self.assertEqual(process['stderr']['bytes'],0)
        self.assertEqual(worker['status'],'HELD_WAL_PASS')
        self.assertTrue(worker['source_equal'])
        self.assertEqual(worker['predecessor_complete_rows'],6)
        self.assertEqual(worker['successor_complete_rows'],5)
        self.assertEqual(worker['native_public_calls'],15)
        self.assertEqual(len(worker['original_calls']),5)
        self.assertLessEqual(worker['pause']['reached_ns'],worker['writer_completed_ns'])
        self.assertLessEqual(worker['writer_completed_ns'],worker['release_ns'])
        self.assertLessEqual(worker['release_ns'],worker['pause']['resumed_ns'])
        self.assertEqual(worker['production_library'],report['native_build']['artifacts']['state-import-snapshot.so'])
        self.assertEqual(worker['exact_production_objects'],{name:report['native_build']['artifacts'][name]
            for name in ('snapshot-driver-public.o','coordinator-named.o','rows-named.o')})
        for key in ('full_snapshot_qualification','full_qualification_passed','physical_qualified',
                    'production_node_qualified','rust_retirement_authorized','original_stream_full_gate_replaced',
                    'source_finality_verified','application_root_recomputed','full_100m_capacity_executed'):
            self.assertFalse(report[key],key)


    def test_held_wal_execution_failure_cannot_admit_public_semantics(self):
        from unittest import mock
        supplied=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_OUTPUT')
        output=(Path(supplied)/'negative-held-wal-denied' if supplied else
                Path(tempfile.mkdtemp(prefix='trnm-native-snapshot-denied-'))/'qualification')
        # Keep this negative run inside the configured always-retained artifact.
        output.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        # This is an explicit negative gate test, never successful WAL evidence.
        # Production objects, provider and public custody still execute for real.
        with mock.patch('hia.platform.state_import_snapshot.qualification.wal_qualification.qualify',
                side_effect=RuntimeError('held-WAL execution explicitly denied by negative gate test')) as held:
            report=qualify(output,provider_directory=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_PROVIDER'))
        held.assert_called_once_with(output/'native',output/'held-wal',
            output/'original/snapshot-owner',output/'original-reference.json')
        self.assertEqual(report['status'],'FAIL')
        self.assertEqual(report['semantic_status'],'PASS')
        self.assertEqual(report['held_wal_status'],'FAIL')
        self.assertEqual(report['existing_stream_status'],'NOT_EXECUTED')
        self.assertIsNone(report['existing_stream_full_gate'])
        self.assertIn('held-WAL execution explicitly denied',report['failure'])
        self.assertEqual(report['source_after']['status'],'PASS')
        self.assertEqual(report['public_custody']['status'],'SEMANTIC_PASS')
        self.assertEqual(report['public_custody']['native_public_calls'],132)
        self.assertEqual(len(report['public_custody']['original_calls']),21)
        self.assertIsNone(report['held_wal'])
        self.assertEqual(report['strict_qualification']['status'],'FAIL')
        controls={row['id']:row['status'] for row in report['strict_qualification']['controls']}
        self.assertEqual(controls,{'public-custody':'PASS','held-wal-interleave':'FAIL',
            'native-arena-relocation':'NOT_EXECUTED','native-allocation-failure':'NOT_EXECUTED',
            'late-sqlite-failure':'NOT_EXECUTED','guarded-carrier-lifetimes':'NOT_EXECUTED',
            'negative-source-integrity':'NOT_EXECUTED','existing-stream-full-gate':'NOT_EXECUTED'})
        self.assertEqual(len(report['strict_qualification']['missing_required_controls']),7)
        for key in ('full_snapshot_qualification','full_qualification_passed','physical_qualified',
                    'production_node_qualified','rust_retirement_authorized','original_stream_full_gate_replaced'):
            self.assertFalse(report[key],key)


    def test_existing_stream_gate_failure_cannot_admit_snapshot_controls(self):
        from unittest import mock
        supplied=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_OUTPUT')
        output=(Path(supplied)/'negative-stream-gate-denied' if supplied else
                Path(tempfile.mkdtemp(prefix='trnm-native-stream-denied-'))/'qualification')
        output.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with mock.patch('hia.platform.state_import_row_stream.qualify.qualify',
                side_effect=RuntimeError('full streamed-row execution explicitly denied by negative gate test')) as stream:
            report=qualify(output,provider_directory=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_PROVIDER'))
        self.assertEqual(stream.call_count,1)
        self.assertEqual(stream.call_args.args,(output/'existing-stream-full-gate',))
        self.assertEqual(Path(stream.call_args.kwargs['provider_directory']).absolute(),
            Path(report['native_build']['provider_build']).parent)
        self.assertEqual(report['status'],'FAIL')
        self.assertEqual(report['semantic_status'],'PASS')
        self.assertEqual(report['held_wal_status'],'PASS')
        self.assertEqual(report['held_wal']['status'],'HELD_WAL_PASS')
        self.assertEqual(report['existing_stream_status'],'FAIL')
        self.assertIn('full streamed-row execution explicitly denied',report['failure'])
        self.assertIsNone(report['existing_stream_full_gate'])
        self.assertEqual(report['source_after']['status'],'PASS')
        self.assertEqual(report['strict_qualification']['status'],'FAIL')
        controls={row['id']:row['status'] for row in report['strict_qualification']['controls']}
        self.assertEqual(controls,{'public-custody':'PASS','held-wal-interleave':'PASS',
            'native-arena-relocation':'NOT_EXECUTED','native-allocation-failure':'NOT_EXECUTED',
            'late-sqlite-failure':'NOT_EXECUTED','guarded-carrier-lifetimes':'NOT_EXECUTED',
            'negative-source-integrity':'NOT_EXECUTED','existing-stream-full-gate':'FAIL'})
        self.assertEqual(len(report['strict_qualification']['missing_required_controls']),6)
        for key in ('full_snapshot_qualification','full_qualification_passed','physical_qualified',
                    'production_node_qualified','rust_retirement_authorized','original_stream_full_gate_replaced'):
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
