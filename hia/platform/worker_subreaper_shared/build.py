"""Build and retain the actual HIA shared Once/complete install graph."""
from pathlib import Path
import argparse
import fcntl
import json
import os
import subprocess
import time
from hia.platform.build import new_output
from hia.platform.worker_proc_identity.build import TOOLS, instructions, run_tool
from hia.platform.worker_subreaper_install.build import build as build_frozen
from hia.platform.worker_subreaper_install.libc_profile import current_profile, require_current, PROFILES
from hia.platform.worker_subreaper_shared import contract
from hia.platform.worker_subreaper_shared.authoring.generate_emitter import reference, generate
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain, build_native

HERE=Path(__file__).resolve().parent


def save_json(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")


def held_producer(out,wire,compiler):
    """Retain actual sealed-compiler argv, streams and execution outcome."""
    raw=compiler.read_bytes()
    if contract.digest(raw)!=contract.COMPILER_SHA256:raise ValueError("Exact native compiler required")
    (out/"native-compiler.elf").write_bytes(raw)
    (out/"compiler.stdin.raw").write_bytes(wire)
    fd=os.memfd_create("trnm-shared-install-compiler",os.MFD_ALLOW_SEALING)
    try:
        position=0
        while position<len(raw):
            count=os.write(fd,raw[position:])
            if count<=0:raise OSError("Short native compiler capture")
            position+=count
        os.fchmod(fd,0o500)
        fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
        seals=fcntl.fcntl(fd,getattr(fcntl,"F_GET_SEALS",1034))
        if seals!=15:raise ValueError("Native compiler capture is not sealed")
        argv=["/proc/self/fd/"+str(fd)]; started=time.monotonic()
        try:
            result=subprocess.run(argv,input=wire,capture_output=True,timeout=30,
                cwd=HIA_ROOT.parent,env={"PATH":""},pass_fds=(fd,))
            stdout,stderr,code,timed_out=result.stdout,result.stderr,result.returncode,False
        except subprocess.TimeoutExpired as error:
            stdout,stderr,code,timed_out=error.stdout or b"",error.stderr or b"",None,True
        (out/"compiler.stdout.raw").write_bytes(stdout)
        (out/"compiler.stderr.raw").write_bytes(stderr)
        receipt={"argv":argv,"cwd":str(HIA_ROOT.parent),"environment":{"PATH":""},"pass_fds":[fd],
                 "seals":seals,"compiler_sha256":contract.digest(raw),"timeout_seconds":30,
                 "timed_out":timed_out,"exit_code":code,"seconds":time.monotonic()-started,
                 "stdin_sha256":contract.digest(wire),"stdout_sha256":contract.digest(stdout),
                 "stderr_sha256":contract.digest(stderr)}
        save_json(out/"compiler.receipt.json",receipt)
        if code!=0 or timed_out or stderr:raise ValueError("Held native compiler execution failed")
        return stdout,receipt
    finally:os.close(fd)


def build(output):
    out=new_output(Path(output)); pinned_toolchain()
    selected_libc=current_profile()
    actual={p.relative_to(HERE).as_posix() for p in HERE.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts}
    if actual!=set(contract.OWN_FILES):raise ValueError('Shared owner source roster differs')
    names=set(contract.BUILD_INPUTS)
    captured={name:contract.digest((HIA_ROOT/name).read_bytes()) for name in sorted(names)}
    tools={name:contract.digest(path.read_bytes()) for name,path in TOOLS.items()}
    (out/'inspection-tools').mkdir()
    for name,path in TOOLS.items():
        raw=path.read_bytes()
        if contract.digest(raw)!=tools[name]:raise ValueError('Native inspection tool changed during capture')
        (out/'inspection-tools'/name).write_bytes(raw)
    if contract.digest((HERE/'adapter_linux_x64.S').read_bytes())!=contract.ASSEMBLY_SHA256:
        raise ValueError("Reviewed complete shared installation source changed")
    if (HERE/'emitter.hepta').read_bytes()!=generate():raise ValueError("Source-owned HIA emitter differs")
    frozen_paths,frozen_proof=build_frozen(out/'frozen-install')
    if frozen_proof.get('libc_profile')!=selected_libc:raise ValueError('Shared installation dependency libc profile changed')
    frozen_profiles={name:frozen_paths[name+'-worker-install'].read_bytes() for name in PROFILES}
    frozen=frozen_paths['worker-install'].read_bytes()
    expected,body=reference(frozen,profile=selected_libc['profile'])
    if (len(body),contract.digest(body))!=(contract.BODY_BYTES,contract.BODY_SHA256):
        raise ValueError("Reviewed shared Once instructions changed")
    if [i for i,(a,b) in enumerate(zip(frozen,expected[4096:4096+len(frozen)],strict=True)) if a!=b]!=[176+0x6E8]:
        raise ValueError("Frozen install derivation changed more than the publication return")
    (out/'adapter.text').write_bytes(body)
    rows,decoded=instructions(out/'adapter.text'); (out/'adapter.disassembly.txt').write_text(decoded)
    if any(op in ('int','int3','sysenter') for _,op,_ in rows):raise ValueError("Unexpected kernel transfer")
    obj=out/'adapter.o';run_tool('as','--64',HERE/'adapter_linux_x64.S','-o',obj)
    symbols=run_tool('readelf','-sW',obj).decode()
    for name,offset in contract.ENTRIES.items():
        matches=[line.split() for line in symbols.splitlines() if line.split()[-1:]==['shared_'+name]]
        if len(matches)!=1 or int(matches[0][1],16)!=offset-232:raise ValueError("Shared callable entry changed")
    calls=[];profile_calls=[];images={};profile_images={}
    def capture(name,args,result,*,profile=False):
        directory=out/('emitter-profile-calls' if profile else 'emitter-calls')/name;directory.mkdir(parents=True)
        for index,label in enumerate(('request','output','scratch')):
            (directory/(label+'.before.raw')).write_bytes(args[index])
            (directory/(label+'.after.raw')).write_bytes(result.arguments[index])
        row={'name':name,'status':result.status,'process_exit_code':result.returncode,
             'abi_status':result.abi_status,'value':result.value,'stderr':result.stderr}
        save_json(directory/'receipt.json',row)
        (profile_calls if profile else calls).append(row)
    payload=contract.REQUEST+frozen
    with NativeModule(HERE/'emitter.hepta',byte_exports=('f0',),backend='selfhost') as emitter:
        for profile_name in PROFILES:
            variant_frozen=frozen_profiles[profile_name]
            variant_expected,variant_body=reference(variant_frozen,profile=profile_name)
            if variant_body!=body:raise ValueError('Shared profile changed the Once adapter')
            variant_payload=contract.REQUEST+variant_frozen
            variant_args=[variant_payload,b'\xa5'*(contract.IMAGE_BYTES+17),b'canary']
            variant_result=emitter.call('f0',variant_args).require_returned()
            if (variant_result.abi_status,variant_result.value,variant_result.arguments)!=(
                    0,contract.IMAGE_BYTES,[variant_payload,variant_expected+b'\xa5'*17,b'canary']):
                raise ValueError('Actual HIA shared profile image differs from complete independent construction')
            capture(profile_name,variant_args,variant_result,profile=True)
            variant=variant_result.arguments[1][:contract.IMAGE_BYTES]
            elf=contract.inspect_image(variant,profile=profile_name)
            images[profile_name]=variant
            profile_images[profile_name]={'bytes':len(variant),'sha256':contract.digest(variant),'elf':elf}
        args=[payload,b'\xa5'*(contract.IMAGE_BYTES+17),b'canary']
        result=emitter.call('f0',args).require_returned()
        if (result.abi_status,result.value,result.arguments)!=(0,contract.IMAGE_BYTES,[payload,expected+b'\xa5'*17,b'canary']):
            raise ValueError("Actual HIA emitter differs from complete independent shared owner")
        capture('exact',args,result);image=result.arguments[1][:contract.IMAGE_BYTES]
        specs=(('empty',b'',contract.IMAGE_BYTES),('short',payload[:-1],contract.IMAGE_BYTES),
               ('long',payload+b'x',contract.IMAGE_BYTES),('wrong',b'wrongtag'+frozen,contract.IMAGE_BYTES),
               ('empty-output',payload,0),('short-output',payload,contract.IMAGE_BYTES-1),
               ('invalid-before-capacity',b'wrongtag'+frozen,0))
        for name,request,size in specs:
            args=[request,b'\xa5'*size,b'unchanged'];result=emitter.call('f0',args).require_returned()
            if (result.abi_status,result.value,result.arguments)!=(0,0xfffffffe,args):
                raise ValueError("Actual HIA refusal changed output or accepted malformed input")
            capture(name,args,result)
        receipt=emitter.receipt;document=emitter.document
        (out/'emitter.so').write_bytes(emitter.library.read_bytes())
    if receipt['claims']['fallback_used'] or receipt['claims']['python_emitter_used']:
        raise ValueError("Native shared installation construction selected a fallback")
    from hepta.hia_agent_assembly import render_assembly
    selected=dict(document);selected['module']='selfhost_elf';wire=render_assembly(selected).encode()
    (out/'emitter.wire').write_bytes(wire);save_json(out/'emitter.core.json',document)
    compiler=Path(os.environ['HIA_NATIVE_COMPILER']).resolve(strict=True)
    object_receipt,object_document=build_native(HERE/'emitter.hepta',out/'emitter.o',
        byte_exports=('f0',),kind='object',backend='selfhost',compiler=str(compiler),compiler_sha256=contract.COMPILER_SHA256)
    if object_document!=document or object_receipt['object_sha256']!=receipt['object_sha256']:
        raise ValueError("Fresh object differs from actual native shared emitter")
    save_json(out/'emitter-object.receipt.json',object_receipt)
    produced,producer=held_producer(out,wire,compiler)
    if produced!=(out/'emitter.o').read_bytes():raise ValueError("Held compiler did not produce actual emitter object")
    linker=Path('/usr/bin/ld').resolve(strict=True)
    linker_bytes=linker.read_bytes();linker_hash=contract.digest(linker_bytes)
    (out/'linker.elf').write_bytes(linker_bytes)
    command=[str(linker),'-m','elf_x86_64','-shared','-z','defs','-z','noexecstack','-z','relro','-z','now',
             '--build-id=none','--hash-style=both',str(out/'emitter.o'),'-lc','-o',str(out/'emitter-relinked.so')]
    result=subprocess.run(command,capture_output=True,timeout=30,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
    (out/'link.stdout.raw').write_bytes(result.stdout);(out/'link.stderr.raw').write_bytes(result.stderr)
    link={'argv':command,'exit_code':result.returncode,'timed_out':False,'timeout_seconds':30,
          'linker_sha256':linker_hash};save_json(out/'link.receipt.json',link)
    if result.returncode or result.stdout or result.stderr or (out/'emitter-relinked.so').read_bytes()!=(out/'emitter.so').read_bytes():
        raise ValueError("Actual captured native object did not reproduce executed shared emitter")
    for name,value in frozen_proof['source_inputs'].items():
        if name in captured and captured[name]!=value:raise ValueError("Frozen/shared source changed during build")
        captured[name]=value
    for row in receipt['chain_migration']['inputs']:
        name,value=row['path'],row['sha256']
        if name in captured and captured[name]!=value:raise ValueError("Shared source changed during native emission")
        captured[name]=value
    for name,value in captured.items():
        source=HIA_ROOT/name
        if source.is_symlink() or contract.digest(source.read_bytes())!=value:raise ValueError("Shared source closure changed")
        target=out/'source'/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(source.read_bytes())
    if any(contract.digest(TOOLS[name].read_bytes())!=value for name,value in tools.items()):
        raise ValueError("Shared build inspection tool changed")
    if contract.digest(compiler.read_bytes())!=contract.COMPILER_SHA256:raise ValueError("Native compiler changed")
    if contract.digest(linker.read_bytes())!=linker_hash:raise ValueError('Native linker changed during actual construction')
    require_current(selected_libc)
    profile=contract.inspect_image(image,profile=selected_libc['profile'])
    if image!=images[selected_libc['profile']]:raise ValueError('Selected shared profile emission changed')
    for profile_name,variant in images.items():
        variant_path=out/(profile_name+'.elf');variant_path.write_bytes(variant);variant_path.chmod(0o500)
    path=out/'worker-subreaper-shared.elf';path.write_bytes(image);path.chmod(0o500)
    proof={'schema':'trnm.worker-subreaper-shared-build.v1','status':'PASS',
           'artifact':{'bytes':len(image),'sha256':contract.digest(image),'elf':profile},'entries':contract.ENTRIES,
           'libc_profile':selected_libc,'profile_images':profile_images,'profile_emitter_calls':profile_calls,
           'source_inputs':captured,'source_after':captured.copy(),'build_tools_sha256':tools,
           'frozen_install':frozen_proof,'frozen_image_sha256':contract.frozen_sha256(selected_libc['profile']),
           'frozen_derivation':[{'offset':176+0x6E8,'old_hex':'41','new_hex':'c3'}],
           'emitter':receipt,'emitter_object':object_receipt,'compiler_invocation':producer,
           'link':link,'emitter_calls':calls,'runtime_host_business_proxy':False,'runtime_host_language':False,
           'whole_worker_native':False,'production_activation':False}
    save_json(out/'build.json',proof)
    return path,proof


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();path,proof=build(args.output)
    print(json.dumps({'path':str(path),**proof['artifact']},sort_keys=True))
