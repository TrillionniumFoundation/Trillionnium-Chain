"""Source-owned constructor around actual lock and reader native images."""
from pathlib import Path
import argparse
import subprocess
import tempfile
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values
from hia.platform.worker_journal_ingress_snapshot_v3.authoring.generate_reader import reference as reader_reference
from hia.platform.worker_journal_lock.authoring.generate_emitter import reference as lock_reference
from hia.platform.elf_object_storage import canonicalize
from hia.platform.worker_journal_replace_v2 import contract

HERE = Path(__file__).resolve().parents[1]

def reference(reader_image=None, lock_image=None, retained=None):
    if reader_image is None:
        reader_image, _ = reader_reference()
    if lock_image is None:
        lock_image, _ = lock_reference()
    contract.images(reader_image, lock_image)
    temporary = None
    if retained is None:
        temporary = tempfile.TemporaryDirectory(prefix="trnm-replace-reference-")
        directory = Path(temporary.name)
    else:
        directory = Path(retained)
        directory.mkdir(parents=True, exist_ok=False)
    try:
        (directory / "lock-image.head").write_bytes(lock_image[:8192])
        (directory / "reader-image.rx").write_bytes(reader_image[:49152])
        (directory / "reader-image.rw").write_bytes(reader_image[49152:])
        (directory / "owner_offsets.inc").write_text(contract.offsets())
        argv = ["/usr/bin/as", "--64", "-I", str(directory), "-I", str(HERE),
                str(HERE / "adapter_linux_x64.S"), "-o", str(directory / "raw.o")]
        result = subprocess.run(argv, capture_output=True, timeout=30)
        (directory / "assemble.stdout.raw").write_bytes(result.stdout)
        (directory / "assemble.stderr.raw").write_bytes(result.stderr)
        contract.require(result.returncode == 0 and not result.stderr,
                         "Independent replacement assembly failed: "+result.stderr.decode(errors="replace"))
        raw = canonicalize((directory / "raw.o").read_bytes(), retained=directory / "storage")
        (directory / "reference.o").write_bytes(raw)
        contract.require(len(raw) % 8 == 0 and len(raw) < 1 << 20,
                         "Replacement reference exceeds unchanged native fixture profile")
        combined = lock_image[:8192] + reader_image
        for offset, length, start in contract.holes(raw):
            contract.require(raw[offset:offset+length] == combined[start:start+length],
                             "Reference changed an embedded qualified owner byte")
        return raw
    finally:
        if temporary is not None:
            temporary.cleanup()

def generate(reader_image=None, lock_image=None):
    raw = reference(reader_image, lock_image)
    holes = contract.holes(raw)
    required = 8 + 61440
    size = len(raw)
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_replace_constructor_v2

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  expected:usize = const() {{"value":{required}}}
  valid:bool = compare.eq(n,expected)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(contract.REQUEST, "little")}}}
  valid:bool = compare.eq(value,expected)
  branch valid capacity(request,image) refuse()
block capacity(request:readbuf,image:mutbuf)
  n:usize = buffer.len(image)
  required:usize = const() {{"value":{size}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(request,image) refuse()
block construct(request:readbuf,image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
'''
    for index in range(len(holes)):
        source += f'  copied_{index}:u64 = call(request,image) {{"function":"wjr_copy_{index}"}}\n'
    source += f'''  size:u32 = const() {{"value":{size}}}
  ret(size)
block refuse()
  code:u32 = const() {{"value":4294967294}}
  ret(code)
end

'''
    source += MAIN[MAIN.index("fn wpio_read64"):MAIN.index("fn wpio_prefix")]
    source += MAIN[MAIN.index("fn wpio_prefix"):].replace('"value":4096', '"value":'+str(size))
    words = [(at, int.from_bytes(raw[at:at+8], "little")) for at in range(0, size, 8)
             if any(raw[at:at+8]) and not any(begin <= at < begin+length for begin, length, _ in holes)]
    groups = [words[start:start+128] for start in range(0, len(words), 128)]
    for index in range(len(groups)):
        source += f'  part_{index}:u64 = call(out) {{"function":"wjr_literals_{index}"}}\n'
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, group in enumerate(groups):
        source += (f'fn wjr_literals_{index}(out:mutbuf) -> (u64) effects(read,write,trap) entry(entry)\n'
                   'block entry(out:mutbuf)\n')
        for at, value in group:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) {{"function":"wpio_put64"}}\n')
        source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, (target, length, start) in enumerate(holes):
        source += f'''fn wjr_copy_{index}(request:readbuf,image:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  jump loop(request,image,zero)
block loop(request:readbuf,image:mutbuf,index:u64)
  size:u64 = const() {{"value":{length}}}
  complete:bool = compare.eq(index,size)
  branch complete done() copy(request,image,index)
block copy(request:readbuf,image:mutbuf,index:u64)
  prefix:u64 = const() {{"value":{8+start}}}
  input_offset:u64 = int.add.wrap(index,prefix)
  input_index:usize = int.cast(input_offset) {{"mode":"wrap"}}
  byte:u8 = buffer.load(request,input_index)
  target:u64 = const() {{"value":{target}}}
  output_offset:u64 = int.add.wrap(index,target)
  output_index:usize = int.cast(output_offset) {{"mode":"wrap"}}
  _ = buffer.store(image,output_index,byte)
  one:u64 = const() {{"value":1}}
  next:u64 = int.add.wrap(index,one)
  jump loop(request,image,next)
block done()
  zero:u64 = const() {{"value":0}}
  ret(zero)
end

'''
    return unique_values(source).rstrip("\n").encode() + b"\n"

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = generate()
    target = HERE / "emitter.hepta"
    if args.check:
        contract.require(target.read_bytes() == raw, "Replacement constructor source changed")
    else:
        with target.open("xb") as stream:
            stream.write(raw)
