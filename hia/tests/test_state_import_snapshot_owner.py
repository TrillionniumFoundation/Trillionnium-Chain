"""Five full controls plus mandatory partial SQLite cases; strict remains open."""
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
        self.assertEqual(report['schema'],'trnm.snapshot-private-custody-qualification.v5')
        self.assertEqual(report['semantic_status'],'PASS')
        self.assertEqual(report['held_wal_status'],'PASS')
        self.assertEqual(report['existing_stream_status'],'PASS')
        self.assertEqual(report['source_after']['status'],'PASS')
        self.assertEqual(len(report['public_custody']['controls']),12)
        self.assertEqual(report['public_custody']['native_public_calls'],132)
        self.assertEqual(len(report['public_custody']['original_calls']),21)
        self.assertEqual(report['strict_qualification']['status'],'FAIL')
        self.assertEqual(report['strict_qualification']['missing_required_controls'],[
            'late-sqlite-failure','guarded-carrier-lifetimes','negative-source-integrity'])
        controls={row['id']:row['status'] for row in report['strict_qualification']['controls']}
        self.assertEqual(controls['public-custody'],'PASS')
        self.assertEqual(controls['held-wal-interleave'],'PASS')
        self.assertEqual(controls['existing-stream-full-gate'],'PASS')
        self.assertEqual(report['native_arena_status'],'PASS')
        self.assertEqual(report['native_allocation_status'],'PASS')
        self.assertEqual(report['physical_status'],'SCOPED_SNAPSHOT_ARENA_AND_ALLOCATION_PASS')
        self.assertEqual(report['physical_source_before'],report['physical_source_after'])
        self.assertTrue(report['physical_source_before'])
        self.assertEqual(controls['native-arena-relocation'],'PASS')
        self.assertEqual(controls['native-allocation-failure'],'PASS')
        arena=report['native_arena'];observation=arena['worker']
        self.assertEqual(arena['status'],'ARENA_RELOCATION_PASS')
        self.assertTrue(arena['strict_control_admitted'])
        self.assertIsNone(arena['failure'])
        self.assertIsNone(arena['source_error'])
        self.assertEqual(observation['complete_original_rows'],6)
        self.assertEqual(observation['maximum_original_value_bytes'],16777216)
        self.assertEqual(observation['native_public_calls'],11)
        self.assertEqual(len(observation['original_calls']),3)
        self.assertGreater(observation['pending_owner_observations'],0)
        self.assertEqual(observation['nonzero_pending_owner_observations_at_growth'],0)
        self.assertEqual(len(observation['relocations']),5)
        self.assertEqual(len(arena['kernel_confirmed_relocations']),5)
        self.assertEqual({row['region'] for row in observation['relocations']},{'heap','output'})
        self.assertEqual(arena['pending_growth_invariant']['strict_requirement_unchanged'],
            'Observe actual row mapping relocation with retained pending offsets, preserved SQL continuation and no consumed SQL retry')
        self.assertFalse(arena['pending_growth_invariant']['nonzero_pending_during_relocation_claimed'])
        self.assertTrue(arena['pending_growth_invariant']['no_private_state_mutation'])
        for row in observation['relocations']:
            self.assertNotEqual(row['old_address'],row['new_address'])
            self.assertTrue(row['moved'])
            self.assertTrue(row['retry_verified'])
            self.assertEqual(row['retry_row_call'],row['row_calls']+1)
            self.assertEqual(row['mapping_before'],row['mapping_after_prefix'])
            self.assertEqual(row['owner_offsets_before'],row['owner_offsets_after'])
            self.assertEqual(row['sql_before'],row['sql_after'])
        allocation=report['native_allocation']
        self.assertEqual(allocation['status'],'RESOURCE_FAILURE_PASS')
        self.assertIsNone(allocation['failure'])
        self.assertIsNone(allocation['source_error'])
        self.assertFalse(allocation['syscall_return_injection'])
        self.assertEqual(set(allocation['workers']),{'heap','output','result'})
        self.assertEqual(set(allocation['kernel_confirmations']),{'heap','output','result'})
        self.assertEqual(len({row['worker_pid'] for row in allocation['workers'].values()}),3)
        for mode,worker in allocation['workers'].items():
            with self.subTest(actual_allocation_boundary=mode):
                self.assertEqual(worker['status'],'RESOURCE_FAILURE_PASS')
                self.assertTrue(worker['source_equal'])
                self.assertFalse(worker['observer_errors'])
                self.assertTrue(worker['destructor_executed'])
                self.assertEqual(worker['actual_fault']['actual_errno'],12)
                self.assertEqual(worker['actual_fault']['actual_return'],0 if mode=='result' else 18446744073709551615)
                self.assertEqual(worker['actual_fault']['limit_before'],worker['actual_fault']['limit_restored'])
                self.assertFalse(worker['actual_fault']['return_or_errno_replaced'])
                self.assertTrue(worker['actual_fault']['only_own_process_modified'])
                self.assertEqual([row['driver'] for row in worker['public_calls']],
                    [103,104,104] if mode=='heap' else [0,103,104,104])
                self.assertTrue(all(row['result_bytes']==0 for row in worker['public_calls'] if row['driver']))
                self.assertEqual(worker['poison']['dead'],1)
                self.assertEqual(set(worker['poison']['regions']),{'sql-state','sql-work','provider-response','heap','output'})
                self.assertTrue(all(row['all_zero'] for row in worker['poison']['regions'].values()))
                self.assertEqual(worker['post_refusal']['actual_native_call_counts_before'],
                    worker['post_refusal']['actual_native_call_counts_after'])
                self.assertEqual(worker['actual_provider_resets'][0]['actual_released_resources'],2 if mode=='heap' else 0)
                self.assertEqual(worker['production_library'],report['native_build']['artifacts']['state-import-snapshot.so'])
                self.assertEqual(worker['exact_production_objects'],{name:report['native_build']['artifacts'][name]
                    for name in ('snapshot-driver-public.o','coordinator-named.o','rows-named.o')})
                process=allocation['worker_processes'][mode]
                self.assertEqual(process['leader_exit_code'],0)
                self.assertFalse(process['timed_out'])
                self.assertTrue(process['owned_group_absent'])
                self.assertEqual(process['stderr']['bytes'],0)
                self.assertTrue(allocation['kernel_confirmations'][mode]['actual_kernel_failure'])
                self.assertEqual(len(allocation['kernel_confirmations'][mode]['actual_mapping_release']),2)
        self.assertEqual(report['late_sqlite_status'],'SCOPED_RETURN_CHAINS_PASS')
        self.assertEqual(controls['late-sqlite-failure'],'INCOMPLETE')
        late=report['late_sqlite'];proof=late['close_source_proof']
        self.assertEqual(late['status'],'SCOPED_RETURN_CHAINS_PASS')
        self.assertIsNone(late['failure'])
        self.assertIsNone(late['source_error'])
        self.assertTrue(late['source_equal'])
        self.assertFalse(late['strict_control_admitted'])
        self.assertFalse(late['independent_close_failure_observed'])
        self.assertEqual(set(late['cases']),set(late['required_cases']))
        self.assertEqual(len(late['cases']),6)
        self.assertEqual(proof['status'],'SOURCE_BINDING_PASS')
        self.assertEqual(proof['source_before'],proof['source_after'])
        self.assertEqual(proof['sqlite_version_number'],3054001)
        self.assertEqual(proof['actual_provider_library'],report['native_build']['artifacts']['provider.so'])
        self.assertEqual(len(proof['source_excerpts']),20)
        self.assertFalse(proof['strict_control_admitted'])
        self.assertIn('independent-CLOSE-error',late['unobserved_boundaries'])
        self.assertEqual(len(late['negative_evidence_reader']),3)
        for row in late['negative_evidence_reader'].values():
            self.assertEqual(row['status'],'REJECTED')
            self.assertFalse(row['actual_execution_evidence'])
        for key,item in late['cases'].items():
            with self.subTest(actual_sqlite_case=key):
                worker=item['worker'];process=item['process']
                self.assertEqual(worker['status'],'ACTUAL_CASE_PASS')
                self.assertIsNone(worker['failure'])
                self.assertTrue(worker['source_equal'])
                self.assertEqual(process['leader_exit_code'],0)
                self.assertFalse(process['timed_out'])
                self.assertTrue(process['owned_group_absent'])
                self.assertEqual(process['stderr']['bytes'],0)
                self.assertEqual(worker['sqlite']['audit']['live_external_handles_after'],0)
                self.assertFalse(worker['sqlite']['audit']['independent_close_failure_observed'])
                self.assertFalse(worker['sqlite']['audit']['complete_internal_sqlite_call_graph_claimed'])
                self.assertFalse(worker['strict_control_admitted'])
                self.assertEqual(item['original_cold_export_after'],
                    late['cases']['original-passive']['original_cold_export_after'])
                self.assertTrue(all(row['return_code']==0 and row['live_statements_before']==0
                    for row in worker['sqlite']['audit']['close_results']))
                if worker['mode']=='commit-interrupt':
                    self.assertEqual([list(row) for row in worker['sqlite']['audit']['commit_results']],[[2,0],[3,9],[4,9]])
                if worker['lane']=='native':
                    self.assertEqual(worker['complete_original_rows'],6)
                    self.assertFalse(worker['observer_errors'])
                    self.assertTrue(worker['actual_row_close'][0]['all_zero'])
                    self.assertEqual(worker['actual_provider_resets'][0]['released_resources'],
                        {'passive':0,'commit-interrupt':2,'commit-authorization-denied':1}[worker['mode']])
                    self.assertEqual(len(worker['native_public_calls']),8 if worker['mode']=='passive' else 3)
                    self.assertEqual(worker['exact_snapshot_objects'],{name:report['native_build']['artifacts'][name]
                        for name in ('snapshot-driver-public.o','coordinator-named.o','rows-named.o')})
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


    def test_arena_execution_failure_cannot_admit_prior_controls(self):
        from unittest import mock
        supplied=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_OUTPUT')
        output=(Path(supplied)/'negative-arena-denied' if supplied else
                Path(tempfile.mkdtemp(prefix='trnm-native-arena-denied-'))/'qualification')
        output.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with mock.patch('hia.platform.state_import_snapshot.qualification.arena_qualification.qualify',
                side_effect=RuntimeError('Snapshot arena execution explicitly denied by negative gate test')) as arena:
            report=qualify(output,provider_directory=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_PROVIDER'))
        arena.assert_called_once_with(output/'native',output/'native-arena',
            output/'original/snapshot-owner',output/'original-reference.json')
        self.assertEqual(report['status'],'FAIL')
        for name in ('semantic_status','held_wal_status','existing_stream_status'):
            self.assertEqual(report[name],'PASS')
        self.assertEqual(report['native_arena_status'],'FAIL')
        self.assertEqual(report['native_allocation_status'],'NOT_EXECUTED')
        self.assertIsNone(report['native_arena'])
        self.assertIsNone(report['native_allocation'])
        self.assertIn('Snapshot arena execution explicitly denied',report['failure'])
        self.assertEqual(report['source_after']['status'],'PASS')
        self.assertEqual(len(report['strict_qualification']['missing_required_controls']),5)
        for key in ('full_snapshot_qualification','full_qualification_passed','physical_qualified',
                    'production_node_qualified','rust_retirement_authorized','original_stream_full_gate_replaced'):
            self.assertFalse(report[key],key)

    def test_allocation_execution_failure_cannot_admit_arena_success(self):
        from unittest import mock
        supplied=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_OUTPUT')
        output=(Path(supplied)/'negative-allocation-denied' if supplied else
                Path(tempfile.mkdtemp(prefix='trnm-native-allocation-denied-'))/'qualification')
        output.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with mock.patch('hia.platform.state_import_snapshot.qualification.resource_qualification.qualify',
                side_effect=RuntimeError('Snapshot allocation execution explicitly denied by negative gate test')) as allocation:
            report=qualify(output,provider_directory=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_PROVIDER'))
        allocation.assert_called_once_with(output/'native',output/'native-allocation',
            output/'original/snapshot-owner',output/'original-reference.json')
        self.assertEqual(report['status'],'FAIL')
        for name in ('semantic_status','held_wal_status','existing_stream_status','native_arena_status'):
            self.assertEqual(report[name],'PASS')
        self.assertEqual(report['native_arena']['status'],'ARENA_RELOCATION_PASS')
        self.assertEqual(report['native_allocation_status'],'FAIL')
        self.assertIsNone(report['native_allocation'])
        self.assertIn('Snapshot allocation execution explicitly denied',report['failure'])
        self.assertEqual(report['source_after']['status'],'PASS')
        self.assertEqual(report['physical_source_before'],report['physical_source_after'])
        self.assertEqual(len(report['strict_qualification']['missing_required_controls']),4)
        for key in ('full_snapshot_qualification','full_qualification_passed','physical_qualified',
                    'production_node_qualified','rust_retirement_authorized','original_stream_full_gate_replaced'):
            self.assertFalse(report[key],key)


    def test_late_sqlite_execution_failure_cannot_admit_prior_controls(self):
        from unittest import mock
        supplied=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_OUTPUT')
        output=(Path(supplied)/'negative-late-sqlite-denied' if supplied else
                Path(tempfile.mkdtemp(prefix='trnm-native-late-sqlite-denied-'))/'qualification')
        output.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with mock.patch('hia.platform.state_import_snapshot.qualification.sqlite_qualification.qualify',
                side_effect=RuntimeError('late SQLite execution explicitly denied by negative gate test')) as late:
            report=qualify(output,provider_directory=os.environ.get('TRNM_HIA_STATE_IMPORT_SNAPSHOT_PROVIDER'))
        late.assert_called_once_with(output/'native',output/'late-sqlite',
            output/'original/snapshot-owner',output/'original-reference.json')
        self.assertEqual(report['status'],'FAIL')
        for name in ('semantic_status','held_wal_status','existing_stream_status','native_arena_status','native_allocation_status'):
            self.assertEqual(report[name],'PASS')
        self.assertEqual(report['late_sqlite_status'],'FAIL')
        self.assertIsNone(report['late_sqlite'])
        self.assertIn('late SQLite execution explicitly denied',report['failure'])
        self.assertEqual(report['source_after']['status'],'PASS')
        self.assertEqual(report['strict_qualification']['missing_required_controls'],[
            'late-sqlite-failure','guarded-carrier-lifetimes','negative-source-integrity'])
        controls={row['id']:row['status'] for row in report['strict_qualification']['controls']}
        self.assertEqual(controls['late-sqlite-failure'],'FAIL')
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


class SnapshotArenaSourceCapture(unittest.TestCase):
    def test_every_arena_qualification_input_is_in_workflow_source_capture(self):
        import hashlib
        from hia.platform.state_import_snapshot.build import ROOT
        from hia.tools.qualify import sources
        captured=sources()
        for suffix in ('arena_observer.S','arena/exports.map','arena/abi.json',
                       'build_arena_observer.py','arena_qualification.py','resource_qualification.py','arena/README.md',
                       'build_sqlite_observer.py','sqlite_qualification.py','sqlite_trace.py','sqlite_source.py',
                       'sqlite/abi.json','sqlite/README.md'):
            name='hia/platform/state_import_snapshot/qualification/'+suffix
            with self.subTest(source=name):
                raw=(ROOT/name).read_bytes()
                self.assertIn(name,captured)
                self.assertEqual(captured[name],hashlib.sha256(raw).hexdigest())

        for fixture in ('hia/tests/snapshot_sqlite_observer.c','hia/tests/snapshot_sqlite_close_return_contract.json'):
            with self.subTest(test_fixture=fixture):
                self.assertIn(fixture,captured)
                self.assertEqual(captured[fixture],hashlib.sha256((ROOT/fixture).read_bytes()).hexdigest())

if __name__=='__main__':unittest.main()
