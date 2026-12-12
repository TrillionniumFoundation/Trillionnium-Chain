"""Author the native shared-install graph; builds execute its checked-in HIA."""
from pathlib import Path
import argparse
import hashlib
import struct
import subprocess
import tempfile
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values
from hia.platform.worker_subreaper_install.libc_profile import current_profile

HERE = Path(__file__).resolve().parents[1]
PREFIX = 4096
FROZEN_BYTES = 29038
FROZEN_SHA256 = "b72117071f5a05597513d54613654eb60bed3e1fca87659d3d7626b533f8593c"
FROZEN_SHA256_BY_PROFILE = {
    "cleanup-errno": FROZEN_SHA256,
    "construction-errno": "7c3592fb4ae87f0bf33e858fed688f1de8b972255189723a1a6291384bbf4ae6",
}
STATE = 36864
IMAGE_BYTES = 40960
ENTRY = 232
PUBLISH = PREFIX + 176 + 0x6E8
REQUEST = b"WSHCIMG1"


def assemble():
    with tempfile.TemporaryDirectory(prefix="trnm-shared-install-author-") as temporary:
        directory = Path(temporary)
        obj, body = directory / "adapter.o", directory / "adapter.text"
        subprocess.run(["as", "--64", HERE / "adapter_linux_x64.S", "-o", obj],
                       capture_output=True, check=True, timeout=30)
        result = subprocess.run(["readelf", "-rW", obj], capture_output=True, check=True, timeout=30)
        if b"There are no relocations" not in result.stdout or result.stderr:
            raise ValueError("Shared install contains unresolved relocations")
        subprocess.run(["objcopy", "--only-section=.text", "-O", "binary", obj, body],
                       capture_output=True, check=True, timeout=30)
        text = body.read_bytes()
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x400000+ENTRY,
                         64, 0, 0, 64, 56, 3, 0, 0, 0)
    executable = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, STATE, STATE, 4096)
    writable = struct.pack("<IIQQQQQQ", 1, 6, STATE, 0x400000+STATE, 0x400000+STATE, 4096, 4096, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    prefix = header+executable+writable+stack+text
    if len(prefix) > PREFIX:
        raise ValueError("Shared install adapter overlaps frozen operation")
    return prefix.ljust(PREFIX,b"\0"), text


def reference(frozen, *, profile=None):
    selected = current_profile()["profile"] if profile is None else profile
    if selected not in FROZEN_SHA256_BY_PROFILE:
        raise ValueError("Unknown shared-install libc profile")
    if len(frozen) != FROZEN_BYTES or hashlib.sha256(frozen).hexdigest() != FROZEN_SHA256_BY_PROFILE[selected]:
        raise ValueError("Exact existing native install image required")
    if frozen[176+0x6E8:176+0x6F0] != bytes.fromhex("418b842400020000"):
        raise ValueError("Frozen publication bridge instruction changed")
    prefix, body = assemble()
    image = bytearray((prefix+frozen).ljust(IMAGE_BYTES,b"\0"))
    image[PUBLISH] = 0xC3
    struct.pack_into("<I",image,STATE,3)
    return bytes(image), body


def generate():
    prefix, _ = assemble()
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_subreaper_shared_emitter_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  required:usize = const() {{"value":{8+FROZEN_BYTES}}}
  valid:bool = compare.eq(n,required)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(REQUEST,'little')}}}
  valid:bool = compare.eq(value,expected)
  branch valid capacity(request,image) refuse()
block capacity(request:readbuf,image:mutbuf)
  n:usize = buffer.len(image)
  required:usize = const() {{"value":{IMAGE_BYTES}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(request,image) refuse()
block construct(request:readbuf,image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
  zero:u64 = const() {{"value":0}}
  jump copy(request,image,zero)
block copy(request:readbuf,image:mutbuf,index:u64)
  total:u64 = const() {{"value":{FROZEN_BYTES}}}
  complete:bool = compare.eq(index,total)
  branch complete done(image) byte(request,image,index)
block byte(request:readbuf,image:mutbuf,index:u64)
  header:u64 = const() {{"value":8}}
  source:u64 = int.add.wrap(index,header)
  source_at:usize = int.cast(source) {{"mode":"wrap"}}
  value:u8 = buffer.load(request,source_at)
  prefix:u64 = const() {{"value":{PREFIX}}}
  target:u64 = int.add.wrap(index,prefix)
  target_at:usize = int.cast(target) {{"mode":"wrap"}}
  _ = buffer.store(image,target_at,value)
  one:u64 = const() {{"value":1}}
  next:u64 = int.add.wrap(index,one)
  jump copy(request,image,next)
block done(image:mutbuf)
  target:usize = const() {{"value":{PUBLISH}}}
  instruction:u8 = const() {{"value":195}}
  _ = buffer.store(image,target,instruction)
  size:u32 = const() {{"value":{IMAGE_BYTES}}}
  ret(size)
block refuse()
  code:u32 = const() {{"value":4294967294}}
  ret(code)
end

'''
    source += MAIN[MAIN.index("fn wpio_read64"):MAIN.index("fn wpio_prefix")]
    source += MAIN[MAIN.index("fn wpio_prefix"):].replace('"value":4096','"value":'+str(IMAGE_BYTES))
    values = [(at,int.from_bytes(prefix[at:at+8],"little")) for at in range(0,PREFIX,8)]
    values.append((STATE,3))
    for at,value in values:
        if value:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) '
                       '{"function":"wpio_put64"}\n')
    return unique_values(source+'  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n').encode()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    raw=generate(); target=HERE/"emitter.hepta"
    if args.check:
        if target.read_bytes()!=raw:raise ValueError("Shared install authored HIA differs")
    else:target.write_bytes(raw)
