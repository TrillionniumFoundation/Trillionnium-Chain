"""Initialize disposable original-format journals with physical SQLite and HIA."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_task_operation_binding_v2 import execute
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import PINS, expected

SOURCE = ROOT / "hia/platform/generation_sqlite_initialize_v2/initialize.hepta"


def empty_point(journal):
    domain = b"TRNM/M12/full-generation-recovery/context/v3\0"
    context = hashlib.sha512(domain + len(CONFIG).to_bytes(8, "big") + CONFIG + journal).digest()
    return expected(context, 0, bytes(32))


def observe(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as con:
        app = con.execute("PRAGMA application_id").fetchone()[0]
        version = con.execute("PRAGMA user_version").fetchone()[0]
        mode = con.execute("PRAGMA journal_mode").fetchone()[0]
        schema = con.execute("SELECT sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*' "
                             "ORDER BY name").fetchall()
        meta = events = None
        if app:
            meta = con.execute("SELECT singleton,configuration,journal,sequence,root "
                               "FROM native_generation_meta_v2").fetchall()
            events = con.execute("SELECT * FROM native_generation_events_v2").fetchall()
    return app, version, mode, schema, meta, events


class GenerationSqliteInitializeTests(unittest.TestCase):
    def test_create_and_empty_format_match_locked_rust_with_durable_ack_cuts(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-initialize-") as name:
            d = Path(name).resolve()
            provider = ProviderBuild(provider_dependencies(), d / "provider").run()
            provenance = Reader()
            check_provider(provenance.read, provider.parent, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            probe = cold_probe(d)
            reference = d / "rust-original.sqlite"
            for path, digest_value in PINS.items():
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest_value)
            original = execute([probe, reference]).stdout
            original_view = observe(reference)
            self.assertEqual(original, empty_point(original_view[4][0][2]))
            self.assertEqual(original_view[:3], (0x504E4732, 2, "wal"))

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as native:
                    def run(db, *, short_after=None, config=CONFIG):
                        request = {"image": [str(native.library), native.artifact_sha256],
                                   "provider": [str(provider), digest], "directory": str(d),
                                   "database": str(db), "config": config.hex(),
                                   "short_after": short_after}
                        result = subprocess.run(
                            [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_initialize_v2.fixture_host"],
                            cwd=ROOT, input=json.dumps(request), text=True, capture_output=True, timeout=35)
                        self.assertEqual((result.returncode, result.stderr), (0, ""), result.stderr)
                        return json.loads(result.stdout)

                    for existing in (False, True):
                        db = d / f"{backend}-new-{existing}.sqlite"
                        if existing:
                            with closing(sqlite3.connect(db)) as empty:
                                empty.execute("VACUUM")
                            self.assertEqual(observe(db)[:4], (0, 0, "delete", []))
                        got = run(db)
                        self.assertEqual(got["status"], 0, got)
                        self.assertEqual(got["trace"][-1], [10, 3, 24, 0])
                        self.assertEqual([r[1] for r in got["trace"][:6]], [15, 15, 15, 15, 2, 4])
                        self.assertEqual(got["released"], 0)
                        self.assertEqual(got["sql"][:2], ["PRAGMA trusted_schema=OFF", "PRAGMA synchronous=FULL"])
                        self.assertEqual(got["sql"].count("BEGIN IMMEDIATE"), 1)
                        self.assertEqual(got["sql"].count("COMMIT"), 1)
                        self.assertEqual(got["sql"].index("PRAGMA journal_mode=WAL"),
                                         got["sql"].index("COMMIT")+2)
                        self.assertEqual([r[1] for r in got["trace"]].count(10), 1)
                        journal = bytes.fromhex(got["output"])
                        self.assertEqual(observe(db), (*original_view[:4],
                                                      [(1, CONFIG, journal, 0, bytes(32))], []))
                        self.assertEqual(execute([probe, db]).stdout, empty_point(journal))
                        before = hashlib.sha256(db.read_bytes()).digest()
                        again = run(db)
                        self.assertEqual((again["status"], again["output"]), (100, None))
                        self.assertNotIn("BEGIN IMMEDIATE", again["sql"])
                        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(), before)

                    for cut, code in (("insert", 100), ("commit", 106), ("close", 106)):
                        db = d / f"{backend}-short-{cut}.sqlite"
                        got = run(db, short_after=cut)
                        self.assertEqual((got["status"], got["output"], got["tainted"]),
                                         (code, None, True), got)
                        if cut == "insert":
                            self.assertEqual(observe(db)[:4], (0, 0, "delete", []))
                        else:
                            app, version, mode, schema, meta, events = observe(db)
                            self.assertEqual((app, version, schema, events),
                                             (0x504E4732, 2, original_view[3], []))
                            self.assertEqual(mode, "wal" if cut == "close" else "delete")
                            self.assertEqual(len(meta), 1)
                            self.assertEqual((*meta[0][:2], *meta[0][3:]), (1, CONFIG, 0, bytes(32)))
                            self.assertEqual(len(meta[0][2]), 32)
                            self.assertEqual(execute([probe, db]).stdout, empty_point(meta[0][2]))
                            self.assertEqual(observe(db)[4:], (meta, events))

                    foreign = d / f"{backend}-foreign.sqlite"
                    with closing(sqlite3.connect(foreign)) as con, con:
                        con.execute("CREATE TABLE unrelated (value INTEGER)")
                    before = hashlib.sha256(foreign.read_bytes()).digest()
                    got = run(foreign)
                    self.assertEqual((got["status"], got["output"]), (100, None), got)
                    self.assertNotIn("COMMIT", got["sql"])
                    self.assertEqual(hashlib.sha256(foreign.read_bytes()).digest(), before)
                    failed = subprocess.run([probe, foreign], capture_output=True, timeout=10)
                    self.assertNotEqual(failed.returncode, 0)
                    self.assertIn(b"GENERATION_FOREIGN_DATABASE", failed.stderr)

                    invalid = d / f"{backend}-invalid.sqlite"
                    for records in (0, 4097):
                        bad = run(invalid, config=CONFIG[:96] + struct.pack("<I", records))
                        self.assertEqual((bad["status"], bad["output"], bad["trace"]), (100, None, []))
                        self.assertFalse(invalid.exists())

                    target = d / f"{backend}-sidecar-target"
                    target.write_bytes(b"not SQLite")
                    sidecar = invalid.with_name(invalid.name + "-wal")
                    sidecar.symlink_to(target)
                    bad = run(invalid)
                    self.assertEqual((bad["status"], bad["output"]), (100, None))
                    self.assertEqual([row[1] for row in bad["trace"]], [15, 15, 15])
                    self.assertFalse(invalid.exists())
                    self.assertEqual(target.read_bytes(), b"not SQLite")
