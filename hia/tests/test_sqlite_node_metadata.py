"""Pinned fixed metadata-only relay against real original Node live and cold open."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.platform.build import inspect_executable
from hia.tests.native_support import NativeModule
from hia.tests.test_node_history_persistent_full_owner import ROOT, compile_owner, make_overlay

SOURCE = ROOT / "hia/platform/sqlite_node_metadata/emit.hepta"
PROBE = Path(__file__).with_name("rust_sqlite_node_metadata_probe.rs")
SOURCE_SHA = "46cd044f6a17883954bc0c5b7c279c639ede8b4dc143e67ccbdcb6462d3f19c1"
IMAGE_SHA = "08faa7cc90037bea7eb2c0a26ee32feaa464e1f7dc500fc39e52fc16dfa88f78"
LOCK_SOURCE = ROOT / "hia/platform/sqlite_node_owner_lock/emit.hepta"
LOCK_SOURCE_SHA = "eba075a827c7856d9f8452b7f87275e9ceb3aa1a2ad95d2482d9f7ea98d9a9d0"
LOCK_IMAGE_SHA = "e57d6cc2c951ad462165f5483af0b509c18c6cec749bd03716f46ef026a82455"
DB_TAIL = b".\0native.sqlite\0"
LOCK_TAIL = b".\0owner.lock\0\0\0\0"
EXTENT = 645
FILTER = "store::native_ancestry_tests::private_fixed_sqlite_node_metadata_live_and_cold"


class SqliteNodeMetadata(unittest.TestCase):
    def emit(self, work, source, source_sha, image_sha, exact_tail):
        images = {}
        accepted = (b"", b"P" * (EXTENT + 7), b"S" * 13)
        short = (b"", b"P" * (EXTENT - 1), accepted[2])
        extra = (b"x", accepted[1], accepted[2])
        self.assertEqual(sha256(source.read_bytes()).hexdigest(), source_sha)
        for backend in ("direct", "selfhost"):
            with NativeModule(source, backend=backend, byte_exports=("f0",)) as module:
                self.assertEqual(module.receipt["chain_migration"]["backend"], backend)
                self.assertEqual(sha256(module.library.read_bytes()).hexdigest(), module.artifact_sha256)
                results = module.call_many([("f0", request) for request in (accepted, short, extra)])
                ok = results[0].require_returned()
                raw = ok.arguments[1][:EXTENT]
                self.assertEqual((ok.value, ok.arguments),
                                 (EXTENT, [accepted[0], raw + b"P" * 7, accepted[2]]))
                for failure, inputs in zip(results[1:], (short, extra), strict=True):
                    failure.require_returned()
                    self.assertEqual((failure.value, failure.arguments), (0xfffffffe, list(inputs)))
                self.assertEqual(inspect_executable(raw)["machine"], "x86_64")
                self.assertTrue(raw.endswith(exact_tail))
                self.assertEqual(sha256(raw).hexdigest(), image_sha)
                image = work / (source.parent.name + "-" + backend)
                image.write_bytes(raw)
                image.chmod(0o500)
                images[backend] = image
        return images

    def test_fixed_metadata_live_and_cold_original_node(self):
        with tempfile.TemporaryDirectory(prefix="trnm-node-meta-") as name:
            root = Path(name)
            images = self.emit(root, SOURCE, SOURCE_SHA, IMAGE_SHA, DB_TAIL)
            lock_images = self.emit(root, LOCK_SOURCE, LOCK_SOURCE_SHA, LOCK_IMAGE_SHA, LOCK_TAIL)
            for backend, image in images.items():
                self.assertEqual(image.read_bytes()[:-len(DB_TAIL)],
                                 lock_images[backend].read_bytes()[:-len(LOCK_TAIL)])
            empty = root / "empty"
            empty.mkdir(mode=0o700)
            for image in (*images.values(), *lock_images.values()):
                for extra in ((), ("not-an-input",)):
                    raw = subprocess.run([image, *extra], cwd=empty, env={}, input=b"",
                                         capture_output=True, timeout=3)
                    self.assertEqual((raw.returncode, raw.stdout, raw.stderr), (70, b"", b""))
                    self.assertEqual(list(empty.iterdir()), [])
            # An ordinary DB-only fixture is not a substitute for owner.lock.
            (empty / "native.sqlite").touch()
            for image in lock_images.values():
                wrong_leaf = subprocess.run([image], cwd=empty, env={}, input=b"",
                                            capture_output=True, timeout=3)
                self.assertEqual((wrong_leaf.returncode, wrong_leaf.stdout, wrong_leaf.stderr), (70, b"", b""))
                self.assertEqual([item.name for item in empty.iterdir()], ["native.sqlite"])
            workspace, overlay = make_overlay(root)
            [(store, raw), (shared, witness)] = overlay
            probe = PROBE.read_bytes()
            self.assertNotIn(probe, witness)
            shared.write_bytes(witness + b"\n" + probe)
            binary = compile_owner(root, workspace)
            env = {k: v for k, v in os.environ.items() if k not in {"TRNM_TEST_SQLITE_NODE_META_IMAGE", "TRNM_TEST_SQLITE_NODE_OWNER_IMAGE"}}
            for label, image in [("original", None), *images.items()]:
                selected = env if image is None else {**env, "TRNM_TEST_SQLITE_NODE_META_IMAGE": str(image),
                                                     "TRNM_TEST_SQLITE_NODE_OWNER_IMAGE": str(lock_images[label])}
                result = subprocess.run([binary, "--exact", FILTER, "--nocapture", "--test-threads=1"],
                                        cwd=workspace, env=selected, timeout=30, capture_output=True)
                self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
                self.assertEqual(result.stderr, b"")
                self.assertIn(b"1 passed; 0 failed", result.stdout)
                status = b"original-live+cold-db+owner" if image is None else b"live+cold-paired-db+owner"
                self.assertEqual(result.stdout.count(b"HIA_NODE_METADATA " + status), 1)
                print(f"Original Node metadata {label}: {status.decode()}", flush=True)
            self.assertEqual(store.read_bytes(), raw)
            self.assertEqual(shared.read_bytes(), witness + b"\n" + probe)
            self.assertEqual(PROBE.read_bytes(), probe)
            self.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(), SOURCE_SHA)
            self.assertEqual(sha256(LOCK_SOURCE.read_bytes()).hexdigest(), LOCK_SOURCE_SHA)
            print(f"Fixed original Node metadata: paired DB and owner.lock image SHA256s="
                  f"{IMAGE_SHA}/{LOCK_IMAGE_SHA}", flush=True)
