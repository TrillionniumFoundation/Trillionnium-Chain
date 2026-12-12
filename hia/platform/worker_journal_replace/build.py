"""Build actual HIA products into the complete snapshot replacement owner."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
from hia.platform.build import new_output
from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.platform.worker_journal_replace import contract
from hia.platform.worker_journal_replace.authoring.generate_emitter import reference, generate
from hia.platform.worker_journal_read.build import build as build_reader
from hia.platform.worker_journal_lock.build import build as build_lock
from hia.platform.worker_journal_write.build import build as build_writer
from hia.platform.worker_journal_read import contract as reader_contract
from hia.platform.worker_journal_lock import contract as lock_contract
from hia.platform.worker_journal_write import contract as writer_contract
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HIA_ROOT.parent
TOOLS = {name: Path('/usr/bin',name).resolve(strict=True)
         for name in ('as','ld','objcopy','readelf','nm')}
KERNELS = {'encode': HIA_ROOT/'src/worker_agent/journal_ingress_encode.hepta',
           'digest': HIA_ROOT/'src/worker_agent/journal_snapshot_digest.hepta'}


def save(path, data):
    Path(path).write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')


def identity(path):
    raw=Path(path).read_bytes()
    return {'bytes':len(raw),'sha256':contract.digest(raw)}


def sources():
    paths={p.relative_to(ROOT).as_posix() for p in HERE.rglob('*')
           if p.is_file() and '__pycache__' not in p.parts}
    for dependency in (reader_contract,lock_contract,writer_contract):
        paths.update('hia/'+p for p in dependency.BUILD_INPUTS)
        paths.update(dependency.ROOT_INPUTS)
    paths.update({
        'hia/components.json','hia/toolchain.lock.json','hia/tools/toolchain.py',
        'hia/tests/native_support.py','hia/platform/elf_object_storage.py',
        'hia/platform/worker_journal_next_task/contract.py',
        'hia/src/worker_agent/journal_ingress_encode.hepta',
        'hia/src/worker_agent/journal_ingress_encode.md',
        'hia/tests/test_worker_journal_ingress_encode.py',
        'hia/tools/generate_worker_journal_ingress_encode.py',
        'hia/src/worker_agent/journal_snapshot_digest.hepta',
        'hia/src/worker_agent/journal_snapshot_digest.md',
        'hia/tests/test_worker_journal_snapshot_digest.py',
        'hia/tools/generate_worker_journal_snapshot_digest.py',
        'hia/src/bench/text.hepta','hia/src/codec/json_primitives.hepta',
        'hia/src/crypto/sha256_stream.hepta','hia/tests/original_locked_graph.py',
        'hia/tools/ml_dsa_original.py','rust-toolchain.toml',
        'trillionnium/crates/trnm-worker-agent/src/main.rs',
        'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs',
        'trillionnium/crates/trnm-worker-agent/Cargo.toml','trillionnium/Cargo.lock',
        'tests/fuzz/Cargo.lock','hia/platform/worker_journal_next_task/dependency_profile.py',
        'hia/tools/current_rust_reference.py',
    })
    if (ROOT/'hia/tests/test_worker_journal_replace.py').exists():
        paths.add('hia/tests/test_worker_journal_replace.py')
    return {p:identity(ROOT/p) for p in sorted(paths)}


def build(output):
    out=new_output(Path(output));pinned_toolchain()
    before=sources();save(out/'source-before.json',before)
    for p in before:
        target=out/'source'/p;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/p,target)
    tools={name:identity(path) for name,path in TOOLS.items()}
    preflight=out/'preflight';preflight.mkdir()
    completed=subprocess.run(COMMAND,cwd=ROOT,capture_output=True,timeout=30)
    (preflight/'stdout.raw').write_bytes(completed.stdout)
    (preflight/'stderr.raw').write_bytes(completed.stderr)
    save(preflight/'receipt.json',{'argv':COMMAND,'cwd':str(ROOT),'exit_code':completed.returncode,
        'timed_out':False,'timeout_seconds':30,
        'stdout':{'bytes':len(completed.stdout),'sha256':contract.digest(completed.stdout)},
        'stderr':{'bytes':len(completed.stderr),'sha256':contract.digest(completed.stderr)}})
    require_audit(preflight)
    reader_path,reader_proof=build_reader(out/'reader')
    lock_path,lock_proof=build_lock(out/'lock')
    writer_path,writer_proof=build_writer(out/'writer')
    reader,lock=reader_path.read_bytes(),lock_path.read_bytes()
    contract.images(reader,lock)
    expected=reference(reader,lock,out/'reference')
    contract.require((HERE/'emitter.hepta').read_bytes()==generate(reader,lock),
                     'Replacement constructor does not match current reviewed source')
    request=contract.REQUEST+lock[:8192]+reader
    constructor=out/'constructor';constructor.mkdir()
    calls=[]
    with NativeModule(HERE/'emitter.hepta',backend='selfhost',byte_exports=('f0',)) as emitter:
        arguments=[request,b'\xa5'*(len(expected)+17),b'owned-constructor-scratch']
        observed=emitter.call('f0',arguments,timeout=60).require_returned()
        contract.require(observed.value==len(expected)
                         and observed.arguments==[request,expected+b'\xa5'*17,arguments[2]],
                         'Actual HIA replacement constructor differs from exact source')
        owner=observed.arguments[1][:len(expected)]
        for index,name in enumerate(('request','output','scratch')):
            (constructor/(name+'.before.raw')).write_bytes(arguments[index])
            (constructor/(name+'.after.raw')).write_bytes(observed.arguments[index])
        calls.append({'case':'exact','value':observed.value,'abi_status':observed.abi_status})
        for label,supplied,capacity in (('empty',b'',len(expected)),
            ('wrong-tag',b'wrongtag'+request[8:],len(expected)),
            ('trailing',request+b'x',len(expected)),('short-output',request,len(expected)-1)):
            arguments=[supplied,b'\xa5'*capacity,b'owned-constructor-scratch']
            observed=emitter.call('f0',arguments,timeout=60).require_returned()
            contract.require(observed.value==0xfffffffe and observed.arguments==arguments,
                             'Constructor refusal changed owned allocations: '+label)
            calls.append({'case':label,'value':observed.value,'abi_status':observed.abi_status})
        shutil.copy2(emitter.library,constructor/'emitter.so')
        emitter_receipt=emitter.receipt;save(constructor/'build.json',emitter_receipt)
    (out/'owner.o').write_bytes(owner)
    compiler=os.environ['HIA_NATIVE_COMPILER']
    contract.require(identity(compiler)['sha256']==contract.COMPILER_SHA256,'Pinned compiler changed')
    constructor_receipt,constructor_core=build_native(HERE/'emitter.hepta',constructor/'emitter.o',
        backend='selfhost',kind='object',byte_exports=('f0',),compiler=compiler,
        compiler_sha256=contract.COMPILER_SHA256)
    contract.require(constructor_receipt['object_sha256']==emitter_receipt['object_sha256'],
                     'Executed and retained constructor machine objects differ')
    save(constructor/'object-build.json',constructor_receipt)
    save(constructor/'core.json',constructor_core)
    kernel_proofs={}
    for name,source in KERNELS.items():
        required=contract.ENCODER_SHA256 if name=='encode' else contract.DIGEST_SHA256
        contract.require(identity(source)['sha256']==required,'Qualified business source changed: '+name)
        receipt,core=build_native(source,out/(name+'.o'),backend='selfhost',kind='object',
            byte_exports=('f0',),compiler=compiler,compiler_sha256=contract.COMPILER_SHA256)
        contract.require(not receipt['claims']['fallback_used'] and not receipt['claims']['python_emitter_used'],
                         'Actual selfhost business machine code required')
        save(out/(name+'-build.json'),receipt);save(out/(name+'-core.json'),core)
        kernel_proofs[name]=receipt
    renames={}
    for label,source,target,old,new in (
        ('writer',writer_path.parent/'owner.o',out/'writer-owned.o','_start','wjr_writer_unused_start'),
        ('encode',out/'encode.o',out/'encode-owned.o','f0','wjr_encode'),
        ('digest',out/'digest.o',out/'digest-owned.o','f0','wjr_digest')):
        argv=[str(TOOLS['objcopy']),'--redefine-sym',old+'='+new,str(source),str(target)]
        completed=subprocess.run(argv,capture_output=True,timeout=30,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
        (out/(label+'-rename.stdout.raw')).write_bytes(completed.stdout)
        (out/(label+'-rename.stderr.raw')).write_bytes(completed.stderr)
        contract.require(completed.returncode==0 and not completed.stdout and not completed.stderr,
                         'Private native export rename failed')
        renames[label]={'argv':argv,'exit_code':completed.returncode,
                       **contract.verify_renamed_object(source.read_bytes(),target.read_bytes(),old,new)}
        save(out/(label+'-rename.json'),renames[label])
    objects=[out/name for name in ('owner.o','writer-owned.o','encode-owned.o','digest-owned.o')]
    links,artifacts,platform_inputs={},{},{}
    for kind,filename in (('shared','owner.so'),('normal','owner.elf')):
        target=out/filename
        argv=[str(TOOLS['ld']),'-m','elf_x86_64','-z','defs','-z','noexecstack','-z','relro','-z','now',
              '--build-id=none','--hash-style=both','-Bsymbolic-functions',
              '--version-script='+str(HERE/'owned.map'),'-T',str(HERE/'owner_sections.ld'),'-t']
        argv+=['-shared'] if kind=='shared' else ['-e','_start','--dynamic-linker='+writer_contract.INTERPRETER]
        argv += [*(str(p) for p in objects),'-lc','-o',str(target)]
        completed=subprocess.run(argv,capture_output=True,timeout=30,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
        (out/(kind+'-link.stdout.raw')).write_bytes(completed.stdout)
        (out/(kind+'-link.stderr.raw')).write_bytes(completed.stderr)
        contract.require(completed.returncode==0 and not completed.stderr,
                         'Native replacement link failed: '+completed.stderr.decode(errors='replace'))
        traced=completed.stdout.decode().splitlines()
        contract.require(traced[:4]==list(map(str,objects)),'Link trace lacks actual HIA products')
        for name in traced[4:]:
            path=Path(name);contract.require(path.is_absolute() and path.is_file(),'Unaccounted platform input')
            current={'resolved':str(path.resolve(strict=True)),**identity(path)}
            contract.require(name not in platform_inputs or platform_inputs[name]==current,'Platform input changed')
            platform_inputs[name]=current
        links[kind]={'argv':argv,'exit_code':completed.returncode,'traced_inputs':traced}
        artifacts[kind]={'filename':filename,**identity(target),
                         'elf':contract.inspect_linked(target.read_bytes(),reader,lock,kind)}
        target.chmod(0o500)
        for name,flags in (('headers',['-lW']),('dynamic',['-dW']),('relocations',['-rW']),('symbols',['-sW'])):
            seen=subprocess.run([str(TOOLS['readelf']),*flags,str(target)],capture_output=True,check=True,timeout=15)
            (out/(kind+'-'+name+'.stdout.raw')).write_bytes(seen.stdout)
            (out/(kind+'-'+name+'.stderr.raw')).write_bytes(seen.stderr)
    after=sources();contract.require(after==before,'Replacement source changed during construction')
    save(out/'source-after.json',after)
    (out/'build-tools').mkdir()
    for name,path in TOOLS.items():
        contract.require(identity(path)==tools[name],'Build tool changed')
        shutil.copy2(path,out/'build-tools'/name)
    (out/'platform-inputs').mkdir()
    for index,(name,value) in enumerate(sorted(platform_inputs.items())):
        contract.require(identity(name)=={k:value[k] for k in ('bytes','sha256')},'Platform input changed after linking')
        shutil.copy2(name,out/'platform-inputs'/str(index));value['retained']='platform-inputs/'+str(index)
    proof={'schema':'trnm.worker-journal-replace-build.v1','status':'PASS','source_inputs':before,
           'source_after':after,'build_tools':tools,'reader':reader_proof,'lock':lock_proof,'writer':writer_proof,
           'constructor':emitter_receipt,'constructor_calls':calls,'owner_object':identity(out/'owner.o'),
           'kernels':kernel_proofs,'renames':renames,'links':links,'artifacts':artifacts,
           'platform_inputs':platform_inputs,'genuine_hia_typed_encoding':True,'genuine_hia_digest':True,
           'owner_glue':'reviewed-x86-64-emitted-by-HIA-constructor','runtime_host_business_proxy':False,
           'whole_worker_native':False,'production_activation':False,'rust_retired':False,
           'semantic_qualification_by_this_build':False,'allocator_unwind_equivalence':False}
    save(out/'build.json',proof)
    return out/'owner.elf',proof


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True)
    args=parser.parse_args();path,proof=build(args.output)
    print(json.dumps({'status':proof['status'],'executable':str(path),'sha256':identity(path)['sha256']}))
