"""Original-side descriptor observation prerequisite, not a native HIA claim."""

import hashlib
from copy import deepcopy
from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
import subprocess
import struct
import tomllib
import unittest

from hia.tests.test_settlement_schema_read import execute
from hia.platform.build import Build, inspect_executable
from hia.tests.native_support import NativeModule
from hia.tests.sqlite_owner_stat_original import checked_original
from hia.tests import sqlite_owner_stat_original as frozen
from hia.tests import sqlite_owner_stat_current as current

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "hia/platform/service_settlement/qualification/original_sources.json"
WITNESS = ROOT / "hia/tests/rust_sqlite_owner_stat_reference.rs"
BOUND_REPLAY = ROOT / "hia/src/sqlite_io_boundary/stat_bound_replay.hepta"
EMITTER = ROOT / "hia/platform/sqlite_owner_stat/emit.hepta"
TOOLCHAIN = ROOT / "rust-toolchain.toml"
LIB = Path("trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs")
TEST = LIB.with_name("owner_stat_witness.rs")
INJECTION = b'\n#[cfg(all(test, target_os = "linux"))]\nmod owner_stat_witness;\n'
FILTER = "owner_stat_witness::original_fd_and_held_name_observation"
MARKER = b"owner-stat-v1|"


def pinned(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Immutable input differs: {path.name}")
    return data


def tool_environment():
    pin = tomllib.loads(pinned(TOOLCHAIN, "24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a").decode())["toolchain"]["channel"]
    requested = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    first = execute([requested, "--version"]).stdout
    sysroot = Path(execute([requested, "--print", "sysroot"]).stdout.decode().strip()).resolve(strict=True)
    rustc, cargo, lib = sysroot / "bin/rustc", sysroot / "bin/cargo", sysroot / "lib"
    if (first.decode().split()[1] != pin or execute([rustc, "--version"]).stdout != first
            or any(path.resolve(strict=True) != path for path in (rustc, cargo, lib))
            or not lib.is_dir() or os.environ.get("LD_LIBRARY_PATH") not in (None, "", str(lib))):
        raise ValueError("Original build tool or approved canonical loader differs")
    return cargo, {**os.environ, "RUSTC": str(rustc), "LD_LIBRARY_PATH": str(lib), "CARGO_BUILD_JOBS": "2"}


class SqliteOwnerStatSourceGuards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.originals = frozen.frozen_original()
        cls.current_workspace, cls.current_record = current.capture()

    @contextmanager
    def current_fixture(self):
        with tempfile.TemporaryDirectory(prefix="sqlite-original-source-guard-") as directory:
            root = Path(directory)
            for rel, (data, mode) in self.originals.items():
                if rel.is_relative_to(frozen.CRATE) or rel in frozen.WORKSPACE:
                    path = root / rel
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                    path.chmod(mode)
            self.git(root, "init", "-q")
            self.git(root, "add", ".")
            self.git(root, "commit", "-qm", "Exact current SQLite fixture")
            frozen.require_current(self.originals, root=root)
            yield root

    @staticmethod
    def git(root, *args):
        return subprocess.run(["git", "-c", "user.name=Original source guard",
                               "-c", "user.email=source-guard@example.invalid", *args],
                              cwd=root, capture_output=True, check=True, timeout=30)

    def test_frozen_full_tree_and_live_dependency_are_exact(self):
        self.assertEqual(len(self.originals), 1710)
        self.assertEqual(sum(len(data) for data, _ in self.originals.values()), 29073850)
        self.assertEqual(frozen.git_tree(self.originals), frozen.ORIGINAL_TREE)
        with self.assertRaisesRegex(ValueError, "Current SQLite immutable bytes or mode differ"):
            checked_original()
        self.assertEqual(current.checked_current(), self.current_workspace)
        self.assertEqual(current.require_record(self.current_record), self.current_record)
        with self.current_fixture() as root:
            unrelated = root / "trillionnium/crates/other-component/new_source.rs"
            unrelated.parent.mkdir(parents=True)
            unrelated.write_text("// An unrelated crate may evolve.\n")
            self.git(root, "add", ".")
            self.git(root, "commit", "-qm", "Unrelated current component")
            self.assertEqual(checked_original(root=root), self.originals)

    def test_current_crate_workspace_and_lock_changes_are_refused(self):
        with self.current_fixture() as root:
            for rel in (LIB, frozen.CRATE / "Cargo.toml", *frozen.WORKSPACE):
                with self.subTest(path=rel):
                    path = root / rel
                    original, mode = self.originals[rel]
                    path.write_bytes(original + b"\n")
                    with self.assertRaisesRegex(ValueError, "Current SQLite immutable bytes or mode differ"):
                        frozen.require_current(self.originals, root=root)
                    with self.assertRaisesRegex(ValueError, "Current SQLite Rust bytes or mode differ"):
                        current._tracked_workspace(root)
                    path.write_bytes(original)
                    path.chmod(0o600)
                    with self.assertRaisesRegex(ValueError, "Current SQLite immutable bytes or mode differ"):
                        frozen.require_current(self.originals, root=root)
                    with self.assertRaisesRegex(ValueError, "Current SQLite Rust bytes or mode differ"):
                        current._tracked_workspace(root)
                    path.chmod(mode)
            path = root / LIB
            path.write_bytes(path.read_bytes() + b"\n// A committed change is still not frozen.\n")
            self.git(root, "add", ".")
            self.git(root, "commit", "-qm", "Changed current SQLite implementation")
            with self.assertRaisesRegex(ValueError, "Current SQLite immutable bytes or mode differ"):
                frozen.require_current(self.originals, root=root)

        # Current source identity is neither historical readback nor native
        # provider qualification. Every changed stored namespace is explicit.
        manifest = current.read_manifest()
        variants = []
        changed = deepcopy(manifest)
        changed["schema"] = "trnm.sqlite-owner-stat-frozen-original.v1"
        variants.append(changed)
        changed = deepcopy(manifest)
        changed["current_profile"]["rust_subtree"] = frozen.ORIGINAL_TREE
        variants.append(changed)
        changed = deepcopy(manifest)
        changed["current_profile"]["lock_profile"]["crates"]["serde"]["version"] = "1.0.229"
        variants.append(changed)
        for field in ("compiled_features_attested", "external_native_build_qualified",
                      "native_or_production_qualification_granted",
                      "historical_results_requalified"):
            changed = deepcopy(manifest)
            changed[field] = True
            variants.append(changed)
        for index, changed in enumerate(variants):
            with self.subTest(manifest=index), self.assertRaisesRegex(ValueError, "differs"):
                current.require_manifest(changed)
        for field, value in (
                ("schema", "trnm.sqlite-owner-stat-frozen-original.v1"),
                ("source_commit", "0" * 40),
                ("rust_subtree", frozen.ORIGINAL_TREE),
                ("source_set_sha256", "0" * 64),
                ("compiled_features_attested", True),
                ("external_native_build_qualified", True),
                ("native_or_production_qualification_granted", True),
                ("historical_results_requalified", True)):
            changed = deepcopy(self.current_record)
            changed[field] = value
            with self.subTest(record=field), self.assertRaisesRegex(ValueError, "differs"):
                current.require_record(changed)

    def test_added_missing_and_linked_crate_inputs_are_refused(self):
        with self.current_fixture() as root:
            extra = root / frozen.CRATE / "src/added.rs"
            extra.write_bytes(b"// Additional crate input\n")
            with self.assertRaisesRegex(ValueError, "Current SQLite workspace roster differs"):
                frozen.require_current(self.originals, root=root)
            with self.assertRaisesRegex(ValueError, "Current SQLite Rust workspace roster differs"):
                current._tracked_workspace(root)
            extra.unlink()
            path = root / LIB
            data, mode = self.originals[LIB]
            path.unlink()
            with self.assertRaisesRegex(ValueError, "Current SQLite workspace roster differs"):
                frozen.require_current(self.originals, root=root)
            with self.assertRaisesRegex(ValueError, "Current SQLite Rust workspace roster differs"):
                current._tracked_workspace(root)
            target = root / "private-lib.rs"
            target.write_bytes(data)
            path.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "Nonordinary current SQLite workspace entry"):
                frozen.require_current(self.originals, root=root)
            with self.assertRaisesRegex(ValueError, "Nonordinary current SQLite Rust workspace entry"):
                current._tracked_workspace(root)
            path.unlink()
            path.write_bytes(data)
            path.chmod(mode)
            frozen.require_current(self.originals, root=root)

            # A present worktree file cannot stand in for an absent Git blob.
            # This is a disposable fixture with its own ordinary object store.
            blob = self.git(root, "rev-parse", "HEAD:" + LIB.as_posix()).stdout.decode().strip()
            object_path = root / ".git/objects" / blob[:2] / blob[2:]
            packed, mode = object_path.read_bytes(), object_path.stat().st_mode & 0o777
            object_path.unlink()
            try:
                with self.assertRaisesRegex(ValueError, "source object missing or mismatched"):
                    current._tracked_workspace(root)
            finally:
                object_path.write_bytes(packed)
                object_path.chmod(mode)
            frozen.require_current(self.originals, root=root)

    def test_archive_and_manifest_changes_are_refused_before_use(self):
        with tempfile.TemporaryDirectory(prefix="sqlite-frozen-archive-guard-") as directory:
            root = Path(directory)
            archive, manifest = root / "original.tar.xz", root / "original_sources.json"
            for label, source, target, keyword in (
                    ("archive", frozen.ARCHIVE, archive, "archive_path"),
                    ("manifest", frozen.MANIFEST, manifest, "manifest_path")):
                with self.subTest(input=label):
                    data = source.read_bytes()
                    target.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
                    with self.assertRaisesRegex(ValueError, "Immutable original input differs"):
                        frozen.frozen_original(**{keyword: target})
                    target.unlink()
                    target.symlink_to(source)
                    with self.assertRaisesRegex(ValueError, "Nonordinary frozen original input"):
                        frozen.frozen_original(**{keyword: target})

            current_manifest = root / "current-sources.json"
            original = current.MANIFEST.read_bytes()
            current_manifest.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.assertRaises(ValueError):
                current.read_manifest(current_manifest)
            current_manifest.unlink()
            current_manifest.symlink_to(current.MANIFEST)
            with self.assertRaisesRegex(ValueError, "Nonordinary frozen original input"):
                current.read_manifest(current_manifest)


class SqliteOwnerStatReferenceTests(unittest.TestCase):
    def test_original_held_stat_and_bind(self):
        self.check_held_stat(native=False)

    def test_pinned_native_and_original_same_inode_stat(self):
        self.check_held_stat(native=True)

    def check_held_stat(self, *, native):
        originals = current.checked_current()
        witness = pinned(WITNESS, "7b185db6540d5fbf8aedacba53871f98a1dd0359c3edd8d9cbf5195918e7c677")
        cargo, env = tool_environment()
        env.pop("TRNM_TEST_OWNED_STAT_IMAGE", None)
        with tempfile.TemporaryDirectory(prefix="m15-stat-") as directory:
            root = Path(directory)
            if native:
                image = self.native_image(root)
                env["TRNM_TEST_OWNED_STAT_IMAGE"] = str(image)
                self.check_native_refusals(root, image)
            self.assertNotIn(TEST, originals)
            for rel, (data, mode) in originals.items():
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                path.chmod(mode)
            (root / LIB).write_bytes(originals[LIB][0] + INJECTION)
            (root / TEST).write_bytes(witness)
            files = {p.relative_to(root) for p in (root / "trillionnium").rglob("*") if p.is_file()}
            self.assertEqual(files, originals.keys() | {TEST})
            for rel, (data, _) in originals.items():
                self.assertEqual((root / rel).read_bytes(), data + (INJECTION if rel == LIB else b""), rel)
            self.assertEqual((root / TEST).read_bytes(), witness)
            args = ["--locked", "--offline", "--manifest-path", root / "trillionnium/Cargo.toml",
                    "--target-dir", root / "target", "-p", "trnm-sqlite-io-boundary", "--lib"]
            run = execute([cargo, "test", *args, FILTER, "--", "--exact", "--nocapture"],
                          env=env, cwd=root, timeout=160).stdout
            rows = []
            for line in run.splitlines():
                if line.startswith(MARKER):
                    _, length, fd, named = line.split(b"|")
                    fd, named = json.loads(fd), json.loads(named)
                    self.assertEqual(fd, named)
                    self.assertEqual(len(fd), 7)
                    self.assertEqual(fd[4:6], [1, int(length)])
                    rows.append(fd)
            self.assertEqual([row[5] for row in rows], [0, 3, 8193])
            self.assertTrue(all(row[:5] == rows[0][:5] for row in rows))
            pairs = [s for s in run.splitlines() if s.startswith(b"owner-stat-native-v1|")]
            self.assertEqual(pairs, [f"owner-stat-native-v1|{n}|paired-112".encode()
                                     for n in (0, 3, 8193)] if native else [])
            binds = [s for s in run.splitlines() if s.startswith(b"owner-stat-bind-v1|")]
            if native:
                self.check_native_bind(binds)
            else:
                self.assertEqual(binds, [])
            self.assertIn(b"1 passed; 0 failed", run)
            full = execute([cargo, "test", *args], env=env, cwd=root, timeout=160).stdout
            self.assertIn(b"24 passed; 0 failed; 0 ignored", full)
            execute([cargo, "build", *args], env=env, cwd=root, timeout=160)
            self.assertNotIn(MARKER, (root / "target/debug/libtrnm_sqlite_io_boundary.rlib").read_bytes())
        self.assertEqual(current.checked_current(), originals)

    def native_image(self, root):
        native = Build(root / "native-build")
        source = pinned(EMITTER, "5114c59dab5ba5191e3038a70f26faa67ca01188cf14fe057033d6eb52fc99d6")
        emitter = native.stage(native.compiler, source, "compile-stat-emitter")
        inspect_executable(emitter)
        image = native.stage(emitter, b"", "emit-owned-stat-v1")
        inspect_executable(image)
        self.assertEqual(len(image), 684)
        self.assertEqual(hashlib.sha256(image).hexdigest(),
                         "092f350e2169ab37df0d15871e37922c4c691acd197eeb243a8868766039332f")
        self.assertTrue(image.endswith(b".\0native.sqlite\0"))
        native.check_pin()
        path = root / "owned-stat-linux-x86-64"
        path.write_bytes(image)
        path.chmod(0o500)
        return path

    def check_native_refusals(self, root, image):
        directory = root / "native-refusals"
        directory.mkdir(mode=0o700)
        leaf = directory / "native.sqlite"

        def refuse(*extra):
            result = subprocess.run([image, *extra], cwd=directory, env={},
                                    input=b"", capture_output=True, timeout=3)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (70, b"", b""))

        refuse()  # no file
        leaf.write_bytes(b"")
        leaf.chmod(0o640)
        refuse()  # not the fixture's private mode
        leaf.chmod(0o600)
        refuse("unexpected")
        leaf.write_bytes(bytes(8194))
        refuse()  # exceeds the closed fixture profile
        self.assertEqual(leaf.read_bytes(), bytes(8194))


    def check_native_bind(self, binds):
        frames = []
        for row in binds:
            _, raw, expected = row.split(b"|")
            frames.append((json.loads(raw), json.loads(expected)))
        self.assertEqual([raw[23] for raw, _ in frames], [0, 3, 8193])
        self.assertEqual([reply[13] for _, reply in frames], [1, 0, 0])
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(BOUND_REPLAY, byte_exports=("f0",),
                                                            backend=backend) as module:
                for request, reply in frames:
                    payload = struct.pack("<39Q", *request)
                    expected = struct.pack("<14Q", *reply[1:])
                    scratch = b"Q" * 9
                    output = b"X" * 120
                    value = module.call("f0", [payload, output, scratch]).require_returned()
                    self.assertEqual((value.value, value.arguments),
                                     (reply[0], [payload, expected + output[112:], scratch]))
                original = frames[-1][0]
                refusals = []
                for index in list(range(20, 39)) + [0, 1]:
                    altered = original.copy()
                    altered[index] ^= 1
                    refusals.append((struct.pack("<39Q", *altered), 120, 100))
                # Both physical tuples agreeing is insufficient if the
                # values are outside the closed profile or stale physically.
                for indexes, new in [((27,34), 0o100640), ((28,35), 1 << 32),
                                     ((29,36), 2), ((30,37,23), 8194), ((31,38,24), 1 << 63)]:
                    altered = original.copy()
                    for index in indexes:
                        altered[index] = new
                    refusals.append((struct.pack("<39Q", *altered), 120, 100))
                raw = struct.pack("<39Q", *original)
                refusals.extend([(raw[:-1], 120, 100), (raw+b"0", 120, 100), (raw, 111, 102)])
                for request, capacity, status in refusals:
                    args = [request, b"X"*capacity, b"Q"*9]
                    result = module.call("f0", args).require_returned()
                    self.assertEqual((result.value, result.arguments), (status, args))
