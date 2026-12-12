"""Author the snapshot ELF literals; actual products use the native HIA emitter."""
from pathlib import Path
import argparse
import struct
import subprocess
import tempfile

from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values

HERE = Path(__file__).resolve().parents[1]
PREFIX = 8192
PROFILE_PATCH = 0x56c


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
        raise ValueError("Snapshot adapter overlaps compiled task-name body")
    prefix = prefix.ljust(PREFIX, b"\0")
    source = MAIN.replace("trnm_worker_proc_identity_emitter_v1", "trnm_worker_child_snapshot_emitter_v1")
    if source.count("compare.le(mode,one)") != 1:
        raise ValueError("Reviewed emitter entry-mode shape changed")
    source = source.replace('  mode_ok:bool = compare.le(mode,one)',
        '  four_profile:u64 = const() {"value":4}\n'
        '  cleanup:bool = compare.eq(mode,zero)\n'
        '  construction:bool = compare.eq(mode,four_profile)\n'
        '  mode_ok:bool = bool.or(cleanup,construction)')
    if source.count('const() {"value":4096}') != 3:
        raise ValueError("Reviewed emitter prefix shape changed")
    source = source.replace('const() {"value":4096}', 'const() {"value":8192}')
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
    return unique_values(source).encode()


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
