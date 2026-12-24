"""Fresh unchanged original/shared native Once qualification with complete readback."""
from pathlib import Path
import argparse
import json
import os
import shutil
import struct
import sys
from hia.platform.build import new_output
from hia.platform.worker_subreaper_shared import contract, controls, normal
from hia.platform.worker_subreaper_shared.build import build, save_json
from hia.platform.worker_subreaper_shared.original import ROOT, compile_original
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current
from hia.platform.worker_subreaper_shared.verification import (
    SCENARIOS, control_argv, require, require_native, require_original, require_pair, require_normal, execution,
)

BASE_INPUTS=('rust-toolchain.toml','trillionnium/Cargo.lock',
    'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs',
    'hia/platform/worker_subreaper_install/original.py','hia/platform/worker_pipe_drain/original.py',
    'hia/tests/test_worker_proc_identity.py','hia/tests/test_worker_subreaper_shared.py','hia/tools/ml_dsa_original.py')
MUTANT_NAMES=('missing-original-library','missing-original-executable','empty-original-commands',
    'wrong-original-compiler-version','missing-cargo-execution','missing-anyhow-dependency','wrong-case-argv',
    'missing-kernel-notification','wrong-native-futex-address','writable-executable-native-mapping',
    'missing-owned-result-lifetime','wrong-fork-wait-status','wrong-result-both-observers','empty-phase-roster',
    'empty-native-source-closure','minimal-native-emitter-receipt','missing-held-compiler-execution',
    'renamed-emitter-controls','missing-protocol-raw','wrong-protocol-command','missing-c-caller',
    'empty-case-roster','changed-image-relabelled','false-whole-worker-claim',
    'empty-native-inspection-tool-identities','missing-native-linker-identity','zero-initializer-thread-identity',
    'wrong-libc-profile','missing-profile-image','empty-profile-emitter-calls','profile-alias-swapped')


def identity(path):
    path=Path(path)
    require(path.is_file() and not any(p.is_symlink() for p in (path,*path.parents)), 'Missing or linked evidence: '+str(path))
    raw=path.read_bytes();return {'bytes':len(raw),'sha256':contract.digest(raw)}


def sources():
    names=set(BASE_INPUTS)|{'hia/'+name for name in contract.BUILD_INPUTS}
    here=Path(__file__).resolve().parent
    actual={p.relative_to(here).as_posix() for p in here.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    require(actual==set(contract.OWN_FILES),'Publishable shared owner source roster differs')
    return {name:identity(ROOT/name) for name in sorted(names)}


def retained(out):
    out=Path(out)
    return {p.relative_to(out).as_posix():identity(p) for p in sorted(out.rglob('*'))
            if p.is_file() and p!=out/'qualification.json'}


def validate(directory,*,current_source=True,negatives=True):
    out=Path(directory);proof=json.loads((out/'qualification.json').read_text());executed=Path(proof['executed_output'])
    require(executed.is_absolute() and '..' not in executed.parts,'Original execution boundary is not canonical')
    require(proof['schema']=='trnm.worker-subreaper-shared-qualification.v1' and proof['status']=='PASS',
            'Shared installation qualification incomplete')
    require(proof['source_inputs']==proof['source_after'] and set(proof['source_inputs'])==set(BASE_INPUTS)|{
        'hia/'+name for name in contract.BUILD_INPUTS},'Complete qualification source closure omitted')
    if current_source:require(proof['source_inputs']==sources(),'Current shared qualification source differs')
    for name,expected in proof['source_inputs'].items():
        require(identity(out/'source'/name)==expected,'Retained shared qualification source differs')
    require(proof['retained_files']==retained(out),'Complete retained file roster/bytes differ')
    native=json.loads((out/'native/build.json').read_text());require_native(out/'native',native,proof['source_inputs'])
    require(proof.get('libc_profile')==native.get('libc_profile'),'Shared qualification libc profile differs')
    require(proof['image']==native['artifact'],'Actual native image summary differs')
    original=json.loads((out/'original/original-build.json').read_text())
    require_original(out/'original',original,executed/'original')
    require(original.get('libc_profile')==proof['libc_profile'],'Original/native shared libc profile differs')
    require(proof['original']==original,'Actual original execution summary differs')
    driver=proof['driver'];python=Path(driver['path'])
    require(python.is_absolute() and identity(out/'driver/python-retained')==driver['identity'],
            'Actual qualification interpreter identity omitted')
    version=execution(out/'driver','python-version',[python,'--version'],b'',0,10)
    require(version.decode().strip()==driver['version'] and re_python_version(driver['version']),
            'Actual qualification interpreter version differs')
    require([row['name'] for row in proof['cases']]==list(SCENARIOS),'Complete original/native scenario roster omitted')
    expected=[]
    for scenario in SCENARIOS:
        pair=require_pair(out/'cases'/scenario,executed/'cases'/scenario,scenario,python,
                          original['artifacts']['cdylib']['sha256'])
        expected.append(pair)
    require(proof['cases']==expected,'Original/native actual thread observation summary differs')
    protocol,c=require_normal(out,executed)
    require(proof['protocol']==protocol and proof['c_callers']==c,'Normal route/C caller summary differs')
    require(all(proof[key] is False for key in ('runtime_host_business_proxy','whole_worker_native',
                'production_activation','rust_retired')),'Unqualified runtime or retirement claim')
    if negatives:
        report=json.loads((out/'readback-controls.json').read_text())
        require(report==proof['readback_controls'] and report['status']=='PASS' and report['baseline_unchanged'] is True
                and [row['name'] for row in report['rows']]==list(MUTANT_NAMES),'Mandatory readback control roster omitted')
        mutant_root=out.with_name(out.name+'-readback-mutants')
        require(sorted(p.name for p in mutant_root.iterdir())==sorted(MUTANT_NAMES),'Retained negative evidence roster differs')
        for row in report['rows']:
            require(row['status']=='REFUSED','Readback control did not refuse')
            try:validate(mutant_root/row['name'],current_source=current_source,negatives=False)
            except (ValueError,KeyError,TypeError,FileNotFoundError,UnicodeError,struct.error) as error:
                detail=str(error).replace(str(mutant_root/row['name']),'<mutant>')
                require(type(error).__name__==row['exception'] and detail==row['detail'],
                        'Retained omission/forgery no longer yields its actual recorded refusal')
            else:raise ValueError('Retained omission/forgery was accepted: '+row['name'])
    return proof


def re_python_version(value):
    import re
    return re.fullmatch(r'Python 3\.[0-9]+\.[0-9]+',value) is not None


def mutation_controls(out):
    out=Path(out);before=retained(out);baseline=(out/'qualification.json').read_bytes()
    root=new_output(out.with_name(out.name+'-readback-mutants'));rows=[]
    for name in MUTANT_NAMES:
        target=root/name;shutil.copytree(out,target,copy_function=os.link)
        proof=json.loads((target/'qualification.json').read_text())
        def replace(path,raw):
            path=target/path;path.unlink();path.write_bytes(raw)
        def change(path,function):
            value=json.loads((target/path).read_text());function(value)
            replace(path,(json.dumps(value,sort_keys=True,indent=2)+'\n').encode());return value
        def original(function):
            proof['original']=change('original/original-build.json',function)
        def report(scenario,backend,function):
            value=change('cases/'+scenario+'/'+backend+'/report.json',function)
            next(row for row in proof['cases'] if row['name']==scenario)[backend]=value
            return value
        if name=='missing-original-library':(target/'original/shared-reference.so').unlink()
        elif name=='missing-original-executable':(target/'original/shared-reference').unlink()
        elif name=='empty-original-commands':original(lambda p:p.update(compiler_commands=[]))
        elif name=='wrong-original-compiler-version':original(lambda p:p.update(rustc_version='rustc 0.0.0'))
        elif name=='missing-cargo-execution':
            for filename in ('dependency-0.stderr','dependency-1.stderr','dependency-0.command.json','dependency-1.command.json'):
                (target/'original'/filename).unlink()
        elif name=='missing-anyhow-dependency':
            key=next(k for k in proof['original']['retained_dependency_inputs'] if '/libanyhow-' in k)
            (target/'original'/key).unlink()
            def remove_dependency(p):
                p['retained_dependency_inputs'].pop(key)
                p['dependency_inputs'].pop(str(Path(p['executed_directory'])/key))
            original(remove_dependency)
        elif name=='wrong-case-argv':change('cases/success/original.command.json',lambda p:p.update(argv=['/bin/false']))
        elif name=='missing-kernel-notification':report('success','native',lambda p:p.update(actual_set_pause=[]))
        elif name=='wrong-native-futex-address':
            def shift(p):
                blocked=p['actual_set_pause'][0]['blocked_worker'];blocked['address']+=4
                words=blocked['syscall_raw'].split();words[1]=hex(blocked['address']);blocked['syscall_raw']=' '.join(words)+'\n'
            report('success','native',shift)
        elif name=='writable-executable-native-mapping':
            report('success','native',lambda p:p['mapping']['maps'].__setitem__(0,p['mapping']['maps'][0].replace('r-xp','rwxp')))
        elif name=='missing-owned-result-lifetime':
            report('success','native',lambda p:p['phases'][0]['rows'][0].update(lifetime=None))
        elif name=='wrong-fork-wait-status':report('fork-after-complete','native',lambda p:p['fork'].update(wait_status=9))
        elif name=='wrong-result-both-observers':
            for backend in ('original','native'):
                raw=bytearray((target/'cases/success'/backend/'contended-00.raw').read_bytes());struct.pack_into('<I',raw,20,77)
                replace('cases/success/'+backend+'/contended-00.raw',raw)
                def wrong(p):
                    row=p['phases'][0]['rows'][0];row['observation']=controls.fields(raw)
                    if row['lifetime'] is not None:row['lifetime']['snapshot_after_hex']=raw.hex()
                report('success',backend,wrong)
        elif name=='empty-phase-roster':report('success','native',lambda p:p.update(phases=[]))
        elif name=='empty-native-source-closure':change('native/build.json',lambda p:p.update(source_inputs={},source_after={}))
        elif name=='minimal-native-emitter-receipt':
            change('native/build.json',lambda p:p.update(emitter={'claims':{'fallback_used':False,'python_emitter_used':False}}))
        elif name=='missing-held-compiler-execution':
            for filename in ('compiler.receipt.json','compiler.stdin.raw','compiler.stdout.raw','compiler.stderr.raw'):
                (target/'native'/filename).unlink()
        elif name=='renamed-emitter-controls':
            change('native/build.json',lambda p:[row.update(name='unrelated-'+str(i)) for i,row in enumerate(p['emitter_calls'])])
        elif name=='missing-protocol-raw':(target/'protocol/repeat-native.stdout.raw').unlink()
        elif name=='wrong-protocol-command':change('protocol/repeat-native.command.json',lambda p:p.update(argv=['/bin/true']))
        elif name=='missing-c-caller':(target/'c-callers/c11').unlink()
        elif name=='empty-case-roster':proof['cases']=[]
        elif name=='changed-image-relabelled':
            path='native/worker-subreaper-shared.elf';raw=bytearray((target/path).read_bytes());raw[contract.ENTRIES['install']]^=1
            replace(path,raw);change('native/build.json',lambda p:p['artifact'].update(sha256=contract.digest(raw)))
            proof['image']['sha256']=contract.digest(raw)
        elif name=='false-whole-worker-claim':proof['whole_worker_native']=True
        elif name=='empty-native-inspection-tool-identities':change('native/build.json',lambda p:p.update(build_tools_sha256={}))
        elif name=='missing-native-linker-identity':
            change('native/link.receipt.json',lambda p:p.pop('linker_sha256'))
            change('native/build.json',lambda p:p['link'].pop('linker_sha256'))
        elif name=='zero-initializer-thread-identity':
            def zero_initializer(p):
                event=p['actual_set_pause'][0];old=event['initializer_tid'];event['initializer_tid']=0
                raw=bytearray.fromhex(event['request_hex']);struct.pack_into('<I',raw,8,0);event['request_hex']=raw.hex()
                next(row for row in p['phases'][0]['rows'] if row['tid']==old)['tid']=0
            report('success','native',zero_initializer)
        elif name=='wrong-libc-profile':
            other=next(key for key in contract.IMAGE_SHA256_BY_PROFILE if key!=proof['libc_profile']['profile'])
            change('native/build.json',lambda p:p['libc_profile'].update(profile=other))
        elif name=='missing-profile-image':
            other=next(key for key in contract.IMAGE_SHA256_BY_PROFILE if key!=proof['libc_profile']['profile'])
            (target/'native'/(other+'.elf')).unlink()
        elif name=='empty-profile-emitter-calls':
            change('native/build.json',lambda p:p.update(profile_emitter_calls=[]))
        elif name=='profile-alias-swapped':
            other=next(key for key in contract.IMAGE_SHA256_BY_PROFILE if key!=proof['libc_profile']['profile'])
            raw=(target/'native'/(other+'.elf')).read_bytes()
            replace('native/worker-subreaper-shared.elf',raw)
            change('native/build.json',lambda p:p['artifact'].update(sha256=contract.digest(raw)))
            proof['image']['sha256']=contract.digest(raw)
        else:raise ValueError('Unknown mandatory readback control')
        proof['retained_files']=retained(target);replace('qualification.json',(json.dumps(proof,sort_keys=True,indent=2)+'\n').encode())
        try:validate(target,negatives=False)
        except (ValueError,KeyError,TypeError,FileNotFoundError,UnicodeError,struct.error) as error:
            rows.append({'name':name,'status':'REFUSED','exception':type(error).__name__,
                         'detail':str(error).replace(str(target),'<mutant>')})
        else:raise ValueError('Actual resealed omission/forgery was accepted: '+name)
    require(retained(out)==before and (out/'qualification.json').read_bytes()==baseline,'Readback controls changed baseline evidence')
    report={'status':'PASS','baseline_unchanged':True,'rows':rows}
    save_json(out/'readback-controls.json',report);return report


def qualify(output):
    out=new_output(Path(output));before=sources()
    selected_libc=current_profile()
    for name in before:
        dest=out/'source'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/name).read_bytes())
    image,native=build(out/'native')
    original_out=out/'original';original_out.mkdir();artifacts,original=compile_original(original_out)
    require(native.get('libc_profile')==original.get('libc_profile')==selected_libc,
            'Original/native shared libc profile changed during construction')
    python=Path(sys.executable).resolve(strict=True);driver_out=out/'driver';driver_out.mkdir()
    shutil.copyfile(python,driver_out/'python-retained')
    receipt,stdout,stderr=normal.execute([python,'--version'],driver_out,'python-version',timeout=10)
    require(receipt['exit_code']==0 and not receipt['timed_out'] and not stderr,'Actual Python driver identification failed')
    driver={'path':str(python),'identity':identity(python),'version':stdout.decode().strip()}
    cases=[]
    for scenario in SCENARIOS:
        directory=out/'cases'/scenario;directory.mkdir(parents=True)
        for backend,artifact in (('original',artifacts['cdylib']),('native',image)):
            argv=control_argv(python,backend,artifact,original['artifacts']['cdylib']['sha256'],scenario,directory/backend)
            receipt,stdout,stderr=normal.execute(argv,directory,backend,timeout=25)
            require(receipt['exit_code']==0 and not receipt['timed_out'] and not stderr,
                    'Actual original/native concurrency control failed: '+scenario+':'+backend)
        cases.append(require_pair(directory,directory,scenario,python,original['artifacts']['cdylib']['sha256']))
    protocol=normal.protocol(image,artifacts['bin'],out/'protocol')
    c=normal.c_callers(image,out/'c-callers')
    after=sources();require(before==after,'Qualification sources changed during actual execution')
    require_current(selected_libc)
    proof={'schema':'trnm.worker-subreaper-shared-qualification.v1','status':'PASS','executed_output':str(out),
           'source_inputs':before,'source_after':after,'image':native['artifact'],'original':original,'driver':driver,
           'libc_profile':selected_libc,
           'cases':cases,'protocol':protocol,'c_callers':c,'retained_files':retained(out),
           'runtime_host_business_proxy':False,'whole_worker_native':False,'production_activation':False,'rust_retired':False}
    save_json(out/'qualification.json',proof);validate(out,negatives=False)
    proof['readback_controls']=mutation_controls(out);proof['retained_files']=retained(out)
    save_json(out/'qualification.json',proof);validate(out);return proof


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--readback',action='store_true');args=parser.parse_args()
    proof=validate(args.output) if args.readback else qualify(args.output)
    print(json.dumps({'status':proof['status'],'cases':len(proof['cases']),'image':proof['image']},sort_keys=True))
