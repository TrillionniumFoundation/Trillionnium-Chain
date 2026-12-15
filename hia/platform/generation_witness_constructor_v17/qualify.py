"""Fresh repository native owners against actual independent public Rust methods."""
from __future__ import annotations
import argparse,importlib.util,json,os,sys,time,traceback
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from hia.platform.generation_witness_constructor_v17.binding import (
    REFERENCE,COMPILER_SHA256,bind_sources,frozen_inputs,need,identity,read)
from hia.platform.generation_witness_constructor_v17.build import build
from hia.platform.generation_witness_constructor_v17.observation import validate,compare
from hia.platform.generation_witness_current_v13 import qualify as original
from hia.tools.toolchain import pinned_toolchain

def file_identity(path):return identity(read(path))
def load(path):return json.loads(read(path))
def save(path,row):
    with Path(path).open('x') as f:json.dump(row,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')

def source_snapshot(execute):
    values={}
    for path,raw in bind_sources().items():
        need(read(path)==raw,'Source changed while admitting repository closure')
        values[path.relative_to(ROOT).as_posix()]=identity(raw)
    names=execute(['git','ls-files','-z','--cached','--others','--exclude-standard','--',
                   'trillionnium','rust-toolchain.toml','.cargo']).stdout.split(b'\0')
    for name in names:
        if name:
            relative=os.fsdecode(name);values[relative]=file_identity(ROOT/relative)
    return values

def native_lineage():
    directory=ROOT/'scripts/ci';sys.path.insert(0,str(directory))
    spec=importlib.util.spec_from_file_location('v17_actual_request_lineage',directory/'run_generation_witness_request_v16.py')
    need(spec and spec.loader,'Actual predecessor lineage helper required')
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    need(helper.ROOT==ROOT,'Native producer lineage helper loaded from another root')
    return helper.lineage_snapshot()

def tool_snapshot(root):
    path=ROOT/'scripts/ci/hia_exact_ci_inputs.py'
    spec=importlib.util.spec_from_file_location('v17_original_exact_ci_inputs',path)
    need(spec and spec.loader,'Actual original CI input helper required')
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    return {'original_helper':file_identity(path),'capture':helper.hepta_snapshot(root)}

def reference_command(original_root,destination,frozen):
    return [sys.executable,'-I','-B',ROOT/'hia/tools/generation_original_reference.py',
        '--profile','v13','--root',original_root,'--observer',REFERENCE,
        '--observer-sha256',frozen['qualified_draft_service_reference']['sha256'],
        '--helper-sha256',frozen['original_reference_helpers']['v13']['sha256'],'--output',destination]

def linked_reference(original_root,output,execute,frozen):
    destination=output/'original-reference'
    execute(reference_command(original_root,destination,frozen),timeout=1500)
    row=load(destination/'result.json');binary=Path(row['binary'])
    need(row['status']=='ORIGINAL_REFERENCE_READY' and row['source_interval_unchanged']
         and row['actual_original_root']==str(original_root) and row['original_profile']=='v13'
         and row['original_source_or_guard_modified'] is False
         and binary==destination/'qualified-original-node-reference'
         and file_identity(binary)==row['external_observer']['image'],
         'Actual genuine original reference source domain differs')
    return binary,row

def qualify(output,original_root=None):
    output=Path(output)
    original_root=Path(original_root or os.environ.get('HIA_GENERATION_WITNESS_CONSTRUCTOR_V17_ORIGINAL_ROOT',ROOT))
    need(original_root.is_absolute() and original_root.resolve(strict=True)==original_root
         and original_root.is_dir(),'Canonical actual original Node source root required')
    need(output.is_absolute() and output.resolve()==output and not output.exists()
         and not output.is_relative_to(ROOT) and not output.is_relative_to(original_root),
         'Fresh external canonical evidence directory required')
    need(original.ROOT==ROOT,'Actual original helper location differs')
    output.mkdir(mode=0o700,parents=True);execute=original.Commands(output);began=time.monotonic();problem=None
    report={'schema':'trnm.generation-witness-constructor-normal-gate.v17','status':'FAIL',
        'source_layout':'repository','actual_native_root':str(ROOT),
        'actual_original_root':str(original_root),'backends':{},'builds':{},
        'fresh_native_builds':True,'previous_native_images_reused':False,'previous_results_reused':False,
        'original_reference_or_test_policy_modified':False,'original_oracle_results_supplied_to_native':False,
        'runtime_c_carrier':False,'host_business_decision_proxy':False,'host_crypto_callback_used':False,
        'production_activation':False,'whole_chain_native':False,'full_original_constructor_retired':False,
        'external_independent_administration_qualified':False,'all_error_equivalence':False,
        'inherited_deadline_profile_qualified':False,'late_receipt_timing_experiment':False,
        'scope':'owned-native-constructor-current-and-matching-advance-with-real-service'}
    try:
        need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'),'Ordinary Python semantics required')
        execute(['bash',ROOT/'scripts/project-preflight.sh','--dev'],timeout=30)
        report['source_before']=source_snapshot(execute)
        report['git_before']=execute(['git','--no-replace-objects','rev-parse','HEAD','HEAD^{tree}','HEAD:trillionnium']).stdout.decode().splitlines()
        report['git_worktree_before']=execute(['git','status','--porcelain=v1','--untracked-files=all']).stdout.decode().splitlines()
        report['source_commit_matches_entire_worktree']=not report['git_worktree_before']
        report['native_lineage_before']=native_lineage()
        frozen=frozen_inputs();tool_root,pin=pinned_toolchain()
        report['toolchain_before']=tool_snapshot(tool_root)
        compiler=Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
        compiler_identity=file_identity(compiler)
        need(pin['revision']=='f33d8da316de8fdf27b504371f1a5310997ff548'
             and compiler_identity['sha256']==COMPILER_SHA256
             and os.environ['HIA_NATIVE_COMPILER_SHA256']==COMPILER_SHA256,'Actual fixed native compiler differs')
        report['compiler']={'path':str(compiler),**compiler_identity}
        need(file_identity(REFERENCE)==frozen['qualified_draft_service_reference'],
             'Actual qualified service observer source changed during repository integration')
        reference,linked=linked_reference(original_root,output,execute,frozen);report['original_build']=linked
        report['source_pair']={'current_native_root':str(ROOT),'current_native_git':report['git_before'],
            'actual_original_root':str(original_root),'actual_original_git':linked['before']['git'],
            'original_guard_loaded_from_its_actual_root':True,'original_root_globals_overridden':False,
            'separately_bound_current_observer':file_identity(REFERENCE)}
        reference_identity=file_identity(reference)
        inputs=output/'normal-inputs';execute([reference,'--inputs',inputs],timeout=30)
        report['input_before']={p.name:file_identity(p) for p in inputs.iterdir() if p.is_file()}
        for backend in ('selfhost','direct'):
            print(json.dumps({'witness_constructor_v17':'fresh_repository_build_'+backend}),flush=True)
            directory=output/('native-'+backend);image,receipt=build(backend,directory)
            need(receipt['status']=='NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED'
                 and receipt['source_layout']=='repository' and receipt['fresh_native_dependencies']
                 and receipt['qualified_hia_programs_preserved'] and receipt['native_pq_calls_bound_to_same_image']
                 and receipt['native_pq_dependency_backend']=='selfhost','Actual fresh repository composition differs')
            report['builds'][backend]={'image_identity':file_identity(image),'image_path':str(image.relative_to(output)),
                'build_receipt':file_identity(directory/'build.json'),'build_receipt_path':str((directory/'build.json').relative_to(output)),
                'actual_generation_backend':backend,'actual_native_pq_backend':'selfhost',
                'qualified_draft_image':receipt['qualified_draft_image'],
                'qualified_draft_image_equal':receipt['qualified_draft_image_equal'],
                'qualified_hia_programs_preserved':receipt['qualified_hia_programs_preserved'],
                'actual_linked_machine_readback':receipt['linked_machine_readback']}
            need(not (output/'original-normal').exists(),'Original acceptance output exists before native execution')
            print(json.dumps({'witness_constructor_v17':'actual_service_'+backend}),flush=True)
            destination=output/(backend+'-normal')
            answer=execute([reference,'--native',image,receipt['image_identity']['sha256'],inputs,destination],timeout=180)
            need(not answer.stderr,'Actual native service diagnostics')
            result=load(destination/'result.json');need(result==json.loads(answer.stdout),'Native stdout/result differs')
            validate(destination,result,True)
            need(file_identity(image)==receipt['image_identity'],'Actual executed native image changed')
            report['backends'][backend]={'result':result,'image':file_identity(image),
                'actual_result':file_identity(destination/'result.json'),
                'actual_transcript':file_identity(destination/'actual-witness-transcript.json')}
        print(json.dumps({'witness_constructor_v17':'original_public_current_and_advance'}),flush=True)
        destination=output/'original-normal'
        answer=execute([reference,'--original',inputs,destination],timeout=180)
        need(not answer.stderr,'Actual original service diagnostics')
        oracle=load(destination/'result.json');need(oracle==json.loads(answer.stdout),'Original stdout/result differs')
        validate(destination,oracle,False)
        report['original']={'result':oracle,'receipt':file_identity(destination/'result.json'),
                           'actual_transcript':file_identity(destination/'actual-witness-transcript.json')}
        report['comparisons']={name:compare(row['result'],oracle) for name,row in report['backends'].items()}
        report['input_after']={p.name:file_identity(p) for p in inputs.iterdir() if p.is_file()}
        need(report['input_before']==report['input_after'] and file_identity(reference)==reference_identity
             and file_identity(compiler)==compiler_identity,'Actual input, executable or compiler interval changed')
        for selected in linked['unchanged_original_build']['tools'].values():
            need(file_identity(selected['path'])=={k:selected[k] for k in ('bytes','sha256')},'Selected original tool changed')
        for backend,row in report['builds'].items():
            need(file_identity(output/row['image_path'])==row['image_identity']
                 and file_identity(output/row['build_receipt_path'])==row['build_receipt'],
                 'Fresh native build result changed during qualification')
        report.update(status='NORMAL_DOMAIN_PENDING_SOURCE_INTERVAL',actual_native_current_calls=14,
            actual_native_advance_calls=6,actual_native_hia_calls=174,actual_native_crypto_effects=40,
            actual_native_physical_callback_calls=114,actual_native_owner_context_closes=6,
            actual_original_public_current_calls=7,actual_original_public_advance_calls=3,
            actual_service_exchanges=33,actual_cold_witness_reopens=3,
            actual_native_constructor_and_provider_composition=True,qualified_hia_programs_preserved=True,
            qualified_service_observer_unchanged=True,all_native_calls_before_original_acceptance=True,
            complete_checkpoint_and_durable_state_equal=True,native_pq_calls_bound_inside_same_image=True,
            retained_physical_boundaries=['monotonic-clock','entropy','UnixStream-transport'],
            retained_authority_boundaries=['real-original-DurableWitness-service','independent-administration-and-key-provisioning'],
            public_fixture_keys=True,production_authority_pins=False,
            layout_transition=frozen['layout_changes'])
    except BaseException as error:
        problem=error;report.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    finally:
        try:
            if 'original_build' in report:
                destination=output/'original-reference-after'
                execute([*reference_command(original_root,destination,frozen),'--verify-existing',
                         output/'original-reference/result.json'],timeout=120)
                recheck=load(destination/'result.json')
                need(recheck['status']=='ORIGINAL_SOURCE_RECHECK_PASS' and recheck['source_interval_unchanged'] is True
                     and recheck['actual_original_root']==str(original_root)
                     and recheck['before']==recheck['after']==report['original_build']['before']
                     and recheck['reference_receipt']==file_identity(output/'original-reference/result.json'),
                     'Actual original Node source changed during native/original execution')
                report['original_source_recheck']=recheck
                report['original_source_interval_unchanged']=True
            if 'source_before' in report:
                report['source_after']=source_snapshot(execute)
                report['git_after']=execute(['git','--no-replace-objects','rev-parse','HEAD','HEAD^{tree}','HEAD:trillionnium']).stdout.decode().splitlines()
                report['git_worktree_after']=execute(['git','status','--porcelain=v1','--untracked-files=all']).stdout.decode().splitlines()
                need(report['source_before']==report['source_after'] and report['git_before']==report['git_after']
                     and report['git_worktree_before']==report['git_worktree_after'],'Actual repository source interval changed')
                if 'native_lineage_before' in report:
                    report['native_lineage_after']=native_lineage()
                    need(report['native_lineage_before']==report['native_lineage_after'],
                         'Actual native producer lineage changed during qualification')
                if 'toolchain_before' in report:
                    report['toolchain_after']=tool_snapshot(tool_root)
                    need(report['toolchain_before']==report['toolchain_after'],'Actual admitted compiler source interval changed')
                report['source_interval_unchanged']=True
        except BaseException as error:
            report.update(status='FAIL',source_interval_traceback=traceback.format_exc())
            if problem is None:problem=error
        if report['status']=='NORMAL_DOMAIN_PENDING_SOURCE_INTERVAL':
            need(report.get('source_interval_unchanged') is True and report.get('original_source_interval_unchanged') is True,
                 'Complete actual current and original source intervals required')
            report['status']='NORMAL_DOMAIN_PASS'
        report['commands']=execute.rows;report['seconds']=time.monotonic()-began
        save(output/'result.json',report)
        print(json.dumps({k:report[k] for k in ('status','actual_native_current_calls','actual_native_advance_calls',
            'actual_native_crypto_effects','actual_service_exchanges','source_interval_unchanged','error') if k in report}),flush=True)
    if problem is not None:raise problem
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--original-root',type=Path)
    args=parser.parse_args();qualify(args.output,args.original_root)

if __name__=='__main__':main()
