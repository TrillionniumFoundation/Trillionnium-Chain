"""Fresh real-Rust/provider qualification of the scoped private snapshot API.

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
    builder=None;semantic=None;failure=None;source_errors=[];commands=[];started=time.monotonic_ns()
    reference_before={name:identity(ROOT/name) for name in REFERENCE_SOURCES}
    owned_before=sorted(p for p in HERE.rglob('*') if p.is_file())
    unit=(ROOT/'hia/tests/test_state_import_snapshot_owner.py' if HERE==ROOT/'hia/platform/state_import_snapshot'
          else HERE.parent/'test_state_import_snapshot_owner.py')
    helpers_before={str(p):identity(p) for p in (*owned_before,unit,*(ROOT/name for name in EXPLICIT))}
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
        semantic=public_corpus(builder.output,output/'public-custody',original,output/'original-reference.json',ROOT)
        need(semantic['status']=='SEMANTIC_PASS' and len(semantic['controls'])==12
             and semantic['native_public_calls']==132 and len(semantic['original_calls'])==21,
             'Incomplete actual public snapshot corpus')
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
        passed=failure is None and not source_errors and semantic is not None and semantic['status']=='SEMANTIC_PASS'
        controls=[{**row,'status':'PASS' if row['id']=='public-custody' and passed else
                    'FAIL' if row['id']=='public-custody' else 'NOT_EXECUTED'} for row in strict['required_controls']]
        strict_pass=all(row['status']=='PASS' for row in controls)
        report={'schema':'trnm.snapshot-private-custody-qualification.v1',
            'status':'SEMANTIC_PASS' if passed else 'FAIL','semantic_status':'PASS' if passed else 'FAIL',
            'scope':'Only actual original private-snapshot custody semantics',
            'source_location':'canonical' if HERE==ROOT/'hia/platform/state_import_snapshot' else 'staging',
            'native_build':None if builder is None else builder.report,
            'public_custody':semantic,'source_after':{'status':'PASS' if not source_errors else 'FAIL','errors':source_errors},
            'original_source_before':reference_before,'original_source_after':after,
            'qualification_source_before':helpers_before,'qualification_source_after':helpers_after,
            'strict_qualification':{'status':'PASS' if strict_pass else 'FAIL','controls':controls,
                'contract':helpers_before[str(HERE/'strict_qualification.json')],
                'missing_required_controls':[r['id'] for r in controls if r['status']!='PASS']},
            'physical_status':'NOT_EXECUTED_BY_THIS_SCOPED_QUALIFIER',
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
    return 0 if report['status']=='SEMANTIC_PASS' else 1

if __name__=='__main__':raise SystemExit(main())
