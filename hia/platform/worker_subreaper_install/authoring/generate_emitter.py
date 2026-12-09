"""Author the install emitter with exact return and File-close guard bridges."""
from pathlib import Path
import argparse
import struct
import subprocess
import tempfile

from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values

HERE = Path(__file__).resolve().parents[1]
PREFIX = 4096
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
    raw = generate().encode()
    path = HERE / "emitter.hepta"
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError("Install HIA emitter differs from exact source authoring")
    else:
        path.write_bytes(raw)


if __name__ == "__main__":
    main()
