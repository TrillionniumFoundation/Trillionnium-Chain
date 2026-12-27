"""Reproduce the standalone mathematical AArch64 Direct emulation observation."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys

UPSTREAM='62649f3b05e84ef1309837de52958ca6df8fb923'
TREE='189b18b3532ac745743e4deed2d560ec10250f27'
MATH_BLOB='41c31d06178483a4181f07b95426b88b6dc3b43d'
MANIFEST_BLOB='c90fc158da92ac97bf57b749a66a949882e62005'
TARGET_BLOB='c24e7d9815dfdc0293f36d3cc392ed2fc126192b'
OLD_REPLAY_SHA='4a7106f88d4f52a66446793b95d0771ba387cea0160f9df8e284e0aa4051b011'
PUBLIC_REPLAY_SHA='5fae5f2745870d9221ce13283a65688fd69da45f999fcc416d67106ec85418c6'
TOOL_DIGESTS={'rustc':'ba4b837efb6612dfa8d941c5a72b8a50d1d03a0f36216743b173949aa8d9eb75','lld':'d9e01686cf6c278090dd461f9f033e49252829e1388cfa88c9643579701d8c39','qemu':'73cc2584f119f9e74c85c0a8549dbb6fd104ae3897a06a7500797f9e5b4d0943'}
DRIVER_DIGESTS={'scalar':'a704e051d8a535330e59444ee990a4c941afb8e05dd4b9105ad6ab4818100c2e','byte':'1dcb390d4812c2d35e954eb23f6baaf6db3370fc46706b59d684b175bc3b1939'}

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def git_blob(p):return subprocess.check_output(['git','hash-object',str(p)],text=True).strip()
def gitrev(p,expr):return subprocess.check_output(['git','-C',str(p),'rev-parse',expr],text=True).strip()
def load(name,p):
    s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('chain-root','upstream-root','output-dir','rustc','lld','qemu'):
        cli.add_argument('--'+name,type=Path,required=True)
    a=cli.parse_args();root=a.chain_root.resolve();upstream=a.upstream_root.resolve();d=a.output_dir.resolve()
    if not d.is_dir() or any(d.iterdir()):raise ValueError('Use a fresh empty output directory')
    tools={k:getattr(a,k).resolve() for k in TOOL_DIGESTS}
    assert {k:sha(v) for k,v in tools.items()}==TOOL_DIGESTS
    source=root/'hia/src/math/binary64.hepta';manifest=root/'hia/components.json';targets=root/'hia/toolchain-targets.lock.json'
    old=root/'hia/qualification/binary64-internal-mathematical-spec-v1-20261225/replay.py'
    public=root/'hia/qualification/binary64-standalone-twelve-scalar-v1-20261227/replay.py'
    assert git_blob(source)==MATH_BLOB and git_blob(manifest)==MANIFEST_BLOB and git_blob(targets)==TARGET_BLOB
    assert 'src/math/binary64.hepta' not in json.loads(manifest.read_text())['includes']
    lock=json.loads(targets.read_text())['targets']['aarch64-unknown-linux-gnu']
    assert (lock['revision'],lock['tree'],lock['backend'])==(UPSTREAM,TREE,'aarch64-direct')
    assert sha(old)==OLD_REPLAY_SHA and sha(public)==PUBLIC_REPLAY_SHA
    assert gitrev(upstream,'HEAD')==UPSTREAM and gitrev(upstream,'HEAD^{tree}')==TREE
    assert not subprocess.check_output(['git','-C',str(upstream),'status','--porcelain=v1','--untracked-files=no'])
    sys.path.insert(0,str(upstream))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_aarch64_direct import build_program_aarch64_direct
    checked=assemble_program(source.read_bytes())
    fresh=load('public_math_reference',public);helper=load('old_math_reference',old)
    ops={name:i for i,name in enumerate(('from_u64','add','mul','div','valid','jam','mantissa','exponent','product_low','product_high','pack','ratio'))}
    scount=Counter();bcount=Counter()
    with (d/'scalar-input.bin').open('wb') as si,(d/'scalar-expected.bin').open('wb') as se,(d/'byte-input.bin').open('wb') as bi,(d/'byte-expected.bin').open('wb') as be:
        for op,x,y,want in fresh.rows():
            args=(ops[op],x,0 if y is None else y)
            si.write(struct.pack('<QQQQ',*args,0));bi.write(struct.pack('<QQQ',*args))
            value=struct.pack('<Q',want);se.write(value);be.write(value)
            scount[op]+=1;bcount[op]+=1
        for name,values,want in helper.corpus():
            op=name.removeprefix('fp64_');v=values+[0]*(3-len(values))
            si.write(struct.pack('<QQQQ',ops[op],*v));se.write(struct.pack('<Q',want));scount[op]+=1
        for value in (1,3,2,4,4,4,4,4,100):be.write(struct.pack('<Q',value))
    result={}
    for name,borrowed,count in [('scalar',(),sum(scount.values())),('byte',(('f0',1<<20),),sum(bcount.values())+9)]:
        p=d/(name+'.o')
        receipt=build_program_aarch64_direct(checked.as_dict(),p,foreign_buffer_exports=borrowed)
        hdr=p.read_bytes()[:64]
        assert hdr[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<HH',hdr,16)==(1,183)
        exports=sorted(receipt['exports'])
        assert len(exports)==(12 if name=='scalar' else 13) and ('f0' in exports)==(name=='byte')
        driver=Path(__file__).resolve().parent/(name+'-driver.rs')
        assert sha(driver)==DRIVER_DIGESTS[name]
        local=d/(name+'-driver.rs');shutil.copyfile(driver,local)
        exe=d/(name+'-elf')
        cmd=[str(tools['rustc']),'--edition=2024','--target','aarch64-unknown-linux-gnu','-C','panic=abort','-C','opt-level=2','-C','relocation-model=static','-C','linker='+str(tools['lld']),'-C','linker-flavor=ld.lld','-C','default-linker-libraries=no','-C','link-arg=-static','-C','link-arg=-e','-C','link-arg=_start','-C','link-arg='+str(p),'-o',str(exe),str(local)]
        subprocess.run(cmd,cwd=d,check=True,timeout=120)
        actual=d/(name+'-actual.bin');stderr=d/(name+'-stderr.txt')
        with actual.open('wb') as o,stderr.open('wb') as e:exitcode=subprocess.run([str(tools['qemu']),str(exe)],stdout=o,stderr=e,timeout=120).returncode
        wanted=d/(name+'-expected.bin')
        good=exitcode==0 and stderr.stat().st_size==0 and actual.stat().st_size==count*8 and sha(actual)==sha(wanted)
        result[name]={'rows':count,'profile':receipt['profile'],'exports':exports,'object_sha256':sha(p),'object_bytes':p.stat().st_size,'linked_elf_sha256':sha(exe),'driver_sha256':sha(local),'input_sha256':sha(d/(name+'-input.bin')),'expected_sha256':sha(wanted),'actual_sha256':sha(actual),'actual_bytes':actual.stat().st_size,'exit_code':exitcode,'stderr_bytes':stderr.stat().st_size,'status':'PASS' if good else 'FAIL'}
    assert git_blob(source)==MATH_BLOB and git_blob(targets)==TARGET_BLOB and git_blob(manifest)==MANIFEST_BLOB
    passed=all(x['status']=='PASS' for x in result.values())
    report={'schema':'trnm.binary64.standalone-aarch64-direct-qemu.v1','chain_context_commit':gitrev(root,'HEAD'),'source_blob':MATH_BLOB,'source_sha256':sha(source),'manifest_blob':MANIFEST_BLOB,'target_lock_blob':TARGET_BLOB,'upstream_commit':UPSTREAM,'upstream_tree':TREE,'tool_digests':TOOL_DIGESTS,'qemu_version':subprocess.check_output([str(tools['qemu']),'--version'],text=True).splitlines()[0],'rustc_version':subprocess.check_output([str(tools['rustc']),'--version'],text=True).strip(),'public_replay_sha256':PUBLIC_REPLAY_SHA,'helper_replay_sha256':OLD_REPLAY_SHA,'scalar_counts':dict(scount),'byte_success_counts':dict(bcount),'byte_refusal_controls':9,'results':result,'total_native_emulated_calls':sum(x['rows'] for x in result.values()),'status':'PASS' if passed else 'FAIL','limits':{'qemu_user_mode':True,'physical_arm64':False,'full_chain_current_admission':False,'selfhost':False,'original_rust_oracle':False,'whole_chain_native':False,'production_activation':False}}
    (d/'observation.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'scalar':result['scalar']['rows'],'byte':result['byte']['rows'],'total':report['total_native_emulated_calls'],'status':report['status']}))
    return int(not passed)
if __name__=='__main__':raise SystemExit(main())
