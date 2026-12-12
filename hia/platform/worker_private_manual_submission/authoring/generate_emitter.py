"""Retain reviewed platform ISA as a source-owned HIA object constructor.

Typed framing, workflow templates and record construction are separately
compiled genuine HIA. These object literals are not HIA business semantics.
"""
from pathlib import Path
import argparse
import subprocess
import tempfile
from hia.platform.elf_object_storage import canonicalize
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values

HERE = Path(__file__).resolve().parents[1]
REQUEST = b"WPMSUBB1"


def reference(retained=None):
    temporary = tempfile.TemporaryDirectory(prefix="trnm-private-manual-submission-reference-") if retained is None else None
    out = Path(temporary.name) if temporary else Path(retained)
    if not temporary:
        out.mkdir(parents=True, exist_ok=False)
    try:
        argv = ["/usr/bin/as", "--64", str(HERE / "adapter_linux_x64.S"), "-o", str(out / "assembled.o")]
        result = subprocess.run(argv, capture_output=True, timeout=30)
        (out / "assemble.stdout.raw").write_bytes(result.stdout)
        (out / "assemble.stderr.raw").write_bytes(result.stderr)
        if result.returncode or result.stdout or result.stderr:
            raise ValueError("Typed manual private platform assembly failed: " + result.stderr.decode(errors="replace"))
        raw = canonicalize((out / "assembled.o").read_bytes(), retained=out / "object-storage")
        if len(raw) % 8 or not 0 < len(raw) < 65536:
            raise ValueError("Unexpected Typed manual private platform object extent")
        return raw
    finally:
        if temporary:
            temporary.cleanup()


def generate():
    raw = reference()
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_private_manual_submission_constructor_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  expected:usize = const() {{"value":8}}
  valid:bool = compare.eq(n,expected)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  actual:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(REQUEST, "little")}}}
  valid:bool = compare.eq(actual,expected)
  branch valid capacity(image) refuse()
block capacity(image:mutbuf)
  n:usize = buffer.len(image)
  expected:usize = const() {{"value":{len(raw)}}}
  valid:bool = compare.ge(n,expected)
  branch valid zero_start(image) refuse()
block zero_start(image:mutbuf)
  start:u64 = const() {{"value":0}}
  jump zero_loop(image,start)
block zero_loop(image:mutbuf,i:u64)
  maximum:u64 = const() {{"value":{len(raw)}}}
  done:bool = compare.eq(i,maximum)
  branch done constants(image) zero_byte(image,i)
block zero_byte(image:mutbuf,i:u64)
  at:usize = int.cast(i) {{"mode":"wrap"}}
  zero:u8 = const() {{"value":0}}
  _ = buffer.store(image,at,zero)
  one:u64 = const() {{"value":1}}
  next:u64 = int.add.wrap(i,one)
  jump zero_loop(image,next)
block constants(image:mutbuf)
'''
    # The pinned native compiler refuses the former single large literal
    # function. Use the same bounded 128-word constructor helpers as the
    # unchanged manual owner; emitted object bytes and ABI remain identical.
    words = [(at, int.from_bytes(raw[at:at + 8], "little")) for at in range(0, len(raw), 8)
             if any(raw[at:at + 8])]
    groups = [words[start:start + 128] for start in range(0, len(words), 128)]
    for index in range(len(groups)):
        source += f'  part_{index}:u64 = call(image) {{"function":"wms_literals_{index}"}}\n'
    source += (f'  result:u32 = const() {{"value":{len(raw)}}}\n  ret(result)\n'
               'block refuse()\n  code:u32 = const() {"value":4294967294}\n  ret(code)\nend\n')
    for index, group in enumerate(groups):
        source += (f'fn wms_literals_{index}(image:mutbuf) -> (u64) effects(read,write,trap) entry(entry)\n'
                   'block entry(image:mutbuf)\n')
        for at, word in group:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  word_{at}:u64 = const() {{"value":{word}}}\n'
                       f'  stored_{at}:u64 = call(image,at_{at},word_{at}) {{"function":"wpio_put64"}}\n')
        source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n'
    helpers = "\nfn wpio_read64" + MAIN.split("\nfn wpio_read64", 1)[1].split("\nfn wpio_prefix", 1)[0]
    return (unique_values(source + helpers).rstrip() + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    Path(args.output).write_bytes(generate())
