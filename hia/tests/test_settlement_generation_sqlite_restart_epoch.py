"""Exact original and native read-only facts cannot distinguish an exact clone."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import PINS, ROOT, STORE
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, provider_dependencies
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_reconcile_history_v2/reconcile.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_restart_epoch_reference.rs")


def restart_probe(folder):
    def originals_pinned():
        if any(hashlib.sha256(p.read_bytes()).hexdigest() != sha for p, sha in PINS.items()):
            raise ValueError("Original Rust restart source changed")

    originals_pinned()
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    version = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != version:
        raise ValueError("Original restart requires pinned Rust")
    _, artifacts = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                       package="trnm-service-settlement", execute=execute)
    [artifact] = [row for row in artifacts if row.get("reason") == "compiler-artifact"
                  and row["target"]["name"] == "trnm_service_settlement"
                  and not row["profile"]["test"]]
    if (artifact["features"] != ["default"] or Path(artifact["manifest_path"]) != STORE / "Cargo.toml"
            or Path(artifact["target"]["src_path"]) != STORE / "src/lib.rs"):
        raise ValueError("Unexpected pinned settlement owner")
    [lib] = [unlinked_path(p) for p in artifact["filenames"] if p.endswith(".rlib")]
    [sql] = [row for row in artifacts if row.get("reason") == "build-script-executed"
             and row["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [link] = sql["linked_paths"]
    if not link.startswith("native=") or sql["linked_libs"] != ["static=sqlite3"]:
        raise ValueError("Expected exact bundled SQLite")
    native = unlinked_path(link[7:], directory=True)
    path = folder / "original-generation-restart"
    execute([rustc, "--edition=2024", "-Dwarnings",
             "--extern", f"trnm_service_settlement={lib}", "-L", f"dependency={lib.parent / 'deps'}",
             "-L", f"native={native}", REFERENCE, "-o", path], timeout=60)
    originals_pinned()
    return path


def identity(db):
    st = db.stat(follow_symlinks=False)
    return st.st_dev, st.st_ino


class GenerationSqliteRestartEpochTests(unittest.TestCase):
    def test_cold_same_path_exact_clone_preserves_all_original_pins_not_held_inode(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-batch-reopen-history-epoch-") as name:
            folder = Path(name).resolve()
            histories = original(folder)
            probe = restart_probe(folder)
            provider = ProviderBuild(provider_dependencies(), folder / "provider").run()
            provenance = Reader()
            check_provider(provenance.read, provider.parent, ROOT)
            provider_id = [str(provider), provenance.checked[str(provider)]["sha256"]]

            def original_reopen(db, expected):
                # A fresh executable process opens each time. Nothing remains
                # held from its predecessor, including any SQLite OS fd.
                call = execute([probe, db], timeout=30)
                self.assertEqual((call.stdout, call.stderr), (expected, b""))
                self.assertFalse(any(db.with_name(db.name + suffix).exists()
                                     for suffix in ("-wal", "-shm", "-journal")))

            def reconcile(reader, db, journal, seq, root, want):
                request = {"directory": str(folder), "database": str(db),
                           "pins": (journal + CONFIG + struct.pack("<Q", seq) + root).hex(),
                           "provider": provider_id,
                           "reader": [str(reader.library), reader.artifact_sha256]}
                call = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_reconcile_history_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True, timeout=45)
                self.assertEqual((call.returncode, call.stderr), (0, ""), call.stderr)
                observed = json.loads(call.stdout)
                trace = observed["transcript"]
                self.assertEqual((observed["status"], observed["changed"], observed["released"]),
                                 (want, False, 0) if want != 100 else (100, False, observed["released"]), trace)
                self.assertEqual(trace[0], [1, 2, 24, 0])
                self.assertTrue(all(row[1] in (2, 3, 5, 7, 8, 9) for row in trace))
                if want != 100:
                    self.assertEqual(trace[-1], [23, 3, 24, 0])
                return observed

            self.assertNotEqual(histories[0][0], histories[1][0])
            self.assertNotEqual(histories[0][2], histories[1][2])
            for backend in ("direct", "selfhost"):
                with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as reader:
                    for i, (journal, rows, context, point) in enumerate(histories, 1):
                        with self.subTest(backend=backend, journal=i):
                            path = folder / f"events-{i}.sqlite"
                            old = folder / f"{backend}-{i}-retired.sqlite"
                            candidate = folder / f"{backend}-{i}-copy.sqlite"
                            raw = path.read_bytes()
                            expected = journal + context + point
                            original_reopen(path, expected)
                            self.assertEqual(path.read_bytes(), raw)
                            before = [reconcile(reader, path, journal, seq, root,
                                                0 if seq == len(rows) else 2)
                                      for seq, _, root in rows]
                            # Cold replacement retains the exact pathname and
                            # every byte, but must have a distinct inode while
                            # the old directory entry still exists.
                            shutil.copyfile(path, candidate)
                            self.assertEqual(candidate.read_bytes(), raw)
                            original_inode = identity(path)
                            replacement_inode = identity(candidate)
                            self.assertNotEqual(original_inode, replacement_inode)
                            path.rename(old)
                            try:
                                candidate.rename(path)
                                self.assertEqual(identity(path), replacement_inode)
                                self.assertEqual(identity(old), original_inode)
                                original_reopen(path, expected)
                                after = [reconcile(reader, path, journal, seq, root,
                                                   0 if seq == len(rows) else 2)
                                         for seq, _, root in rows]
                                self.assertEqual(after, before)
                                self.assertEqual(path.read_bytes(), raw)
                                self.assertEqual(old.read_bytes(), raw)
                                reconcile(reader, path, histories[2-i][0], rows[-1][0], rows[-1][2], 100)
                            finally:
                                if path.exists():
                                    path.unlink()
                                old.rename(path)
