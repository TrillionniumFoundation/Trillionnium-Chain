"""Author a literal HIA journal lock from independently reviewed native code."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import subprocess
import tempfile
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values
from hia.platform.worker_journal_file.authoring.generate_emitter import reference as file_reference
from hia.platform.worker_journal_file import contract as file_contract

HERE = Path(__file__).resolve().parents[1]
IMAGE_BYTES = 20480
RX_BYTES = 16384
ENTRY = 232
FILE_IMAGE_AT = 8192
REQUEST = b"WJLIMAGE"
FILE_IMAGE_SHA256 = "505a9683d21385e8f5a58e051e6c4c7fb91dee8bc0a2c0e365533116c3d93df6"


def reference():
    origin = json.loads((HERE / "authoring/path_parts_source.json").read_bytes())
    held = origin["declaration_utf8"].encode()
    current = (HERE / "adapter_linux_x64.S").read_bytes()
    a = current.index(b"wjl_path_parts:\n")
    z = current.index(b"\n/* Rust1.95 DirBuilder", a)
    copied = current[a:z].rstrip() + b"\n"
    if (hashlib.sha256(held).hexdigest() != origin["declaration_sha256"]
            or held.replace(b"wjw_", b"wjl_") != copied):
        raise ValueError("Reviewed raw Path parser copy changed")
    with tempfile.TemporaryDirectory(prefix="trnm-journal-lock-author-") as temporary:
        root = Path(temporary)
        obj, body = root / "adapter.o", root / "adapter.text"
        subprocess.run(["as", "--64", HERE / "adapter_linux_x64.S", "-o", obj],
                       capture_output=True, check=True, timeout=30)
        result = subprocess.run(["readelf", "-rW", obj], capture_output=True, check=True, timeout=30)
        if b"There are no relocations" not in result.stdout or result.stderr:
            raise ValueError("Journal lock contains unresolved relocations")
        subprocess.run(["objcopy", "--only-section=.text", "-O", "binary", obj, body],
                       capture_output=True, check=True, timeout=30)
        text = body.read_bytes()
    if len(text) != FILE_IMAGE_AT - ENTRY:
        raise ValueError("Journal lock code does not end at the bound file-image position")
    file_image, _ = file_reference()
    file_contract.inspect_image(file_image)
    if file_contract.digest(file_image) != FILE_IMAGE_SHA256:
        raise ValueError("Journal lock file dependency changed; independently requalify composition")
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x400000 + ENTRY,
                         64, 0, 0, 64, 56, 3, 0, 0, 0)
    executable = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000,
                             RX_BYTES, RX_BYTES, 4096)
    writable = struct.pack("<IIQQQQQQ", 1, 6, RX_BYTES, 0x400000 + RX_BYTES,
                           0x400000 + RX_BYTES, 4096, 4096, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    image = header + executable + writable + stack + text + file_image
    if len(image) != IMAGE_BYTES or any(image[RX_BYTES:]):
        raise ValueError("Journal lock composite image has an invalid RX/RW layout")
    return image, text


def generate():
    image, _ = reference()
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_lock_emitter_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  eight:usize = const() {{"value":8}}
  valid:bool = compare.eq(n,eight)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(REQUEST, "little")}}}
  valid:bool = compare.eq(value,expected)
  branch valid capacity(image) refuse()
block capacity(image:mutbuf)
  n:usize = buffer.len(image)
  required:usize = const() {{"value":{IMAGE_BYTES}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(image) refuse()
block construct(image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
  size:u32 = const() {{"value":{IMAGE_BYTES}}}
  ret(size)
block refuse()
  code:u32 = const() {{"value":4294967294}}
  ret(code)
end

'''
    source += MAIN[MAIN.index("fn wpio_read64"):MAIN.index("fn wpio_prefix")]
    source += MAIN[MAIN.index("fn wpio_prefix"):].replace('"value":4096', '"value":'+str(IMAGE_BYTES))
    words = [(at, int.from_bytes(image[at:at+8], "little"))
             for at in range(0, IMAGE_BYTES, 8) if any(image[at:at+8])]
    groups = [words[start:start+128] for start in range(0, len(words), 128)]
    # The pinned native compiler admits bounded functions. Keep each literal
    # writer within that existing profile instead of changing compiler limits.
    for index in range(len(groups)):
        source += (f'  part_{index}:u64 = call(out) '
                   f'{{"function":"wjl_literals_{index}"}}\n')
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, group in enumerate(groups):
        source += (f'fn wjl_literals_{index}(out:mutbuf) -> (u64) '
                   'effects(read,write,trap) entry(entry)\nblock entry(out:mutbuf)\n')
        for at, value in group:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) '
                       '{"function":"wpio_put64"}\n')
        source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    return unique_values(source).rstrip().encode()+b"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = generate()
    target = HERE / "emitter.hepta"
    if args.check:
        if target.read_bytes() != raw:
            raise ValueError("Journal lock HIA emitter differs from independently authored source")
    else:
        target.write_bytes(raw)
