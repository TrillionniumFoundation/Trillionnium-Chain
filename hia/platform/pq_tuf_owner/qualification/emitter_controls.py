"""Ordinary native emitter ABI observations; no runtime or source injection."""
from pathlib import Path
import ctypes as C,json,hashlib,fcntl,os
def run(build,output):
    build=Path(build);out=Path(output);out.mkdir(mode=0o700)
    raw=(build/"tuf-owned-emitter.so").read_bytes()
    fd=os.memfd_create("tuf-emitter-controls",os.MFD_ALLOW_SEALING)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:]);assert n>0;at+=n
        fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
        library=C.CDLL("/proc/self/fd/"+str(fd))
    finally:os.close(fd)
    f=library.f0;f.argtypes=[C.c_void_p,C.c_uint64]*3;f.restype=C.c_uint64
    expected=(build/"tuf-owned.o").read_bytes();needed=len(expected)+8
    rows=[]
    for name,incoming,capacity,code in (
        ("empty",b"",needed,100),("short",b"TUFOWN0",needed,100),
        ("long",b"TUFOWN011",needed,100),("wrong-magic",b"TUFOWN00",needed,100),
        ("invalid-before-capacity",b"wrong",0,100),
        ("no-output",b"TUFOWN01",0,101),("prefix-only",b"TUFOWN01",8,101),
        ("one-byte-short",b"TUFOWN01",needed-1,101),
        ("exact",b"TUFOWN01",needed,0),("spare-tail",b"TUFOWN01",needed+16,0)):
        r=C.create_string_buffer(incoming,max(len(incoming),1))
        o=C.create_string_buffer(b"\xa5"*(needed+16));w=C.create_string_buffer(b"\x5a"*64)
        before_o=bytes(o);before_w=bytes(w);before_r=bytes(r)
        actual=f(r,len(incoming),o,capacity,w,64)
        assert actual==code and bytes(w)==before_w and bytes(r)==before_r
        output_bytes=bytes(o)
        if code:assert output_bytes==before_o
        else:
            assert int.from_bytes(output_bytes[:8],"little")==len(expected)
            assert output_bytes[8:needed]==expected
            assert output_bytes[needed:]==before_o[needed:]
        for label,data in (("input",before_r),("output-before",before_o),("output-after",output_bytes),("work-after",bytes(w))):
            (out/(name+"."+label+".raw")).write_bytes(data)
        rows.append({"name":name,"status":actual,"atomic_refusal_or_exact_output":True})
    result={"status":"PASS","rows":rows,"controls":10,"emitter_sha256":hashlib.sha256(raw).hexdigest()}
    (out/"report.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    return result
