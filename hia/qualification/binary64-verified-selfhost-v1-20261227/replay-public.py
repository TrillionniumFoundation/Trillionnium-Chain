"""Replay the public arithmetic corpus with a byte-verified Selfhost compiler."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

COMPILER='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
UPSTREAM='f33d8da316de8fdf27b504371f1a5310997ff548'
SOURCE='41c31d06178483a4181f07b95426b88b6dc3b43d'
MANIFEST='c90fc158da92ac97bf57b749a66a949882e62005'
REPLAY='5fae5f2745870d9221ce13283a65688fd69da45f999fcc416d67106ec85418c6'
EXPECTED='f9b9f2b94d09511dfeba56789307086e20fc55feab1646eefd9a24e016a083f4'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def blob(p):return subprocess.check_output(['git','hash-object',str(p)],text=True).strip()
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ('chain-root','upstream-root','compiler','report'):cli.add_argument('--'+k,type=Path,required=True)
    a=cli.parse_args();root=a.chain_root.resolve();upstream=a.upstream_root.resolve();compiler=a.compiler.resolve();report=a.report.resolve()
    if report.exists():raise FileExistsError(report)
    assert sha(compiler)==COMPILER
    assert subprocess.check_output(['git','-C',str(upstream),'rev-parse','HEAD'],text=True).strip()==UPSTREAM
    assert not subprocess.check_output(['git','-C',str(upstream),'status','--porcelain=v1','--untracked-files=no'])
    source=root/'hia/src/math/binary64.hepta';manifest=root/'hia/components.json'
    assert blob(source)==SOURCE and blob(manifest)==MANIFEST
    p=root/'hia/qualification/binary64-standalone-twelve-scalar-v1-20261227/replay.py'
    assert sha(p)==REPLAY
    sys.path.insert(0,str(root))
    os.environ.update(HIA_TOOLCHAIN_ROOT=str(upstream),HIA_NATIVE_COMPILER=str(compiler),HIA_NATIVE_COMPILER_SHA256=COMPILER)
    from hia.tests.native_support import NativeModule
    spec=importlib.util.spec_from_file_location('exact_math',p)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    rows=list(m.rows()); op_codes={'from_u64':0,'add':1,'mul':2,'div':3}
    def actual_test(mode):
        counts=Counter();bad=Counter();actual=hashlib.sha256()
        result={'mode':mode,'backend':'selfhost','status':'HOLD'}
        try:
            with NativeModule(source,byte_exports=('f0',) if mode=='byte' else (),backend='selfhost') as native:
                result['artifact_sha256']=native.artifact_sha256;result['exports']=sorted(native.exports)
                for start in range(0,len(rows),512):
                    part=rows[start:start+512]
                    if mode=='scalar': calls=[('fp64_'+op,[x] if y is None else [x,y]) for op,x,y,w in part]
                    else: calls=[('f0',[b'EXFP0001'+struct.pack('<QQQ',op_codes[op],x,0 if y is None else y),b'\xa7'*19,b'unchanged']) for op,x,y,w in part]
                    results=native.call_many(calls,timeout=60)
                    assert len(results)==len(part)
                    for (op,x,y,w),r,(_,args) in zip(part,results,calls):
                        r.require_returned()
                        if mode=='scalar':got=r.value;ok=got==w
                        else:
                            got=struct.unpack('<Q',r.arguments[1][:8])[0]
                            ok=r.value==0 and got==w and r.arguments[0]==args[0] and r.arguments[1][8:]==args[1][8:] and r.arguments[2]==args[2]
                        counts[op]+=1;actual.update(m.enc([op,x,y,got]))
                        if not ok:bad[op]+=1
                result['status']='PASS' if not bad and sum(counts.values())==len(rows) and actual.hexdigest()==EXPECTED else 'FAIL'
        except Exception as e:result['failure_type']=type(e).__name__
        result.update(counts=dict(counts),mismatches=dict(bad),actual_sha256=actual.hexdigest())
        print(mode,result['status'],sum(counts.values()),dict(bad),flush=True)
        return result
    with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(actual_test,('scalar','byte')))
    assert blob(source)==SOURCE and blob(manifest)==MANIFEST and sha(compiler)==COMPILER and sha(p)==REPLAY
    result={'schema':'trnm.binary64.verified-selfhost-public-corpus.v1','context_commit':subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),'compiler_sha256':COMPILER,'source_blob':SOURCE,'manifest_blob':MANIFEST,'public_replay_sha256':REPLAY,'public_rows_per_mode':len(rows),'expected_sha256':EXPECTED,'results':out,'whole_chain_native':False,'production_activation':False}
    report.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    return int(not all(x['status']=='PASS' for x in out))
if __name__=='__main__':raise SystemExit(main())
