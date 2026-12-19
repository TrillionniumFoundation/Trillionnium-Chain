"""Four actual native handoff writes against the original M13 SQLite owner."""
from contextlib import closing
import errno
import hashlib
import itertools
import json
import os
from pathlib import Path
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import traceback
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_state_import_snapshot_shadow import CRATE, _build_original, _run
from hia.tests.test_state_import_sqlite_cold_read import OWNER, ROOT
from hia.tests.test_state_import_sqlite_handoff_read import (
    ADAPTER as READ_ADAPTER, retained_fixture,
)
from hia.tests.test_state_import_sqlite_handoff_fence import ADAPTER as FENCE_ADAPTER

ADAPTER = ROOT / "hia/tests/rust_state_import_handoff_transition_reference.rs"
SOURCE = OWNER / "handoff_transition.hepta"


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def source_inputs():
    manifest = json.loads((ROOT / "hia/components.json").read_text())
    key = "platform/state_import_sqlite/handoff_transition.hepta"
    paths = {
        "hia/components.json", "hia/platform/state_import_sqlite/handoff_transition.hepta",
        "hia/platform/state_import_sqlite/handoff_transition_host.py",
        "hia/platform/state_import_sqlite/HANDOFF_TRANSITIONS.md",
        "hia/tests/rust_state_import_handoff_transition_reference.rs",
        "hia/tests/test_state_import_sqlite_handoff_transition.py",
        "hia/tests/rust_state_import_handoff_read_reference.rs",
        "hia/tests/rust_state_import_handoff_fence_reference.rs",
        "hia/tests/test_state_import_sqlite_handoff_read.py",
        "hia/tests/test_state_import_sqlite_handoff_fence.py",
        "hia/tests/test_state_import_snapshot_shadow.py",
        "hia/tests/test_state_import_sqlite_cold_read.py",
        "hia/tests/native_support.py", "hia/platform/state_import_sqlite/qualification_host.py",
        "hia/platform/task_kernel/build_provider.py", "hia/platform/task_kernel/readback_provider.py",
        "hia/tools/toolchain.py", "trillionnium/crates/trnm-state-import/src/lib.rs",
        "trillionnium/crates/trnm-state-import/Cargo.toml", "trillionnium/Cargo.toml",
        "trillionnium/Cargo.lock", "rust-toolchain.toml",
    }
    paths.update("hia/" + row["source"] for row in manifest["includes"][key])
    return {name: digest((ROOT / name).read_bytes()) for name in sorted(paths)}


def actual_raw(path):
    # sqlite3's context manager ends a transaction but does not close its fd.
    # Every fixture observation closes its real connection deterministically.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        [(revision, checksum, record)] = connection.execute(
            "SELECT revision, record_digest, record FROM migration_handoff_record_v0")
        return struct.pack(">Q", revision) + checksum + record


def alter(path, sql, *bindings):
    with closing(sqlite3.connect(path)) as connection:
        with connection:
            connection.execute(sql, bindings)


def changed(payload, offset, replacement):
    result = bytearray(payload)
    result[1 + offset:1 + offset + len(replacement)] = replacement
    return bytes(result)


def agreement_hash(payload, domain=b"trnm.migration.cutover-agreement.v0"):
    data = payload[1:]
    fields = (data[:32], data[32:64], data[64:96], data[96:104], data[104:112], data[112:144])
    raw = struct.pack(">Q", len(domain)) + domain
    raw += b"".join(struct.pack(">Q", len(field)) + field for field in fields)
    return changed(payload, 144, hashlib.sha256(raw).digest())


class StateImportSqliteHandoffTransition(unittest.TestCase):
    def test_native_original_install_cas_cutover_readiness_and_real_transaction_cuts(self):
        started = time.monotonic_ns()
        before = source_inputs()
        cases, original_calls = [], []
        failure = None
        artifact = provider_digest = compiled_adapter = None
        original_identity = native_receipt = provider_provenance = None
        output = os.environ.get("HIA_HANDOFF_EVIDENCE")
        evidence = None if output is None else Path(output)
        if evidence is not None:
            self.assertTrue(evidence.is_absolute())
            evidence.mkdir(mode=0o700)
            (evidence / "source-inputs.json").write_text(json.dumps(before, sort_keys=True, indent=2) + "\n")
        def journal(kind, value):
            if evidence is not None:
                with (evidence / "observations.jsonl").open("a") as stream:
                    stream.write(json.dumps({"kind": kind, "value": value}, sort_keys=True) + "\n")
        descriptor_counts = {}
        try:
            with tempfile.TemporaryDirectory(prefix="m13-handoff-transitions-") as tmp, NativeModule(
                SOURCE, byte_exports=("f0",), backend="selfhost"
            ) as native:
                directory = Path(tmp).resolve()
                artifact, native_receipt = native.artifact_sha256, native.receipt
                adapter = directory / "original-transition.rs"
                read, fence = READ_ADAPTER.read_bytes(), FENCE_ADAPTER.read_bytes()
                self.assertEqual((read.count(b"fn main()"), fence.count(b"fn main()")), (1, 1))
                adapter_bytes = (
                    retained_fixture((CRATE / "src/lib.rs").read_bytes())
                    + read.replace(b"fn main()", b"fn fixture_main()", 1)
                    + b"\n" + fence.replace(b"fn main()", b"fn fence_main()", 1)
                    + b"\n" + ADAPTER.read_bytes()
                )
                adapter.write_bytes(adapter_bytes)
                compiled_adapter = digest(adapter_bytes)
                if evidence is not None:
                    (evidence / "original-transition.rs").write_bytes(adapter_bytes)
                    (evidence / "native-build.json").write_text(json.dumps(native.receipt, sort_keys=True, indent=2) + "\n")
                original, dependency = _build_original(directory, adapter, ("sha2",))
                original_identity = digest(original.read_bytes())
                provider = ProviderBuild(dependency, directory / "provider").run()
                provenance = Reader()
                check_provider(provenance.read, provider.parent, ROOT)
                provider_provenance = provenance.checked
                provider_digest = provenance.checked[str(provider)]["sha256"]
                owned = directory / "owned"
                owned.mkdir(mode=0o700)
                peer_reason = bytes(range(32, 64))
                descriptor_counts["before_cases"] = len(os.listdir("/proc/self/fd"))

                def call_original(mode, db, supplied=None, success=True):
                    argv = [original, mode, db]
                    if supplied is not None:
                        argv.append(supplied.hex())
                    child = subprocess.run(argv, capture_output=True, timeout=15)
                    original_calls.append({
                        "mode": mode, "database": db.name, "payload": None if supplied is None else supplied.hex(),
                        "returncode": child.returncode, "stdout_hex": child.stdout.hex(),
                        "stderr": child.stderr.decode(errors="replace"),
                    })
                    journal("original-call", original_calls[-1])
                    if success:
                        self.assertEqual((child.returncode, child.stdout, child.stderr), (0, b"", b""))
                    else:
                        self.assertNotEqual(child.returncode, 0)
                        self.assertEqual(child.stdout, b"")
                    return child

                def cold(db):
                    raw = actual_raw(db)
                    observed = _run([original, "read", db]).stdout
                    journal("actual-original-cold-read", {"database": db.name, "stdout_hex": observed.hex(), "record_hex": raw.hex()})
                    self.assertEqual((observed, raw[-32:]), (raw[:40], raw[8:40]))
                    return raw

                def initialize(name, phase):
                    db = owned / (name + ".db")
                    call_original("init-installed", db)
                    for step, mode in ((2, "project-installed"), (3, "install-installed"),
                                       (4, "cas-installed"), (5, "cutover-installed"), (6, "ready-installed")):
                        if phase >= step:
                            call_original(mode, db)
                    self.assertEqual(cold(db)[46], phase)
                    return db

                def clone(db, name):
                    copied = owned / (name + ".db")
                    with closing(sqlite3.connect(db)) as old, closing(sqlite3.connect(copied)) as new:
                        old.backup(new)
                    self.assertEqual(actual_raw(copied), actual_raw(db))
                    return copied

                def invoke(db, payload, **fault):
                    message = {
                        "reader": [str(native.library), native.artifact_sha256],
                        "provider": [str(provider), provider_digest],
                        "directory": str(owned), "database": str(db), "payload": payload.hex(),
                        "original": str(original), "peer_reason": peer_reason.hex(), **fault,
                    }
                    child = subprocess.run(
                        [sys.executable, "-I", "-S", "-B", str(OWNER / "handoff_transition_host.py")],
                        input=json.dumps(message), capture_output=True, text=True, check=False, timeout=60,
                    )
                    row = {"name": db.name, "payload": payload.hex(), "fault": fault,
                           "returncode": child.returncode, "stdout": child.stdout, "stderr": child.stderr}
                    cases.append(row)
                    journal("native-child", row)
                    if fault.get("kill_after"):
                        self.assertEqual((child.returncode, child.stdout, child.stderr), (-signal.SIGKILL, "", ""))
                        return None
                    self.assertEqual((child.returncode, child.stderr), (0, ""), child.stdout)
                    observation = json.loads(child.stdout)
                    row["observation"] = observation
                    return observation

                def accepted(observation, expected):
                    self.assertEqual((observation["status"], observation["result"], observation["released"]),
                                     (0, expected.hex(), 0))
                    self.assertEqual((observation["updates"], observation["commits"],
                                      observation["synchronized"], observation["sqlite_opens"]), (1, 1, 2, 2))
                    self.assertIsNone(observation["actual_fsync_error"])
                    self.assertIsNone(observation["actual_commit_error"])
                    ops = [(phase, op) for phase, _, _, op, _, _ in observation["transcript"]]
                    self.assertLess(ops.index((32, 19)), ops.index((35, 19)))
                    self.assertLess(ops.index((35, 19)), ops.index((36, 18)))
                    self.assertLess(ops.index((36, 18)), ops.index((33, 18)))
                    self.assertEqual(ops[-1], (30, 3))

                baselines = {phase: initialize("phase-" + str(phase), phase) for phase in range(1, 7)}
                terminal = cold(baselines[6])
                payloads = {
                    3: b"\3" + terminal[384:416] + terminal[417:521] + terminal[522:762],
                    4: b"\4" + terminal[522:762],
                    5: b"\5" + terminal[763:939],
                    6: b"\6" + terminal[940:973] + terminal[974:1007] + terminal[1008:1041],
                }
                self.assertEqual([len(payloads[op]) for op in range(3, 7)], [377, 241, 177, 100])

                def positive(name, payload, baseline=None):
                    op = payload[0]
                    baseline = baselines[op - 1] if baseline is None else baseline
                    old = cold(baseline)
                    native_db, original_db = clone(baseline, name), clone(baseline, name + "-original")
                    call_original("transition-payload", original_db, payload)
                    expected = cold(original_db)
                    self.assertEqual((expected[46], int.from_bytes(expected[:8], "big")),
                                     (op, int.from_bytes(old[:8], "big") + 1))
                    self.assertEqual(expected[55:383], old[55:383])
                    accepted(invoke(native_db, payload), expected)
                    self.assertEqual(cold(native_db), expected)
                    return native_db, original_db, expected

                def negative(name, payload, baseline=None, *, corrupt=False):
                    op = payload[0] if payload else 3
                    baseline = baselines[op - 1] if baseline is None else baseline
                    native_db, original_db = clone(baseline, name), clone(baseline, name + "-original")
                    prior = actual_raw(baseline)
                    call_original("transition-payload", original_db, payload, success=False)
                    denied = invoke(native_db, payload)
                    self.assertEqual((denied["status"], denied["result"], denied["updates"], denied["commits"]),
                                     (100, None, 0, 0))
                    self.assertEqual((actual_raw(native_db), actual_raw(original_db)), (prior, prior))
                    if not corrupt:
                        self.assertEqual(cold(native_db), prior)
                    return denied

                for op in range(3, 7):
                    positive("positive-" + str(op), payloads[op])
                    for phase in range(1, 7):
                        if phase != op - 1:
                            negative(f"wrong-phase-{op}-{phase}", payloads[op], baselines[phase])
                for phase in range(1, 7):
                    fenced = clone(baselines[phase], "fenced-source-" + str(phase))
                    call_original("fence-reason", fenced, peer_reason)
                    for op in range(3, 7):
                        negative(f"fenced-{phase}-op-{op}", payloads[op], fenced)

                # Install validates all original bindings; row count and receipt
                # generation remain the original public u64 values.
                install = payloads[3]
                for name, offset, replacement in (
                    ("zero-identity", 0, bytes(32)), ("zero-previous", 32, bytes(32)),
                    ("wrong-previous", 32, b"\x91" * 32), ("wrong-installed", 64, b"\x92" * 32),
                    ("zero-generation", 96, bytes(8)), ("zero-delta", 104, bytes(32)),
                    ("read-plan", 136, b"\x93" * 32), ("read-schema", 168, b"\x94" * 32),
                    ("read-source", 200, b"\x95" * 32), ("read-target", 232, b"\x96" * 32),
                    ("read-rows", 264, b"\x97" * 32), ("read-root", 296, b"\x98" * 32),
                    ("read-generation", 336, struct.pack(">Q", 9)), ("read-delta", 344, b"\x99" * 32),
                ):
                    negative("install-" + name, changed(install, offset, replacement))
                positive("install-alternate-identity", changed(install, 0, b"\x81" * 32))
                positive("install-zero-rowcount", changed(install, 328, bytes(8)))
                high = changed(install, 96, struct.pack(">Q", (1 << 64) - 1))
                high = changed(high, 328, struct.pack(">Q", (1 << 64) - 1))
                high = changed(high, 336, struct.pack(">Q", (1 << 64) - 1))
                high = changed(high, 104, b"\x83" * 32)
                high = changed(high, 344, b"\x83" * 32)
                high_db, _, high_raw = positive("install-high-u64-linked-values", high)
                positive("cas-high-u64-linked-values", b"\4" + high_raw[522:762], high_db)

                # Every byte of all nine readback fields participates in CAS.
                for offset in range(240):
                    mutated = bytes([payloads[4][1 + offset] ^ 128])
                    negative("cas-byte-" + str(offset), changed(payloads[4], offset, mutated))

                agreement = payloads[5]
                self.assertEqual(agreement_hash(agreement), agreement)
                for offset in (0, 32, 64):
                    negative("cutover-binding-" + str(offset),
                             agreement_hash(changed(agreement, offset, b"\x90" * 32)))
                for name, signed, required in (
                    ("zero-required", 1, 0), ("zero-signed", 0, 1),
                    ("underweight", 1, 2), ("high-underweight", (1 << 64) - 2, (1 << 64) - 1),
                ):
                    payload = changed(changed(agreement, 96, struct.pack(">Q", signed)), 104, struct.pack(">Q", required))
                    negative("cutover-" + name, agreement_hash(payload))
                negative("cutover-zero-digest", changed(agreement, 144, bytes(32)))
                negative("cutover-uncommitted-signers", changed(agreement, 112, b"\x91" * 32))
                negative("cutover-record-domain", agreement_hash(agreement, b"trnm.migration.cutover-agreement-record.v0"))
                for name, signed, required in (
                    ("unsigned-maximum", (1 << 64) - 1, (1 << 64) - 1),
                    ("unsigned-large", 1 << 63, 1),
                ):
                    payload = changed(changed(agreement, 96, struct.pack(">Q", signed)), 104, struct.pack(">Q", required))
                    positive("cutover-" + name, agreement_hash(payload))
                positive("cutover-zero-signer-set-value", agreement_hash(changed(agreement, 112, bytes(32))))

                readiness = payloads[6]
                for order in itertools.permutations((1, 2, 8)):
                    if order != (1, 2, 8):
                        payload = readiness
                        for slot, module in enumerate(order):
                            payload = changed(payload, slot * 33, bytes([module]))
                        negative("readiness-order-" + "".join(map(str, order)), payload)
                for slot in range(3):
                    negative("readiness-zero-digest-" + str(slot), changed(readiness, slot * 33 + 1, bytes(32)))
                    negative("readiness-unknown-module-" + str(slot), changed(readiness, slot * 33, b"\xff"))
                    positive("readiness-last-byte-nonzero-" + str(slot),
                             changed(readiness, slot * 33 + 1, bytes(31) + b"\1"))
                negative("readiness-duplicate-module", changed(readiness, 33, b"\1"))
                repeated = readiness
                for slot in range(3):
                    repeated = changed(repeated, slot * 33 + 1, b"\x85" * 32)
                positive("readiness-equal-receipt-values", repeated)

                for op, payload in payloads.items():
                    for length in (0, 1, len(payload) // 2, len(payload) - 1):
                        denied = negative(f"truncated-{op}-{length}", payload[:length], baselines[op - 1])
                        self.assertEqual(denied["sqlite_opens"], 0)
                    denied = negative("trailing-" + str(op), payload + b"\0", baselines[op - 1])
                    self.assertEqual(denied["sqlite_opens"], 0)
                for op in (0, 1, 2, 7, 255):
                    denied = negative("unknown-op-" + str(op), bytes([op]) + install[1:], baselines[2])
                    self.assertEqual(denied["sqlite_opens"], 0)

                for op in range(3, 7):
                    payload = payloads[op]
                    for name, sql in (
                        ("checksum", "UPDATE migration_handoff_record_v0 SET record_digest=zeroblob(32)"),
                        ("application", "PRAGMA application_id=0"),
                    ):
                        bad = clone(baselines[op - 1], f"bad-{op}-{name}")
                        alter(bad, sql)
                        negative(f"reject-bad-{op}-{name}", payload, bad, corrupt=True)

                    overflow = clone(baselines[op - 1], "overflow-source-" + str(op))
                    body = bytearray(actual_raw(overflow)[40:-32])
                    body[7:15] = struct.pack(">Q", (1 << 63) - 1)
                    domain = b"trnm.migration.handoff-record.v0"
                    checksum = hashlib.sha256(struct.pack(">Q", len(domain)) + domain
                                               + struct.pack(">Q", len(body)) + body).digest()
                    alter(overflow, "UPDATE migration_handoff_record_v0 SET revision=?,record_digest=?,record=?",
                          (1 << 63) - 1, checksum, body + checksum)
                    negative("revision-overflow-" + str(op), payload, overflow)

                    def pair(name):
                        baseline = baselines[op - 1]
                        native_db, original_db = clone(baseline, name), clone(baseline, name + "-original")
                        call_original("transition-payload", original_db, payload)
                        return native_db, cold(original_db), original_db

                    contended, expected, _ = pair("concurrent-writer-" + str(op))
                    observation = invoke(contended, payload, contend_before_update=True)
                    accepted(observation, expected)
                    self.assertNotEqual(observation["blocked_writer"]["returncode"], 0)
                    self.assertEqual(observation["blocked_writer"]["stdout"], "")
                    self.assertIn("locked", observation["blocked_writer"]["stderr"].lower())
                    self.assertEqual(cold(contended), expected)

                    held, expected, _ = pair("held-reader-" + str(op))
                    prior = cold(held)
                    with closing(sqlite3.connect(held)) as connection:
                        connection.execute("BEGIN DEFERRED")
                        first = connection.execute("SELECT record FROM migration_handoff_record_v0").fetchone()[0]
                        accepted(invoke(held, payload), expected)
                        second = connection.execute("SELECT record FROM migration_handoff_record_v0").fetchone()[0]
                        self.assertEqual((first, second), (prior[40:], prior[40:]))
                        connection.rollback()
                    self.assertEqual(cold(held), expected)

                    interleaved, expected, expected_db = pair("writer-after-commit-" + str(op))
                    call_original("fence-reason", expected_db, peer_reason)
                    later = cold(expected_db)
                    observation = invoke(interleaved, payload, advance_after_commit=True)
                    self.assertEqual((observation["status"], observation["result"], observation["advanced"],
                                      observation["updates"], observation["commits"], observation["synchronized"]),
                                     (100, None, True, 1, 1, 2))
                    self.assertNotEqual(later, expected)
                    self.assertEqual(cold(interleaved), later)

                    failed_commit, _, _ = pair("commit-io-failure-" + str(op))
                    prior = cold(failed_commit)
                    observation = invoke(failed_commit, payload, fail_commit=True)
                    self.assertEqual((observation["status"], observation["result"], observation["updates"],
                                      observation["commits"], observation["synchronized"], observation["actual_commit_error"]),
                                     (100, None, 1, 0, 0, sqlite3.SQLITE_IOERR))
                    self.assertIsInstance(observation["closed_wal_descriptor"], int)
                    self.assertGreater(observation["released"], 0)
                    self.assertEqual(cold(failed_commit), prior)

                    for location in ("file", "parent"):
                        failed_sync, expected, _ = pair(f"sync-failure-{op}-{location}")
                        observation = invoke(failed_sync, payload, fail_fsync=location)
                        self.assertEqual((observation["status"], observation["result"], observation["commits"],
                                          observation["actual_fsync_error"]), (100, None, 1, errno.EBADF))
                        self.assertEqual(observation["synchronized"], 0 if location == "file" else 1)
                        self.assertEqual(cold(failed_sync), expected)

                    for seam in ("update", "commit", "file-sync", "sync"):
                        cut, expected, _ = pair(f"kill-{op}-{seam}")
                        prior = cold(cut)
                        invoke(cut, payload, kill_after=seam)
                        self.assertEqual(cold(cut), prior if seam == "update" else expected)

                    for kind in ("missing", "linked"):
                        path = owned / f"path-{op}-{kind}.db"
                        if kind == "linked":
                            path.symlink_to(baselines[op - 1])
                        refused = invoke(path, payload)
                        self.assertEqual((refused["status"], refused["result"], refused["sqlite_opens"],
                                          refused["updates"], refused["commits"]), (100, None, 0, 0, 0))
                self.assertEqual(len(cases), 420)
                descriptor_counts["after_cases"] = len(os.listdir("/proc/self/fd"))
                self.assertEqual(descriptor_counts["after_cases"], descriptor_counts["before_cases"])
        except BaseException as error:
            failure = {"error": repr(error), "traceback": traceback.format_exc()}
            raise
        finally:
            try:
                after = source_inputs()
                source_errors = [name for name in before if before[name] != after.get(name)]
            except BaseException as error:
                source_errors = ["source recheck failed: " + repr(error)]
            report = {
                "schema": "trnm.state-import-handoff-transition-native.v1",
                "status": "PASS" if failure is None and not source_errors else "FAIL",
                "native_artifact_sha256": artifact, "provider_artifact_sha256": provider_digest,
                "original_executable": original_identity, "compiled_original_adapter": compiled_adapter,
                "native_build": native_receipt, "provider_provenance": provider_provenance,
                "native_cases": len(cases), "cases": cases, "original_calls": original_calls,
                "controller_descriptor_counts": descriptor_counts,
                "source_inputs": before, "source_after": {"status": "PASS" if not source_errors else "FAIL", "errors": source_errors},
                "source_set_sha256": hashlib.sha256(json.dumps(before, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                "elapsed_ns": time.monotonic_ns() - started, "primary_error": failure,
                "source_finality_verified": False, "external_install_owner_issued": False,
                "cutover_signatures_verified": False, "readiness_authority_verified": False,
            }
            if evidence is not None:
                (evidence / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
            print(json.dumps({key: report[key] for key in
                ("status", "native_cases", "native_artifact_sha256", "provider_artifact_sha256",
                 "source_set_sha256", "source_after", "elapsed_ns", "primary_error")}, sort_keys=True), flush=True)
        self.assertEqual(source_errors, [])
