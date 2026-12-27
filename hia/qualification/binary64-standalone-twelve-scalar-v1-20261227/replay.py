"""Independent bounded arithmetic differential for standalone scalar Binary64.

Only the exact mathematical component is admitted. This is not the Chain
component-manifest admission, public byte-f0 ABI, selfhost or production gate.
"""
import argparse
import ctypes
import importlib.util
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys
from collections import Counter
from fractions import Fraction

PIN='f33d8da316de8fdf27b504371f1a5310997ff548'
SOURCE_BLOB='41c31d06178483a4181f07b95426b88b6dc3b43d'
MANIFEST_BLOB='c90fc158da92ac97bf57b749a66a949882e62005'
HELPER_REPLAY_SHA256='4a7106f88d4f52a66446793b95d0771ba387cea0160f9df8e284e0aa4051b011'
SIGN=1<<63
HIDDEN=1<<52
MASK=(1<<64)-1
INF=0x7ff0000000000000
MAX=INF-1
def sha(x):return hashlib.sha256(x).hexdigest()
def enc(x): return (json.dumps(x,separators=(',',':'))+'\n').encode()
def pure(bits):
    assert 0<=bits<=MAX or bits==SIGN
    if bits==SIGN: return Fraction(0)
    e,f=divmod(bits,HIDDEN)
    n=f if e==0 else HIDDEN+f
    sh=-1074 if e==0 else e-1075
    return Fraction(n<<sh,1) if sh>=0 else Fraction(n,1<<(-sh))
def round_int(n,d):
    q,r=divmod(n,d)
    return q+int(2*r>d or (2*r==d and q&1))
def exact_round(v):
    if not v:return 0
    assert v>0
    # Determine the correct exponent using only exact integer comparisons.
    n,d=v.numerator,v.denominator
    e=n.bit_length()-d.bit_length()
    if (n<d<<e if e>=0 else n<<(-e)<d):e-=1
    if e<-1022: return round_int(n<<1074,d)
    if e>1023:return INF
    shift=52-e
    m=round_int(n<<shift,d) if shift>=0 else round_int(n,d<<(-shift))
    if m==2*HIDDEN:e+=1;m=HIDDEN
    return INF if e>1023 else ((e+1023)<<52)|(m-HIDDEN)
def oracle(op,a,b=None):
    if op=='from_u64': return exact_round(Fraction(a))
    x,y=pure(a),pure(b)
    if op=='add': return SIGN if a==b==SIGN else exact_round(x+y)
    if op=='mul': return ((a^b)&SIGN)|exact_round(x*y)
    assert op=='div' and y>0
    return ((a^b)&SIGN)|exact_round(x/y)
def rows():
    rng=random.Random(0xB16420261227)
    integers={0,1,MASK}
    for e in range(65):
        p=1<<e
        integers|={p+k for k in range(-8,9) if 0<=p+k<=MASK}
        # All rounding tie parities near each relevant integer exponent.
        if e>=53:
            step=1<<(e-52)
            for j in range(1,8):
                integers|={p+j*step+k for k in (-step//2-1,-step//2,-step//2+1) if 0<=p+j*step+k<=MASK}
    integers|={rng.getrandbits(64) for _ in range(8192)}
    for a in sorted(integers):yield ('from_u64',a,None,oracle('from_u64',a))
    edges={0,SIGN,1,2,HIDDEN-1,HIDDEN,HIDDEN+1,MAX-1,MAX,0x3ff0000000000000,0x3fe0000000000000,0x4000000000000000}
    for e in (0,1,2,3,1021,1022,1023,1024,1025,2044,2045,2046):
        for f in (0,1,2,HIDDEN//2,HIDDEN-2,HIDDEN-1):
            edges.add((e<<52)|f)
    pairs={(a,b) for a in edges for b in edges}
    # Every finite exponent paired with three exact boundaries, both orders.
    for e in range(2047):
        for f in (0,1,HIDDEN-1):
            a=(e<<52)|f
            for b in (1,HIDDEN,0x3fe0000000000000,0x3ff0000000000000,0x4000000000000000,MAX):
                pairs.add((a,b));pairs.add((b,a))
    # Independent random sampling of both full word and exponent-biased pairs.
    for _ in range(16384):
        a=rng.randrange(INF);b=rng.randrange(INF)
        pairs.add((a,b))
    for _ in range(8192):
        e=rng.randrange(2047)
        a=(e<<52)|rng.getrandbits(52)
        b=(rng.choice([0,1,1022,1023,1024,2045,2046,e])<<52)|rng.getrandbits(52)
        pairs.add((a,b))
    for a,b in sorted(pairs):
        for op in ('add','mul','div'):
            if op=='div' and b in (0,SIGN):continue
            yield (op,a,b,oracle(op,a,b))
def git_blob(p):
    return subprocess.check_output(['git','hash-object',str(p)],text=True).strip()

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--chain-root',type=Path,required=True)
    cli.add_argument('--upstream-root',type=Path,required=True)
    cli.add_argument('--output-dir',type=Path,required=True)
    args=cli.parse_args()
    root,upstream,d=(args.chain_root.resolve(),args.upstream_root.resolve(),args.output_dir.resolve())
    if not d.is_dir(): raise ValueError("Use an existing dedicated output directory")
    source_path=root/'hia/src/math/binary64.hepta'
    manifest_path=root/'hia/components.json'
    helper_path=root/'hia/qualification/binary64-internal-mathematical-spec-v1-20261225/replay.py'
    assert git_blob(source_path)==SOURCE_BLOB and git_blob(manifest_path)==MANIFEST_BLOB
    assert 'src/math/binary64.hepta' not in json.loads(manifest_path.read_text())['includes']
    assert sha(helper_path.read_bytes())==HELPER_REPLAY_SHA256
    assert subprocess.check_output(['git','-C',str(upstream),'rev-parse','HEAD'],text=True).strip()==PIN
    assert not subprocess.check_output(['git','-C',str(upstream),'status','--porcelain=v1','--untracked-files=no'])
    sys.path.insert(0,str(upstream))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    source=source_path.read_bytes()
    out=d/'scalar-standalone.so'
    result_path=d/'observation.json'
    if out.exists() or result_path.exists():raise FileExistsError("Use a new output directory")
    receipt=build_program_machine(assemble_program(source),out,kind='shared',linker='ld',foreign_buffer_exports=())
    exports=sorted(receipt['exports'])
    assert len(exports)==12
    lib=ctypes.CDLL(str(out))
    funcs={}
    for name,n in (('from_u64',1),('add',2),('mul',2),('div',2),('valid',1),('jam',2),('mantissa',1),('exponent',1),('product_low',2),('product_high',2),('pack',3),('ratio',2)):
        f=getattr(lib,'fp64_'+name);f.argtypes=[ctypes.c_uint64]*n;f.restype=ctypes.c_uint64;funcs[name]=f
    # Fresh exact public arithmetic corpus, and unchanged independent internal helper corpus.
    spec=importlib.util.spec_from_file_location('historical_binary64_math_reference',helper_path)
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    import struct
    to_float=lambda u:struct.unpack('>d',struct.pack('>Q',u))[0]
    to_bits=lambda x:struct.unpack('>Q',struct.pack('>d',x))[0]
    counts=Counter();failures=Counter();examples=[];want_hash=hashlib.sha256();actual_hash=hashlib.sha256();hw_hash=hashlib.sha256();hw_mismatch=Counter()
    for op,a,b,want in rows():
        got=funcs[op](a) if b is None else funcs[op](a,b)
        if op=='from_u64': hardware=to_bits(float(a))
        else:
            x,y=to_float(a),to_float(b)
            hardware=to_bits(x+y if op=='add' else x*y if op=='mul' else x/y)
        counts[op]+=1
        want_hash.update(enc([op,a,b,want]));actual_hash.update(enc([op,a,b,got]));hw_hash.update(enc([op,a,b,hardware]))
        if hardware!=want:hw_mismatch[op]+=1
        if got!=want:
            failures[op]+=1
            if len(examples)<8:examples.append([op,a,b,want,got])
    hcounts=Counter();hfails=Counter();hwant=hashlib.sha256();hgot=hashlib.sha256()
    for name,params,want in helper.corpus():
        got=funcs[name.removeprefix('fp64_')](*params);hcounts[name]+=1
        hwant.update(helper.encoding([name,params,want]));hgot.update(helper.encoding([name,params,got]))
        if got!=want:hfails[name]+=1
    assert git_blob(source_path)==SOURCE_BLOB and git_blob(manifest_path)==MANIFEST_BLOB and sha(helper_path.read_bytes())==HELPER_REPLAY_SHA256
    passed=not failures and not hfails and not hw_mismatch
    result={'schema':'trnm.binary64.standalone-twelve-scalar-exact-rational.v1','chain_context_commit':subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip(),'source_blob':SOURCE_BLOB,'source_sha256':sha(source),'manifest_blob':MANIFEST_BLOB,'historical_helper_replay_sha256':HELPER_REPLAY_SHA256,'upstream_revision':PIN,'artifact_sha256':sha(out.read_bytes()),'exports':exports,'backend':'standalone upstream x86_64 Direct (no chain component-manifest gate executed)','oracle':'exact Python integer/Fraction RN-even, finite nonnegative and negative zero; public arithmetic cross-checked against host Python binary64 bits','public':{'counts':dict(counts),'mismatch_counts':dict(failures),'mismatch_examples':examples,'expected_sha256':want_hash.hexdigest(),'actual_sha256':actual_hash.hexdigest(),'hardware_sha256':hw_hash.hexdigest(),'hardware_mismatches':dict(hw_mismatch)},'helpers':{'counts':dict(hcounts),'mismatch_counts':dict(hfails),'expected_sha256':hwant.hexdigest(),'actual_sha256':hgot.hexdigest()},'status':'PASS' if passed else 'FAIL','limitations':{'public_byte_f0':False,'selfhost':False,'physical_arm64':False,'original_rust_oracle':False,'whole_chain_native':False,'production_activation':False}}
    result_path.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'public_rows':sum(counts.values()),'helper_rows':sum(hcounts.values()),'total':sum(counts.values())+sum(hcounts.values()),'mismatch_counts':dict(failures),'helper_mismatch_counts':dict(hfails),'hardware_mismatch_counts':dict(hw_mismatch),'status':result['status']}))
    return int(not passed)
if __name__=='__main__': raise SystemExit(main())
