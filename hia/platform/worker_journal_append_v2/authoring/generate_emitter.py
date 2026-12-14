"""Fresh source-owned append object; embeds the unchanged v3 raw-reader image."""
from pathlib import Path
import argparse
import subprocess
import tempfile
from hia.platform.elf_object_storage import canonicalize
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values
from hia.platform.worker_journal_ingress_snapshot_v3.authoring.generate_reader import reference as reader_reference
from hia.platform.worker_journal_append_v2 import contract, compose_adapter

HERE = Path(__file__).resolve().parents[1]


def reference(reader_image=None, retained=None):
    if reader_image is None:
        reader_image, _ = reader_reference()
    contract.failed_reader.reader(reader_image)
    temporary = tempfile.TemporaryDirectory(prefix="trnm-append-v2-reference-") if retained is None else None
    out = Path(temporary.name) if temporary else Path(retained)
    if not temporary:
        out.mkdir(parents=True, exist_ok=False)
    try:
        contract.require((HERE / "adapter_linux_x64.S").read_bytes() == compose_adapter.compose(),
                         "Append ownership-only composition changed")
        (out / "reader-image.rx").write_bytes(reader_image[:49152])
        (out / "reader-image.rw").write_bytes(reader_image[49152:])
        (out / "reader_offsets.inc").write_text(contract.offsets())
        (out / "directory_helpers.inc").write_text(contract.previous.directory_helpers())
        argv = ["/usr/bin/as", "--64", "-I", str(out), "-I", str(HERE),
                str(HERE / "adapter_linux_x64.S"), "-o", str(out / "assembled.o")]
        observed = subprocess.run(argv, capture_output=True, timeout=30)
        (out / "assemble.stdout.raw").write_bytes(observed.stdout)
        (out / "assemble.stderr.raw").write_bytes(observed.stderr)
        contract.require(observed.returncode == 0 and not observed.stdout and not observed.stderr,
                         "Append v2 assembly failed: " + observed.stderr.decode(errors="replace"))
        raw = canonicalize((out / "assembled.o").read_bytes(), retained=out / "object-storage")
        contract.require(len(raw) % 8 == 0 and 0 < len(raw) < 1 << 20,
                         "Append v2 reference extent exceeds the qualified constructor profile")
        for offset, length, start in contract.holes(raw):
            contract.require(raw[offset:offset + length] == reader_image[start:start + length],
                             "Append v2 altered an embedded qualified reader byte")
        (out / "reference.o").write_bytes(raw)
        return raw
    finally:
        if temporary:
            temporary.cleanup()


def generate(reader_image=None):
    raw = reference(reader_image)
    holes = contract.holes(raw)
    required = 8 + 53248
    size = len(raw)
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_append_constructor_v2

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
        source += f'  copied_{index}:u64 = call(request,image) {{"function":"wja_copy_{index}"}}\n'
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
        source += f'  part_{index}:u64 = call(out) {{"function":"wja_literals_{index}"}}\n'
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, group in enumerate(groups):
        source += (f'fn wja_literals_{index}(out:mutbuf) -> (u64) effects(read,write,trap) entry(entry)\n'
                   'block entry(out:mutbuf)\n')
        for at, value in group:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) {{"function":"wpio_put64"}}\n')
        source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, (target, length, start) in enumerate(holes):
        source += f'''fn wja_copy_{index}(request:readbuf,image:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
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
    return (unique_values(source).rstrip('\n') + '\n').encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    Path(args.output).write_bytes(generate())
