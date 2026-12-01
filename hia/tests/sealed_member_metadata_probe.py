"""Fixed Linux metadata image and original same-FD byte comparisons."""
import os
from pathlib import Path
import platform
import re
import stat
import struct
import subprocess
import sys

from hia.platform.build import inspect_executable, sha256
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT

SOURCE = ROOT / "hia/src/data_availability/cell_sealed_member_metadata_elf.hepta"
PROBE = Path(__file__).with_name("rust_da_cell_sealed_member_metadata_probe.rs")
IMAGE_SHA = "cdca7aae2b44c3ee63fba9836bee2780d83ec7e93c031fafd7685cfa00becef2"
IMAGE_LEN = 328
EXEC_NAMES = {"direct": "TRNM_TEST_M09_METADATA_DIRECT", "selfhost": "TRNM_TEST_M09_METADATA_SELFHOST"}
RECORD = struct.Struct("<QQQII")
REQUIRED = 0x2F
BEFORE = b"            #[cfg(test)]\n            tests::at_stage(files.len(), tests::Stage::BeforeSeal, &file);\n"
AFTER = b"            let payload_sha512 = verify_sealed_member(&file, declared, deadline, cancelled)?;\n"


def instrument(original):
    overlaid = original
    hooks = []
    for before, flag in ((BEFORE, b"false"), (AFTER, b"true")):
        if original.count(before) != 1:
            raise ValueError("unexpected locked descriptor observation site")
        after = (before + b"            #[cfg(test)]\n"
                 b"            observe_hia_sealed_metadata(&file, declared, " + flag + b");\n")
        overlaid = overlaid.replace(before, after)
        hooks.append((after, before))
    leaf = b"\n" + PROBE.read_bytes()
    overlaid += leaf
    restored = overlaid.removesuffix(leaf)
    for after, before in hooks:
        restored = restored.replace(after, before)
    if restored != original:
        raise ValueError("unexpected source change outside temporary observation")
    return overlaid


def build(test, root):
    test.assertEqual((platform.system(), platform.machine()), ("Linux", "x86_64"))
    env, images = os.environ.copy(), {}
    for stock, name in EXEC_NAMES.items():
        padding = b"\xa5" * 7
        source = bytes(IMAGE_LEN) + padding
        with NativeModule(SOURCE, byte_exports=("f0",), backend=stock) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            emitted = native.call("f0", (b"", source, b"unchanged")).require_returned()
            test.assertEqual(emitted.value, IMAGE_LEN)
            raw = emitted.arguments[1][:IMAGE_LEN]
            test.assertEqual(emitted.arguments, [b"", raw+padding, b"unchanged"])
            test.assertEqual(sha256(raw), IMAGE_SHA)
            test.assertEqual(inspect_executable(raw)["load_flags"], "RX")
            test.assertEqual([m.start() for m in re.finditer(b"\x0f\x05", raw[176:])],
                             [0x11, 0x26, 0x7C, 0x92])
            for payload, out in ((b"x", source), (b"", source[:IMAGE_LEN-1])):
                refused = native.call("f0", (payload, out, b"unchanged")).require_returned()
                test.assertEqual((refused.value, refused.arguments), (0, [payload, out, b"unchanged"]))
        path = root / ("sealed-member-" + stock + ".elf")
        path.write_bytes(raw)
        path.chmod(0o500)
        images[stock] = path
        env[name] = str(path)
        wrong = subprocess.run([path], stdin=subprocess.DEVNULL, env={}, capture_output=True, timeout=4)
        absent = subprocess.run([sys.executable, "-I", "-S", "-B", "-c",
            "import os,sys; os.close(0); os.execve(sys.argv[1],[sys.argv[1]],{})", str(path)],
            stdin=subprocess.DEVNULL, env={}, capture_output=True, timeout=4)
        for result in (wrong, absent):
            test.assertEqual((result.returncode, result.stdout, result.stderr), (74, b"", b""))
    return env, images


def verify(test, stdout, images):
    rows = {}
    for line in stdout.splitlines():
        if b"HIA_MEMFD_META " not in line:
            continue
        stock, stage, extent, offset, raw = line.split(b"HIA_MEMFD_META ", 1)[1].split()
        name = stock.decode("ascii")
        test.assertIn(name, EXEC_NAMES)
        sealed, size, position = map(int, (stage, extent, offset))
        record = bytes.fromhex(raw.decode("ascii"))
        device, inode, kernel_size, mode, seals = RECORD.unpack(record)
        test.assertEqual((kernel_size, position, stat.S_IFMT(mode)), (size, size, stat.S_IFREG))
        test.assertIn(sealed, (0, 1))
        test.assertEqual(bool(seals & REQUIRED == REQUIRED), bool(sealed))
        if sealed:
            test.assertEqual(stat.S_IMODE(mode), 0o400)
        group = rows.setdefault((device, inode, sealed), {})
        test.assertNotIn(name, group)
        group[name] = record
    test.assertEqual(len(rows), 6)
    ids = {(dev, inode) for dev, inode, _ in rows}
    test.assertEqual(len(ids), 3)
    for dev, inode in ids:
        before, after = rows[(dev, inode, 0)], rows[(dev, inode, 1)]
        for stage in (before, after):
            test.assertEqual(set(stage), set(EXEC_NAMES))
            test.assertEqual(stage["direct"], stage["selfhost"])
        b, a = RECORD.unpack(before["direct"]), RECORD.unpack(after["direct"])
        test.assertEqual(b[:3], a[:3])
        test.assertNotEqual(b[4], a[4])
    for path in images.values():
        test.assertEqual(sha256(path.read_bytes()), IMAGE_SHA)
    return {"sealed_member_metadata_image_sha256": IMAGE_SHA,
            "original_descriptor_metadata_observations_per_stock": len(rows),
            "metadata_negative_fd_controls_per_stock": 2}
