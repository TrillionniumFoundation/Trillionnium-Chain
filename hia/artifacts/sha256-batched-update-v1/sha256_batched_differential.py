"""Public SHA-256 update-state and throughput differential for exact old/new HIA."""
from __future__ import annotations
import base64
import ctypes
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import random
import resource
import statistics
import struct
import subprocess
import time

ROOT=Path(__file__).resolve().parent
BACKENDS=("direct","selfhost")
VERSIONS=("original","batched")
MAX=(1<<61)-1
GUARD=32
SMALL_LIMIT=2098176

resource.setrlimit(resource.RLIMIT_CORE,(0,0))
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
libc=ctypes.CDLL(None,use_errno=True)
libc.prctl.argtypes=[ctypes.c_int,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong]
libc.prctl.restype=ctypes.c_int
assert libc.prctl(4,0,0,0,0)==0

def sha(raw):return hashlib.sha256(raw).hexdigest()
def w(x):return struct.pack("<Q",x)
def word(data,offset):return struct.unpack_from("<Q",data,offset)[0]
def sample(n):
    seed=bytes((i*97+i//17+29)&255 for i in range(4093))
    return (seed*(n//len(seed)+1))[:n]

class Guarded:
    def __init__(self,data,alignment=0):
        self.data=data
        self.prefix=GUARD+alignment
        self.buf=(ctypes.c_uint8*(self.prefix+len(data)+GUARD))()
        ctypes.memset(self.buf,0x5c,self.prefix)
        ctypes.memmove(ctypes.addressof(self.buf)+self.prefix,data,len(data))
        ctypes.memset(ctypes.addressof(self.buf)+self.prefix+len(data),0xc5,GUARD)
        self.ptr=ctypes.c_void_p(ctypes.addressof(self.buf)+self.prefix)
        self.n=len(data)
        assert self.ptr.value%8==alignment%8
    def read(self):
        raw=bytes(self.buf)
        assert raw[:self.prefix]==b"\x5c"*self.prefix and raw[self.prefix+self.n:]==b"\xc5"*GUARD, "outer ABI canary changed"
        return raw[self.prefix:self.prefix+self.n]

class Native:
    def __init__(self,version,role,backend):
        name=f"{role}-{backend}"
        directory=ROOT/version
        expected=json.loads((directory/f"{name}.json").read_text())["artifact_sha256"]
        raw=(directory/f"{name}.so").read_bytes()
        assert sha(raw)==expected
        self.fd=os.memfd_create("sha256-public-differential",os.MFD_ALLOW_SEALING)
        position=0
        while position<len(raw):position+=os.write(self.fd,raw[position:])
        fcntl.fcntl(self.fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
        self.lib=ctypes.CDLL(f"/proc/self/fd/{self.fd}")
        self.f=self.lib.f0
        self.f.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;self.f.restype=ctypes.c_uint32
    def call(self,frame,out,state,alignment=0):
        i=Guarded(frame,alignment);o=Guarded(out,(alignment+1)%8);s=Guarded(state,(alignment+2)%8)
        status=self.f(i.ptr,i.n,o.ptr,o.n,s.ptr,s.n)
        assert i.read()==frame
        return status,o.read(),s.read()
    def close(self):os.close(self.fd)

def oracle(rows,bench=False):
    request=b"".join(w(len(data))+w(len(parts))+b"".join(w(n) for n in parts)+data for data,parts in rows)
    p=subprocess.run([str(ROOT/"rust-sha2-reference")]+(["bench"] if bench else []),input=request,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,timeout=30)
    assert not p.stderr
    return [line.split() for line in p.stdout.decode().splitlines()]

def parts(n,size):
    if not n:return [0]
    if isinstance(size,int):
        return [min(size,n-i) for i in range(0,n,size)]
    widths=[];off=0;k=0
    while off<n:
        x=min(n-off,size[k%len(size)]);widths.append(x);off+=x;k+=1
    return widths
def frame(mode,offset=0,length=0,limit=SMALL_LIMIT,data=b""):
    return bytes([mode])+w(offset)+w(length)+w(limit)+data

variants={(v,b):{role:Native(v,role,b) for role in ("raw","standalone","boundary")} for v in VERSIONS for b in BACKENDS}
counts={}
def compare(role,request,out,state,alignment=0,expected_status=None,unchanged=False):
    results={pair:modules[role].call(request,out,state,alignment) for pair,modules in variants.items()}
    old=results["original","direct"]
    for pair,actual in results.items():
        assert actual==old,(role,pair,alignment,actual[0],old[0],len(request),sha(actual[2]),sha(old[2]))
    if expected_status is not None:assert old[0]==expected_status,(role,old[0],expected_status)
    if unchanged:assert old[1:]==(out,state),(role,old[0],"state changed on refusal")
    counts[role]=counts.get(role,0)+1
    return old

def standalone_and_raw():
    lengths=[0,1,2,3,7,8,15,16,17,31,32,33,55,56,57,63,64,65,95,111,112,113,127,128,129,255,256,257,511,512,513,1023,1024,1025,4095,4096,4097,65535,65536,65537,131073]
    data=[sample(n) for n in lengths]+[b"abc",b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",b"a"*1_000_000]
    known={b"": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
           b"abc":"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
           data[-2]:"248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1",
           data[-1]:"cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0"}
    rows=[];records=[]
    for i,payload in enumerate(data):
        for width in ([1,63,64,65,[1,13,64,3,129]] if len(payload)<=513 else [63,4093,65536,[1,17,64,65,4093]]):
            chunks=parts(len(payload),width)
            rows.append((payload,chunks))
            records.append((i,width))
    answers=oracle(rows)
    assert len(answers)==len(rows)
    raw_cases=0
    for index,((payload,chunks),(data_index,width),answer) in enumerate(zip(rows,records,answers)):
        expected=bytes.fromhex(answer[0]);assert expected==hashlib.sha256(payload).digest()
        if payload in known:assert expected.hex()==known[payload]
        chunk_width=width if isinstance(width,int) else 65
        standalone=compare("standalone",w(chunk_width)+payload,b"\xa5"*71,b"\xc7"*1231,index%8,0)
        assert standalone[1][:32]==expected and word(standalone[1],32)==len(payload) and word(standalone[1],40)==1
        assert standalone[1][48:]==b"\xa5"*23 and standalone[2][1208:]==b"\xc7"*23
        if not payload:continue
        # Exact real release ABI, compare full scratch after every operation.
        state=b"\xc7"*1247;out=b"\xa5"*39
        _,_,state=compare("raw",b"\0"+w(len(payload)),out,state,index%8,0)
        off=0
        for j,n in enumerate(chunks):
            _,o,state=compare("raw",b"\1"+payload[off:off+n],out,state,(index+j)%8,0)
            assert o==out and word(state,1088)==off+n and word(state,1096)==(off+n)%64 and state[1224:]==b"\xc7"*23
            off+=n
        _,o,state=compare("raw",b"\2",out,state,index%8,0)
        assert o==expected+out[32:] and word(state,1200)==1
        compare("raw",b"\2",out,state,index%8,101,True)
        raw_cases+=1
    # Explicit malformed lifecycle/length/output-capacity controls.
    out=b"\xa5"*39;state=b"\xc7"*1247
    for request,status in ((b"",100),(b"\2",101),(b"\0"+w(0),102),(b"\0"+w((128<<30)+1),102),(b"\3",100),(b"\0",100)):
        compare("raw",request,out,state,0,status,True)
    _,_,st=compare("raw",b"\0"+w(65),out,state,0,0)
    compare("raw",b"\2",out,st,0,102,True)
    compare("raw",b"\1"+b"x"*66,out,st,0,102,True)
    compare("raw",b"\1",out,st,0,0,True)
    _,_,st=compare("raw",b"\1"+b"x"*65,out,st,0,0)
    compare("raw",b"\2",b"\xa5"*31,st,0,103,True)
    return dict(rows=len(rows),raw_cases=raw_cases,standard_vectors=len(known),public_data_cases=len(data))

def boundary_cases():
    out=b"\xa5"*41
    state=b"\xc7"*(1208+384)
    _,_,initial=compare("boundary",frame(0),out,state,0,0)
    cases=0
    for used in range(64):
        prefix=sample(used)
        _,_,base=compare("boundary",frame(1,25,used,SMALL_LIMIT,prefix),out,initial,used%8,0)
        available=64-used
        for length in sorted({0,1,max(0,available-1),available,available+1,63,64,65,127,128,129,255}):
            payload=sample(length)
            _,_,readonly=compare("boundary",frame(1,25,length,SMALL_LIMIT,payload),out,base,used%8,0)
            assert word(readonly,1088)==used+length and word(readonly,1096)==(used+length)%64
            scratch=bytearray(base);scratch[1208:1208+length]=payload
            _,_,work=compare("boundary",frame(2,1208,length,SMALL_LIMIT),out,bytes(scratch),(used+1)%8,0)
            assert work[:1208]==readonly[:1208] and work[1208:]==bytes(scratch[1208:])
            cases+=2
    # Precheck error precedence and maximal unsigned length admission.
    for mode,offset in [(1,25),(2,1208)]:
        for total,used,finalized,limit,length,expected in [
            (0,0,0,MAX+1,0,102),(0,64,0,128,0,102),(0,0,1,128,1,102),
            (129,0,0,128,0,102),(127,0,0,128,2,102),(128,0,0,128,0,0),
            (MAX-1,63,0,MAX,1,0),(MAX,0,0,MAX,1,102),
            (MAX-100,7,0,MAX,0,0),(0,0,0,0,0,0),(0,0,0,0,1,101),
        ]:
            st=bytearray(initial);st[1088:1096]=w(total);st[1096:1104]=w(used);st[1200:1208]=w(finalized)
            payload=sample(length)
            if mode==2:st[1208:1208+length]=payload
            req=frame(mode,offset,length,limit,payload if mode==1 else b"")
            compare("boundary",req,out,bytes(st),used%8,expected,expected!=0 or length==0)
            cases+=1
        for bad_offset,bad_len,expected in [(2**64-1,1,100),(offset,2**64-1,101)]+([(1207,1,100)] if mode==2 else [(26,1,100),(25,1,101)]):
            compare("boundary",frame(mode,bad_offset,bad_len,SMALL_LIMIT),out,initial,3,expected,True)
            cases+=1
        compare("boundary",frame(mode,offset,0,SMALL_LIMIT),out,initial[:1207],4,100,True)
        cases+=1
    # Admitted inconsistent total/used and wider chaining words: same legacy fallback.
    for used in (0,1,31,63):
        for total in (0,1,65,MAX-128):
            st=bytearray(initial);st[1088:1096]=w(total);st[1096:1104]=w(used)
            st[1024:1032]=w(0x100000001)
            payload=sample(65)
            compare("boundary",frame(1,25,len(payload),MAX,payload),out,bytes(st),used%8,0)
            cases+=1
    return cases

def perf():
    data=sample(67*65536);chunks=[65536]*67
    expected=hashlib.sha256(data).hexdigest()
    input_frames=[b"\0"+w(len(data))]
    input_frames.extend(b"\1"+data[i:i+65536] for i in range(0,len(data),65536))
    input_frames.append(b"\2")
    frames=[Guarded(x) for x in input_frames]
    out_bytes=b"\xa5"*39;state_bytes=b"\xc7"*1247
    final_states={};records=[]
    affinity=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(affinity)})
    try:
        for rep in range(5):
            order=list(variants)
            if rep%2:order.reverse()
            for pair in order:
                module=variants[pair]["raw"]
                o=Guarded(out_bytes);s=Guarded(state_bytes)
                cpu=time.process_time_ns();wall=time.monotonic_ns()
                for f in frames:
                    assert module.f(f.ptr,f.n,o.ptr,o.n,s.ptr,s.n)==0
                wall=time.monotonic_ns()-wall;cpu=time.process_time_ns()-cpu
                assert o.read()==bytes.fromhex(expected)+out_bytes[32:]
                final_states[pair]=s.read()
                assert all(f.read()==raw for f,raw in zip(frames,input_frames))
                records.append(dict(rep=rep,implementation=pair[0],backend=pair[1],cpu_ns=cpu,wall_ns=wall))
            [answer]=oracle([(data,chunks)],bench=True)
            assert answer[0]==expected
            records.append(dict(rep=rep,implementation="rust_sha2_0.10.9",backend="release",cpu_ns=int(answer[1]),wall_ns=int(answer[2])))
    finally:os.sched_setaffinity(0,affinity)
    assert len(set(final_states.values()))==1
    def summarize(group):
        d={}
        for metric in ("cpu_ns","wall_ns"):
            values=sorted(r[metric] for r in group)
            d[metric]=dict(min=min(values),p50=statistics.median(values),p95=values[math.ceil(len(values)*.95)-1],max=max(values))
        return d
    summary={f"{v}/{b}":summarize([r for r in records if (r["implementation"],r["backend"])==(v,b)]) for v,b in (*variants,("rust_sha2_0.10.9","release"))}
    return dict(bytes=len(data),updates=len(chunks),update_bytes=65536,data_sha256=expected,
                same_complete_final_scratch_sha256=sha(next(iter(final_states.values()))),single_same_cpu_affinity=True,
                native_time_includes_only_69_actual_ffi_calls_and_python_loop_checks=True,rust_release_time_actual_update_finalize=True,
                records=records,summary=summary)

if __name__=="__main__":
    try:
        report=dict(schema="trnm.sha256.batched-update.public-differential.v1",original_and_candidate_full_return_state_match=True,
                    data=standalone_and_raw(),internal_boundary_cases=boundary_cases(),case_counts=counts,
                    performance=perf(),production_activation=False,crypto_authority_changed=False)
        (ROOT/"differential-result.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
        print(json.dumps({**report,"performance":{k:v for k,v in report["performance"].items() if k!="records"}},sort_keys=True),flush=True)
    finally:
        for modules in variants.values():
            for module in modules.values():module.close()
