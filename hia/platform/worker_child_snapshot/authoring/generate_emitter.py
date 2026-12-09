"""Author the snapshot ELF literals; actual products use the native HIA emitter."""
from pathlib import Path
import argparse
import struct
import subprocess
import tempfile

from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values

HERE = Path(__file__).resolve().parents[1]
PREFIX = 8192


def generate():
    with tempfile.TemporaryDirectory(prefix="trnm-worker-snapshot-author-") as temporary:
        directory = Path(temporary)
        obj, text = directory / "adapter.o", directory / "adapter.text"
        subprocess.run(["as", "--64", HERE / "adapter_linux_x64.S", "-o", obj],
                       check=True, capture_output=True, timeout=30)
        relocations = subprocess.run(["readelf", "-rW", obj], check=True,
                                     capture_output=True, timeout=30)
        if b"There are no relocations" not in relocations.stdout or relocations.stderr:
            raise ValueError("Snapshot adapter must be fully resolved")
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
        raise ValueError("Snapshot adapter overlaps compiled task-name body")
    prefix = prefix.ljust(PREFIX, b"\0")
    source = MAIN.replace("trnm_worker_proc_identity_emitter_v1", "trnm_worker_child_snapshot_emitter_v1")
    if source.count("compare.le(mode,one)") != 1:
        raise ValueError("Reviewed emitter entry-mode shape changed")
    source = source.replace("compare.le(mode,one)", "compare.eq(mode,zero)")
    if source.count('const() {"value":4096}') != 3:
        raise ValueError("Reviewed emitter prefix shape changed")
    source = source.replace('const() {"value":4096}', 'const() {"value":8192}')
    for at in range(0, PREFIX, 8):
        value = int.from_bytes(prefix[at:at+8], "little")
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
    path = HERE / "emitter.hepta"
    if args.check:
        if path.read_bytes() != raw:
            raise ValueError("Snapshot emitter differs from independently authored source")
    else:
        path.write_bytes(raw)


if __name__ == "__main__":
    main()
