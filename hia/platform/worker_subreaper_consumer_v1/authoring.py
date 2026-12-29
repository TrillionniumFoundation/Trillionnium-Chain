"""Author the new directory-unwind return and private ordinary namespace."""
from pathlib import Path
import struct
import subprocess
import tempfile

from hia.platform.worker_subreaper_shared import contract as shared
from hia.platform.worker_subreaper_shared.authoring import generate_emitter as prior
from hia.platform.worker_subreaper_install import build as installation

HERE = Path(__file__).resolve().parent
MAGIC = b"WSCO0001"
REQUEST = b"WSCOIMG1"
STUB = 2304
PIDFD_CALLBACK = 2496
PIDFD_STUB = 2560
IMAGE_BYTES = 40960
STATE = 36864


def require(ok, message):
    if not ok:
        raise ValueError("Subreaper ordinary derivation: " + message)


def command(argv):
    result = subprocess.run(list(map(str, argv)), capture_output=True, timeout=30)
    require(result.returncode == 0 and not result.stderr, repr(argv) + " failed")
    return result.stdout


def geometry():
    """Independent comparison operands; reference image bytes are never executed."""
    prefix, body = prior.assemble()
    require(len(body) == shared.BODY_BYTES and shared.digest(body) == shared.BODY_SHA256,
            "unchanged shared adapter differs")
    with tempfile.TemporaryDirectory(prefix="trnm-subreaper-ordinary-author-") as name:
        out = Path(name)
        obj = out / "unwind.o"
        command(["/usr/bin/as", "--64", HERE / "unwind_return_linux_x64.S", "-o", obj])
        require(b"There are no relocations" in command(["/usr/bin/readelf", "-rW", obj]),
                "new return bridge has relocations")
        raw = out / "unwind.text"
        command(["/usr/bin/objcopy", "--only-section=.text", "-O", "binary", obj, raw])
        stub = raw.read_bytes()
        original = out / "original-install.o"
        command(["/usr/bin/as", "--64", installation.HERE / "adapter_linux_x64.S", "-o", original])
        symbols = command(["/usr/bin/nm", "-an", original]).decode().splitlines()
        matches = [line.split() for line in symbols
                   if line.split()[-1:] == ["directory_drop_failure"]]
        require(len(matches) == 1 and matches[0][1] == "t",
                "one original directory-drop entry required")
        fatal_at = 4096 + 176 + int(matches[0][0], 16)
        original_text = out / "original-install.text"
        command(["/usr/bin/objcopy", "--only-section=.text", "-O", "binary", original, original_text])
        original_raw = original_text.read_bytes()
        syscall = bytes.fromhex("b8b20100000f05")
        require(original_raw.count(syscall) == 1, "one original pidfd syscall required")
        pidfd_at = 4096 + 176 + original_raw.index(syscall)
        accepted = [line.split() for line in symbols
                    if line.split()[-1:] == ["directory_drop_accepted"]]
        require(len(accepted) == 1 and accepted[0][1] == "t" and
                0 < original_raw.index(syscall) - int(accepted[0][0], 16) < 32,
                "pidfd syscall must remain after the actual directory-drop point")
        pidfd_object = out / "pidfd-callback.o"
        command(["/usr/bin/as", "--64", HERE / "pidfd_callback_linux_x64.S", "-o", pidfd_object])
        require(b"There are no relocations" in command(["/usr/bin/readelf", "-rW", pidfd_object]),
                "selected pidfd bridge has relocations")
        pidfd_text = out / "pidfd-callback.text"
        command(["/usr/bin/objcopy", "--only-section=.text", "-O", "binary", pidfd_object, pidfd_text])
        pidfd_bridge = pidfd_text.read_bytes()
    require(0 < len(stub) < 128 and prefix[STUB:STUB + len(stub)] == bytes(len(stub)),
            "return bridge must fit original zero padding")
    require(0 < len(pidfd_bridge) < 128 and
            prefix[PIDFD_STUB:PIDFD_STUB + len(pidfd_bridge)] == bytes(len(pidfd_bridge)) and
            prefix[PIDFD_CALLBACK:PIDFD_CALLBACK + 8] == bytes(8) and
            STUB + len(stub) <= PIDFD_CALLBACK < PIDFD_CALLBACK + 8 <= PIDFD_STUB,
            "selected pidfd code/immutable slot must fit disjoint original zero padding")
    magic_at = [i for i in range(len(prefix)) if prefix.startswith(b"WSHC0001", i)]
    require(len(magic_at) == 3, "exact install/snapshot/release magic roster required")
    patches = [{"at":i, "old":b"WSHC0001", "new":MAGIC} for i in magic_at]
    patches += [
        {"at":STUB, "old":bytes(len(stub)), "new":stub},
        {"at":PIDFD_CALLBACK, "old":bytes(8), "new":bytes(8)},
        {"at":PIDFD_STUB, "old":bytes(len(pidfd_bridge)), "new":pidfd_bridge},
        {"at":pidfd_at, "old":syscall,
         "new":b"\xe8" + struct.pack("<i", PIDFD_STUB - pidfd_at - 5) + b"\x90\x90"},
        {"at":fatal_at, "old":bytes.fromhex("bf65000000"),
         "new":b"\xe9" + struct.pack("<i", STUB - fatal_at - 5)},
    ]
    patches.sort(key=lambda row: row["at"])
    require(all(len(row["old"]) == len(row["new"]) for row in patches),
            "fixed-width patches required")
    return patches


def reference(image, *, profile):
    shared.inspect_image(image, profile=profile)
    patches = geometry()
    result = bytearray(image)
    for row in patches:
        at = row["at"]
        require(image[at:at + len(row["old"])] == row["old"], "exact original bytes differ")
        result[at:at + len(row["new"])] = row["new"]
    changed = {i for i, (a, b) in enumerate(zip(image, result, strict=True)) if a != b}
    expected = {row["at"] + i for row in patches
                for i, (a, b) in enumerate(zip(row["old"], row["new"], strict=True)) if a != b}
    require(changed == expected and result[STATE:] == image[STATE:],
            "only declared return/namespace/pidfd/padding bytes may change")
    return bytes(result), patches


def generate():
    patches = geometry()
    checks = [(row["at"] + i, value) for row in patches
              for i, value in enumerate(row["old"])]
    stores = [(row["at"] + i, value) for row in patches
              for i, value in enumerate(row["new"])]
    text = '''hia-asm.v1 hepta.hia.program.v8 trnm_worker_subreaper_consumer_image_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  length:usize = buffer.len(request)
  expected:usize = const() {"value":40968}
  valid:bool = compare.eq(length,expected)
  branch valid capacity(request,image) refuse()
block capacity(request:readbuf,image:mutbuf)
  length:usize = buffer.len(image)
  expected:usize = const() {"value":40960}
  valid:bool = compare.ge(length,expected)
  branch valid check_tag_0(request,image) refuse()
'''
    total_checks = list(enumerate(REQUEST)) + [(8 + at, value) for at, value in checks]
    for index, (at, value) in enumerate(total_checks):
        label = "check_tag_0" if index == 0 else "check_" + str(index)
        next_label = "begin_copy" if index + 1 == len(total_checks) else "check_" + str(index + 1)
        text += f'''block {label}(request:readbuf,image:mutbuf)
  at:usize = const() {{"value":{at}}}
  expected:u8 = const() {{"value":{value}}}
  actual:u8 = buffer.load(request,at)
  valid:bool = compare.eq(actual,expected)
  branch valid {next_label}(request,image) refuse()
'''
    text += '''block begin_copy(request:readbuf,image:mutbuf)
  zero:u64 = const() {"value":0}
  jump copy(request,image,zero)
block copy(request:readbuf,image:mutbuf,index:u64)
  total:u64 = const() {"value":40960}
  complete:bool = compare.eq(index,total)
  branch complete patch(image) byte(request,image,index)
block byte(request:readbuf,image:mutbuf,index:u64)
  header:u64 = const() {"value":8}
  source:u64 = int.add.wrap(index,header)
  source_at:usize = int.cast(source) {"mode":"wrap"}
  target_at:usize = int.cast(index) {"mode":"wrap"}
  value:u8 = buffer.load(request,source_at)
  _ = buffer.store(image,target_at,value)
  one:u64 = const() {"value":1}
  next:u64 = int.add.wrap(index,one)
  jump copy(request,image,next)
block patch(image:mutbuf)
'''
    for index, (at, value) in enumerate(stores):
        text += (f'  at_{index}:usize = const() {{"value":{at}}}\n'
                 f'  value_{index}:u8 = const() {{"value":{value}}}\n'
                 f'  _ = buffer.store(image,at_{index},value_{index})\n')
    text += '''  size:u32 = const() {"value":40960}
  ret(size)
block refuse()
  code:u32 = const() {"value":4294967294}
  ret(code)
end
'''
    from hia.platform.worker_proc_identity.authoring.generate_emitter import unique_values
    return unique_values(text).encode()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = HERE / "emitter.hepta"
    raw = generate()
    if args.check:
        require(path.read_bytes() == raw, "checked-in emitter differs")
    else:
        path.write_bytes(raw)
