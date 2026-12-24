"""Build-only observation of the actual native HIA ownership emitter."""
from pathlib import Path
import ctypes,fcntl,hashlib,json,os,sys
request=json.load(sys.stdin)
raw=Path(request["image"]).read_bytes()
assert hashlib.sha256(raw).hexdigest()==request["sha256"]
fd=os.memfd_create("release-rotation-emitter",os.MFD_ALLOW_SEALING)
try:
    position=0
    while position<len(raw):
        n=os.write(fd,raw[position:]);assert n>0;position+=n
    fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
    library=ctypes.CDLL("/proc/self/fd/"+str(fd))
except BaseException:
    os.close(fd)
    raise
# The sealed descriptor remains live for the complete loader/image lifetime.
entry=library.f0
entry.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3
entry.restype=ctypes.c_uint64
incoming=ctypes.create_string_buffer(b"RLROT001")
outgoing=ctypes.create_string_buffer(1<<20)
work=ctypes.create_string_buffer(1)
code=entry(incoming,8,outgoing,len(outgoing),work,0)
assert code==0
size=int.from_bytes(outgoing.raw[:8],"little")
assert 0<size<=len(outgoing)-8
result=outgoing.raw[8:8+size]
assert result.startswith(b"\x7fELF\x02\x01")
with Path(request["output"]).open("xb") as stream:stream.write(result)
print(json.dumps({"status":"PASS","object_bytes":size,"object_sha256":hashlib.sha256(result).hexdigest(),
                  "emitter_image_sha256":request["sha256"],"host_compiler_modules_loaded":[name for name in sys.modules if name.startswith("hepta")]}))
