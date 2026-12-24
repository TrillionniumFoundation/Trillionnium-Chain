"""Pure public encoding predicate against exact locked original Rust parser."""
import argparse,ctypes,hashlib,json,subprocess,itertools,struct
from pathlib import Path
from collections import Counter
A5=b"\xa5"; WORK=32;OUT=64;REFUSED=0xfffffffd
MAX=1<<20
VECTOR_SHA="1ca235f61928421a173a171780beb00264ae9155dc33c52a11e1766cc7979034"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def mutate(signature,pos,value):
    return signature[:pos]+bytes([value])+signature[pos+1:]
def coeff(signature,position,value):
    a=bytearray(signature);start=48*8+position*20
    for k in range(20):
        i,b=divmod(start+k,8)
        a[i]=(a[i]&~(1<<b))|(((value>>k)&1)<<b)
    return bytes(a)
def corpus(v):
    selected=None
    for group in v["testGroups"]:
        for test in group["tests"]:
            sig=bytes.fromhex(test["sig"])
            yield "wycheproof",sig
            if test["tcId"]==1:
                assert test["result"]=="valid"
                selected=sig
    assert selected and len(selected)==3309
    for i,byte in enumerate(selected):yield "each_signature_byte",mutate(selected,i,byte^1)
    for i in range(3248,3309):
        for value in range(256):yield "all_hint_bytes",mutate(selected,i,value)
    for i in range(1280):
        for value in (0,195,196,197,524288,1048379,1048380,1048575):
            yield "all_z_positions_exact_boundaries",coeff(selected,i,value)
    for n in (0,1,47,48,3247,3248,3308,3309,3310,65536,MAX):
        yield "width", (selected+bytes(max(0,n-len(selected))))[:n]
def bind(p):
    f=ctypes.CDLL(str(p.resolve())).f0
    f.argtypes=[ctypes.c_void_p,ctypes.c_size_t]*3
    f.restype=ctypes.c_uint32
    return f
def native(f,data,offset=16,out=OUT,work=WORK,bad=False):
    i=ctypes.create_string_buffer(A5*offset+data+A5*16)
    o=ctypes.create_string_buffer(A5*(offset+out+16))
    w=ctypes.create_string_buffer(A5*(offset+work+16))
    before=i.raw
    r=f(ctypes.byref(i,offset),len(data),ctypes.byref(o,offset),out,ctypes.byref(w,offset),work)
    assert i.raw==before
    assert o.raw[:offset]==A5*offset and o.raw[offset+out:]==A5*16+b"\0"
    reply=o.raw[offset:offset+out]
    assert w.raw[:offset]==A5*offset and w.raw[offset+work:]==A5*16+b"\0"
    scratch=w.raw[offset:offset+work]
    if bad:
        # Direct borrowed wrapper may reject before entering HIA with status 0.
        # No output is written; neither 0 nor HIA's invalid ABI status is a
        # shape acceptance. Exact acceptance requires status24 and reply words.
        assert r in (0,REFUSED) and reply==A5*out and scratch==A5*work,hex(r)
        return r
    assert r==24 and reply[24:]==A5*(out-24),hex(r)
    code,a,b=struct.unpack("<3Q",reply[:24])
    assert code in (0,2) and a==b==0
    assert scratch==A5*work
    return code
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("fixture","original","direct","selfhost","output"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();assert sha(a.fixture)==VECTOR_SHA
    d=json.loads(a.fixture.read_bytes())
    fs={n:bind(getattr(a,n)) for n in ("direct","selfhost")}
    insha=hashlib.sha256();outsha=hashlib.sha256()
    counts=Counter();hist=Counter();matching=Counter()
    index=0;source=iter(corpus(d))
    while True:
        batch=list(itertools.islice(source,256))
        if not batch:break
        raw=b"".join(x.hex().encode()+b"\n" for _,x in batch);insha.update(raw)
        r=subprocess.run([str(a.original.resolve())],input=raw,stdout=subprocess.PIPE,check=True).stdout
        outsha.update(r)
        codes=[int(x) for x in r.splitlines()]
        assert len(codes)==len(batch)
        for (label,sig),code in zip(batch,codes):
            counts[label]+=1;hist[str(code)]+=1
            for name,f in fs.items():
                actual=native(f,sig,16+index%8)
                assert actual==code,(name,index,label,actual,code)
                matching[name]+=1
            index+=1
    abi={}
    for name,f in fs.items():
        abi[name]={
          "output_short":native(f,bytes(3309),out=23,bad=True),
          "sentinel_short":native(f,bytes(3309),work=31,bad=True),
          "old_scratch_32768":native(f,bytes(3309),work=32768,bad=True),
          "input_oversize":native(f,bytes(MAX+1),bad=True),
          "output_oversize":native(f,bytes(3309),out=MAX+1,bad=True),
          "scratch_oversize":native(f,bytes(3309),work=MAX+1,bad=True)}
    report={"schema":"trnm.pq.public-encoding-shape-probe.differential.v1","scope":"public signature encoding and strict coefficient norm predicate only, not signature verification",
      "fixture_sha256":VECTOR_SHA,"original_executable_sha256":sha(a.original),
      "original_input_sha256":insha.hexdigest(),"original_output_sha256":outsha.hexdigest(),
      "corpus":dict(counts),"verdicts":dict(hist),"total":index,"backends":{n:{"matched":matching[n],"abi_refusals":6,"abi_raw_status":abi[n],"shared_sha256":sha(getattr(a,n))} for n in fs},
      "alignment_residues":8,"guards_input_output_scratch_checked":True,
      "cryptographic_authority":False,"production_activation":False}
    a.output.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True))
if __name__=="__main__":main()
