"""Regenerate HIA source; production build executes the checked-in emitter only."""
from pathlib import Path
import argparse
import struct
import subprocess
import tempfile

from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values

HERE = Path(__file__).resolve().parents[1]
PREFIX = 16384


def adapter():
    with tempfile.TemporaryDirectory(prefix="trnm-descendant-author-") as temporary:
        directory = Path(temporary)
        obj, text = directory / "adapter.o", directory / "adapter.text"
        subprocess.run(["as", "--64", HERE / "adapter_linux_x64.S", "-o", obj],
                       check=True, capture_output=True, timeout=30)
        relocation = subprocess.run(["readelf", "-rW", obj], check=True,
                                    capture_output=True, timeout=30)
        if b"There are no relocations" not in relocation.stdout or relocation.stderr:
            raise ValueError("Native descendant adapter has unresolved relocations")
        subprocess.run(["objcopy", "--only-section=.text", "-O", "binary", obj, text],
                       check=True, capture_output=True, timeout=30)
        return text.read_bytes()


def prefix(text):
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIQQQIHHHHHH", ident, 2, 62, 1, 0x4000B0,
                         64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, 0, 0, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474E551, 6, 0, 0, 0, 0, 0, 16)
    raw = header + load + stack + text
    if len(raw) > PREFIX:
        raise ValueError("Native owner overlaps the immutable reader")
    return raw.ljust(PREFIX, b"\0")


def generate():
    raw = prefix(adapter())
    source = MAIN.replace("trnm_worker_proc_identity_emitter_v1", "trnm_worker_descendant_reap_emitter_v1")
    if source.count("compare.le(mode,one)") != 1 or source.count('const() {"value":4096}') != 3:
        raise ValueError("Reviewed emitter template changed")
    source = source.replace("compare.le(mode,one)", "compare.eq(mode,zero)")
    source = source.replace('const() {"value":4096}', 'const() {"value":16384}')
    for at in range(0, PREFIX, 8):
        value = int.from_bytes(raw[at:at+8], "little")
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
            raise ValueError("Descendant HIA emitter differs from authored source")
    else:
        target.write_bytes(raw)


if __name__ == "__main__":
    main()
