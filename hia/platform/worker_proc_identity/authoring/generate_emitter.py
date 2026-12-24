"""Author fixed HIA literals from the independently reviewed syscall listing.

This tool only regenerates source. The product builder executes emitter.hepta
with the pinned native HIA compiler; it never executes this authoring tool.
"""
from pathlib import Path
import argparse
import re
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parents[1]
PREFIX = 4096


MAIN = '''hia-asm.v1 hepta.hia.program.v8 trnm_worker_proc_identity_emitter_v1

fn f0(compiled:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(compiled:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(compiled)
  count:u64 = int.cast(n) {"mode":"wrap"}
  header:u64 = const() {"value":16}
  valid:bool = compare.ge(count,header)
  branch valid envelope(compiled,image,count) refuse()
block envelope(compiled:readbuf,image:mutbuf,count:u64)
  zero:u64 = const() {"value":0}
  eight:u64 = const() {"value":8}
  mode:u64 = call(compiled,zero) {"function":"wpio_read64"}
  size:u64 = call(compiled,eight) {"function":"wpio_read64"}
  one:u64 = const() {"value":1}
  maximum:u64 = const() {"value":524288}
  mode_ok:bool = compare.le(mode,one)
  nonempty:bool = compare.gt(size,zero)
  bounded:bool = compare.le(size,maximum)
  sizes:bool = bool.and(nonempty,bounded)
  valid:bool = bool.and(mode_ok,sizes)
  branch valid extent(compiled,image,count,mode,size) refuse()
block extent(compiled:readbuf,image:mutbuf,count:u64,mode:u64,size:u64)
  header:u64 = const() {"value":16}
  expected:u64 = int.add.wrap(size,header)
  equal:bool = compare.eq(expected,count)
  branch equal capacity(compiled,image,mode,size) refuse()
block capacity(compiled:readbuf,image:mutbuf,mode:u64,size:u64)
  prefix:u64 = const() {"value":4096}
  total:u64 = int.add.wrap(prefix,size)
  n:usize = buffer.len(image)
  cap:u64 = int.cast(n) {"mode":"wrap"}
  valid:bool = compare.ge(cap,total)
  branch valid construct(compiled,image,mode,size,total) refuse()
block construct(compiled:readbuf,image:mutbuf,mode:u64,size:u64,total:u64)
  ignored:u64 = call(image) {"function":"wpio_prefix"}
  load_size:u64 = const() {"value":96}
  memory_size:u64 = const() {"value":104}
  first:u64 = call(image,load_size,total) {"function":"wpio_put64"}
  second:u64 = call(image,memory_size,total) {"function":"wpio_put64"}
  four:u64 = const() {"value":4}
  displacement:u64 = int.mul.wrap(mode,four)
  ordinary:u64 = const() {"value":4194480}
  target:u64 = int.add.wrap(ordinary,displacement)
  entry_at:u64 = const() {"value":24}
  third:u64 = call(image,entry_at,target) {"function":"wpio_put64"}
  start:u64 = const() {"value":0}
  jump copy(compiled,image,size,total,start)
block copy(compiled:readbuf,image:mutbuf,size:u64,total:u64,i:u64)
  complete:bool = compare.eq(i,size)
  branch complete done(total) copy_byte(compiled,image,size,total,i)
block copy_byte(compiled:readbuf,image:mutbuf,size:u64,total:u64,i:u64)
  header:u64 = const() {"value":16}
  prefix:u64 = const() {"value":4096}
  source:u64 = int.add.wrap(header,i)
  target:u64 = int.add.wrap(prefix,i)
  source_at:usize = int.cast(source) {"mode":"wrap"}
  target_at:usize = int.cast(target) {"mode":"wrap"}
  value:u8 = buffer.load(compiled,source_at)
  _ = buffer.store(image,target_at,value)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(i,one)
  jump copy(compiled,image,size,total,next)
block done(total:u64)
  value:u32 = int.cast(total) {"mode":"wrap"}
  ret(value)
block refuse()
  code:u32 = const() {"value":4294967294}
  ret(code)
end

fn wpio_read64(raw:readbuf,at:u64) -> (u64) effects(read,trap) entry(entry)
block entry(raw:readbuf,at:u64)
  zero:u64 = const() {"value":0}
  jump loop(raw,at,zero,zero)
block loop(raw:readbuf,at:u64,i:u64,value:u64)
  eight:u64 = const() {"value":8}
  complete:bool = compare.eq(i,eight)
  branch complete done(value) read(raw,at,i,value)
block read(raw:readbuf,at:u64,i:u64,value:u64)
  offset:u64 = int.add.wrap(at,i)
  index:usize = int.cast(offset) {"mode":"wrap"}
  byte:u8 = buffer.load(raw,index)
  wide:u64 = int.cast(byte) {"mode":"wrap"}
  eight:u64 = const() {"value":8}
  shift:u64 = int.mul.wrap(i,eight)
  part:u64 = int.shl.checked(wide,shift)
  joined:u64 = bit.or(value,part)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(i,one)
  jump loop(raw,at,next,joined)
block done(value:u64)
  ret(value)
end

fn wpio_put64(out:mutbuf,at:u64,value:u64) -> (u64) effects(read,write,trap) entry(entry)
block entry(out:mutbuf,at:u64,value:u64)
  zero:u64 = const() {"value":0}
  jump loop(out,at,value,zero)
block loop(out:mutbuf,at:u64,value:u64,i:u64)
  eight:u64 = const() {"value":8}
  complete:bool = compare.eq(i,eight)
  branch complete done() write(out,at,value,i)
block write(out:mutbuf,at:u64,value:u64,i:u64)
  eight:u64 = const() {"value":8}
  shift:u64 = int.mul.wrap(i,eight)
  shifted:u64 = int.shr.checked(value,shift)
  byte:u8 = int.cast(shifted) {"mode":"wrap"}
  offset:u64 = int.add.wrap(at,i)
  index:usize = int.cast(offset) {"mode":"wrap"}
  _ = buffer.store(out,index,byte)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(i,one)
  jump loop(out,at,value,next)
block done()
  zero:u64 = const() {"value":0}
  ret(zero)
end

fn wpio_prefix(out:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(out:mutbuf)
  zero:u64 = const() {"value":0}
  jump zero_loop(out,zero)
block zero_loop(out:mutbuf,i:u64)
  size:u64 = const() {"value":4096}
  complete:bool = compare.eq(i,size)
  branch complete constants(out) zero_byte(out,i)
block zero_byte(out:mutbuf,i:u64)
  index:usize = int.cast(i) {"mode":"wrap"}
  zero:u8 = const() {"value":0}
  _ = buffer.store(out,index,zero)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(i,one)
  jump zero_loop(out,next)
block constants(out:mutbuf)
'''


def unique_values(source):
    """Give every block-local spelling its distinct function-wide SSA identity."""
    chunks = re.split(r"(?m)(?=^block )", source)
    output = [chunks[0]]
    for chunk in chunks[1:]:
        head, *body = chunk.splitlines(keepends=True)
        match = re.fullmatch(r"block (\w+)\((.*)\)\n", head)
        if match is None:
            raise ValueError("Unexpected authored block header")
        block, arguments = match.groups()
        names = re.findall(r"\b(\w+):\w+", arguments)
        names += re.findall(r"(?m)^  (\w+):\w+ =", "".join(body))
        mapping = {name: (name if block == "entry" else block + "_" + name)
                   for name in names}

        def rename(raw):
            return re.sub(r"\b\w+\b", lambda item: mapping.get(item[0], item[0]), raw)

        output.append(f"block {block}({rename(arguments)})\n")
        for line in body:
            if line.startswith("fn ") or line in ("end\n", "\n"):
                output.append(line)
            else:
                # Attribute keys and function names are not SSA values.
                code, marker, attributes = line.partition(" {")
                output.append(rename(code) + marker + attributes)
    return "".join(output)


def generate():
    with tempfile.TemporaryDirectory(prefix="trnm-wpio-author-") as temporary:
        directory = Path(temporary)
        obj, text = directory / "adapter.o", directory / "adapter.text"
        subprocess.run(["as", "--64", HERE / "adapter_linux_x64.S", "-o", obj],
                       check=True, capture_output=True, timeout=30)
        relocations = subprocess.run(["readelf", "-rW", obj], check=True,
                                     capture_output=True, timeout=30)
        if b"There are no relocations" not in relocations.stdout or relocations.stderr:
            raise ValueError("Adapter must be fully resolved")
        subprocess.run(["objcopy", "--only-section=.text", "-O", "binary", obj, text],
                       check=True, capture_output=True, timeout=30)
        adapter = text.read_bytes()
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x4000B0,
                         64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 0, 0, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    prefix = header + load + stack + adapter
    if len(prefix) > PREFIX:
        raise ValueError("Reviewed adapter overlaps parser body")
    prefix = prefix.ljust(PREFIX, b"\0")
    source = MAIN
    for at in range(0, PREFIX, 8):
        value = int.from_bytes(prefix[at:at+8], "little")
        if value:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) '
                       '{"function":"wpio_put64"}\n')
    return unique_values(source + '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generated = generate().encode()
    destination = HERE / "emitter.hepta"
    if args.check:
        if destination.read_bytes() != generated:
            raise ValueError("HIA emitter differs from its exact authoring source")
    else:
        destination.write_bytes(generated)


if __name__ == "__main__":
    main()
