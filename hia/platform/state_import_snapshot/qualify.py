"""Fresh custody, WAL, stream, arena, allocation and scoped SQLite qualification.

This entry never substitutes for the existing complete streamed-row physical
gate. Every remaining strict snapshot resource control is reported explicitly.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import traceback
from types import SimpleNamespace

from .build import Build, HERE, ROOT, EXPLICIT
from .public_qualification import run as public_corpus
from hia.platform.task_kernel.build_provider import ProviderBuild, identity, need
from hia.platform.state_import_rows import qualify as rows_original
from hia.platform.state_import_row_stream import build as stream_build
from hia.tests import test_state_import_snapshot_shadow as snapshot_original

REFERENCE_SOURCES = (
    'trillionnium/crates/trnm-state-import/src/lib.rs',
    'hia/tests/rust_state_import_snapshot_shadow_reference.rs',
    'trillionnium/Cargo.lock', 'rust-toolchain.toml',
)
STRICT_CONTROLS = (
    'public-custody', 'held-wal-interleave', 'native-arena-relocation',
    'native-allocation-failure', 'late-sqlite-failure', 'guarded-carrier-lifetimes',
    'negative-source-integrity', 'existing-stream-full-gate',
)

def qualify(output, *, provider_directory=None):
    output=Path(output).absolute()
    need(output.resolve()==output and not output.exists() and ROOT not in output.parents,
         'Fresh external canonical qualification directory required')
    output.mkdir(mode=0o700)
    builder=None;semantic=None;held_wal=None;stream=None;arena=None;resources=None;late_sqlite=None;late_sqlite_status='NOT_EXECUTED';failure=None;source_errors=[];commands=[];started=time.monotonic_ns()
    control_status={name:'NOT_EXECUTED' for name in STRICT_CONTROLS}
    reference_before={name:identity(ROOT/name) for name in REFERENCE_SOURCES}
    owned_before=sorted(p for p in HERE.rglob('*') if p.is_file())
    unit=(ROOT/'hia/tests/test_state_import_snapshot_owner.py' if HERE==ROOT/'hia/platform/state_import_snapshot'
          else HERE.parent/'test_state_import_snapshot_owner.py')
    stream_owned_before=stream_build.owned_paths()
    stream_helpers=sorted(set(stream_owned_before+list(stream_build.EXPLICIT)+list(stream_build.ORIGINAL)))
    helpers_before={str(p):identity(p) for p in (*owned_before,unit,ROOT/'hia/tests/snapshot_sqlite_observer.c',
        ROOT/'hia/tests/snapshot_sqlite_close_return_contract.json',*(ROOT/name for name in EXPLICIT),
        *(ROOT/name for name in stream_helpers))}
    strict=json.loads((HERE/'strict_qualification.json').read_text())
    need(strict['schema']=='trnm.hia.snapshot-strict-qualification-contract.v1', 'Wrong strict contract')
    need(tuple(row['id'] for row in strict['required_controls'])==STRICT_CONTROLS,
         'Missing or reordered strict qualification control')
    def write(name,value): (output/name).write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')
    write('qualification-source-before.json',helpers_before)
    try:
        need(__debug__,'Optimized qualification refused')
        preflight=subprocess.run(['bash','scripts/project-preflight.sh','--audit'],cwd=ROOT,capture_output=True,timeout=30)
        (output/'preflight.stdout.raw').write_bytes(preflight.stdout);(output/'preflight.stderr.raw').write_bytes(preflight.stderr)
        preflight.check_returncode()
        original_dir=output/'original'
        real_subprocess=snapshot_original.subprocess
        rows_subprocess=rows_original.subprocess
        def capture_run(argv,**options):
            index=len(commands);row={'argv':list(map(str,argv)),
                'timeout_seconds':options.get('timeout',30),
                'environment':{n:options.get('env',os.environ).get(n) for n in ('RUSTC','CARGO_HOME','TRNM_HIA_RUSTC','TRNM_HIA_CARGO')}}
            commands.append(row)
            try:
                actual=real_subprocess.run(argv,**options)
                (original_dir/f'snapshot-build-{index}.stdout.raw').write_bytes(actual.stdout)
                (original_dir/f'snapshot-build-{index}.stderr.raw').write_bytes(actual.stderr)
                row.update(exit_code=actual.returncode,completed=True);return actual
            except subprocess.TimeoutExpired as error:
                (original_dir/f'snapshot-build-{index}.stdout.raw').write_bytes(error.stdout or b'')
                (original_dir/f'snapshot-build-{index}.stderr.raw').write_bytes(error.stderr or b'')
                row.update(completed=False,error=repr(error),timed_out=True);raise
            except BaseException as error:
                for suffix in ('stdout','stderr'):
                    stream=original_dir/f'snapshot-build-{index}.{suffix}.raw'
                    if not stream.exists():stream.write_bytes(b'')
                row.update(completed=False,error=repr(error));raise
            finally: write('original-snapshot-build-commands.json',commands)
        # The original _run still checks its actual CompletedProcess. This
        # module-local recorder preserves raw failure streams before that check.
        snapshot_original.subprocess=SimpleNamespace(run=capture_run)
        rows_original.subprocess=SimpleNamespace(run=capture_run)
        try:
            _,receipt=rows_original.original_build(original_dir)
            original,dependency=snapshot_original._build_original(original_dir)
        finally:
            snapshot_original.subprocess=real_subprocess
            rows_original.subprocess=rows_subprocess
        receipt['snapshot_executable']=identity(original)
        receipt['snapshot_adapter']=identity(snapshot_original.ADAPTER)
        reference={'original':receipt,'build':{'source_inputs':reference_before},
            'commands':commands,'actual_locked_offline_original_build':True}
        write('original-reference.json',reference)
        need(reference_before=={name:identity(ROOT/name) for name in REFERENCE_SOURCES}, 'Original source changed during build')
        if provider_directory is None:
            provider_directory=output/'provider';ProviderBuild(dependency,provider_directory).run()
        builder=Build(output/'native',provider_directory)
        builder.run()
        control_status['public-custody']='FAIL'
        semantic=public_corpus(builder.output,output/'public-custody',original,output/'original-reference.json',ROOT)
        need(semantic['status']=='SEMANTIC_PASS' and len(semantic['controls'])==12
             and semantic['native_public_calls']==132 and len(semantic['original_calls'])==21,
             'Incomplete actual public snapshot corpus')
        control_status['public-custody']='PASS'
        control_status['held-wal-interleave']='FAIL'
        # Import after module initialization: the isolated worker shares this
        # module's exact source roster and strict control identifiers.
        from .qualification.wal_qualification import qualify as held_wal_corpus
        held_wal=held_wal_corpus(builder.output,output/'held-wal',original,output/'original-reference.json')
        worker=held_wal['worker'];process=held_wal['worker_process']
        need(held_wal['status']=='HELD_WAL_PASS' and held_wal['failure'] is None
             and held_wal['source_error'] is None and process['timed_out'] is False
             and process['failure'] is None and process['leader_exit_code']==0
             and process['owned_group_absent'] and process['stderr']['bytes']==0
             and worker['status']=='HELD_WAL_PASS' and worker['source_equal']
             and worker['predecessor_complete_rows']==6 and worker['successor_complete_rows']==5
             and worker['native_public_calls']==15 and len(worker['original_calls'])==5
             and worker['production_library']==builder.report['artifacts']['state-import-snapshot.so']
             and worker['exact_production_objects']=={name:builder.report['artifacts'][name]
                 for name in ('snapshot-driver-public.o','coordinator-named.o','rows-named.o')},
             'Incomplete actual held-WAL snapshot corpus')
        control_status['held-wal-interleave']='PASS'
        control_status['existing-stream-full-gate']='FAIL'
        from hia.platform.state_import_row_stream.qualify import qualify as stream_corpus
        stream=stream_corpus(output/'existing-stream-full-gate',provider_directory=provider_directory)
        need(stream['status']=='PASS' and stream['primary_error'] is None
             and stream['semantic_status']=='PASS' and stream['physical_status']=='PASS'
             and stream['source_after']['status']=='PASS' and not stream['source_after']['errors']
             and stream['controls_total']==10 and len(stream['controls'])==10
             and all(row['status']=='PASS' for row in stream['controls'])
             and len(stream['oracle_cases'])==22 and len(stream['sqlite_cases'])==3,
             'Incomplete existing streamed-row full qualification')
        retained=stream['build'];need(retained['status']=='PASS' and retained['source_after']['status']=='PASS'
             and retained['failure'] is None,'Existing streamed-row native build failed')
        row_sources={record['source']:builder.report['source_before'][record['source']]
            for record in builder.report['function_sources']['rows'].values()}
        need(all(retained['source_inputs'][str(Path(path).relative_to(ROOT))]==expected
             for path,expected in row_sources.items()),'Existing full gate used different native row sources')
        need(all(case['provider_artifact']==builder.report['artifacts']['provider.so']['sha256']
             for case in stream['sqlite_cases']),'Existing full gate used a different production provider')
        control_status['existing-stream-full-gate']='PASS'
        control_status['native-arena-relocation']='FAIL'
        from .qualification.arena_qualification import qualify as arena_corpus
        arena=arena_corpus(builder.output,output/'native-arena',original,output/'original-reference.json')
        observed=arena['worker'];process=arena['worker_process']
        need(arena['status']=='ARENA_RELOCATION_PASS' and arena['strict_control_admitted'] is True
             and arena['failure'] is None and arena['source_error'] is None
             and process['failure'] is None and not process['timed_out']
             and process['leader_exit_code']==0 and process['owned_group_absent'] and process['stderr']['bytes']==0
             and observed['status']=='ARENA_RELOCATION_PASS' and observed['failure'] is None
             and observed['source_equal'] and not observed['observer_errors']
             and observed['complete_original_rows']==6 and observed['maximum_original_value_bytes']==16777216
             and observed['native_public_calls']==11 and len(observed['original_calls'])==3
             and observed['pending_owner_observations']>0 and observed['nonzero_pending_owner_observations_at_growth']==0
             and len(observed['relocations'])==len(arena['kernel_confirmed_relocations'])==5
             and {row['region'] for row in observed['relocations']}=={'heap','output'}
             and all(row['moved'] and row['retry_verified']
                 and row['mapping_before']==row['mapping_after_prefix']
                 and row['sql_before']==row['sql_after']
                 and row['owner_offsets_before']==row['owner_offsets_after']
                 for row in observed['relocations'])
             and observed['production_library']==builder.report['artifacts']['state-import-snapshot.so']
             and observed['exact_production_objects']=={name:builder.report['artifacts'][name]
                 for name in ('snapshot-driver-public.o','coordinator-named.o','rows-named.o')},
             'Incomplete actual Snapshot arena relocation and retained-offset corpus')
        control_status['native-arena-relocation']='PASS'
        control_status['native-allocation-failure']='FAIL'
        from .qualification.resource_qualification import qualify as resource_corpus
        resources=resource_corpus(builder.output,output/'native-allocation',original,output/'original-reference.json')
        need(resources['status']=='RESOURCE_FAILURE_PASS' and resources['failure'] is None
             and resources['source_error'] is None and resources['syscall_return_injection'] is False
             and resources['required_boundaries']==['heap','output','result']
             and set(resources['workers'])==set(resources['worker_processes'])==set(resources['kernel_confirmations'])=={'heap','output','result'},
             'Incomplete actual private allocation boundaries')
        for mode,worker in resources['workers'].items():
            process=resources['worker_processes'][mode];fault=worker['actual_fault'];calls=worker['public_calls']
            need(worker['status']=='RESOURCE_FAILURE_PASS' and worker['failure'] is None and worker['source_equal']
                 and not worker['observer_errors'] and worker['destructor_executed']
                 and process['failure'] is None and not process['timed_out'] and process['leader_exit_code']==0
                 and process['owned_group_absent'] and process['stderr']['bytes']==0
                 and fault['completed'] and fault['actual_errno']==12 and fault['return_or_errno_replaced'] is False
                 and fault['actual_return']==(0 if mode=='result' else 18446744073709551615)
                 and fault['limit_before']==fault['limit_restored'] and fault['only_own_process_modified']
                 and [row['driver'] for row in calls]==([103,104,104] if mode=='heap' else [0,103,104,104])
                 and all(row['result_bytes']==0 for row in calls if row['driver'])
                 and worker['poison']['dead']==1 and worker['poison']['captured_input_pointers_and_lengths_zero']
                 and set(worker['poison']['regions'])=={'sql-state','sql-work','provider-response','heap','output'}
                 and all(row['all_zero'] for row in worker['poison']['regions'].values())
                 and worker['post_refusal']['actual_native_call_counts_before']==worker['post_refusal']['actual_native_call_counts_after']
                 and worker['post_refusal']['no_result_published'] and worker['post_refusal']['driver_codes']==[104,104]
                 and len(worker['actual_provider_resets'])==1
                 and worker['actual_provider_resets'][0]['actual_released_resources']==(2 if mode=='heap' else 0)
                 and worker['production_library']==builder.report['artifacts']['state-import-snapshot.so']
                 and worker['exact_production_objects']=={name:builder.report['artifacts'][name]
                     for name in ('snapshot-driver-public.o','coordinator-named.o','rows-named.o')},
                 'Incomplete actual '+mode+' allocation refusal, permanent invalidation or cleanup')
        control_status['native-allocation-failure']='PASS'
        control_status['late-sqlite-failure']='FAIL';late_sqlite_status='FAIL'
        from .qualification.sqlite_qualification import qualify as sqlite_corpus
        late_sqlite=sqlite_corpus(builder.output,output/'late-sqlite',original,output/'original-reference.json')
        need(late_sqlite['status']=='SCOPED_RETURN_CHAINS_PASS' and late_sqlite['failure'] is None
             and late_sqlite['source_error'] is None and late_sqlite['source_equal']
             and late_sqlite['strict_control_admitted'] is False
             and late_sqlite['independent_close_failure_observed'] is False
             and late_sqlite['provider_return_replacement'] is False
             and late_sqlite['sqlite_return_replacement'] is False
             and late_sqlite['production_objects_modified'] is False
             and len(late_sqlite['cases'])==len(late_sqlite['required_cases'])==6
             and len(late_sqlite['negative_evidence_reader'])==3
             and all(row['status']=='REJECTED' and row['actual_execution_evidence'] is False
                     for row in late_sqlite['negative_evidence_reader'].values()),
             'Incomplete actual late SQLite return/cleanup corpus')
        proof=late_sqlite['close_source_proof']
        need(proof['status']=='SOURCE_BINDING_PASS' and proof['source_before']==proof['source_after']
             and proof['actual_provider_library']==builder.report['artifacts']['provider.so']
             and proof['strict_control_admitted'] is False
             and proof['strict_requirement_unchanged']==next(row['requirement']
                 for row in strict['required_controls'] if row['id']=='late-sqlite-failure'),
             'Actual close return-path proof is not bound to the unchanged strict requirement')
        for key,item in late_sqlite['cases'].items():
            worker=item['worker'];process=item['process']
            need(worker['status']=='ACTUAL_CASE_PASS' and worker['failure'] is None and worker['source_equal']
                 and process['failure'] is None and not process['timed_out']
                 and process['leader_exit_code']==0 and process['owned_group_absent'] and process['stderr']['bytes']==0
                 and worker['production_library']==builder.report['artifacts']['state-import-snapshot.so']
                 and worker['production_provider']==builder.report['artifacts']['provider.so']
                 and worker['exact_snapshot_objects']=={name:builder.report['artifacts'][name]
                     for name in ('snapshot-driver-public.o','coordinator-named.o','rows-named.o')},
                 'Incomplete actual SQLite worker: '+key)
        # The six observed return/cleanup cases are mandatory. No independent
        # CLOSE failure was observed, so the original strict item remains open.
        late_sqlite_status='SCOPED_RETURN_CHAINS_PASS'
        control_status['late-sqlite-failure']='INCOMPLETE'
    except BaseException as error:
        failure=repr(error);(output/'failure.txt').write_text(traceback.format_exc())
    finally:
        if builder is not None:
            try: builder.bind_checked_entry();builder.fence()
            except BaseException as error: source_errors.append(repr(error))
        after={}
        for name in REFERENCE_SOURCES:
            try:after[name]=identity(ROOT/name)
            except BaseException as error:after[name]={'read_failure':repr(error)}
        if after!=reference_before: source_errors.append('Original reference source changed')
        helpers_after={}
        for path in helpers_before:
            try: helpers_after[path]=identity(path)
            except BaseException as error: helpers_after[path]={'read_failure':repr(error)}
        if helpers_after!=helpers_before: source_errors.append('Qualification source/helper changed')
        try:
            if sorted(p for p in HERE.rglob('*') if p.is_file())!=owned_before:
                source_errors.append('Qualification source inventory changed')
        except BaseException as error:source_errors.append('Qualification source inventory unreadable: '+repr(error))
        try:
            if stream_build.owned_paths()!=stream_owned_before:
                source_errors.append('Existing stream qualification source inventory changed')
        except BaseException as error:source_errors.append('Existing stream inventory unreadable: '+repr(error))
        stream_source_after={};stream_artifacts_after={};stream_errors=[]
        if stream is not None and isinstance(stream.get('build'),dict):
            retained=stream['build']
            for name,expected in retained['source_inputs'].items():
                try:stream_source_after[name]=identity(ROOT/name)
                except BaseException as error:stream_source_after[name]={'read_failure':repr(error)}
                if stream_source_after[name]!=expected:stream_errors.append('Stream source changed: '+name)
            artifacts={name+'.image':expected for name,expected in retained['images'].items()}
            if retained.get('executable') is not None:artifacts['owner.elf']=retained['executable']
            for name,expected in artifacts.items():
                try:stream_artifacts_after[name]=identity(output/'existing-stream-full-gate/build'/name)
                except BaseException as error:stream_artifacts_after[name]={'read_failure':repr(error)}
                if stream_artifacts_after[name]!=expected:stream_errors.append('Stream image changed: '+name)
            source_errors.extend(stream_errors)
        physical_source_before={};physical_source_after={}
        physical_workers=[]
        if arena is not None and isinstance(arena.get('worker'),dict):physical_workers.append(arena['worker'])
        if resources is not None and isinstance(resources.get('workers'),dict):
            physical_workers.extend(worker for worker in resources['workers'].values() if isinstance(worker,dict))
        if late_sqlite is not None and isinstance(late_sqlite.get('source_before'),dict):
            physical_workers.append(late_sqlite)
        for worker in physical_workers:
            for path,expected in worker['source_before'].items():
                if path in physical_source_before and physical_source_before[path]!=expected:
                    source_errors.append('Conflicting physical source/artifact identity: '+path)
                physical_source_before[path]=expected
        for path,expected in physical_source_before.items():
            try:physical_source_after[path]=identity(path)
            except BaseException as error:physical_source_after[path]={'read_failure':repr(error)}
            if physical_source_after[path]!=expected:source_errors.append('Physical source/artifact changed: '+path)
        if source_errors:
            if late_sqlite_status!='NOT_EXECUTED':
                late_sqlite_status='FAIL';control_status['late-sqlite-failure']='FAIL'
            control_status={name:'FAIL' if status=='PASS' else status for name,status in control_status.items()}
        passed=failure is None and not source_errors and late_sqlite_status=='SCOPED_RETURN_CHAINS_PASS' and all(control_status[name]=='PASS'
            for name in ('public-custody','held-wal-interleave','existing-stream-full-gate',
                         'native-arena-relocation','native-allocation-failure'))
        controls=[{**row,'status':control_status[row['id']]} for row in strict['required_controls']]
        strict_pass=all(row['status']=='PASS' for row in controls)
        report={'schema':'trnm.snapshot-private-custody-qualification.v5',
            'status':'SCOPED_CONTROLS_PASS' if passed else 'FAIL',
            'semantic_status':control_status['public-custody'],
            'held_wal_status':control_status['held-wal-interleave'],
            'existing_stream_status':control_status['existing-stream-full-gate'],
            'native_arena_status':control_status['native-arena-relocation'],
            'native_allocation_status':control_status['native-allocation-failure'],
            'late_sqlite_status':late_sqlite_status,
            'scope':'Actual custody, WAL, full stream, arena, allocation and mandatory partial late SQLite return/cleanup chains',
            'source_location':'canonical' if HERE==ROOT/'hia/platform/state_import_snapshot' else 'staging',
            'native_build':None if builder is None else builder.report,
            'public_custody':semantic,'held_wal':held_wal,'existing_stream_full_gate':stream,
            'native_arena':arena,'native_allocation':resources,'late_sqlite':late_sqlite,
            'physical_source_before':physical_source_before,'physical_source_after':physical_source_after,
            'stream_source_after':stream_source_after,'stream_artifacts_after':stream_artifacts_after,
            'source_after':{'status':'PASS' if not source_errors else 'FAIL','errors':source_errors},
            'original_source_before':reference_before,'original_source_after':after,
            'qualification_source_before':helpers_before,'qualification_source_after':helpers_after,
            'strict_qualification':{'status':'PASS' if strict_pass else 'FAIL','controls':controls,
                'contract':helpers_before[str(HERE/'strict_qualification.json')],
                'missing_required_controls':[r['id'] for r in controls if r['status']!='PASS']},
            'physical_status':('SCOPED_SNAPSHOT_ARENA_AND_ALLOCATION_PASS'
                if not source_errors and control_status['native-arena-relocation']==control_status['native-allocation-failure']=='PASS'
                else 'SNAPSHOT_PHYSICAL_CONTROLS_INCOMPLETE'),
            'full_snapshot_qualification':False,'full_qualification_passed':False,
            'physical_qualified':False,'production_node_qualified':False,'rust_retirement_authorized':False,
            'original_stream_full_gate_replaced':False,'source_finality_verified':False,
            'application_root_recomputed':False,'full_100m_capacity_executed':False,
            'failure':failure,'elapsed_ns':time.monotonic_ns()-started}
        write('report.json',report)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path);parser.add_argument('--provider',type=Path)
    args=parser.parse_args();report=qualify(args.output,provider_directory=args.provider)
    print(json.dumps({name:report[name] for name in ('status','full_snapshot_qualification','physical_qualified','failure')},sort_keys=True))
    return 0 if report['status']=='SCOPED_CONTROLS_PASS' else 1

if __name__=='__main__':raise SystemExit(main())
