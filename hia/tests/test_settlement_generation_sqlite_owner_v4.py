"""Actual original connection policy around the unchanged native v3 owner."""
from contextlib import ExitStack, closing
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from hia.platform.generation_sqlite_owner_v4.binding import bind_sources, policy_queries
from hia.platform.generation_sqlite_owner_v4.build import LinkedOwner
from hia.platform.generation_sqlite_owner_v4.fixture_host import frame
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import PINS
from hia.tests.test_settlement_generation_replay_dispatch_v2 import REFERENCE as DISPATCH_REFERENCE
from hia.tests.test_settlement_generation_replay_local_v2 import ORIGINAL, STORE, reference
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_owner_v2 import CANARY, cold_reference, physical
from hia.tests import test_settlement_generation_sqlite_owner_v2 as prior
from hia.tests import test_settlement_generation_sqlite_owner_v3 as held
from hia.tests.test_task_operation_binding_v2 import execute

SOURCE = ROOT / "hia/platform/generation_sqlite_owner_v4/snapshot.hepta"
REFERENCE = Path(__file__).with_name("rust_generation_sqlite_owner_v4_reference.rs")
BUDGET = STORE / "src/native_budget.rs"
BUDGET_SHA = "ca9cbdcf910d777d703793fcb0667426f3003c7c76b4c99feb750dc01815fe81"


def connection_reference(folder):
    original_source = ORIGINAL.read_bytes()
    budget = BUDGET.read_bytes()
    if hashlib.sha256(budget).hexdigest() != BUDGET_SHA:
        raise ValueError("Original shared native path policy changed")
    for path, digest in PINS.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Original generation owner changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    _, artifacts = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                     package="trnm-service-settlement", execute=execute)
    names = {"borsh": None, "rusqlite": None, "serde_json": None,
             "trnm_service_settlement": None, "sha2": "sha2@0.10.9"}
    libs = {}
    for name, exact in names.items():
        [artifact] = [e for e in artifacts if e.get("reason") == "compiler-artifact"
                      and e["target"]["name"] == name and e["target"]["kind"] == ["lib"]
                      and not e["profile"]["test"] and (exact is None or e["package_id"].endswith(exact))]
        [lib] = [Path(f) for f in artifact["filenames"] if f.endswith(".rlib")]
        libs[name] = lib
    [sql] = [e for e in artifacts if e.get("reason") == "build-script-executed"
             and e["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sql["linked_paths"]
    if not native.startswith("native=") or sql["linked_libs"] != ["static=sqlite3"]:
        raise ValueError("Original connection did not use pinned SQLite")
    start = budget.index(b"fn require(")
    end = budget.index(b"\n#[derive(", start)
    (folder / "budget-path.rs").write_bytes(
        b"use std::path::Path;\npub use trnm_service_settlement::native_budget::*;\n" + budget[start:end])
    recovery = STORE / "src/native_generation_budget_v2/recovery_checkpoint_v3.rs"
    (folder / "recovery_checkpoint_v3.rs").write_bytes(recovery.read_bytes())
    source = folder / "original-connection.rs"
    # The complete original module is copied without changing a single byte.
    # The suffix only reads private connection values and invokes public methods.
    source.write_bytes(b"#![allow(dead_code)]\n" + original_source
                       + b'\n#[path = "budget-path.rs"]\nmod native_budget;\n'
                       + REFERENCE.read_bytes())
    binary = folder / "original-connection"
    args = [rustc, "--edition=2024", "-Dwarnings"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({lib.parent for lib in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", native, source, "-o", binary], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != original_source or BUDGET.read_bytes() != budget:
        raise ValueError("Original connection source changed during compile")
    return binary


def journal_mode(path):
    with closing(sqlite3.connect(path)) as connection:
        return connection.execute("PRAGMA journal_mode").fetchone()[0]


def delete_mode(path):
    with closing(sqlite3.connect(path)) as connection:
        if connection.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise ValueError("Fixture could not establish actual DELETE mode")


class GenerationSqliteOwnerV4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stack = ExitStack()
        cls.addClassCleanup(cls.stack.close)
        cls.folder = Path(cls.stack.enter_context(tempfile.TemporaryDirectory(prefix="m12-sqlite-owner-"))).resolve()
        cls.journals = original(cls.folder)
        cls.cold = cold_reference(cls.folder)
        cls.original_connection = connection_reference(cls.folder)
        oracle_dir = cls.folder / "oracle"
        oracle_dir.mkdir()
        cls.oracle = reference(oracle_dir, adapter=DISPATCH_REFERENCE)
        cls.provider = cls.folder / "provider"
        clean = dict(os.environ)
        clean.pop("LD_LIBRARY_PATH", None)
        built = subprocess.run([sys.executable, "-B", "-m", "hia.platform.task_kernel.build_provider",
                                "--dependency", str(provider_dependencies()), "--output", str(cls.provider)],
                               cwd=ROOT, env=clean, capture_output=True, timeout=120, check=True)
        if built.stderr or json.loads(built.stdout)["status"] != "PASS":
            raise ValueError("Actual provider did not qualify")
        reader = Reader()
        check_provider(reader.read, cls.provider, ROOT)
        cls.provider_sha = hashlib.sha256((cls.provider / "provider.so").read_bytes()).hexdigest()
        cls.images = {backend: cls.stack.enter_context(LinkedOwner(backend, cls.provider))
                      for backend in ("selfhost", "direct")}
        cls.observed = {backend: cls.stack.enter_context(LinkedOwner(backend, cls.provider, observed=True))
                        for backend in ("selfhost", "direct")}
        cls.readers = {backend: cls.stack.enter_context(NativeModule(SOURCE, byte_exports=("f0",), backend=backend))
                       for backend in ("selfhost", "direct")}
        cls.calls = 0
        print(json.dumps({"generation_owner_v4": "actual_existing_connection_policy",
                          "images": {name: image.artifact_sha256 for name, image in cls.images.items()},
                          "native_snapshot_functions": {name: image.receipt["units"]["snapshot"]["functions"]
                                                        for name, image in cls.images.items()}}), flush=True)

    database = prior.GenerationSqliteOwnerV2Tests.database
    cold_state = prior.GenerationSqliteOwnerV2Tests.cold_state
    append = prior.GenerationSqliteOwnerV2Tests.append
    refuse = prior.GenerationSqliteOwnerV2Tests.refuse
    test_all_eight_events_replay_complete_original_histories = prior.GenerationSqliteOwnerV2Tests.test_all_eight_events_replay_complete_original_histories
    test_static_provider_binding_rejects_instruction_and_call_substitution = prior.GenerationSqliteOwnerV2Tests.test_static_provider_binding_rejects_instruction_and_call_substitution

    def request(self, image, path, journal, event, config=CONFIG, *, raw=None, capacity=64):
        return {"directory": str(self.folder), "database": str(path),
                "image": [str(image.library), image.artifact_sha256], "capacity": capacity,
                "input": (frame(journal, config, event, path) if raw is None else raw).hex()}

    def invoke(self, image, path, journal, event, config=CONFIG, *, raw=None, capacity=64):
        message = self.request(image, path, journal, event, config, raw=raw, capacity=capacity)
        done = subprocess.run([sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v4.fixture_host"],
                              cwd=ROOT, input=json.dumps(message), text=True, capture_output=True,
                              timeout=45, check=True)
        self.assertEqual(done.stderr, "")
        type(self).calls += 1
        result = json.loads(done.stdout)
        result["output"] = bytes.fromhex(result["output"])
        return result

    def policy(self, backend, path, journal, *, fault=None):
        image = self.readers[backend]
        message = {"directory": str(self.folder), "database": str(path), "identity": journal.hex(),
                   "reader": [str(image.library), image.artifact_sha256],
                   "provider": [str(self.provider / "provider.so"), self.provider_sha]}
        if fault:
            message["fault"] = fault
        run = subprocess.run([sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v4.policy_fixture"],
                             cwd=ROOT, input=json.dumps(message), text=True, capture_output=True,
                             timeout=55, check=True)
        self.assertEqual(run.stderr, "")
        return json.loads(run.stdout)

    def original_policy(self, path, event=None):
        args = [self.original_connection, path]
        if event is not None:
            input_path = path.with_suffix(".event")
            input_path.write_bytes(event)
            args.append(input_path)
        run = execute(args, timeout=30)
        self.assertEqual(run.stderr, b"")
        if run.stdout[:1] == b"\1":
            return run.stdout
        self.assertEqual(run.stdout[0], 0)
        fields = struct.unpack_from("<3Q", run.stdout, 1)
        length = struct.unpack_from("<I", run.stdout, 25)[0]
        mode = run.stdout[29:29 + length]
        self.assertEqual((fields, mode), ((5000, 2, 0), b"wal"))
        journal = run.stdout[29 + length:61 + length]
        count = struct.unpack_from("<Q", run.stdout, 61 + length)[0]
        root = run.stdout[69 + length:101 + length]
        self.assertEqual(len(run.stdout), 101 + length)
        return fields, mode, journal, count, root

    def test_actual_policy_values_original_open_and_delete_to_wal(self):
        queries = policy_queries(ORIGINAL.read_bytes())
        for backend in self.images:
            for index, (journal, rows, _, _) in enumerate(self.journals):
                path, _ = self.database(f"{backend}-policy-{index}", [row[1] for row in rows], journal_index=index)
                delete_mode(path)
                before = physical(path)
                result = self.policy(backend, path, journal)
                self.assertEqual(result["status"], 0)
                self.assertEqual(result["terminal"][:3], [24, 0, 0])
                self.assertEqual(result["released"], 1)
                self.assertFalse(result["injected"])
                self.assertEqual(physical(path), before)
                self.assertEqual(journal_mode(path), "wal")
                sql = [text for phase, text in result["sql"] if phase == 61]
                self.assertEqual(sql, [q.decode() for q in queries] + [queries[1].decode()])
                observed = {}
                for row in result["values"]:
                    raw = bytes.fromhex(row["reply"])
                    self.assertEqual(struct.unpack_from("<Q", raw)[0], 0)
                    kind, length = struct.unpack_from("<QQ", raw, 8)
                    self.assertEqual(length, len(raw) - 24)
                    observed[row["query"]] = (kind, raw[24:])
                self.assertEqual(observed, {1: (1, struct.pack("<Q", 2)),
                                             2: (1, struct.pack("<Q", 5000)),
                                             3: (1, bytes(8)), 4: (1, struct.pack("<Q", 1)),
                                             5: (3, b"wal"), 6: (1, struct.pack("<Q", 2))})
                timeout_calls = [row for row in result["trace"] if row["op"] == 4]
                self.assertEqual(len(timeout_calls), 1)
                self.assertEqual(bytes.fromhex(timeout_calls[0]["request"])[8:], struct.pack("<Q", 5000))
                self.assertEqual(bytes.fromhex(timeout_calls[0]["actual"]), bytes(24))
                self.assertTrue(all(row["actual"] == row["forwarded"] for row in result["trace"]))
                original_result = self.original_policy(path)
                self.assertEqual(original_result[2:], (journal, len(rows), rows[-1][2]))
                self.assertEqual(physical(path), before)
                self.cold_state(path, len(rows), rows[-1][2])

    def test_policy_actual_failures_and_existing_database_boundary(self):
        journal, rows, _, _ = self.journals[0]
        events = [row[1] for row in rows]
        for backend, image in self.images.items():
            for label, mutation in (
                    ("foreign-app", "PRAGMA application_id=7"),
                    ("foreign-version", "PRAGMA user_version=3"),
                    ("extra-table", "CREATE TABLE foreign_table(value INTEGER)")):
                path, _ = self.database(f"{backend}-{label}", events[:2])
                delete_mode(path)
                with closing(sqlite3.connect(path)) as db:
                    db.execute(mutation)
                    db.commit()
                before = physical(path)
                self.refuse(image, path, journal, events[2], 100)
                self.assertEqual(journal_mode(path), "delete")
                self.assertEqual(self.original_policy(path)[:1], b"\1")
                self.assertEqual(journal_mode(path), "delete")
                self.assertEqual(physical(path), before)
            # Native V4 does not CREATE or initialize. Original open does both.
            for exists in (False, True):
                path = self.folder / f"{backend}-empty-{exists}.sqlite"
                if exists:
                    path.touch(mode=0o600)
                result = self.invoke(image, path, bytes(32), events[0])
                self.assertEqual(result, {"status": 100, "output": CANARY})
                self.assertEqual(path.exists(), exists)
                if exists:
                    self.assertEqual(path.read_bytes(), b"")
                result_original = self.original_policy(path)
                self.assertEqual(result_original[3:], (0, bytes(32)))
                self.assertNotEqual(result_original[2], bytes(32))
                self.assertEqual(len(physical(path)[1]), 0)

            path, _ = self.database(backend + "-wal-busy", events[:2])
            delete_mode(path)
            before = physical(path)
            reader = sqlite3.connect(path)
            try:
                reader.execute("BEGIN")
                reader.execute("SELECT count(*) FROM native_generation_events_v2").fetchone()
                self.refuse(image, path, journal, events[2], 100)
                self.assertEqual(journal_mode(path), "delete")
                failed_original = self.original_policy(path)
                self.assertEqual(failed_original[:1], b"\1")
                self.assertIn(b"DatabaseBusy", failed_original)
            finally:
                reader.rollback()
                reader.close()
            self.assertEqual(physical(path), before)
            self.append(image, path, journal, events[2])
            self.assertEqual(journal_mode(path), "wal")

    def test_wrong_policy_replies_are_rejected_before_begin(self):
        journal, rows, _, _ = self.journals[0]
        for backend in self.images:
            for fault in ("timeout-status", "sync-value", "wal-value", "prepare-tail", "extra-row"):
                path, _ = self.database(f"{backend}-reply-{fault}", [row[1] for row in rows])
                before = physical(path)
                result = self.policy(backend, path, journal, fault=fault)
                self.assertEqual(result["status"], 100)
                self.assertTrue(result["injected"])
                self.assertFalse(any(text.startswith("BEGIN") for _, text in result["sql"]))
                self.assertEqual(sum(row["actual"] != row["forwarded"] for row in result["trace"]), 1)
                self.assertGreaterEqual(result["released"], 1)
                self.assertEqual(physical(path), before)

    def test_profile_binding_rejects_policy_or_carrier_substitution(self):
        captured = bind_sources()
        native = SOURCE
        carrier = native.with_name("carrier.c")
        held_source = ROOT / "hia/platform/generation_sqlite_held_snapshot_v3/snapshot.hepta"
        original_read = Path.read_bytes
        changed_sql = captured[native].replace(b'word0:u64 = const() {"value":',
                                               b'word0:u64 = const() {"value":1', 1)
        mutations = ((native, changed_sql),
                     (carrier, captured[carrier].replace(b"op == 4", b"op == 14", 1)),
                     (held_source, captured[held_source].replace(b'"value":1048576', b'"value":1048575', 1)))
        for target, altered in mutations:
            self.assertNotEqual(altered, captured[target])
            def read(path, target=target, altered=altered):
                return altered if path == target else original_read(path)
            with patch.object(Path, "read_bytes", read), self.assertRaises((ValueError, OverflowError)):
                bind_sources()

    def observed_call(self, backend, path, journal, event, *, kill=None, gate=None, interleave=None):
        message = self.request(self.observed[backend], path, journal, event)
        trace_read, trace_write = os.pipe()
        gate_read, gate_write = os.pipe() if interleave else (None, None)
        env = {key: value for key, value in os.environ.items() if not key.startswith("TRNM_GHO_")}
        env["TRNM_GHO_TRACE_FD"] = str(trace_write)
        if kill is not None:
            env["TRNM_GHO_KILL_ACTION"], env["TRNM_GHO_KILL_PHASE"] = map(str, kill)
        if interleave:
            self.assertIsNotNone(gate)
            env["TRNM_GHO_GATE_FD"] = str(gate_read)
            env["TRNM_GHO_GATE_ACTION"], env["TRNM_GHO_GATE_PHASE"] = map(str, gate)
        passed = (trace_write,) if gate_read is None else (trace_write, gate_read)
        child = subprocess.Popen(
            [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v4.fixture_host"],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=env, pass_fds=passed)
        os.close(trace_write)
        if gate_read is not None:
            os.close(gate_read)
        transcript = bytearray()
        try:
            if interleave:
                child.stdin.write(json.dumps(message).encode())
                child.stdin.close()
                child.stdin = None
                deadline = time.monotonic() + 40
                while True:
                    self.assertGreater(deadline, time.monotonic(), "Actual provider boundary was not reached")
                    ready, _, _ = select.select([trace_read], [], [], min(1, deadline - time.monotonic()))
                    if not ready:
                        self.assertIsNone(child.poll(), "Child exited before actual held boundary")
                        continue
                    chunk = os.read(trace_read, 4096)
                    self.assertTrue(chunk, "Trace ended before actual held boundary")
                    transcript.extend(chunk)
                    complete = len(transcript) // 40 * 40
                    rows = list(struct.iter_unpack("<5Q", transcript[:complete]))
                    if any(row[:2] == gate for row in rows):
                        break
                interleave()
                os.write(gate_write, b"G")
                os.close(gate_write)
                gate_write = None
                stdout, stderr = child.communicate(timeout=45)
            else:
                stdout, stderr = child.communicate(json.dumps(message).encode(), timeout=45)
            while True:
                tail = os.read(trace_read, 4096)
                if not tail:
                    break
                transcript.extend(tail)
            self.assertEqual(len(transcript) % 40, 0)
            self.assertEqual(stderr, b"")
            return child.returncode, stdout, list(struct.iter_unpack("<5Q", transcript))
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate(timeout=5)
            os.close(trace_read)
            if gate_write is not None:
                os.close(gate_write)

    def test_actual_five_second_timeout_and_release_match_original_public_update(self):
        journal, rows, _, _ = self.journals[0]
        events = [row[1] for row in rows]
        for backend, image in self.images.items():
            path, _ = self.database(backend + "-writer-timeout", events[:2])
            self.assertEqual(self.original_policy(path)[3], 2)
            before = physical(path)
            locker = sqlite3.connect(path)
            try:
                locker.execute("BEGIN IMMEDIATE")
                started = time.monotonic()
                code, output, trace = self.observed_call(backend, path, journal, events[2])
                elapsed = time.monotonic() - started
                self.assertEqual(code, 0)
                self.assertEqual(json.loads(output), {"status": 100, "output": CANARY.hex()})
                self.assertIn((1, 60, 4, 24, 0), trace)
                self.assertIn((1, 6, 7, 24, 5), trace)
                self.assertGreaterEqual(elapsed, 4.5)
                self.assertLess(elapsed, 12)
                self.assertFalse(any(row[0] == 2 for row in trace))
                self.assertEqual(physical(path), before)
                if backend == "selfhost":
                    began = time.monotonic()
                    original_failure = self.original_policy(path, events[2])
                    original_elapsed = time.monotonic() - began
                    self.assertEqual(original_failure[:1], b"\1")
                    self.assertIn(b"DatabaseBusy", original_failure)
                    self.assertGreaterEqual(original_elapsed, 4.5)
                    self.assertLess(original_elapsed, 12)
                    self.assertEqual(physical(path), before)
            finally:
                locker.rollback()
                locker.close()
            self.append(image, path, journal, events[2])

            path, _ = self.database(backend + "-writer-release", events[:2])
            self.assertEqual(self.original_policy(path)[3], 2)
            writer = sqlite3.connect(path, check_same_thread=False)
            timer = None
            released = threading.Event()
            try:
                writer.execute("BEGIN IMMEDIATE")
                def unhold():
                    writer.rollback()
                    released.set()
                def schedule():
                    nonlocal timer
                    timer = threading.Timer(0.35, unhold)
                    timer.start()
                started = time.monotonic()
                code, output, trace = self.observed_call(
                    backend, path, journal, events[2], gate=(1, 5), interleave=schedule)
                elapsed = time.monotonic() - started
                self.assertEqual(code, 0)
                self.assertTrue(released.wait(0.1))
                self.assertGreaterEqual(elapsed, 0.3)
                self.assertLess(elapsed, 4.5)
                self.assertEqual(json.loads(output), {"status": 0, "output":
                    (struct.pack("<Q", 3) + rows[2][2] + CANARY[40:]).hex()})
                self.assertIn((1, 6, 7, 24, 101), trace)
            finally:
                if timer is not None:
                    timer.cancel()
                    timer.join()
                writer.rollback()
                writer.close()
            self.assertEqual(physical(path)[1], rows)
            self.cold_state(path, 3, rows[2][2])

        original_path, _ = self.database("original-writer-release", events[:2])
        self.assertEqual(self.original_policy(original_path)[3], 2)
        writer = sqlite3.connect(original_path, check_same_thread=False)
        timer = None
        try:
            writer.execute("BEGIN IMMEDIATE")
            timer = threading.Timer(0.35, writer.rollback)
            timer.start()
            started = time.monotonic()
            result = self.original_policy(original_path, events[2])
            elapsed = time.monotonic() - started
            self.assertEqual(result[2:], (journal, 3, rows[2][2]))
            self.assertGreaterEqual(elapsed, 0.3)
            self.assertLess(elapsed, 4.5)
        finally:
            if timer is not None:
                timer.cancel()
                timer.join()
            writer.rollback()
            writer.close()
        self.assertEqual(physical(original_path)[1], rows)
