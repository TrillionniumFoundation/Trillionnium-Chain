"""Native held SQLite read through all original M13 handoff phases."""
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
from hia.tests.test_state_import_snapshot_shadow import CRATE, _build_original, _run
from hia.tests.test_state_import_sqlite_cold_read import OWNER, ROOT

ADAPTER = ROOT / "hia/tests/rust_state_import_handoff_read_reference.rs"


def retained_fixture(raw):
    """Select exact original cfg(test) code, not a replacement policy."""
    start = raw.index(b"#[cfg(test)]\nmod tests {")
    tests = raw[start:]
    pieces = (
        (b"    fn d(byte: u8)", b"    struct WeightOne;"),
        (b"    struct WeightOne;", b"    fn row(byte: u8)"),
        (b"    fn row(byte: u8)", b"\n    }\n"),
        (b"    fn verified_fixture()", b"\n    }\n"),
    )
    extracted = []
    for first, last in pieces:
        at = tests.index(first)
        end = tests.index(last, at)
        if last.startswith(b"\n"):
            end += len(last)
        extracted.append(tests[at:end])
    return b"use trnm_state_import::*;\nuse std::convert::Infallible;\nuse std::io::Write;\nuse sha2::{Digest, Sha256};\n" + b"\n".join(extracted)


def actual_raw(path):
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as connection:
        [(revision, digest, record)] = connection.execute(
            "SELECT revision, record_digest, record FROM migration_handoff_record_v0")
    return struct.pack(">Q", revision) + digest + record


def alter(path, sql, *bindings):
    with sqlite3.connect(path) as connection:
        connection.execute(sql, bindings)


class StateImportSqliteHandoffRead(unittest.TestCase):
    def test_actual_original_handoff_revisions_and_held_wal_snapshot(self):
        source = CRATE / "src/lib.rs"
        source_before = hashlib.sha256(source.read_bytes()).digest()
        with tempfile.TemporaryDirectory(prefix="m13-sqlite-handoff-") as tmp, NativeModule(
            OWNER / "handoff_read.hepta", byte_exports=("f0",), backend="selfhost"
        ) as native:
            directory = Path(tmp).resolve()
            adapter = directory / "original-handoff.rs"
            adapter.write_bytes(retained_fixture(source.read_bytes()) + ADAPTER.read_bytes())
            original, dependency = _build_original(directory, adapter, ("sha2",))
            provider = ProviderBuild(dependency, directory / "provider").run()
            provenance = Reader()
            check_provider(provenance.read, provider.parent, ROOT)
            provider_digest = provenance.checked[str(provider)]["sha256"]
            owned = directory / "owned"
            owned.mkdir(mode=0o700)

            def initialize(name, *, installed_profile=False):
                db = owned / (name + ".db")
                _run([original, "init-installed" if installed_profile else "init", db])
                return db

            def read_original(db):
                observation = _run([original, "read", db]).stdout
                data = actual_raw(db)
                self.assertEqual(observation, data[:40])
                self.assertIn(len(data), (423, 455, 799, 831, 975, 1007, 1074, 1106))
                self.assertEqual(data[8:40], data[-32:])
                return data

            def invoke(db, *, advance=False, mode="project"):
                msg = {
                    "reader": [str(native.library), native.artifact_sha256],
                    "provider": [str(provider), provider_digest],
                    "directory": str(owned), "database": str(db), "handoff": True,
                    "advance": str(original) if advance else None, "handoff_advance": mode,
                }
                child = subprocess.run(
                    [sys.executable, "-I", "-S", "-B", str(OWNER / "qualification_host.py")],
                    input=json.dumps(msg), capture_output=True, text=True, check=False, timeout=55,
                )
                self.assertEqual((child.returncode, child.stderr), (0, ""))
                return json.loads(child.stdout)

            db = initialize("handoff")
            old = read_original(db)
            self.assertEqual((old[:8], old[46]), (bytes(8), 1))
            first = invoke(db)
            self.assertEqual((first["status"], first["result"], first["released"]), (0, old.hex(), 0))
            self.assertEqual(first["transcript"][-1], [18, 3, 24])
            self.assertEqual(read_original(db), old)
            held = invoke(db, advance=True)
            self.assertEqual((held["status"], held["result"], held["advanced"], held["released"]),
                             (0, old.hex(), True, 0))
            new = read_original(db)
            self.assertEqual((new[:8], new[46]), (bytes(7) + b"\1", 2))
            self.assertNotEqual(old[8:40], new[8:40])
            cold = invoke(db)
            self.assertEqual((cold["status"], cold["result"], cold["released"]), (0, new.hex(), 0))
            self.assertEqual(cold["transcript"][-1], [18, 3, 24])
            self.assertNotIn(6, [row[1] for row in cold["transcript"]])

            for name, sql, bindings in (
                ("column-revision", "UPDATE migration_handoff_record_v0 SET revision=4", ()),
                ("column-digest", "UPDATE migration_handoff_record_v0 SET record_digest=zeroblob(32)", ()),
                ("wrong-version", "PRAGMA user_version=2", ()),
                ("wrong-type", "PRAGMA application_id=0", ()),
                ("extra-db-object", "CREATE TABLE unrelated(x INTEGER) STRICT", ()),
                ("wrong-record", "UPDATE migration_handoff_record_v0 SET record=?",
                 (old[40:61] + bytes((old[61] ^ 128,)) + old[62:],)),
                ("trailing-record", "UPDATE migration_handoff_record_v0 SET record=?", (old[40:] + b"\0",)),
                ("missing-row", "DELETE FROM migration_handoff_record_v0", ()),
            ):
                with self.subTest(name=name):
                    bad = initialize(name)
                    alter(bad, sql, *bindings)
                    original_refusal = subprocess.run([original, "read", bad], capture_output=True, timeout=15)
                    self.assertNotEqual(original_refusal.returncode, 0)
                    self.assertEqual(original_refusal.stdout, b"")
                    denied = invoke(bad)
                    self.assertEqual((denied["status"], denied["result"], denied["released"]), (100, None, 2))  # reset reclaimed the statement and connection
                    self.assertNotIn([18, 3, 24], denied["transcript"])

            installed_db = initialize("installed", installed_profile=True)
            _run([original, "project-installed", installed_db])
            projected = read_original(installed_db)
            held_projection = invoke(installed_db, advance=True, mode="install-installed")
            self.assertEqual((held_projection["status"], held_projection["result"],
                              held_projection["advanced"], held_projection["released"]),
                             (0, projected.hex(), True, 0))
            installed = read_original(installed_db)
            self.assertEqual((installed[:8], installed[46], len(installed)), (struct.pack(">Q", 2), 3, 799))
            installed_cold = invoke(installed_db)
            self.assertEqual((installed_cold["status"], installed_cold["result"]), (0, installed.hex()))
            held_installed = invoke(installed_db, advance=True, mode="cas-installed")
            self.assertEqual((held_installed["status"], held_installed["result"],
                              held_installed["advanced"], held_installed["released"]),
                             (0, installed.hex(), True, 0))
            cas = read_original(installed_db)
            self.assertEqual((cas[:8], cas[46], len(cas)), (struct.pack(">Q", 3), 4, 799))
            self.assertEqual(cas[40+343:40+727], installed[40+343:40+727])
            self.assertNotEqual(cas[8:40], installed[8:40])
            new_cold = invoke(installed_db)
            self.assertEqual((new_cold["status"], new_cold["result"], new_cold["released"]),
                             (0, cas.hex(), 0))

            held_cas = invoke(installed_db, advance=True, mode="cutover-installed")
            self.assertEqual((held_cas["status"], held_cas["result"], held_cas["advanced"],
                              held_cas["released"]), (0, cas.hex(), True, 0))
            cutover = read_original(installed_db)
            self.assertEqual((cutover[:8], cutover[46], len(cutover)),
                             (struct.pack(">Q", 4), 5, 975))
            self.assertEqual(cutover[40+343:40+722], cas[40+343:40+722])
            cutover_cold = invoke(installed_db)
            self.assertEqual((cutover_cold["status"], cutover_cold["result"], cutover_cold["released"]),
                             (0, cutover.hex(), 0))
            held_cutover = invoke(installed_db, advance=True, mode="ready-installed")
            self.assertEqual((held_cutover["status"], held_cutover["result"], held_cutover["advanced"],
                              held_cutover["released"]), (0, cutover.hex(), True, 0))
            ready = read_original(installed_db)
            self.assertEqual((ready[:8], ready[46], len(ready)),
                             (struct.pack(">Q", 5), 6, 1074))
            self.assertEqual(ready[40+343:40+899], cutover[40+343:40+899])
            ready_cold = invoke(installed_db)
            self.assertEqual((ready_cold["status"], ready_cold["result"], ready_cold["released"]),
                             (0, ready.hex(), 0))

            def commit_body(db, body):
                domain = b"trnm.migration.handoff-record.v0"
                checksum = hashlib.sha256(struct.pack(">Q", len(domain)) + domain
                                          + struct.pack(">Q", len(body)) + body).digest()
                alter(db, "UPDATE migration_handoff_record_v0 SET revision=?, record_digest=?, record=?",
                      int.from_bytes(body[7:15], "big"), checksum, body + checksum)
                self.assertEqual(actual_raw(db)[8:40], checksum)

            def recommit(db, data, offset, byte):
                body = bytearray(data[40:-32])
                body[offset] = byte
                commit_body(db, body)

            # Each fence is an actual original transaction against its own DB.
            for prior_phase in (1, 2, 3, 4, 5, 6):
                fenced_db = initialize(f"fence-from-{prior_phase}", installed_profile=prior_phase >= 3)
                if prior_phase >= 2:
                    _run([original, "project-installed" if prior_phase >= 3 else "project", fenced_db])
                if prior_phase >= 3:
                    _run([original, "install-installed", fenced_db])
                if prior_phase >= 4:
                    _run([original, "cas-installed", fenced_db])
                if prior_phase >= 5:
                    _run([original, "cutover-installed", fenced_db])
                if prior_phase >= 6:
                    _run([original, "ready-installed", fenced_db])
                prior = read_original(fenced_db)
                self.assertEqual(prior[46], prior_phase)
                fence_held = invoke(fenced_db, advance=True, mode="fence")
                self.assertEqual((fence_held["status"], fence_held["result"], fence_held["advanced"],
                                  fence_held["released"]), (0, prior.hex(), True, 0))
                result = read_original(fenced_db)
                self.assertEqual((int.from_bytes(result[:8], "big"), result[46], len(result)),
                                 (prior_phase, 255, len(prior) + 32))
                self.assertEqual(result[40+343:-65], prior[40+343:-33])  # options preserved
                self.assertEqual(result[-65], 1)
                self.assertNotEqual(result[-64:-32], bytes(32))
                fenced_cold = invoke(fenced_db)
                self.assertEqual((fenced_cold["status"], fenced_cold["result"], fenced_cold["released"]),
                                 (0, result.hex(), 0))

                if prior_phase in (1, 4, 5, 6):
                    old_body = result[40:-32]
                    zeroed = bytearray(old_body)
                    zeroed[-32:] = bytes(32)
                    domain = b"trnm.migration.handoff-record.v0"
                    digest = hashlib.sha256(struct.pack(">Q", len(domain)) + domain
                                            + struct.pack(">Q", len(zeroed)) + zeroed).digest()
                    alter(fenced_db, "UPDATE migration_handoff_record_v0 SET record_digest=?, record=?",
                          digest, zeroed + digest)
                    old_refusal = subprocess.run([original, "read", fenced_db], capture_output=True, timeout=15)
                    self.assertNotEqual(old_refusal.returncode, 0)
                    fence_denial = invoke(fenced_db)
                    self.assertEqual((fence_denial["status"], fence_denial["result"]),
                                     (100, None))
                    self.assertNotIn([18, 3, 24], fence_denial["transcript"])

            wrong_profile = initialize("installed-tag-missing-options")
            recommit(wrong_profile, old, 6, 3)
            original_denied = subprocess.run([original, "read", wrong_profile], capture_output=True, timeout=15)
            self.assertNotEqual(original_denied.returncode, 0)
            denial = invoke(wrong_profile)
            self.assertEqual((denial["status"], denial["result"]), (100, None))

            # A recanonicalized corruption can still satisfy Rust's generic cold
            # codec; the native bounded installed profile additionally enforces
            # the original transition's cross-field install predicate.
            recommit(installed_db, ready, 449, ready[40+449] ^ 1)
            self.assertEqual(_run([original, "read", installed_db]).stdout, actual_raw(installed_db)[:40])
            denied_cas = invoke(installed_db)
            self.assertEqual((denied_cas["status"], denied_cas["result"], denied_cas["released"]),
                             (100, None, 2))
            self.assertNotIn([18, 3, 24], denied_cas["transcript"])

            def cutover_commitment(body, domain=b"trnm.migration.cutover-agreement.v0"):
                fields = (body[723:755], body[755:787], body[787:819],
                          body[819:827], body[827:835], body[835:867])
                framed = struct.pack(">Q", len(domain)) + domain + b"".join(
                    struct.pack(">Q", len(field)) + field for field in fields)
                body[867:899] = hashlib.sha256(framed).digest()

            # These records keep a correct outer record checksum. The generic
            # original cold decoder admits them; the native profile also
            # checks the unchanged original transition predicates.
            corruptions = []
            for name, offset in (("cutover-plan", 723), ("cutover-root", 755),
                                 ("cutover-genesis", 787)):
                body = bytearray(ready[40:-32])
                body[offset] ^= 1
                cutover_commitment(body)
                corruptions.append((name, body, True))
            for name, signed, required in (("zero-required", 2, 0),
                                           ("insufficient-weight", 1, 2),
                                           ("big-endian-weight", 1, 256),
                                           ("unsigned-weight", (1 << 63) - 1, 1 << 63)):
                body = bytearray(ready[40:-32])
                body[819:827] = struct.pack(">Q", signed)
                body[827:835] = struct.pack(">Q", required)
                cutover_commitment(body)
                corruptions.append((name, body, True))
            body = bytearray(ready[40:-32])
            cutover_commitment(body, b"trnm.migration.cutover-agreement-record.v0")
            corruptions.append(("wrong-cutover-domain", body, True))
            for name, offset in (("signer-set-not-committed", 835),
                                 ("agreement-digest", 867)):
                body = bytearray(ready[40:-32])
                body[offset] ^= 1
                corruptions.append((name, body, True))
            body = bytearray(ready[40:-32])
            body[900], body[934] = body[934], body[900]
            corruptions.append(("readiness-order", body, True))
            for name, offset in (("readiness-option", 899), ("unknown-module", 900)):
                body = bytearray(ready[40:-32])
                body[offset] = 3
                corruptions.append((name, body, False))
            for number, offset in enumerate((901, 935, 969), 1):
                body = bytearray(ready[40:-32])
                body[offset:offset+32] = bytes(32)
                corruptions.append((f"zero-readiness-{number}", body, False))
            body = bytearray(cutover[40:-32])
            body[6] = 6
            corruptions.append(("ready-missing-receipts", body, False))
            body = bytearray(cas[40:-32])
            body[6] = 5
            corruptions.append(("cutover-missing-agreement", body, False))
            # The last genuine fence is from RuntimeReady. The original
            # generic cold validator returns early on Fenced, while this
            # profile retains the original pre-fence transition linkage.
            self.assertEqual((result[46], len(result)), (255, 1106))
            body = bytearray(result[40:-32])
            body[901:933] = bytes(32)
            corruptions.append(("fenced-zero-readiness", body, True))
            body = bytearray(result[40:-32])
            body[819:827] = struct.pack(">Q", 1)
            cutover_commitment(body)
            corruptions.append(("fenced-insufficient-weight", body, True))

            for name, body, old_codec_accepts in corruptions:
                with self.subTest(corruption=name):
                    commit_body(installed_db, body)
                    original_read = subprocess.run([original, "read", installed_db],
                                                   capture_output=True, timeout=15)
                    self.assertEqual(original_read.returncode == 0, old_codec_accepts)
                    if old_codec_accepts:
                        self.assertEqual(original_read.stdout, actual_raw(installed_db)[:40])
                    else:
                        self.assertEqual(original_read.stdout, b"")
                    rejected = invoke(installed_db)
                    self.assertEqual((rejected["status"], rejected["result"], rejected["released"]),
                                     (100, None, 2))
                    self.assertNotIn([18, 3, 24], rejected["transcript"])

            # Correctly framed full-width weights are still accepted; these
            # additional read-only records are explicit synthetic observations,
            # separate from the genuine original phase transitions above.
            for signed, required in ((256, 1), (1 << 63, (1 << 63) - 1),
                                     ((1 << 64) - 1, (1 << 64) - 1)):
                body = bytearray(ready[40:-32])
                body[819:827] = struct.pack(">Q", signed)
                body[827:835] = struct.pack(">Q", required)
                cutover_commitment(body)
                commit_body(installed_db, body)
                expected = read_original(installed_db)
                accepted = invoke(installed_db)
                self.assertEqual((accepted["status"], accepted["result"], accepted["released"]),
                                 (0, expected.hex(), 0))
        self.assertEqual(hashlib.sha256(source.read_bytes()).digest(), source_before)
