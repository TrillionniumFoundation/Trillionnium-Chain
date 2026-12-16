"""Fresh recoverable native owner; unchanged V11/V17/V18 dependencies and check order."""
import argparse,hashlib,importlib.util,json,os,shutil,subprocess,sys,traceback
from pathlib import Path
PROFILE=Path(__file__).resolve().parent
ROOT=PROFILE.parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from hia.platform.generation_sqlite_readback_recoverable_owner_v20.binding import bind_sources
from hia.platform.generation_witness_constructor_v17.build import build as build_witness
from hia.platform.generation_sqlite_readback_current_v11.build import LinkedOwner as ReadbackOwner
from hia.platform.generation_witness_constructor_v17.link_readback import check_object
from hia.platform.generation_sqlite_owner_v2.link_readback import check_linked_provider
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader,check_provider
from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies
from hia.tools import toolchain as tooling
COMPILER_SHA='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
WITNESS_OBJECTS=(
 ('pq-owned.o','trnm_pq_seed_copy'),
 ('pq-auth-private.o','trnm_pq_auth_private'),
 ('pq-verify-private.o','trnm_pq_verify_private'),
 ('pq-profile-private.o','trnm_pq_profile_private'),
 ('v16-carrier.o','trnm_witness_request_v16_new'),
 ('v16-step-private.o','trnm_generation_witness_request_v16_step'),
 ('binding-private.o','trnm_generation_witness_binding_v15_private'),
 ('admission-private.o','trnm_witness_constructor_v17_admission_private'),
 ('carrier.o','trnm_witness_constructor_v17_new'),
)
def need(ok,why):
    if not ok:raise ValueError(why)
def identity(path):
    path=Path(path)
    need(path.is_file() and not path.is_symlink(),'Actual regular source/artifact required: '+str(path))
    raw=path.read_bytes();return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def build(backend,output):
    output=Path(output)
    need(backend in ('selfhost','direct') and output.is_absolute() and output.resolve()==output
         and not output.exists() and output!=ROOT and ROOT not in output.parents,
         'Fresh canonical native output outside the source checkout required')
    output.mkdir(mode=0o700,parents=True)
    report={'schema':'trnm.generation-recoverable-owner-native-build.v20','status':'FAIL',
        'backend':backend,'source_layout':'repository','fresh_native_dependencies':True,
        'recoverable_constructor_ownership':True,'constructor_cases_executed':False,
        'test_fault_wrapper_linked':False,
        'runtime_c_carrier':False,'host_crypto_callback_used':False,
        'normal_protocol_qualified':False,'constructor_composition_executed':False,
        'provider_boundaries_retired':False,'whole_chain_native':False,
        'production_activation':False,'commands':[],'units':{}}
    sources={};capsule={}
    def capture(path):
        path=Path(path).resolve(strict=True);value=identity(path)
        if str(path) in sources:
            need(sources[str(path)]==value,'Actual source changed during capture');return
        sources[str(path)]=value
        label=hashlib.sha256(str(path).encode()).hexdigest()[:32]
        copied=output/'inputs'/label/path.name;copied.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(path,copied);need(identity(copied)==value,'Actual source capsule copy differs')
        capsule[str(path)]={'path':copied.relative_to(output).as_posix(),'mode':path.stat().st_mode&0o777,**value}
    def execute(argv,raw=None):
        argv=list(map(str,argv));label='command-'+str(len(report['commands'])).zfill(3)
        row={'argv':argv,'cwd':str(ROOT),'timeout_seconds':60}
        (output/(label+'.stdin.raw')).write_bytes(raw or b'');stdout=stderr=b''
        try:
            result=subprocess.run(argv,cwd=ROOT,input=raw,capture_output=True,timeout=60)
            stdout,stderr=result.stdout,result.stderr;row.update(returncode=result.returncode,timed_out=False)
        except subprocess.TimeoutExpired as error:
            stdout,stderr=error.stdout or b'',error.stderr or b''
            row.update(returncode=None,timed_out=True);raise
        finally:
            for name,body in (('stdout',stdout),('stderr',stderr)):
                path=output/(label+'.'+name+'.raw');path.write_bytes(body)
                row[name]={'path':path.name,**identity(path)}
            report['commands'].append(row)
            (output/(label+'.json')).write_text(json.dumps(row,indent=2,sort_keys=True)+'\n')
        result.check_returncode();return stdout
    try:
        execute(['bash',ROOT/'scripts/project-preflight.sh','--dev'])
        need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'),'Ordinary Python semantics required')
        compiler=Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
        need(identity(compiler)['sha256']==COMPILER_SHA and os.environ['HIA_NATIVE_COMPILER_SHA256']==COMPILER_SHA,
             'Actual fixed native compiler and explicit pin required')
        capture(compiler)
        before=bind_sources()
        for path,raw in before.items():
            need(path.read_bytes()==raw,'Actual source changed while binding');capture(path)
        provider_image=ProviderBuild(provider_dependencies(),output/'provider').run()
        provider=provider_image.parent
        check_provider(Reader().read,provider,ROOT)
        capture(provider/'build.json')
        report['provider']={'image':identity(provider_image),'receipt':identity(provider/'build.json')}
        witness_dir=output/'native-witness-dependency'
        witness_image,witness=build_witness(backend,witness_dir)
        need(witness['status']=='NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED'
             and witness['source_interval_unchanged'] is True
             and witness['qualified_hia_programs_preserved'] is True,
             'Actual fresh owned Witness build is incomplete')
        need(set(witness['dependency_objects'])=={name for name,_ in WITNESS_OBJECTS},
             'Complete owned Witness object roster changed')
        readback_dir=output/'native-readback-dependency'
        with ReadbackOwner(backend,provider,output=readback_dir) as owner:
            readback=dict(owner.receipt);readback_image=identity(owner.library)
        need(readback['status']=='PASS' and readback['backend']==backend
             and readback['private_rename_text_equal'] is True
             and readback['provider_machine_bytes_checked'] is True,
             'Actual fresh SQLite readback owner build is incomplete')
        report['dependency_builds']={'witness':identity(witness_dir/'build.json'),
            'readback':identity(readback_dir/'build.json'),
            'witness_image':identity(witness_image),'readback_image':readback_image}
        for path in (witness_dir/'build.json',readback_dir/'build.json'):capture(path)
        for path,value in witness['sources'].items():
            need(identity(path)==value,'Actual owned Witness source changed: '+path);capture(path)
        for path,value in readback['sources'].items():
            need(identity(path)['sha256']==value,'Actual SQLite readback source changed: '+path);capture(path)
        dependencies=[]
        for name,anchor in WITNESS_OBJECTS:
            original=witness_dir/name
            need(identity(original)==witness['dependency_objects'][name],'Actual owned Witness object changed')
            capture(original);target=output/('v17-carrier.o' if name=='carrier.o' else name)
            shutil.copy2(original,target);dependencies.append((target,anchor))
        for name,anchor in (('carrier.o','trnm_generation_current_v11_new'),
                            ('step-private.o','trnm_generation_current_v11_step'),
                            ('snapshot-private.o','trnm_generation_current_v11_snapshot')):
            original=readback_dir/name;capture(original);target=output/('v11-'+name)
            shutil.copy2(original,target);dependencies.append((target,anchor))
        provider_objects=[]
        for name in ('sqlite','witness','provider'):
            original=provider/(name+'.o');capture(original)
            target=output/('provider-'+name+'.o');shutil.copy2(original,target);provider_objects.append(target)
        execute([sys.executable,'-I','-S','-B',ROOT/'hia/platform/generation_sqlite_readback_owned_witness_v18/authoring/generate_frame.py','--check'])
        execute([sys.executable,'-I','-S','-B',PROFILE/'authoring/generate_cleanup.py','--check'])
        execute([sys.executable,'-I','-S','-B',PROFILE/'authoring/generate_carrier.py','--check',
                 '--receipt',output/'carrier-authoring.json'])
        authoring=json.loads((output/'carrier-authoring.json').read_bytes())
        tooling.pinned_toolchain()
        from hepta.object_symbols import inspect_object_symbols
        options={} if backend=='direct' else {'compiler':str(compiler),'compiler_sha256':COMPILER_SHA}
        for label,source,anchor in (
            ('frame',ROOT/'hia/platform/generation_sqlite_readback_owned_witness_v18/frame.hepta',
             'trnm_generation_owned_witness_v18_frame'),
            ('cleanup',PROFILE/'cleanup.hepta','trnm_generation_recoverable_owner_v20_cleanup'),
            ('callback',ROOT/'hia/platform/generation_sqlite_readback_native_current_v14/callback.hepta',
             'trnm_generation_native_current_v14_callback')):
            raw=output/(label+'.o');private=output/(label+'-private.o')
            receipt,program=tooling.build_native(source,raw,kind='object',byte_exports=('f0',),backend=backend,**options)
            need(receipt['ok'] and not receipt['claims']['fallback_used'],'Actual HIA private unit emission failed')
            symbols=inspect_object_symbols(raw.read_bytes(),'ELF64',62)
            need('f0' in symbols['defined'] and symbols['undefined']<=
                 {'abort','calloc','free','memcpy','memset','memmove'},'Unexpected native private unit import')
            execute(['/usr/bin/objcopy','--redefine-sym','f0='+anchor,
                     *['--localize-symbol='+name for name in sorted(symbols['defined']-{'f0'})],raw,private])
            need(inspect_object_symbols(private.read_bytes(),'ELF64',62)==
                 {**symbols,'defined':frozenset({anchor})},'Private symbol binding changed')
            for tag,path in (('raw',raw),('private',private)):
                execute(['/usr/bin/objcopy','--dump-section','.text='+str(output/(label+'-'+tag+'.text')),
                         path,output/(label+'-'+tag+'-text-copy.o')])
            need((output/(label+'-raw.text')).read_bytes()==(output/(label+'-private.text')).read_bytes(),
                 'Private symbol binding changed actual instructions')
            for item in receipt['chain_migration']['inputs']:
                path=ROOT/'hia'/item['path']
                need(identity(path)['sha256']==item['sha256'],'Actual HIA include changed');capture(path)
            report['units'][label]={'receipt':receipt,'raw':identity(raw),'private':identity(private),
                'anchor':anchor,'private_rename_text_equal':True,'functions':len(program['functions'])}
            dependencies.append((private,anchor))
        emitter=output/'carrier-emitter.so'
        native_emitter,_=tooling.build_native(PROFILE/'carrier_emitter.hepta',emitter,
            kind='shared',byte_exports=('f0',),backend=backend,**options)
        need(native_emitter['ok'] and not native_emitter['claims']['fallback_used'],'Actual HIA carrier emission failed')
        carrier=output/'carrier.o'
        request=json.dumps({'image':str(emitter),'sha256':identity(emitter)['sha256'],
            'object_bytes':authoring['object_bytes'],'output':str(carrier)}).encode()
        emitted=json.loads(execute([sys.executable,'-I','-S','-B',PROFILE/'emit_host.py'],request))
        reference=output/'carrier-reference.o'
        execute(['/usr/bin/as','--64',PROFILE/'carrier_linux_x64.S','-o',reference])
        need(emitted['status']=='PASS' and emitted['sealed_memfd'] is True
             and carrier.read_bytes()==reference.read_bytes()
             and identity(carrier)['sha256']==authoring['object_sha256'],
             'Actually emitted HIA carrier differs from independent ISA reference')
        dependencies.append((carrier,'trnm_generation_recoverable_owner_v20_new'))
        need(len(dependencies)==16 and len(provider_objects)==3,'Complete V20 native object roster changed')
        report['carrier']={'authoring':authoring,'native_build':native_emitter,'native_execution':emitted,
            'assembler_reference_linked':False,'actual_native_carrier_linked':True}
        image=output/'generation-recoverable-owner-v20.so'
        execute(['/usr/bin/cc','-shared',
            '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions',
            '-Wl,--version-script='+str(PROFILE/'exports.map'),
            *[path for path,_ in dependencies],*provider_objects,'-lm','-ldl','-lpthread','-o',image])
        exports=json.loads((PROFILE/'exports.json').read_bytes())
        wanted=set(exports['pq_auth'])|set(exports['composition'])
        actual={line.split()[-1] for line in execute(['/usr/bin/nm','-D','--defined-only',image]).decode().splitlines() if line.strip()}
        need(actual==wanted and len(actual)==62,'Exact public owned readback/native PQ surface changed')
        permitted={'trnm_task_provider','trnm_task_provider_new','trnm_task_provider_reset','trnm_task_provider_free'}
        for path,_ in dependencies:permitted|=inspect_object_symbols(path.read_bytes(),'ELF64',62)['defined']
        readbacks={path.name:check_object(image.read_bytes(),path.read_bytes(),anchor,permitted)
                   for path,anchor in dependencies}
        predecessor_image=(readback_dir/'generation-current-readback.so').read_bytes()
        need(identity(readback_dir/'generation-current-readback.so')==readback_image,
             'Actual fresh predecessor readback image changed')
        predecessor_readback={path.name:check_object(predecessor_image,path.read_bytes(),anchor,permitted)
            for path,anchor in dependencies if path.name.startswith('v11-')}
        provider_readback=check_linked_provider(image.read_bytes(),
            (output/'provider-provider.o').read_bytes(),(output/'provider-witness.o').read_bytes(),
            (output/'provider-sqlite.o').read_bytes())
        need(all(identity(path)==value for path,value in sources.items()),'Actual complete composition source interval changed')
        need(bind_sources()==before,'Repository source interval changed')
        report.update(status='NATIVE_COMPOSITION_EMITTED_NOT_EXECUTED',image=str(image),image_identity=identity(image),
            public_exports=sorted(actual),native_object_count=16,provider_object_count=3,
            dependency_objects={path.name:identity(path) for path,_ in dependencies},
            provider_objects={path.name:identity(path) for path in provider_objects},
            linked_machine_readback=readbacks,sqlite_direct_targets=provider_readback,
            original_readback_object_continuity=predecessor_readback,
            source_interval_unchanged=True,sources=sources,source_capsule=capsule,
            same_image_native_pq=True,physical_callback_actions=[1,2,4],internal_native_crypto_actions=[3,5],
            current_and_cas_share_one_private_owner=True,external_authenticated_current_provider=False,
            shared_generation_context_checked_in_hia=True,cleanup_only_status=119,
            original_constructor_check_order_preserved=True)
    except BaseException as error:
        report['error']=repr(error);(output/'failure.txt').write_text(traceback.format_exc());raise
    finally:
        (output/'build.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
        print(json.dumps({k:report[k] for k in ('status','backend','image','image_identity','error') if k in report},sort_keys=True))
    return image,report
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backend',choices=('selfhost','direct'),required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();build(args.backend,args.output)
if __name__=='__main__':main()
