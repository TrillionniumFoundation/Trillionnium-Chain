"""Compare actual original public methods and V33 native SQLite mutations."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import time

from hia.platform.generation_streaming_prepare_v32.error_abi import (
    CommitPhase, INVALID_REASONS, Kind, decode_error)
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import u64
from .qualify_local import LocalObserver,cases,database,expected_fence
from .run_original import REFERENCE,SOURCES,file_record

HERE=Path(__file__).resolve().parent
HEPTA='f33d8da316de8fdf27b504371f1a5310997ff548'


def inputs():
    return b''.join(json.dumps(case.original_request(),sort_keys=True,separators=(',',':')).encode()
                    +b'\n' for case in cases())


def physical(connection):
    config,journal,sequence,root=connection.execute(
        'SELECT configuration,journal,sequence,root FROM native_generation_meta_v2 WHERE singleton=1').fetchone()
    return {'configuration_hex':config.hex(),'journal_hex':journal.hex(),
            'sequence':sequence,'root_hex':root.hex(),'rows':[
                {'sequence':n,'payload_hex':payload.hex(),'root_hex':row_root.hex()}
                for n,payload,row_root in connection.execute(
                    'SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence')]}


def checkpoint_wire(point):
    return None if point is None else {'sequence':point[0],'root_hex':point[1].hex()}


def emitted_image(path,source_sha256):
    receipt_path=path.with_name(path.stem+'-build.json')
    receipt=json.loads(receipt_path.read_bytes())['emitted']
    chain=receipt['chain_migration'];actual=file_record(path)
    if (receipt.get('schema')!='hepta.hia.program.direct-native.v1'
            or receipt.get('status')!='native_emitted_not_executed'
            or receipt['artifact_sha256']!=actual['sha256']
            or receipt['artifact_bytes']!=actual['bytes']
            or chain['source_sha256']!=source_sha256 or chain['toolchain_revision']!=HEPTA
            or chain['backend']!='direct' or receipt['claims']['fallback_used'] is not False):
        raise ValueError('Native development image is not the matching emitted current source')
    return {'image':actual,'build_receipt':file_record(receipt_path),
            'source_sha256':source_sha256,'core_sha256':chain['core_sha256'],'backend':'direct'}


def compare(input_path,stdout_path,receipt_path,mutation_image,fold_image):
    began=time.monotonic_ns()
    pins=json.loads((HERE/'v32-inputs.json').read_bytes())['source_sha256']
    native_builds={
        'mutate':emitted_image(mutation_image,file_record(HERE/'mutate.hepta')['sha256']),
        'fold':emitted_image(fold_image,pins['hia/platform/generation_streaming_prepare_v32/fold.hepta']),
    }
    raw=input_path.read_bytes()
    if raw!=inputs():raise ValueError('Original input is not this exact complete fixture roster')
    receipt=json.loads(receipt_path.read_bytes())
    if (receipt.get('schema')!='trnm.generation-streaming-local-mutation-v33.original-execution.v1'
            or receipt.get('status')!='ORIGINAL_PUBLIC_METHODS_EXECUTED_NOT_COMPARED'):
        raise ValueError('The original executable needs its separate actual execution receipt')
    before=receipt['reference_before']
    if (before!=receipt['reference_after'] or before['head']!=REFERENCE or before['clean'] is not True
            or before['source_sha256']!=SOURCES):
        raise ValueError('The original reference source interval differs')
    if (receipt['observer_source']!=file_record(HERE/'local_original_observer.rs')
            or receipt['input']!=file_record(input_path) or receipt['stdout']!=file_record(stdout_path)):
        raise ValueError('Original observer source/input/output byte binding differs')
    if (receipt['registry_entries_unchanged'] is not True or receipt['original_service_features']!=[]
            or [row['label'] for row in receipt['commands']]!=['metadata','build','run']
            or any(row['exit_code'] for row in receipt['commands'])):
        raise ValueError('Original observer default-feature build/execution was not successful')
    selected=list(cases());observed=[json.loads(line) for line in stdout_path.read_bytes().splitlines()]
    if receipt['cases']!=[case.name for case in selected] or len(observed)!=len(selected):
        raise ValueError('Original executable skipped or added a fixture')
    observations=[];total_calls=0
    with tempfile.TemporaryDirectory(prefix='trnm-v33-original-compare-') as folder:
        for index,(case,original,line) in enumerate(zip(selected,observed,raw.splitlines(),strict=True)):
            if original['name']!=case.name or original['input_sha256']!=hashlib.sha256(line).hexdigest():
                raise ValueError('Original fixture identity or complete typed argument changed')
            connection=database(Path(folder)/f'{index}.sqlite',case.history)
            initial=physical(connection)
            if initial!=original['before']:
                raise ValueError(case.name+': the two implementations received different physical journals')
            point=expected_fence(case,(initial['sequence'],bytes.fromhex(initial['root_hex'])))
            if checkpoint_wire(point)!=original['expected']:
                raise ValueError(case.name+': original recovery fence differs')
            observer=LocalObserver(connection,mutation_image,fold_image)
            code,result=observer.run_local(case.request(point))
            if code==0:
                actual={'class':'Ok'}
                if result[:32]!=case.record or observer.committed!=result[32:]:
                    raise ValueError(case.name+': native success lost its selected record or invocation COMMIT')
                if observer.commands!=['BEGIN IMMEDIATE','COMMIT','BEGIN DEFERRED','COMMIT']:
                    raise ValueError(case.name+': native success skipped an original transaction/readback phase')
            else:
                error=decode_error(result)
                if error.kind!=Kind.INVALID or error.commit_phase!=CommitPhase.NOT_ATTEMPTED:
                    raise ValueError(case.name+': this fixture produced an unqualified physical or post-commit error')
                actual={'class':'Invalid','reason':INVALID_REASONS[error.detail]}
                if observer.committed is not None:
                    raise ValueError(case.name+': rejected local decision emitted a commit acknowledgement')
            if actual!=original['observed']:
                raise ValueError(f'{case.name}: original {original["observed"]!r} differs from native {actual!r}')
            final=physical(connection)
            if final!=original['after']:
                raise ValueError(case.name+': actual event payloads, roots, or metadata differ')
            if code==0 and result[32:]!=u64(final['sequence'])+bytes.fromhex(final['root_hex']):
                raise ValueError(case.name+': success does not describe this invocation physical head')
            if case.fence_mode=='current' and code==0:
                committed=expected_fence(case,(final['sequence'],bytes.fromhex(final['root_hex'])))
                if checkpoint_wire(committed)!=original['committed']:
                    raise ValueError(case.name+': original recovery committed checkpoint differs')
            elif original['committed'] is not None:
                raise ValueError(case.name+': failed or unfenced invocation published a recovery checkpoint')
            if observer.owner_calls:raise ValueError('Local mutation called an unrelated owner')
            observations.append({'name':case.name,'observed':actual,'history_events':len(case.history),
                'result_event_count':final['sequence'],'native_calls':observer.native_calls,
                'physical_rows_compared':len(final['rows']),
                'original_job_utf8_bytes':len(case.argument.original.get('job_id','').encode())})
            total_calls+=observer.native_calls
            connection.close()
    return {
        'schema':'trnm.generation-streaming-local-mutation-v33.original-differential.v1',
        'status':'ORIGINAL_PUBLIC_METHODS_AND_NATIVE_LOCAL_MUTATIONS_MATCH',
        'reference_commit':REFERENCE,'original_receipt':file_record(receipt_path),
        'original_executable':receipt['executable'],'original_stdout':file_record(stdout_path),
        'input':file_record(input_path),'mutation_image':file_record(mutation_image),
        'fold_image':file_record(fold_image),'native_builds':native_builds,
        'cases':observations,'native_calls':total_calls,
        'elapsed_ns':time.monotonic_ns()-began,'original_rust_compared':True,
        'producer_closure_qualified':False,
        'original_admission_scope':'development observer: four pinned original sources, clean a78, locked registry identities; full build-environment and unpacked registry-source admission remain separate',
        'whole_chain_native':False,'entire_node_native':False,
        'public_node_qualified':False,'production_activation':False,
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    command=parser.add_subparsers(dest='command',required=True)
    emit=command.add_parser('emit');emit.add_argument('--input',type=Path,required=True)
    emit.add_argument('--gzip',type=Path)
    check=command.add_parser('compare')
    for option in ('input','original-stdout','original-receipt','mutation-image','fold-image','output'):
        check.add_argument('--'+option,type=Path,required=True)
    args=parser.parse_args()
    if args.command=='emit':
        raw=inputs();args.input.write_bytes(raw)
        if args.gzip:args.gzip.write_bytes(gzip.compress(raw,mtime=0))
        print(json.dumps({'input':file_record(args.input),'cases':len(list(cases())),
                          'gzip':None if args.gzip is None else file_record(args.gzip)},sort_keys=True))
        return
    result=compare(args.input,args.original_stdout,args.original_receipt,args.mutation_image,args.fold_image)
    args.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({key:value for key,value in result.items() if key!='cases'},sort_keys=True))


if __name__=='__main__':main()
