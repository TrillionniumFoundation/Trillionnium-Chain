"""Author the complete native relocatable object; delivery executes this HIA."""
from pathlib import Path
import argparse
import subprocess
import tempfile
from hia.platform.elf_object_storage import canonicalize
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values
from hia.platform.worker_journal_file.authoring.generate_emitter import reference as file_reference
from hia.platform.worker_journal_file import contract as file_contract

HERE = Path(__file__).resolve().parents[1]
REQUEST = b"WJWOBJ01"
FILE_IMAGE_SHA256 = "505a9683d21385e8f5a58e051e6c4c7fb91dee8bc0a2c0e365533116c3d93df6"


def reference(retained=None):
    file_image, _ = file_reference()
    file_contract.inspect_image(file_image)
    if file_contract.digest(file_image) != FILE_IMAGE_SHA256:
        raise ValueError("Writer file dependency changed; independently requalify composition")
    with tempfile.TemporaryDirectory(prefix="trnm-journal-write-author-") as temporary:
        root = Path(temporary)
        (root / "worker_journal_file.rx").write_bytes(file_image[:file_contract.RX_BYTES])
        obj = root / "owner.o"
        result = subprocess.run(["/usr/bin/as", "--64", "-I", str(root),
                                 str(HERE / "adapter_linux_x64.S"), "-o", str(obj)],
                                capture_output=True, timeout=30)
        if result.returncode or result.stdout or result.stderr:
            raise ValueError("Independent writer assembly failed: " + repr(result.stderr))
        raw = obj.read_bytes()
    raw = canonicalize(raw, retained=retained)
    if len(raw) % 8 or not raw.startswith(b"\x7fELF\x02\x01"):
        raise ValueError("Writer reference is not an aligned ELF64 object")
    return raw


def generate():
    raw = reference()
    size = len(raw)
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_write_emitter_v1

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
  required:usize = const() {{"value":{size}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(image) refuse()
block construct(image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
  size:u32 = const() {{"value":{size}}}
  ret(size)
block refuse()
  code:u32 = const() {{"value":4294967294}}
  ret(code)
end

'''
    source += MAIN[MAIN.index("fn wpio_read64"):MAIN.index("fn wpio_prefix")]
    source += MAIN[MAIN.index("fn wpio_prefix"):].replace('"value":4096', '"value":'+str(size))
    words = [(at, int.from_bytes(raw[at:at+8], "little"))
             for at in range(0, size, 8) if any(raw[at:at+8])]
    groups = [words[start:start+128] for start in range(0, len(words), 128)]
    for index in range(len(groups)):
        source += (f'  part_{index}:u64 = call(out) '
                   f'{{"function":"wjw_literals_{index}"}}\n')
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, group in enumerate(groups):
        source += (f'fn wjw_literals_{index}(out:mutbuf) -> (u64) '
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
            raise ValueError("Writer HIA object emitter differs from its complete native reference")
    else:
        target.write_bytes(raw)
