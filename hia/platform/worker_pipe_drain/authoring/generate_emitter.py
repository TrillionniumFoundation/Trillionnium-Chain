"""Author fixed HIA literals; production builds execute the checked-in emitter."""
from pathlib import Path
import argparse
import struct
import subprocess
import tempfile
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values

HERE = Path(__file__).resolve().parents[1]
IMAGE_BYTES = 8192
REQUEST = b"WPIPIMG1"


def reference():
    with tempfile.TemporaryDirectory(prefix="trnm-pipe-author-") as temporary:
        directory = Path(temporary)
        obj, body = directory / "adapter.o", directory / "adapter.text"
        subprocess.run(["as", "--64", HERE / "adapter_linux_x64.S", "-o", obj],
                       capture_output=True, check=True, timeout=30)
        result = subprocess.run(["readelf", "-rW", obj], capture_output=True, check=True, timeout=30)
        if b"There are no relocations" not in result.stdout or result.stderr:
            raise ValueError("Pipe owner contains unresolved relocations")
        subprocess.run(["objcopy", "--only-section=.text", "-O", "binary", obj, body],
                       capture_output=True, check=True, timeout=30)
        text = body.read_bytes()
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x4000B0,
                         64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, IMAGE_BYTES, IMAGE_BYTES, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    image = header + load + stack + text
    if len(image) > IMAGE_BYTES:
        raise ValueError("Pipe owner exceeds its fixed image extent")
    return image.ljust(IMAGE_BYTES, b"\0"), text


def generate():
    image, _ = reference()
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_pipe_drain_emitter_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  eight:usize = const() {{"value":8}}
  valid:bool = compare.eq(n,eight)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(REQUEST, 'little')}}}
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
    source += MAIN[MAIN.index("fn wpio_prefix"):].replace('"value":4096', '"value":8192')
    for at in range(0, IMAGE_BYTES, 8):
        value = int.from_bytes(image[at:at+8], "little")
        if value:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) '
                       '{"function":"wpio_put64"}\n')
    return unique_values(source + '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = generate()
    target = HERE / "emitter.hepta"
    if args.check:
        if target.read_bytes() != raw:
            raise ValueError("Pipe HIA emitter differs from independent authored source")
    else:
        target.write_bytes(raw)


if __name__ == "__main__":
    main()
