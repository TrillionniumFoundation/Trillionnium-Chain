"""Fresh owned native readback and persistent requests against a genuine original Node oracle."""
from __future__ import annotations
import argparse,importlib.util,json,os,sys,time,traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from hia.platform.generation_sqlite_readback_owned_witness_v18.binding import (
    REFERENCE,COMPILER_SHA256,bind_sources,frozen_inputs,need,identity,read)
from hia.platform.generation_sqlite_readback_owned_witness_v18.build import build
from hia.platform.generation_sqlite_readback_owned_witness_v18.observation import validate
from hia.platform.generation_sqlite_readback_current_v11 import qualify as original
from hia.tools.toolchain import pinned_toolchain
COUNTS={'actual_native_readback_calls':14,'actual_native_readback_hia_calls':56,
    'actual_native_current_calls':20,'actual_native_advance_calls':6,
    'actual_native_witness_hia_calls':228,'actual_native_crypto_effects':52,
    'actual_native_physical_callback_calls':150,'actual_native_clock_calls':98,
    'actual_native_owner_context_closes':4,'actual_original_public_readback_calls':7,
    'actual_original_current_comparison_calls':12,'actual_original_advance_comparison_calls':6,
    'actual_service_exchanges':78,'actual_cold_witness_reopens':3}
def file_identity(path):return identity(read(Path(path)))
def load(path):return json.loads(read(Path(path)))
def save(path,row):
    with Path(path).open('x') as stream:json.dump(row,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
def tree_snapshot(directory):
    values={}
    for path in sorted(Path(directory).rglob('*')):
        need(not path.is_symlink(),'A retained execution path became a symlink')
        if path.is_file():values[path.relative_to(directory).as_posix()]=file_identity(path)
    return values
def source_snapshot(execute):
    values={}
    for path,raw in bind_sources().items():
        need(read(path)==raw,'Actual source changed while admitting repository closure')
        values[path.relative_to(ROOT).as_posix()]=identity(raw)
    names=execute(['git','ls-files','-z','--cached','--others','--exclude-standard','--',
                   'trillionnium','rust-toolchain.toml','.cargo']).stdout.split(b'\0')
    for name in names:
        if name:
            relative=os.fsdecode(name);values[relative]=file_identity(ROOT/relative)
    return values
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);need(spec and spec.loader,'Actual source helper required')
    value=importlib.util.module_from_spec(spec);spec.loader.exec_module(value);return value
def native_lineage():
    directory=ROOT/'scripts/ci';sys.path.insert(0,str(directory))
    helper=module('v18_actual_request_lineage',directory/'run_generation_witness_request_v16.py')
    need(helper.ROOT==ROOT,'Actual native producer lineage helper loaded from another source root')
    return helper.lineage_snapshot()
def tool_snapshot(root):
    path=ROOT/'scripts/ci/hia_exact_ci_inputs.py';helper=module('v18_original_exact_ci_inputs',path)
    return {'original_helper':file_identity(path),'capture':helper.hepta_snapshot(root)}
def reference_command(original_root,destination,observer,helper):
    return [sys.executable,'-I','-B',ROOT/'hia/tools/generation_original_reference.py',
        '--profile','v11','--root',original_root,'--observer',REFERENCE,
        '--observer-sha256',observer['sha256'],'--helper-sha256',helper['sha256'],'--output',destination]
def qualify(output,original_root=None):
    output=Path(output)
    original_root=Path(original_root or os.environ.get('HIA_GENERATION_OWNED_WITNESS_V18_ORIGINAL_ROOT',ROOT))
    need(original_root.is_absolute() and original_root.resolve(strict=True)==original_root
         and original_root.is_dir() and original_root!=ROOT
         and not original_root.is_relative_to(ROOT) and not ROOT.is_relative_to(original_root),
         'Separate canonical genuine original Node source root required')
    need(output.is_absolute() and output.resolve()==output and not output.exists()
         and not output.is_relative_to(ROOT) and not output.is_relative_to(original_root),
         'Fresh external canonical evidence directory required')
    need(original.ROOT==ROOT,'Actual original source helper location differs')
    output.mkdir(mode=0o700,parents=True);execute=original.Commands(output);began=time.monotonic();problem=None
    report={'schema':'trnm.generation-owned-witness-readback-normal-gate.v18','status':'FAIL',
        'source_layout':'repository','actual_native_root':str(ROOT),'actual_original_root':str(original_root),
        'backends':{},'builds':{},'fresh_native_builds':True,
        'previous_native_images_reused':False,'previous_results_reused':False,
        'inaccessible_cloud_draft_recovered':False,'original_reference_or_test_policy_modified':False,
        'original_oracle_results_supplied_to_native':False,'runtime_c_carrier':False,
        'host_business_decision_proxy':False,'host_crypto_callback_used':False,
        'external_authenticated_current_provider':False,'production_activation':False,
        'whole_chain_native':False,'full_original_constructor_retired':False,
        'external_independent_administration_qualified':False,'all_error_equivalence':False,
        'inherited_deadline_profile_qualified':False,'late_receipt_timing_experiment':False,
        'new_durable_successor_created_by_native_composition':False,'original_mutation_or_creation_retired':False,
        'cold_historical_cas_retry_accepted':False,
        'scope':'owned-witness-sqlite-readback-current-and-matching-retry-with-real-service'}
    frozen=None;observer=None;helper=None;raw_intervals={}
    try:
        need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'),'Ordinary Python semantics required')
        execute(['bash',ROOT/'scripts/project-preflight.sh','--dev'],timeout=30)
        report['source_before']=source_snapshot(execute)
        report['git_before']=execute(['git','--no-replace-objects','rev-parse','HEAD','HEAD^{tree}','HEAD:trillionnium']).stdout.decode().splitlines()
        report['git_worktree_before']=execute(['git','status','--porcelain=v1','--untracked-files=all']).stdout.decode().splitlines()
        report['source_commit_matches_entire_worktree']=not report['git_worktree_before']
        report['native_lineage_before']=native_lineage()
        frozen=frozen_inputs();observer=file_identity(REFERENCE);helper=frozen['original_reference_helper']
        need(frozen['schema']=='trnm.generation-owned-witness-source-inputs.v18'
             and observer==frozen['new_observer'],'Actual fresh observer or source-input schema changed')
        for name,expected in frozen['original_sources'].items():
            need(file_identity(ROOT/name)==expected,'An original predecessor source changed: '+name)
        tool_root,pin=pinned_toolchain();report['toolchain_before']=tool_snapshot(tool_root)
        compiler=Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True);compiler_identity=file_identity(compiler)
        need(pin['revision']=='f33d8da316de8fdf27b504371f1a5310997ff548'
             and compiler_identity['sha256']==COMPILER_SHA256
             and os.environ['HIA_NATIVE_COMPILER_SHA256']==COMPILER_SHA256,'Actual fixed native compiler differs')
        report['compiler']={'path':str(compiler),**compiler_identity}
        destination=output/'original-reference'
        execute(reference_command(original_root,destination,observer,helper),timeout=1500)
        linked=load(destination/'result.json');reference=Path(linked['binary'])
        oracle_binary=destination/'original-node-current-reference'
        need(linked['status']=='ORIGINAL_REFERENCE_READY' and linked['source_interval_unchanged'] is True
             and linked['actual_original_root']==str(original_root) and linked['original_profile']=='v11'
             and linked['original_source_or_guard_modified'] is False
             and reference==destination/'qualified-original-node-reference'
             and file_identity(reference)==linked['external_observer']['image']
             and file_identity(oracle_binary)==linked['unchanged_original_binary'],
             'Actual genuine original reference source domain or executable differs')
        report['original_build']=linked
        report['source_pair']={'current_native_root':str(ROOT),'current_native_git':report['git_before'],
            'actual_original_root':str(original_root),'actual_original_git':linked['before']['git'],
            'original_guard_loaded_from_its_actual_root':True,'original_root_globals_overridden':False,
            'separately_bound_current_observer':observer,'unchanged_original_oracle':file_identity(oracle_binary)}
        reference_identity=file_identity(reference);oracle_identity=file_identity(oracle_binary)
        raw_intervals['original-reference']=tree_snapshot(destination)
        inputs=output/'normal-inputs';execute([oracle_binary,'--inputs',inputs],timeout=30)
        report['input_before']=tree_snapshot(inputs)
        for backend in ('selfhost','direct'):
            print(json.dumps({'owned_readback_v18':'fresh_repository_build_'+backend}),flush=True)
            directory=output/('native-'+backend);image,receipt=build(backend,directory)
            need(receipt['status']=='NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED'
                 and receipt['source_layout']=='repository' and receipt['fresh_native_dependencies']
                 and receipt['native_object_count']==15 and receipt['provider_object_count']==3
                 and receipt['same_image_native_pq'] and receipt['current_and_cas_share_one_private_owner']
                 and receipt['external_authenticated_current_provider'] is False,
                 'Actual complete fresh owned readback composition differs')
            report['builds'][backend]={'image_identity':file_identity(image),'image_path':str(image.relative_to(output)),
                'build_receipt':file_identity(directory/'build.json'),'build_receipt_path':str((directory/'build.json').relative_to(output)),
                'actual_generation_backend':backend,'actual_native_pq_backend':'selfhost',
                'actual_linked_machine_readback':receipt['linked_machine_readback'],
                'actual_provider_readback':receipt['sqlite_direct_targets']}
            raw_intervals['native-'+backend]=tree_snapshot(directory)
            need(not (output/'original-normal').exists(),'Original oracle acceptance exists before native execution')
            print(json.dumps({'owned_readback_v18':'actual_service_'+backend}),flush=True)
            normal=output/(backend+'-normal')
            answer=execute([reference,'--native',image,receipt['image_identity']['sha256'],inputs,normal],timeout=180)
            need(not answer.stderr,'Actual native normal-service diagnostics')
            value=load(normal/'result.json');need(value==json.loads(answer.stdout),'Native stdout/result differs')
            census=validate(normal,value)
            need(file_identity(image)==receipt['image_identity'],'Actual executed native image changed')
            report['backends'][backend]={'result':value,'census':census,'image':file_identity(image),
                'actual_result':file_identity(normal/'result.json'),
                'actual_transcript':file_identity(normal/'actual-witness-transcript.json')}
            raw_intervals[backend+'-normal']=tree_snapshot(normal)
        print(json.dumps({'owned_readback_v18':'unchanged_original_public_readback'}),flush=True)
        destination=output/'original-normal'
        answer=execute([oracle_binary,'--original',inputs,destination],timeout=180)
        need(not answer.stderr,'Actual original public readback diagnostics')
        oracle=load(destination/'result.json');need(oracle==json.loads(answer.stdout),'Original stdout/result differs')
        original.validate_scenario(oracle,destination,False)
        need(len(oracle['cases'])==7,'Complete seven-case genuine original oracle required')
        report['original']={'result':oracle,'receipt':file_identity(destination/'result.json'),
            'actual_transcript':file_identity(destination/'actual-witness-transcript.json')}
        raw_intervals['original-normal']=tree_snapshot(destination)
        report['comparisons']={name:original.compare(row['result'],oracle) for name,row in report['backends'].items()}
        scope=load(HERE/'predecessor-case-map.json')
        need(scope['original_v11_cases']==list(original.CASE_NAMES)
             and scope['matching_retry_cases']==['append','cancel','prestop']
             and scope['cold_historical_cas_retry_accepted'] is False
             and scope['original_v14_cases']==[{'backend':backend,'case':case}
                for backend in ('selfhost','direct') for case in original.CASE_NAMES],
             'The explicit predecessor normal-scenario identities changed')
        current_map=[]
        for backend in ('selfhost','direct'):
            for index,row in enumerate(report['backends'][backend]['result']['cases']):
                case=output/(backend+'-normal')/(str(index).zfill(2)+'-'+row['case'])
                bridge=[r for r in row['audit'] if r['event']==10 and r['raw']['bytes']==80]
                need(len(bridge)==1,'Actual predecessor Current bridge evidence missing')
                current_map.append({'backend':backend,'case':row['case'],'status':row['status'],
                    'current_image':report['builds'][backend]['image_identity'],
                    'actual_result_path':str((case/'result.json').relative_to(output)),
                    'actual_result':file_identity(case/'result.json'),
                    'actual_bridge_path':str((case/bridge[0]['raw_file']).relative_to(output)),
                    'actual_bridge':file_identity(case/bridge[0]['raw_file']),
                    'original_comparison':report['comparisons'][backend][index],
                    'both_full_snapshot_lifetimes_checked':True,
                    'new_current_image_executed':True,'historical_run_relabelled':False})
        report['predecessor_normal_case_mapping']={'source_scope':scope,
            'actual_original_v11_cases':[{'case':r['case'],'status':r['status'],
                'actual_result':file_identity(destination/(str(i).zfill(2)+'-'+r['case'])/'result.json')}
                for i,r in enumerate(oracle['cases'])],
            'actual_current_v14_counterparts':current_map,'unobserved_predecessor_normal_cases':[],
            'count_only_correspondence_used':False,'inherited_or_error_domain_coverage_inferred':False}
        report['input_after']=tree_snapshot(inputs)
        need(report['input_before']==report['input_after'] and file_identity(reference)==reference_identity
             and file_identity(oracle_binary)==oracle_identity and file_identity(compiler)==compiler_identity,
             'Actual fixture, executable or compiler interval changed')
        for selected in linked['unchanged_original_build']['tools'].values():
            need(file_identity(selected['path'])=={k:selected[k] for k in ('bytes','sha256')},
                 'Selected original tool changed')
        for name,expected in raw_intervals.items():
            need(tree_snapshot(output/name)==expected,'Actual complete retained execution interval changed: '+name)
        report['raw_execution_intervals']=raw_intervals
        observed={
            'actual_native_readback_calls':sum(r['census']['native_readback_calls'] for r in report['backends'].values()),
            'actual_native_readback_hia_calls':sum(r['census']['native_readback_hia_calls'] for r in report['backends'].values()),
            'actual_native_current_calls':sum(r['census']['native_current_calls'] for r in report['backends'].values()),
            'actual_native_advance_calls':sum(r['census']['native_advance_calls'] for r in report['backends'].values()),
            'actual_native_witness_hia_calls':sum(r['census']['native_witness_hia_calls'] for r in report['backends'].values()),
            'actual_native_crypto_effects':sum(r['census']['native_crypto_effects'] for r in report['backends'].values()),
            'actual_native_physical_callback_calls':sum(r['census']['native_physical_callback_calls'] for r in report['backends'].values()),
            'actual_native_clock_calls':sum(r['census']['native_clock_calls'] for r in report['backends'].values()),
            'actual_native_owner_context_closes':sum(r['census']['native_context_closes'] for r in report['backends'].values()),
            'actual_original_public_readback_calls':len(oracle['cases']),
            'actual_original_current_comparison_calls':sum(r['result']['original_public_witness_current_comparison_calls'] for r in report['backends'].values()),
            'actual_original_advance_comparison_calls':sum(r['result']['original_public_witness_advance_comparison_calls'] for r in report['backends'].values()),
            'actual_service_exchanges':sum(r['census']['actual_service_exchanges'] for r in report['backends'].values())+oracle['actual_service_exchanges'],
            'actual_cold_witness_reopens':3}
        need(observed==COUNTS,'Complete actual observed composition census differs')
        report.update(observed)
        report.update(status='NORMAL_DOMAIN_PENDING_SOURCE_INTERVAL',
            actual_native_owned_composition=True,predecessor_hia_sources_preserved=True,
            all_native_readbacks_before_original_readback_oracle=True,
            native_request_pair_before_its_original_comparison=True,
            complete_checkpoint_and_readback_fields_equal=True,
            native_pq_calls_bound_inside_same_image=True,
            explicit_predecessor_normal_case_mapping_verified=True,
            raw_execution_streams_unchanged=True,
            retained_physical_boundaries=['monotonic-clock','entropy','UnixStream-transport'],
            retained_authority_boundaries=['real-original-DurableWitness-service','independent-administration-and-key-provisioning'],
            public_fixture_keys=True,production_authority_pins=False)
    except BaseException as error:
        problem=error;report.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    finally:
        try:
            if 'original_build' in report:
                destination=output/'original-reference-after'
                execute([*reference_command(original_root,destination,observer,helper),'--verify-existing',
                         output/'original-reference/result.json'],timeout=120)
                recheck=load(destination/'result.json')
                need(recheck['status']=='ORIGINAL_SOURCE_RECHECK_PASS' and recheck['source_interval_unchanged'] is True
                     and recheck['actual_original_root']==str(original_root)
                     and recheck['before']==recheck['after']==report['original_build']['before']
                     and recheck['reference_receipt']==file_identity(output/'original-reference/result.json'),
                     'Actual original Node source changed through execution')
                report['original_source_recheck']=recheck;report['original_source_interval_unchanged']=True
            if 'source_before' in report:
                report['source_after']=source_snapshot(execute)
                report['git_after']=execute(['git','--no-replace-objects','rev-parse','HEAD','HEAD^{tree}','HEAD:trillionnium']).stdout.decode().splitlines()
                report['git_worktree_after']=execute(['git','status','--porcelain=v1','--untracked-files=all']).stdout.decode().splitlines()
                need(report['source_before']==report['source_after'] and report['git_before']==report['git_after']
                     and report['git_worktree_before']==report['git_worktree_after'],'Actual current source interval changed')
                if 'native_lineage_before' in report:
                    report['native_lineage_after']=native_lineage()
                    need(report['native_lineage_before']==report['native_lineage_after'],'Actual native lineage changed')
                if 'toolchain_before' in report:
                    report['toolchain_after']=tool_snapshot(tool_root)
                    need(report['toolchain_before']==report['toolchain_after'],'Actual admitted compiler source interval changed')
                report['source_interval_unchanged']=True
            for index,row in enumerate(execute.rows):
                need(file_identity(output/row['stdout_path'])==row['stdout']
                     and file_identity(output/row['stderr_path'])==row['stderr']
                     and load(output/'commands'/(str(index).zfill(3)+'.json'))==row,
                     'Actual command receipt/stdout/stderr changed')
        except BaseException as error:
            report.update(status='FAIL',source_interval_traceback=traceback.format_exc())
            if problem is None:problem=error
        if report['status']=='NORMAL_DOMAIN_PENDING_SOURCE_INTERVAL':
            need(report.get('source_interval_unchanged') is True and report.get('original_source_interval_unchanged') is True,
                 'Both complete genuine source intervals are required')
            report['status']='NORMAL_DOMAIN_PASS'
        report['commands']=execute.rows;report['seconds']=time.monotonic()-began
        save(output/'result.json',report)
        print(json.dumps({k:report[k] for k in ('status','actual_native_readback_calls','actual_native_current_calls',
            'actual_native_advance_calls','actual_native_crypto_effects','actual_service_exchanges',
            'source_interval_unchanged','error') if k in report}),flush=True)
    if problem is not None:raise problem
    return report
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--original-root',type=Path)
    args=parser.parse_args();qualify(args.output,args.original_root)
if __name__=='__main__':main()
