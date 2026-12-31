"""Execute the actual byte ABI on protected input and guarded output pages."""
from pathlib import Path
import argparse,ctypes,hashlib,json,mmap,random,struct,time
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
class Region:
    def __init__(self,data,readonly=False):
        self.page=mmap.PAGESIZE;self.used=max(1,(len(data)+32+self.page-1)//self.page)*self.page
        self.size=self.used+2*self.page;self.lib=ctypes.CDLL(None,use_errno=True)
        self.lib.mmap.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_long]
        self.lib.mmap.restype=ctypes.c_void_p
        self.lib.mprotect.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int]
        self.lib.munmap.argtypes=[ctypes.c_void_p,ctypes.c_size_t]
        self.base=self.lib.mmap(None,self.size,0,mmap.MAP_PRIVATE|mmap.MAP_ANONYMOUS,-1,0)
        assert self.base not in (None,ctypes.c_void_p(-1).value)
        self.visible=self.base+self.page
        assert self.lib.mprotect(self.visible,self.used,mmap.PROT_READ|mmap.PROT_WRITE)==0
        ctypes.memset(self.visible,165,self.used);self.pointer=self.visible+self.used-len(data)
        if data:ctypes.memmove(self.pointer,data,len(data))
        self.before=self.raw()
        if readonly:assert self.lib.mprotect(self.visible,self.used,mmap.PROT_READ)==0
    def raw(self):return ctypes.string_at(self.visible,self.used)
    def close(self):assert self.lib.munmap(self.base,self.size)==0
def execute(library,output):
    output=Path(output);output.mkdir(mode=0o700);library=Path(library).resolve(strict=True)
    prior=library.read_bytes();lib=ctypes.CDLL(str(library));function=lib.trnm_confirmation_query_step_hia_v1
    function.argtypes=[ctypes.c_void_p,ctypes.c_size_t]*3;function.restype=ctypes.c_uint64
    rows=[];started=time.monotonic()
    def check(name,frame,status,value=None,capacity=8,scratch=19):
        i=Region(frame,True);o=Region(bytes([165])*capacity);s=Region(bytes([165])*scratch)
        try:
            actual=int(function(i.pointer,len(frame),o.pointer,capacity,s.pointer,scratch))
            assert actual==status,(name,actual,status)
            assert i.raw()==i.before and s.raw()==s.before,(name,"input or scratch")
            expected=bytearray(o.before)
            if status==0:
                assert capacity>=8
                at=o.used-capacity;expected[at:at+8]=struct.pack("<Q",value)
            assert o.raw()==bytes(expected),(name,"output or guards")
            rows.append({"name":name,"input":identity(frame),"status":actual,"value":value,"output_capacity":capacity,"scratch_capacity":scratch})
        finally:i.close();o.close();s.close()
    def encode(queries,count=None):
        return b"CQB1"+bytes(4)+struct.pack("<Q",len(queries) if count is None else count)+b"".join(queries)
    def reference(queries):
        if not 1<=len(queries)<=256:return 1
        return 2 if len(set(queries))!=len(queries) else 0
    for count in range(258):
        queries=[bytes(62)+struct.pack("<H",n) for n in range(count)]
        check("extent-"+str(count),encode(queries if 1<=count<=256 else [],count),0,reference(queries))
        if 2<=count<=256:
            queries[-1]=queries[0];check("duplicate-tail-"+str(count),encode(queries),0,2)
    zero=bytes(64)
    for byte in range(64):
        for bit in range(8):
            changed=bytearray(zero);changed[byte]=1<<bit
            check(f"bit-{byte}-{bit}",encode([zero,bytes(changed)]),0,0)
            check(f"bit-duplicate-{byte}-{bit}",encode([zero,bytes(changed),zero]),0,2)
    rng=random.Random(849732)
    for index in range(256):
        count=rng.randrange(1,257);queries=[rng.randbytes(64) for _ in range(count)]
        if count>1 and index%2==0:
            a,b=rng.sample(range(count),2);queries[a]=queries[b]
        check("deterministic-"+str(index),encode(queries),0,reference(queries))
    single=encode([zero])
    for length in range(len(single)):check("truncated-"+str(length),single[:length],4294967295)
    check("extra-byte",single+b"\0",4294967295)
    for byte in range(8):
        changed=bytearray(single);changed[byte]^=1;check("header-"+str(byte),bytes(changed),4294967295)
    for count in [0,257,2**64-1]:
        check("invalid-count-"+str(count),encode([],count),0,1)
        check("invalid-count-extra-"+str(count),encode([zero],count),4294967295)
    for capacity in range(8):
        check("short-output-"+str(capacity),single,4294967294,capacity=capacity)
        check("short-limit-output-"+str(capacity),encode([],0),4294967294,capacity=capacity)
    for capacity in [8,9,16,17,64]:
        for scratch in [0,1,19,64]:check(f"output-scratch-{capacity}-{scratch}",single,0,0,capacity,scratch)
    assert library.read_bytes()==prior
    raw=(json.dumps(rows,indent=2,sort_keys=True)+"\n").encode();(output/"cases.json").write_bytes(raw)
    result={"schema":"trnm.confirmation-query-actual-byte-abi.v1","status":"PASS","actual_native_calls":len(rows),"cases":identity(raw),"library":identity(prior),"all_input_pages_readonly":True,"all_calls_guarded":True,"source_library_interval_unchanged":True,"seconds":time.monotonic()-started}
    (output/"result.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n");return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--library",required=True);p.add_argument("--output",required=True);a=p.parse_args();print(json.dumps(execute(a.library,a.output),sort_keys=True))
