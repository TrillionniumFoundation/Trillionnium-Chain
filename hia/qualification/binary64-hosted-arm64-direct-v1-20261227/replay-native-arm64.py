"""Bounded native ARM64 execution of the exact Binary64 Direct math profiles.

No emulation, original Rust runtime, Chain-wide admission, or production
activation is implied. Refuse on a non-ARM64 host.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys

PIN='62649f3b05e84ef1309837de52958ca6df8fb923'
TREE='189b18b3532ac745743e4deed2d560ec10250f27'
MATH='41c31d06178483a4181f07b95426b88b6dc3b43d'
MANIFEST='c90fc158da92ac97bf57b749a66a949882e62005'
LOCK='c24e7d9815dfdc0293f36d3cc392ed2fc126192b'
PUBLIC='5fae5f2745870d9221ce13283a65688fd69da45f999fcc416d67106ec85418c6'
HELPERS='4a7106f88d4f52a66446793b95d0771ba387cea0160f9df8e284e0aa4051b011'
OBSERVERS={'scalar':'a704e051d8a535330e59444ee990a4c941afb8e05dd4b9105ad6ab4818100c2e','byte':'1dcb390d4812c2d35e954eb23f6baaf6db3370fc46706b59d684b175bc3b1939'}
EXPECTED={'scalar':'70c1cb1ec7a9ec08ec12c85087f200c0ae476649ad0f553f0771a92c8b9814ac','byte':'69234d33dde23980c7f9937b5f6f83e8a75c2dd892e8d1d2f15085fa53aa67fc'}

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def git(p,*args):return subprocess.check_output(['git','-C',str(p),*args],text=True).strip()
def blob(p):return subprocess.check_output(['git','hash-object',str(p)],text=True).strip()
def load(name,p):
    spec=importlib.util.spec_from_file_location(name,p);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
def require_native():
    if platform.system()!='Linux' or platform.machine()!='aarch64':
        raise RuntimeError('This observation requires Linux AArch64 native execution')
    if os.environ.get('RUNNER_OS')!='Linux' or os.environ.get('RUNNER_ARCH')!='ARM64':
        raise RuntimeError('This diagnostic requires the declared hosted ARM64 runner')
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ('chain-root','upstream-root','rustc','lld','output-dir'):cli.add_argument('--'+k,type=Path,required=True)
    cli.add_argument('--head',required=True)
    a=cli.parse_args();require_native()
    root,upstream,d=a.chain_root.resolve(),a.upstream_root.resolve(),a.output_dir.resolve()
    if not d.is_dir() or any(d.iterdir()):raise ValueError('Use a fresh empty output directory')
    assert git(root,'rev-parse','HEAD')==a.head
    assert git(upstream,'rev-parse','HEAD')==PIN and git(upstream,'rev-parse','HEAD^{tree}')==TREE
    assert not git(upstream,'status','--porcelain=v1','--untracked-files=no')
    source=root/'hia/src/math/binary64.hepta';manifest=root/'hia/components.json';target=root/'hia/toolchain-targets.lock.json'
    assert blob(source)==MATH and blob(manifest)==MANIFEST and blob(target)==LOCK
    assert 'src/math/binary64.hepta' not in json.loads(manifest.read_text())['includes']
    cfg=json.loads(target.read_text())['targets']['aarch64-unknown-linux-gnu']
    assert (cfg['revision'],cfg['tree'],cfg['backend'])==(PIN,TREE,'aarch64-direct')
    public=root/'hia/qualification/binary64-standalone-twelve-scalar-v1-20261227/replay.py'
    helpers=root/'hia/qualification/binary64-internal-mathematical-spec-v1-20261225/replay.py'
    assert sha(public)==PUBLIC and sha(helpers)==HELPERS
    rustc,lld=a.rustc.resolve(),a.lld.resolve()
    rust_version=subprocess.check_output([str(rustc),'--version'],text=True).strip()
    assert rust_version.startswith('rustc 1.96.0 ')
    sys.path.insert(0,str(upstream))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_aarch64_direct import build_program_aarch64_direct
    core=assemble_program(source.read_bytes()).as_dict()
    fresh=load('public_reference',public);old=load('helper_reference',helpers)
    ops={n:i for i,n in enumerate(('from_u64','add','mul','div','valid','jam','mantissa','exponent','product_low','product_high','pack','ratio'))}
    counts={'scalar':Counter(),'byte':Counter()}
    with (d/'scalar-input.bin').open('wb') as si,(d/'scalar-expected.bin').open('wb') as se,(d/'byte-input.bin').open('wb') as bi,(d/'byte-expected.bin').open('wb') as be:
        for n,x,y,w in fresh.rows():
            args=(ops[n],x,0 if y is None else y)
            si.write(struct.pack('<QQQQ',*args,0));bi.write(struct.pack('<QQQ',*args))
            row=struct.pack('<Q',w);se.write(row);be.write(row)
            counts['scalar'][n]+=1;counts['byte'][n]+=1
        for n,args,w in old.corpus():
            n=n.removeprefix('fp64_');args=args+[0]*(3-len(args))
            si.write(struct.pack('<QQQQ',ops[n],*args));se.write(struct.pack('<Q',w));counts['scalar'][n]+=1
        for v in (1,3,2,4,4,4,4,4,100):be.write(struct.pack('<Q',v))
    assert {k:sha(d/(k+'-expected.bin')) for k in EXPECTED}==EXPECTED
    result={}
    for name,borrowed in [('scalar',()),('byte',(('f0',1<<20),))]:
        obj=d/(name+'.o');receipt=build_program_aarch64_direct(core,obj,foreign_buffer_exports=borrowed)
        h=obj.read_bytes()[:64];assert h[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<HH',h,16)==(1,183)
        exports=sorted(receipt['exports']);assert len(exports)==(12 if name=='scalar' else 13)
        templ=root/'hia/qualification/binary64-standalone-aarch64-direct-v1-20261227'/(name+'-driver.rs')
        assert sha(templ)==OBSERVERS[name]
        driver=d/(name+'-driver.rs');shutil.copyfile(templ,driver)
        exe=d/(name+'-elf')
        subprocess.run([str(rustc),'--edition=2024','--target','aarch64-unknown-linux-gnu','-C','panic=abort','-C','opt-level=2','-C','relocation-model=static','-C','linker='+str(lld),'-C','linker-flavor=ld.lld','-C','default-linker-libraries=no','-C','link-arg=-static','-C','link-arg=-e','-C','link-arg=_start','-C','link-arg='+str(obj),'-o',str(exe),str(driver)],cwd=d,timeout=120,check=True)
        actual=d/(name+'-actual.bin');stderr=d/(name+'-stderr.txt')
        # Directly execute the native Linux AArch64 ELF. No QEMU path.
        with actual.open('wb') as o,stderr.open('wb') as e:exitcode=subprocess.run([str(exe)],stdout=o,stderr=e,timeout=120).returncode
        n=sum(counts[name].values())+(9 if name=='byte' else 0)
        good=exitcode==0 and stderr.stat().st_size==0 and actual.stat().st_size==8*n and sha(actual)==EXPECTED[name]
        result[name]={'rows':n,'status':'PASS' if good else 'FAIL','profile':receipt['profile'],'exports':exports,'object_sha256':sha(obj),'native_elf_sha256':sha(exe),'input_sha256':sha(d/(name+'-input.bin')),'actual_sha256':sha(actual),'expected_sha256':EXPECTED[name],'exit_code':exitcode,'stderr_bytes':stderr.stat().st_size}
    ok=all(x['status']=='PASS' for x in result.values())
    report={'schema':'trnm.binary64.standalone-hosted-arm64-direct.v1','chain_head':a.head,'upstream_commit':PIN,'upstream_tree':TREE,'math_blob':MATH,'target_lock_blob':LOCK,'runner_os':'Linux','runner_arch':'ARM64','machine':platform.machine(),'native_direct_execution':True,'qemu_used':False,'rustc_version':rust_version,'rustc_sha256':sha(rustc),'lld_sha256':sha(lld),'results':result,'status':'PASS' if ok else 'FAIL','scoped_hosted_arm64_qualified':ok,'whole_chain_native':False,'production_activation':False,'selfhost_arm64_qualified':False,'original_rust_oracle':False}
    (d/'report.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'scalar_rows':result['scalar']['rows'],'byte_rows':result['byte']['rows']}))
    return int(not ok)
if __name__=='__main__':raise SystemExit(main())
