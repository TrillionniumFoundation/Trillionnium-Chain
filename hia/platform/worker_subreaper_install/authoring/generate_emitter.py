"""Author the install emitter with exact return and File-close guard bridges."""
from pathlib import Path
import argparse
import struct
import subprocess
import tempfile

from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values

HERE = Path(__file__).resolve().parents[1]
PREFIX = 4096
PROFILE_PATCH = 0x472
READER_BYTES = 24942
BRIDGE = PREFIX + 176 + 0x26E
FILE_GUARD = PREFIX + 176 + 0x2AA
FILE_GUARD_BYTES = b"\xe8" + struct.pack("<i", 0xC00 - (PREFIX + 0x2AA + 5))


def replace_once(raw, old, new):
    if raw.count(old) != 1:
        raise ValueError("Frozen source-authoring shape changed")
    return raw.replace(old, new)


def generate():
    with tempfile.TemporaryDirectory(prefix="trnm-wsi-author-") as temporary:
        directory = Path(temporary)
        obj, text = directory / "adapter.o", directory / "adapter.text"
        subprocess.run(["as", "--64", HERE / "adapter_linux_x64.S", "-o", obj],
                       check=True, capture_output=True, timeout=30)
        relocations = subprocess.run(["readelf", "-rW", obj], check=True,
                                     capture_output=True, timeout=30)
        if b"There are no relocations" not in relocations.stdout or relocations.stderr:
            raise ValueError("Install adapter must be fully resolved")
        subprocess.run(["objcopy", "--only-section=.text", "-O", "binary", obj, text],
                       check=True, capture_output=True, timeout=30)
        adapter = text.read_bytes()
        subprocess.run(["as", "--64", "--defsym", "PRESERVE_CONSTRUCTION_ERRNO=1",
                        HERE / "adapter_linux_x64.S", "-o", obj],
                       check=True, capture_output=True, timeout=30)
        subprocess.run(["objcopy", "--only-section=.text", "-O", "binary", obj, text],
                       check=True, capture_output=True, timeout=30)
        alternate = text.read_bytes()
        changed = [i for i, (a, b) in enumerate(zip(adapter, alternate, strict=True)) if a != b]
        if changed != list(range(PROFILE_PATCH, PROFILE_PATCH + 15)) or alternate[PROFILE_PATCH:PROFILE_PATCH + 15] != b"\x90" * 15:
            raise ValueError("Directory-construction profiles differ outside their reviewed errno branch")
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x4000B0,
                         64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 0, 0, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    prefix = header + load + stack + adapter
    if len(prefix) > PREFIX:
        raise ValueError("Install adapter overlaps captured reader")
    prefix = prefix.ljust(PREFIX, b"\0")
    source = replace_once(MAIN, "trnm_worker_proc_identity_emitter_v1",
                          "trnm_worker_subreaper_install_emitter_v1")
    source = replace_once(source, 'const() {"value":524288}',
                          'const() {"value":' + str(READER_BYTES) + '}')
    source = replace_once(source, "compare.le(size,maximum)", "compare.eq(size,maximum)")
    source = replace_once(source, '  mode_ok:bool = compare.le(mode,one)',
        '  four_profile:u64 = const() {"value":4}\n'
        '  five_profile:u64 = const() {"value":5}\n'
        '  cleanup:bool = compare.le(mode,one)\n'
        '  construction_first:bool = compare.ge(mode,four_profile)\n'
        '  construction_last:bool = compare.le(mode,five_profile)\n'
        '  construction:bool = bool.and(construction_first,construction_last)\n'
        '  mode_ok:bool = bool.or(cleanup,construction)')
    source = replace_once(source, "branch complete done(total) copy_byte",
                          "branch complete done(image,total) copy_byte")
    bridge = "block done(image:mutbuf,total:u64)\n"
    for label, at, raw in (("return", BRIDGE, bytes.fromhex("c39090")),
                            ("getfd", FILE_GUARD, FILE_GUARD_BYTES)):
        for i, value in enumerate(raw):
            bridge += (f'  {label}_bridge_{i}:usize = const() {{"value":{at+i}}}\n'
                       f'  {label}_byte_{i}:u8 = const() {{"value":{value}}}\n'
                       f'  _ = buffer.store(image,{label}_bridge_{i},{label}_byte_{i})\n')
    source = replace_once(source, "block done(total:u64)\n", bridge)
    source = source.replace('  displacement:u64 = int.mul.wrap(mode,four)',
        '  entry_mask:u64 = const() {"value":1}\n'
        '  entry_mode:u64 = bit.and(mode,entry_mask)\n'
        '  displacement:u64 = int.mul.wrap(entry_mode,four)')
    source = source.replace('  start:u64 = const() {"value":0}\n  jump copy(compiled,image,size,total,start)',
        '  profile_bit:u64 = const() {"value":4}\n'
        '  preserve:bool = compare.ge(mode,profile_bit)\n'
        '  branch preserve construction_profile(compiled,image,size,total) begin_copy(compiled,image,size,total)\n'
        'block construction_profile(compiled:readbuf,image:mutbuf,size:u64,total:u64)\n'
        '  patched:u64 = call(image) {"function":"wpio_construction_profile"}\n'
        '  jump begin_copy(compiled,image,size,total)\n'
        'block begin_copy(compiled:readbuf,image:mutbuf,size:u64,total:u64)\n'
        '  start:u64 = const() {"value":0}\n  jump copy(compiled,image,size,total,start)')
    for at in range(0, PREFIX, 8):
        value = int.from_bytes(prefix[at:at+8], "little")
        if value:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) '
                       '{"function":"wpio_put64"}\n')
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n'
    source += ('\nfn wpio_construction_profile(out:mutbuf) -> (u64) effects(read,write,trap) entry(entry)\n'
               'block entry(out:mutbuf)\n')
    for i in range(15):
        source += (f'  at_{i}:usize = const() {{"value":{176 + PROFILE_PATCH + i}}}\n'
                   f'  value_{i}:u8 = const() {{"value":144}}\n'
                   f'  _ = buffer.store(out,at_{i},value_{i})\n')
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n'
    return unique_values(source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    raw = generate().encode()
    path = HERE / "emitter.hepta"
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError("Install HIA emitter differs from exact source authoring")
    else:
        path.write_bytes(raw)


if __name__ == "__main__":
    main()
