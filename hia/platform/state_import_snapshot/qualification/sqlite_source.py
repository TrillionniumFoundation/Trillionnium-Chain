"""Source-bound return paths for the exact SQLite and original Rust dependencies."""
from __future__ import annotations
import json
from pathlib import Path
from ..build import ROOT
from hia.platform.task_kernel.build_provider import identity, need

CONTRACT=ROOT/'hia/tests/snapshot_sqlite_close_return_contract.json'

def original_package_events(reference):
    reference=Path(reference);receipt=json.loads(reference.read_text())
    need(receipt['actual_locked_offline_original_build'] is True,
         'Actual locked/offline original build receipt required')
    commands=receipt['commands']
    indices=[i for i,row in enumerate(commands) if '--message-format=json' in row['argv']
             and 'trnm-state-import' in row['argv']]
    need(indices,'Missing actual original Cargo artifact log')
    index=indices[-1];row=commands[index]
    need(row['completed'] and row['exit_code']==0 and '--locked' in row['argv']
         and '--offline' in row['argv'],'Original Cargo build did not complete under exact lock')
    log=reference.parent/'original'/f'snapshot-build-{index}.stdout.raw'
    events=[json.loads(line) for line in log.read_bytes().splitlines()]
    packages={}
    for name in ('trnm_state_import','libsqlite3_sys','rusqlite'):
        actual=[event for event in events if event.get('reason')=='compiler-artifact'
                and event['target']['name']==name]
        need(len(actual)==1,'Ambiguous original package artifact: '+name)
        packages[name]=actual[0]
    need(Path(packages['trnm_state_import']['target']['src_path'])==
         ROOT/'trillionnium/crates/trnm-state-import/src/lib.rs'
         and not packages['trnm_state_import']['features'],'Original Rust source or feature set differs')
    return receipt,packages,log

def capture(production,reference,output):
    """Retain exact source sections and premises, without a strict PASS claim."""
    output=Path(output);production=Path(production)
    contract=json.loads(CONTRACT.read_text())
    need(contract['schema']=='trnm.snapshot-sqlite-close-return-contract.v1'
         and contract['qualification_only'] and contract['strict_control_admitted'] is False,
         'Wrong close return-path source contract')
    receipt,packages,log=original_package_events(reference)
    sqlite=packages['libsqlite3_sys'];rusqlite=packages['rusqlite']
    need(sqlite['package_id']==contract['sqlite']['package_id']
         and sqlite['features']==contract['sqlite']['features']
         and rusqlite['package_id']==contract['rusqlite']['package_id']
         and rusqlite['features']==contract['rusqlite']['features'],
         'Original SQLite/rusqlite package or actual features changed')
    sqlite_path=Path(sqlite['manifest_path']).parent/'sqlite3/sqlite3.c'
    rusqlite_root=Path(rusqlite['manifest_path']).parent
    provider_path=Path(json.loads((production/'build.json').read_text())['provider_build'])
    provider=json.loads(provider_path.read_text())
    need(provider['claims']['project_provider_runtime_hia']
         and not provider['claims']['original_project_c_linked'],'The actual production HIA provider is required')
    paths={'sqlite':sqlite_path,'original':ROOT/contract['original']['path'],
           'provider-abi':ROOT/contract['provider_abi']['path']}
    expected={'sqlite':contract['sqlite']['amalgamation'],
              'original':contract['original']['identity'],'provider-abi':contract['provider_abi']['identity']}
    for name,value in contract['rusqlite']['sources'].items():
        paths['rusqlite/'+name]=rusqlite_root/name;expected['rusqlite/'+name]=value
    source_before={str(path):identity(path) for path in paths.values()}
    source_before.update({str(path):identity(path) for path in (CONTRACT,Path(__file__),Path(reference),log,provider_path)})
    for name,path in paths.items():
        need(source_before[str(path)]==expected[name],'Reviewed close return source changed: '+name)
    need(provider['source_before'][str(sqlite_path)]==contract['sqlite']['amalgamation'],
         'Observed original and actual native provider use different SQLite source')
    excerpts=[]
    for row in contract['excerpts']:
        path=paths[row['source']];text=path.read_text();start=text.index(row['start'])
        end=text.index(row['end'],start+len(row['start']))+len(row['end'])
        excerpts.append({**row,'path':str(path),'line':text[:start].count('\n')+1,'text':text[start:end]})
    source_after={name:identity(name) for name in source_before}
    need(source_before==source_after,'Source changed during close return-path capture')
    report={'schema':'trnm.hia.snapshot-sqlite-close-source-proof.v1',
        'status':'SOURCE_BINDING_PASS','strict_control_admitted':False,
        'independent_close_failure_observed':False,'source_before':source_before,'source_after':source_after,
        'sqlite_version':contract['sqlite']['version'],'sqlite_version_number':contract['sqlite']['version_number'],
        'sqlite_source_id':contract['sqlite']['source_id'],
        'actual_provider_objects':{name:provider['artifacts'][name] for name in ('sqlite.o','witness.o','provider.o')},
        'actual_provider_library':provider['artifacts']['provider.so'],
        'actual_original_packages':{name:{key:row[key] for key in ('package_id','manifest_path','target','features','filenames')}
            for name,row in packages.items()},'original_cargo_log':{'path':str(log),**identity(log)},
        'source_excerpts':excerpts,'return_paths':contract['return_paths'],
        'preconditions':contract['preconditions'],'original_semantics':contract['original_semantics'],
        'mandatory_observed_boundaries':contract['mandatory_observed_boundaries'],
        'unobserved_boundaries':contract['unobserved_boundaries'],
        'strict_requirement_unchanged':contract['strict_requirement_unchanged'],
        'full_snapshot_qualification':False,'production_node_qualified':False,'rust_retirement_authorized':False}
    (output/'close-source-proof.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    return report
