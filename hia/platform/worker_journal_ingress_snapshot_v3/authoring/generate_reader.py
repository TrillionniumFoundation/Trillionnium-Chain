"""Compose reviewed I/O instructions with freshly compiled genuine HIA validation."""
from pathlib import Path
import argparse
import struct
import subprocess
import tempfile
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values
from hia.platform.worker_journal_file.authoring.generate_emitter import reference as file_reference
from hia.platform.worker_journal_file import contract as file_contract
from hia.platform.worker_journal_ingress_snapshot_v3 import contract
from hia.platform.worker_journal_read import validator

HERE = Path(__file__).resolve().parents[1]
IMAGE_BYTES = 53248
RX_BYTES = 49152
ENTRY = 232
VALIDATOR_IMAGE_AT = 8192
FILE_IMAGE_AT = 40960
REQUEST = b"WJRIM003"
FILE_IMAGE_SHA256 = "505a9683d21385e8f5a58e051e6c4c7fb91dee8bc0a2c0e365533116c3d93df6"


def reference(validator_text=None):
    if validator_text is None:
        with tempfile.TemporaryDirectory(prefix="trnm-journal-read-validator-") as temporary:
            validator_text, _ = validator.build(Path(temporary) / "validator")
    if (len(validator_text), file_contract.digest(validator_text)) != (
            contract.VALIDATOR_TEXT_BYTES, contract.VALIDATOR_TEXT_SHA256):
        raise ValueError("Fresh genuine HIA validator text differs")
    with tempfile.TemporaryDirectory(prefix="trnm-journal-read-author-") as temporary:
        root = Path(temporary)
        obj, body = root / "adapter.o", root / "adapter.text"
        subprocess.run(["as", "--64", HERE / "reader_adapter_linux_x64.S", "-o", obj],
                       capture_output=True, check=True, timeout=30)
        result = subprocess.run(["readelf", "-rW", obj], capture_output=True, check=True, timeout=30)
        if b"There are no relocations" not in result.stdout or result.stderr:
            raise ValueError("Journal reader contains unresolved relocations")
        subprocess.run(["objcopy", "--only-section=.text", "-O", "binary", obj, body],
                       capture_output=True, check=True, timeout=30)
        text = body.read_bytes()
    if len(text) != FILE_IMAGE_AT - ENTRY:
        raise ValueError("Journal reader code does not end at the bound file-image position")
    at = VALIDATOR_IMAGE_AT - ENTRY
    if any(text[at:]):
        raise ValueError("Reserved validator instruction span is not empty")
    text = text[:at] + validator_text + text[at+len(validator_text):]
    file_image, _ = file_reference()
    file_contract.inspect_image(file_image)
    if file_contract.digest(file_image) != FILE_IMAGE_SHA256:
        raise ValueError("Journal reader file dependency changed; independently requalify composition")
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
        raise ValueError("Journal reader composite image has an invalid RX/RW layout")
    return image, text


def generate(validator_text=None):
    image, _ = reference(validator_text)
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_ingress_utf8_reader_constructor_v3

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  eight:usize = const() {{"value":{8+contract.VALIDATOR_TEXT_BYTES}}}
  valid:bool = compare.eq(n,eight)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(REQUEST, "little")}}}
  valid:bool = compare.eq(value,expected)
  branch valid capacity(request,image) refuse()
block capacity(request:readbuf,image:mutbuf)
  n:usize = buffer.len(image)
  required:usize = const() {{"value":{IMAGE_BYTES}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(request,image) refuse()
block construct(request:readbuf,image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
  copied:u64 = call(request,image) {{"function":"wjr_validator_copy"}}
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
             for at in range(0, IMAGE_BYTES, 8) if any(image[at:at+8])
             and not VALIDATOR_IMAGE_AT <= at < VALIDATOR_IMAGE_AT+contract.VALIDATOR_TEXT_BYTES]
    groups = [words[start:start+128] for start in range(0, len(words), 128)]
    # The pinned native compiler admits bounded functions. Keep each literal
    # writer within that existing profile instead of changing compiler limits.
    for index in range(len(groups)):
        source += (f'  part_{index}:u64 = call(out) '
                   f'{{"function":"wjr_literals_{index}"}}\n')
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, group in enumerate(groups):
        source += (f'fn wjr_literals_{index}(out:mutbuf) -> (u64) '
                   'effects(read,write,trap) entry(entry)\nblock entry(out:mutbuf)\n')
        for at, value in group:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) '
                       '{"function":"wpio_put64"}\n')
        source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    source += f'''fn wjr_validator_copy(request:readbuf,image:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  jump loop(request,image,zero)
block loop(request:readbuf,image:mutbuf,index:u64)
  size:u64 = const() {{"value":{contract.VALIDATOR_TEXT_BYTES}}}
  complete:bool = compare.eq(index,size)
  branch complete done() copy(request,image,index)
block copy(request:readbuf,image:mutbuf,index:u64)
  prefix:u64 = const() {{"value":8}}
  input_offset:u64 = int.add.wrap(index,prefix)
  input_index:usize = int.cast(input_offset) {{"mode":"wrap"}}
  byte:u8 = buffer.load(request,input_index)
  target:u64 = const() {{"value":{VALIDATOR_IMAGE_AT}}}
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
    return (unique_values(source).rstrip() + "\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = generate()
    target = HERE / "reader_emitter.hepta"
    if args.check:
        if target.read_bytes() != raw:
            raise ValueError("Journal reader HIA emitter differs from independently authored source")
    else:
        target.write_bytes(raw)
