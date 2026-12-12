"""Exercise the real native TaskKernel SQLite provider and original M12 journals."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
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
from hia.tests.test_settlement_generation_event_root_v2 import ROOT, original
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_observation_v2/observation.hepta"
CONFIG = b"\1" * 32 + b"\2" * 32 + b"\3" * 32 + struct.pack("<I", 16)


def provider_dependencies():
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    if execute([rustc, "--version"]).stdout.decode().split()[1] != pin:
        raise ValueError("Original SQLite provider requires pinned Rust")
    _, events = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                  package="trnm-service-settlement", execute=execute)
    [package] = [e for e in events if e.get("reason") == "compiler-artifact"
                 and e.get("package_id", "").endswith("libsqlite3-sys@0.39.1")
                 and e["target"]["name"] == "libsqlite3_sys"]
    return unlinked_path(package["manifest_path"]).parent


def observation(journal, rows, idx):
    metadata = journal + CONFIG + struct.pack("<Q", len(rows)) + rows[-1][2]
    if idx == 0:
        return metadata
    sequence, payload, root = rows[idx - 1]
    return metadata + struct.pack("<Q", sequence) + root + struct.pack("<Q", len(payload)) + payload


class GenerationSqliteObservationTests(unittest.TestCase):
    def test_native_provider_physically_reads_exact_original_rows(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-observation-") as name:
            fixture = Path(name).resolve()
            original_rows = original(fixture)
            out = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), out).run()
            provenance = Reader()
            check_provider(provenance.read, out, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            self.assertEqual(hashlib.sha256(provider.read_bytes()).hexdigest(), digest)

            def invoke(reader, path, journal, seq, rewind=False):
                req = {"reader": [str(reader.library), reader.artifact_sha256],
                       "provider": [str(provider), digest], "directory": str(fixture),
                       "database": str(path), "identity": journal.hex(), "sequence": seq,
                       "rewind_fixture": rewind}
                result = subprocess.run(
                    [sys.executable, "-B", "-m",
                     "hia.platform.generation_sqlite_observation_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(req), text=True, capture_output=True,
                    timeout=30, check=True)
                self.assertEqual(result.stderr, "")
                return json.loads(result.stdout)

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as reader:
                    for i, (journal, rows, _, _) in enumerate(original_rows, 1):
                        db = fixture / f"events-{i}.sqlite"
                        before = hashlib.sha256(db.read_bytes()).digest()
                        for seq in (0, 1, 2, 3):
                            got = invoke(reader, db, journal, seq)
                            self.assertEqual((got["status"], got["result"], got["released"]),
                                             (0, observation(journal, rows, seq).hex(), 0))
                            self.assertEqual(got["transcript"][-1], [23, 3, 24, 0])
                            self.assertEqual(got["transcript"][0], [1, 2, 24, 0])
                        for bad_pin, seq in ((bytes(32), 1), (journal, 4)):
                            refused = invoke(reader, db, bad_pin, seq)
                            self.assertEqual((refused["status"], refused["result"]), (100, None))
                            self.assertGreater(refused["released"], 0)
                            self.assertNotIn(20, [entry[0] for entry in refused["transcript"]])
                        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    journal, rows, _, _ = original_rows[0]
                    for index, mutation in enumerate((
                            "PRAGMA application_id=17", "PRAGMA user_version=7",
                            "CREATE TABLE extra (junk INTEGER)",
                            "ALTER TABLE native_generation_events_v2 ADD COLUMN extra INTEGER",
                            "UPDATE native_generation_meta_v2 SET root=zeroblob(31)",
                            "UPDATE native_generation_meta_v2 SET configuration=zeroblob(101)",
                            "UPDATE native_generation_meta_v2 SET sequence=-1",
                    )):
                        with self.subTest(fixture_mutation=mutation):
                            malformed = fixture / f"{backend}-bad-{index}.sqlite"
                            shutil.copyfile(fixture / "events-1.sqlite", malformed)
                            with sqlite3.connect(malformed) as writer:
                                writer.execute("PRAGMA ignore_check_constraints=ON")
                                writer.execute(mutation)
                            writer.close()
                            before = hashlib.sha256(malformed.read_bytes()).digest()
                            result = invoke(reader, malformed, journal, 1)
                            self.assertEqual((result["status"], result["result"]), (100, None))
                            self.assertGreater(result["released"], 0)
                            self.assertEqual(hashlib.sha256(malformed.read_bytes()).digest(), before)

                    held = fixture / f"{backend}-held.sqlite"
                    shutil.copyfile(fixture / "events-1.sqlite", held)
                    result = invoke(reader, held, journal, 3, rewind=True)
                    self.assertTrue(result["altered"])
                    self.assertEqual((result["status"], result["result"], result["released"]),
                                     (0, observation(journal, rows, 3).hex(), 0))
                    current = invoke(reader, held, journal, 0)
                    self.assertEqual((current["status"], current["result"]),
                                     (0, observation(journal, rows[:2], 0).hex()))
                    self.assertEqual(invoke(reader, held, journal, 3)["status"], 100)
