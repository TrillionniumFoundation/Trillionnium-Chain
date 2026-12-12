"""Pinned fixed metadata-only relay against real original Node live and cold open."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import struct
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
SIDECAR_SOURCE = ROOT / "hia/platform/sqlite_node_sidecars/emit.hepta"
SIDECAR_SOURCE_SHA = "175d713f6fc43acdfda02fa8924d68f5f24635f13928f7a32951b44b4f8ee74f"
SIDECAR_IMAGE_SHA = "c55d388edbc744187a8e5fd2927138ec2968e2becf7806241a815c6b436843d2"
SIDECAR_TAIL = b".\0native.sqlite-wal\0native.sqlite-shm\0"
SIDECAR_EXTENT = 563
NAMESPACE_SOURCE = ROOT / "hia/platform/sqlite_node_namespace/emit.hepta"
NAMESPACE_SOURCE_SHA = "899b4047e1aa19edcc8aeb5528e62a2e902624b9f2f21b785eb48e692793524b"
NAMESPACE_IMAGE_SHA = "0d40ee4d515af34f4abade30f568116bfd765c1417c85d1a18dd9e8ac1968c2f"
NAMESPACE_TAIL = b".\0native.sqlite\0native.sqlite-wal\0native.sqlite-shm\0owner.lock\0"
NAMESPACE_EXTENT = 829
DIRFD_SOURCE = ROOT / "hia/platform/sqlite_node_dirfd/emit.hepta"
DIRFD_SOURCE_SHA = "412a4883d5cfaf920872517b47e162f0452c1c0e5054e3763ed7764c5fa678f1"
DIRFD_IMAGE_SHA = "e540354ae7f6b89b808cf1b66baefa78c34751ce13ce9c085afc87eff2c9cfc1"
DIRFD_TAIL = b"native.sqlite\0native.sqlite-wal\0native.sqlite-shm\0owner.lock\0"
DIRFD_EXTENT = 827
FILTER = "store::native_ancestry_tests::private_fixed_sqlite_node_metadata_live_and_cold"


class SqliteNodeMetadata(unittest.TestCase):
    def emit(self, work, source, source_sha, image_sha, exact_tail, extent=EXTENT):
        images = {}
        accepted = (b"", b"P" * (extent + 7), b"S" * 13)
        short = (b"", b"P" * (extent - 1), accepted[2])
        extra = (b"x", accepted[1], accepted[2])
        self.assertEqual(sha256(source.read_bytes()).hexdigest(), source_sha)
        for backend in ("direct", "selfhost"):
            with NativeModule(source, backend=backend, byte_exports=("f0",)) as module:
                self.assertEqual(module.receipt["chain_migration"]["backend"], backend)
                self.assertEqual(sha256(module.library.read_bytes()).hexdigest(), module.artifact_sha256)
                results = module.call_many([("f0", request) for request in (accepted, short, extra)])
                ok = results[0].require_returned()
                raw = ok.arguments[1][:extent]
                self.assertEqual((ok.value, ok.arguments),
                                 (extent, [accepted[0], raw + b"P" * 7, accepted[2]]))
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
            sidecar_images = self.emit(root, SIDECAR_SOURCE, SIDECAR_SOURCE_SHA, SIDECAR_IMAGE_SHA,
                                       SIDECAR_TAIL, SIDECAR_EXTENT)
            namespace_images = self.emit(root, NAMESPACE_SOURCE, NAMESPACE_SOURCE_SHA,
                                         NAMESPACE_IMAGE_SHA, NAMESPACE_TAIL, NAMESPACE_EXTENT)
            dirfd_images = self.emit(root, DIRFD_SOURCE, DIRFD_SOURCE_SHA, DIRFD_IMAGE_SHA,
                                     DIRFD_TAIL, DIRFD_EXTENT)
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
            # Plain generated mixed cases prove each optional leaf is
            # independent; active WAL bytes are never touched by the relay.
            companions = ("native.sqlite-wal", "native.sqlite-shm")
            for idx, present in enumerate(((), (companions[0],), (companions[1],), companions)):
                case = root / f"optional-{idx}"
                case.mkdir(mode=0o700)
                d = case.stat()
                words = [d.st_dev, d.st_ino]
                for leaf in companions:
                    if leaf in present:
                        (case / leaf).touch()
                        m = (case / leaf).stat(follow_symlinks=False)
                        words.extend((1, m.st_dev, m.st_ino))
                    else:
                        words.extend((0, 0, 0))
                for image in sidecar_images.values():
                    result = subprocess.run([image], cwd=case, env={}, input=b"",
                                            capture_output=True, timeout=3)
                    self.assertEqual((result.returncode, result.stdout, result.stderr),
                                     (0, struct.pack("<8Q", *words), b""))
                    bad = subprocess.run([image, "not-an-input"], cwd=case, env={},
                                         input=b"", capture_output=True, timeout=3)
                    self.assertEqual((bad.returncode, bad.stdout, bad.stderr), (70, b"", b""))
                    self.assertEqual(sorted(x.name for x in case.iterdir()), sorted(present))
                # Same fixture, now with two ordinary mandatory leaves:
                # the native one-directory receipt must equal the simple
                # independent metadata inputs for all four presence patterns.
                required_words = []
                for leaf in ("native.sqlite", "owner.lock"):
                    (case / leaf).touch()
                    m = (case / leaf).stat(follow_symlinks=False)
                    required_words.extend((m.st_dev, m.st_ino))
                leaves = sorted((*present, "native.sqlite", "owner.lock"))
                for image in namespace_images.values():
                    result = subprocess.run([image], cwd=case, env={}, input=b"",
                                            capture_output=True, timeout=3)
                    expected = struct.pack("<12Q", *words[:2], *required_words, *words[2:])
                    self.assertEqual((result.returncode, result.stdout, result.stderr),
                                     (0, expected, b""))
                    bad = subprocess.run([image, "not-an-input"], cwd=case, env={}, input=b"",
                                         capture_output=True, timeout=3)
                    self.assertEqual((bad.returncode, bad.stdout, bad.stderr), (70, b"", b""))
                    self.assertEqual(sorted(x.name for x in case.iterdir()), leaves)
            # Separate ordinary absence, with no concurrent mutation or link cases.
            for leaf in ("native.sqlite", "owner.lock"):
                only = root / ("only-" + leaf)
                only.mkdir(mode=0o700)
                (only / leaf).touch()
                for image in namespace_images.values():
                    refused = subprocess.run([image], cwd=only, env={}, input=b"",
                                             capture_output=True, timeout=3)
                    self.assertEqual((refused.returncode, refused.stdout, refused.stderr), (70, b"", b""))
                    self.assertEqual([x.name for x in only.iterdir()], [leaf])
            # Identical valid-looking CWD is not enough: the separate
            # inherited ABI must reject an unbound stream or ordinary file.
            valid_cwd = root / "optional-3"
            for image in dirfd_images.values():
                unbound = subprocess.run([image], cwd=valid_cwd, env={},
                                         input=b"", capture_output=True, timeout=3)
                self.assertEqual((unbound.returncode, unbound.stdout, unbound.stderr), (70, b"", b""))
                with (valid_cwd / "owner.lock").open("rb") as regular:
                    not_dir = subprocess.run([image], cwd=valid_cwd, env={}, stdin=regular,
                                             capture_output=True, timeout=3)
                self.assertEqual((not_dir.returncode, not_dir.stdout, not_dir.stderr), (70, b"", b""))
            workspace, overlay = make_overlay(root)
            [(store, raw), (shared, witness)] = overlay
            probe = PROBE.read_bytes()
            self.assertNotIn(probe, witness)
            shared.write_bytes(witness + b"\n" + probe)
            binary = compile_owner(root, workspace)
            env = {k: v for k, v in os.environ.items() if k not in {"TRNM_TEST_SQLITE_NODE_META_IMAGE", "TRNM_TEST_SQLITE_NODE_OWNER_IMAGE",
                    "TRNM_TEST_SQLITE_NODE_SIDECAR_IMAGE", "TRNM_TEST_SQLITE_NODE_NAMESPACE_IMAGE",
                    "TRNM_TEST_SQLITE_NODE_DIRFD_IMAGE"}}
            for label, image in [("original", None), *images.items()]:
                selected = env if image is None else {**env, "TRNM_TEST_SQLITE_NODE_META_IMAGE": str(image),
                                                     "TRNM_TEST_SQLITE_NODE_OWNER_IMAGE": str(lock_images[label]),
                                                     "TRNM_TEST_SQLITE_NODE_SIDECAR_IMAGE": str(sidecar_images[label]),
                                                     "TRNM_TEST_SQLITE_NODE_NAMESPACE_IMAGE": str(namespace_images[label]),
                                                     "TRNM_TEST_SQLITE_NODE_DIRFD_IMAGE": str(dirfd_images[label])}
                result = subprocess.run([binary, "--exact", FILTER, "--nocapture", "--test-threads=1"],
                                        cwd=workspace, env=selected, timeout=30, capture_output=True)
                self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
                self.assertEqual(result.stderr, b"")
                self.assertIn(b"1 passed; 0 failed", result.stdout)
                status = b"original-live+closed+cold-db+owner+sidecars+namespace+dirfd" if image is None else b"live+closed+cold-paired-db+owner+sidecars+namespace+dirfd"
                self.assertEqual(result.stdout.count(b"HIA_NODE_METADATA " + status), 1)
                print(f"Original Node metadata {label}: {status.decode()}", flush=True)
            self.assertEqual(store.read_bytes(), raw)
            self.assertEqual(shared.read_bytes(), witness + b"\n" + probe)
            self.assertEqual(PROBE.read_bytes(), probe)
            self.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(), SOURCE_SHA)
            self.assertEqual(sha256(LOCK_SOURCE.read_bytes()).hexdigest(), LOCK_SOURCE_SHA)
            self.assertEqual(sha256(SIDECAR_SOURCE.read_bytes()).hexdigest(), SIDECAR_SOURCE_SHA)
            self.assertEqual(sha256(NAMESPACE_SOURCE.read_bytes()).hexdigest(), NAMESPACE_SOURCE_SHA)
            self.assertEqual(sha256(DIRFD_SOURCE.read_bytes()).hexdigest(), DIRFD_SOURCE_SHA)
            print(f"Fixed original Node metadata: DB/owner/sidecars/namespace/dirfd image SHA256s="
                  f"{IMAGE_SHA}/{LOCK_IMAGE_SHA}/{SIDECAR_IMAGE_SHA}/{NAMESPACE_IMAGE_SHA}/{DIRFD_IMAGE_SHA}", flush=True)
