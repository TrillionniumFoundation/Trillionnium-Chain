"""Finite HIA-emitted Linux lock with original Node mutual exclusion."""
from hashlib import sha256
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from hia.tests import test_sqlite_node_metadata as metadata

ROOT = metadata.ROOT
PLATFORM = ROOT / "hia/platform/sqlite_node_lock_acquire"
SOURCE = PLATFORM / "emit.hepta"
SOURCE_SHA = "b255f2b39b1146a2d11b93c90760c1c775e927034f50b7729d90d4446297d90c"
IMAGE_SHA = "26f84a40af8fc3f27486dbabe4f773c55b8447260bb915d4ce4a276d700477e5"
DRIVER = Path(__file__).with_name("rust_sqlite_node_lock_acquire.rs")
TAIL = b"OLK1REL1.\0owner.lock\0"
EXTENT = 775
SELECT = "store::native_ancestry_tests::private_native_owner_lock_mutual_exclusion_and_release"


def reconstruct(directory, platform=PLATFORM):
    """Independent exact object extraction of reviewed opcodes, never execution."""
    obj, binary = directory / "lock.o", directory / "lock.text"
    commands = [
        ["as", "--64", platform / "fixture_linux_x64.S", "-o", obj],
        ["objcopy", "-O", "binary", "-j", ".text", obj, binary],
    ]
    for cmd in commands:
        outcome = subprocess.run(cmd, capture_output=True, timeout=10)
        if outcome.returncode or outcome.stdout or outcome.stderr:
            raise ValueError("Reviewed fixed OS image could not be reproduced")
    code = binary.read_bytes()
    n = 176 + len(code)
    head = struct.pack("<16sHHIQQQIHHHHHH", b"\x7fELF\x02\x01\x01"+bytes(9),
                       2, 62, 1, 0x4000b0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0x400000, 0x400000, n, n, 4096)
    stack = struct.pack("<IIQQQQQQ", 0x6474e551, 6, 0, 0, 0, 0, 0, 16)
    return head + load + stack + code


class SqliteNodeLockAcquire(unittest.TestCase):
    def test_native_nonblocking_lock_and_same_original_node(self):
        with tempfile.TemporaryDirectory(prefix="trnm-node-hia-lock-") as temporary:
            t = Path(temporary)
            reference = reconstruct(t)
            self.assertEqual(sha256(reference).hexdigest(), IMAGE_SHA)
            emit = metadata.SqliteNodeMetadata().emit
            images = emit(t, SOURCE, SOURCE_SHA, IMAGE_SHA, TAIL, EXTENT)
            empty = t / "empty"
            empty.mkdir(mode=0o700)
            for image in images.values():
                self.assertEqual(reference, image.read_bytes())
                absent = subprocess.run([image], cwd=empty, env={}, input=b"R",
                                        timeout=4, capture_output=True)
                self.assertEqual((absent.returncode, absent.stdout, absent.stderr), (70, b"", b""))
                self.assertFalse(list(empty.iterdir()))
            fixture = t / "fixture"
            fixture.mkdir(mode=0o700)
            leaf = fixture / "owner.lock"
            leaf.write_bytes(b"original marker, never read or written by relay")
            before = leaf.read_bytes(), leaf.stat().st_ino, leaf.stat().st_mode
            for image in images.values():
                for action, status, output in ((b"R", 0, b"OLK1REL1"), (b"?", 74, b"OLK1"),
                                               (b"", 74, b"OLK1")):
                    trial = subprocess.run([image], cwd=fixture, env={}, input=action,
                                            timeout=4, capture_output=True)
                    self.assertEqual((trial.returncode, trial.stdout, trial.stderr), (status, output, b""))
                    self.assertEqual((leaf.read_bytes(), leaf.stat().st_ino, leaf.stat().st_mode), before)
                rejected = subprocess.run([image, "unused"], cwd=fixture, env={}, input=b"R",
                                          timeout=4, capture_output=True)
                self.assertEqual((rejected.returncode, rejected.stdout, rejected.stderr), (70, b"", b""))
            workspace, pinned = metadata.make_overlay(t)
            [(store, body), (shared, old_probe)] = pinned
            helper = DRIVER.read_bytes()
            combined = old_probe + b"\n" + helper
            shared.write_bytes(combined)
            binary = metadata.compile_owner(t, workspace)
            for backend, image in images.items():
                env = {**os.environ, "TRNM_TEST_NODE_FIXED_LOCK_IMAGE": str(image)}
                tested = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                        cwd=workspace, env=env, capture_output=True, timeout=30)
                self.assertEqual(tested.returncode, 0, (tested.stdout + tested.stderr).decode())
                self.assertIn(b"1 passed; 0 failed", tested.stdout)
                self.assertIn(b"original-held-native-refuses native-held-original-refuses "
                              b"native-held-native-refuses original-cold-reacquires", tested.stdout)
                self.assertEqual(tested.stderr, b"")
                self.assertEqual(image.read_bytes(), reference)
                print(f"Fixed Node lock {backend}: actual native/original exclusion both directions "
                      "and original cold reacquisition", flush=True)
            self.assertEqual(store.read_bytes(), body)
            self.assertEqual(shared.read_bytes(), combined)
