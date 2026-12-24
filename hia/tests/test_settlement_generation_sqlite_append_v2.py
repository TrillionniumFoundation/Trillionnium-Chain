"""Physically compare the HIA qualification CAS with the original SQLite owner."""
from functools import partial
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import tempfile
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.tests.generation_sqlite_append_transport import run_isolated
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_journal_append_v2 import frame
from hia.tests.test_settlement_generation_sqlite_observation_v2 import (
    CONFIG, ROOT, provider_dependencies,
)
from hia.tests.test_task_operation_binding_v2 import execute

run_native = partial(run_isolated, "plain")

SOURCE = ROOT / "hia/platform/generation_sqlite_append_v2/append.hepta"
APPEND = ROOT / "hia/src/service_settlement/generation_journal_append_v2.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_sqlite_append_v2_reference.rs")


def cold_probe(directory):
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    _, rows = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                package="trnm-service-settlement", execute=execute)
    [crate] = [
        e for e in rows if e["reason"] == "compiler-artifact"
        and e["target"]["name"] == "trnm_service_settlement" and not e["profile"]["test"]
    ]
    [lib] = [Path(p) for p in crate["filenames"] if p.endswith(".rlib")]
    [client] = [e for e in rows if e["reason"] == "compiler-artifact"
                and e["target"]["name"] == "rusqlite" and not e["profile"]["test"]
                and e["package_id"].endswith("rusqlite@0.41.1")]
    if "bundled" not in client["features"]:
        raise ValueError("Expected the same original bundled SQLite Rust client")
    [client_lib] = [Path(p) for p in client["filenames"] if p.endswith(".rlib")]
    [sql] = [e for e in rows if e["reason"] == "build-script-executed"
             and e["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sql["linked_paths"]
    if sql["linked_libs"] != ["static=sqlite3"] or not native.startswith("native="):
        raise ValueError("Wrong original SQLite")
    target = directory / "cold-probe"
    execute([rustc, "--edition=2024", "-Dwarnings", "--extern",
             f"trnm_service_settlement={lib}", "--extern", f"rusqlite={client_lib}",
             "-L", f"dependency={lib.parent / 'deps'}",
             "-L", native, REFERENCE, "-o", target])
    return target


class GenerationSqliteAppendV2Tests(unittest.TestCase):
    def test_disposable_exact_cas_and_physical_cut_readback(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-append-") as path:
            fixture = Path(path).resolve()
            original_rows = original(fixture)
            provider_folder = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), provider_folder).run()
            provenance = Reader()
            check_provider(provenance.read, provider_folder, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            self.assertEqual(hashlib.sha256(provider.read_bytes()).hexdigest(), digest)
            probe = cold_probe(fixture)
            jid, rows, _, point = original_rows[0]
            old = rows[1][2]
            _, payload, proposed = rows[2]

            def rewind(name):
                db = fixture / name
                shutil.copyfile(fixture / "events-1.sqlite", db)
                with sqlite3.connect(db) as sql:
                    sql.execute("DELETE FROM native_generation_events_v2 WHERE sequence=3")
                    sql.execute("UPDATE native_generation_meta_v2 SET sequence=2,root=?", (old,))
                sql.close()
                return db

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as module, NativeModule(
                        APPEND, byte_exports=("f0",), backend=backend) as producer:
                    candidate = producer.call("f0", [
                        frame(jid, old, 2, 16, payload), bytes(80), bytes(1328),
                    ]).require_returned()
                    self.assertEqual(candidate.value, 0)
                    fields = candidate.arguments[1]
                    self.assertEqual(fields[48:80], proposed)
                    raw = jid + CONFIG + fields + struct.pack("<Q", len(payload)) + payload
                    for cut in (None, 20, 28, 32):
                        db = rewind(f"{backend}-{cut}.sqlite")
                        before = execute([probe, db]).stdout
                        status, output, transcript = run_native(
                            module, provider, digest, fixture, db, raw, cut_after=cut)
                        self.assertEqual(status, 0 if cut is None else 199, transcript)
                        self.assertEqual(output, fields[40:] if cut is None else None)
                        expected = point if cut in (None, 32) else before
                        self.assertEqual(execute([probe, db]).stdout, expected)
                    db = rewind(f"{backend}-wrong.sqlite")
                    before = execute([probe, db]).stdout
                    for bad_at in (0, 32, 140):
                        bad = raw[:bad_at] + bytes([raw[bad_at] ^ 1]) + raw[bad_at+1:]
                        status, output, transcript = run_native(
                            module, provider, digest, fixture, db, bad)
                        self.assertEqual((status, output), (100, None), transcript)
                        self.assertLess(transcript[-1][0], 16)
                        self.assertEqual(execute([probe, db]).stdout, before)
