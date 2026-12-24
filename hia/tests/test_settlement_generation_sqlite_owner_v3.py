"""Actual held-write owner with full precommit and original-prefix readback."""
from contextlib import ExitStack, closing
import hashlib
import json
import os
from pathlib import Path
import select
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unittest

from hia.platform.generation_sqlite_owner_v3.build import LinkedOwner
from hia.platform.generation_sqlite_owner_v3.fixture_host import frame
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import PINS
from hia.tests.test_settlement_generation_replay_dispatch_v2 import (
    REFERENCE as DISPATCH_REFERENCE, changed, fixture, statement_id,
)
from hia.tests.test_settlement_generation_replay_local_v2 import ORIGINAL, STORE, reference
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_owner_v2 import (
    CANARY, cold_reference, install_history,
    physical, root_after,
)
from hia.tests import test_settlement_generation_sqlite_owner_v2 as prior
from hia.tests.test_task_operation_binding_v2 import execute

REFERENCE = Path(__file__).with_name("rust_generation_sqlite_owner_v3_reference.rs")


def prefix_reference(folder):
    raw = ORIGINAL.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[ORIGINAL]:
        raise ValueError("Original generation source changed")
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    _, artifacts = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                     package="trnm-service-settlement", execute=execute)
    names = {"borsh": None, "rusqlite": None, "trnm_service_settlement": None, "sha2": "sha2@0.10.9"}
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
        raise ValueError("Unexpected original SQLite link")
    source = folder / "original-prefix-load.rs"
    prelude = b'''#![allow(dead_code)]
use borsh::{BorshDeserialize, BorshSerialize};
use sha2::{Digest, Sha256};
use rusqlite::{Connection, OptionalExtension};
use std::collections::BTreeMap;
use trnm_service_settlement::{native_budget::{NativeBudgetAnchorV1, NativeBudgetErrorV1,
 NativeFundingOwnerV1, NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1},
 native_generation_budget_v2::{Hash, Result, PROFILE, NAMESPACE}};
'''
    # These original ranges are verbatim. Only the adapter's I/O is new.
    constants = raw[raw.index(b"const APP:"):raw.index(b"fn require(")]
    values = raw[raw.index(b"fn require("):raw.index(b"fn parse_hash(")]
    load = raw[raw.index(b"fn event_root("):raw.index(b"impl NativeGenerationStoreV2 {")]
    source.write_bytes(prelude + constants + values + load + REFERENCE.read_bytes())
    executable = folder / "original-prefix-load"
    args = [rustc, "--edition=2024", "-Dwarnings"]
    for name, lib in libs.items():
        args += ["--extern", f"{name}={lib}"]
    for directory in sorted({lib.parent for lib in libs.values()}):
        args += ["-L", f"dependency={directory}"]
    execute([*args, "-L", native, source, "-o", executable], timeout=60,
            env={**os.environ, "CARGO_MANIFEST_DIR": str(STORE)})
    if ORIGINAL.read_bytes() != raw:
        raise ValueError("Original SQLite load source changed during compile")
    return executable


class GenerationSqliteOwnerV3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stack = ExitStack()
        cls.addClassCleanup(cls.stack.close)
        cls.folder = Path(cls.stack.enter_context(tempfile.TemporaryDirectory(prefix="m12-sqlite-owner-"))).resolve()
        cls.journals = original(cls.folder)
        cls.cold = cold_reference(cls.folder)
        cls.prefix = prefix_reference(cls.folder)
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
            raise ValueError("Clean actual provider did not qualify")
        reader = Reader()
        check_provider(reader.read, cls.provider, ROOT)
        cls.images = {backend: cls.stack.enter_context(LinkedOwner(backend, cls.provider))
                      for backend in ("selfhost", "direct")}
        cls.observed = {backend: cls.stack.enter_context(LinkedOwner(backend, cls.provider, observed=True))
                        for backend in ("selfhost", "direct")}
        cls.calls = 0
        print(json.dumps({"generation_owner_v3": "actual_held_write_and_two_readbacks",
                          "images": {name: image.artifact_sha256 for name, image in cls.images.items()},
                          "operations": {name: image.receipt["units"]["step"]["operations"]
                                         for name, image in cls.images.items()}}), flush=True)

    database = prior.GenerationSqliteOwnerV2Tests.database
    cold_state = prior.GenerationSqliteOwnerV2Tests.cold_state
    append = prior.GenerationSqliteOwnerV2Tests.append
    refuse = prior.GenerationSqliteOwnerV2Tests.refuse
    test_all_eight_events_replay_complete_original_histories = prior.GenerationSqliteOwnerV2Tests.test_all_eight_events_replay_complete_original_histories
    test_multiple_records_task_and_operation_census = prior.GenerationSqliteOwnerV2Tests.test_multiple_records_task_and_operation_census
    test_static_provider_binding_rejects_instruction_and_call_substitution = prior.GenerationSqliteOwnerV2Tests.test_static_provider_binding_rejects_instruction_and_call_substitution

    def request(self, image, path, journal, event, config=CONFIG, *, raw=None, capacity=64):
        return {"directory": str(self.folder), "database": str(path),
                "image": [str(image.library), image.artifact_sha256], "capacity": capacity,
                "input": (frame(journal, config, event, path) if raw is None else raw).hex()}

    def invoke(self, image, path, journal, event, config=CONFIG, *, raw=None, capacity=64):
        message = self.request(image, path, journal, event, config, raw=raw, capacity=capacity)
        done = subprocess.run([sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v3.fixture_host"],
                              cwd=ROOT, input=json.dumps(message), text=True, capture_output=True,
                              timeout=45, check=True)
        self.assertEqual(done.stderr, "")
        type(self).calls += 1
        result = json.loads(done.stdout)
        result["output"] = bytes.fromhex(result["output"])
        return result

    def prefix_state(self, path, journal, history, *, accepted, actual_count=None):
        head = bytes(32)
        for sequence, event in enumerate(history, 1):
            head = root_after(journal, head, sequence, event)
        expected = (journal + CONFIG + struct.pack("<Q", len(history)) + head
                    + b"".join(struct.pack("<I", len(event)) + event for event in history))
        file = path.with_suffix(".expected")
        file.write_bytes(expected)
        observed = execute([self.prefix, path, file]).stdout
        if accepted:
            metadata, _ = physical(path)
            self.assertEqual(observed, b"\0" + struct.pack("<Q", metadata[2]) + metadata[3])
            if actual_count is not None:
                self.assertEqual(metadata[2], actual_count)
        else:
            self.assertEqual(observed[:1], b"\1")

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
            [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v3.fixture_host"],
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

    def test_same_write_transaction_blocks_old_row_change_and_checks_three_scans(self):
        journal, rows, _, _ = self.journals[0]
        events = [row[1] for row in rows]
        key = statement_id(events[0][217:786])
        for backend in self.images:
            for boundary in ((1, 19), (3, 19)):
                path, _ = self.database(f"{backend}-held-{boundary[0]}", events[:2])
                old = physical(path)
                def attempted_write():
                    with closing(sqlite3.connect(path, timeout=0)) as writer:
                        with self.assertRaises(sqlite3.OperationalError) as refusal:
                            writer.execute("UPDATE native_generation_events_v2 SET payload=? WHERE sequence=1",
                                           (changed(events[0], 218, b"x" * 32),))
                        self.assertEqual(refusal.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
                    self.assertEqual(physical(path), old)
                code, output, trace = self.observed_call(
                    backend, path, journal, events[2], gate=boundary, interleave=attempted_write)
                self.assertEqual(code, 0)
                self.assertEqual(json.loads(output), {"status": 0, "output":
                    (struct.pack("<Q", 3) + rows[2][2] + CANARY[40:]).hex()})
                self.assertEqual([row[:3] for row in trace if row[2] == 2], [(1, 1, 2)])
                self.assertEqual([row[:3] for row in trace if row[2] == 3], [(5, 23, 3)])
                for action in (1, 3, 5):
                    self.assertIn((action, 19, 9, 24, 0), trace)
                self.assertIn((4, 32, 7, 24, 101), trace)
                self.assertLess(trace.index((3, 19, 9, 24, 0)), trace.index((4, 32, 7, 24, 101)))
                self.assertLess(trace.index((4, 32, 7, 24, 101)), trace.index((5, 19, 9, 24, 0)))
                self.cold_state(path, 3, rows[2][2], ((key, 7),))
                self.assertEqual(physical(path)[1], rows)

    def test_postcommit_prefix_accepts_valid_suffix_and_rejects_invalid_replay(self):
        journal, rows, _, _ = self.journals[0]
        events = [row[1] for row in rows]
        variants, context = fixture(events[0])
        for backend in self.images:
            for label, suffix, accepted in (("legal", variants[5], True),
                                             ("unknown", changed(variants[5], 1, b"?" * 32), False)):
                path, _ = self.database(f"{backend}-post-{label}", events[:2])
                extended = events + [suffix]
                code, output, trace = self.observed_call(
                    backend, path, journal, events[2], gate=(4, 32),
                    interleave=lambda: install_history(path, journal, extended))
                self.assertEqual(code, 0)
                expected = {"status": 0 if accepted else 106,
                            "output": (struct.pack("<Q", 3) + rows[2][2] + CANARY[40:]).hex()
                            if accepted else CANARY.hex()}
                self.assertEqual(json.loads(output), expected)
                self.assertIn((4, 32, 7, 24, 101), trace)
                self.assertIn((5, 23, 3, 24, 0), trace)
                self.prefix_state(path, journal, events, accepted=accepted, actual_count=4)
                if accepted:
                    head = physical(path)[0]
                    self.cold_state(path, 4, head[3], ((context["record"], 39),))
                else:
                    self.assertEqual(execute([self.cold, path, "16"]).stdout[:1], b"\1")
            path, _ = self.database(backend + "-post-old-row", events[:2])
            def corrupt_old():
                with closing(sqlite3.connect(path)) as writer:
                    with writer:
                        writer.execute("UPDATE native_generation_events_v2 SET payload=? WHERE sequence=1",
                                       (changed(events[0], 218, b"x" * 32),))
            code, output, trace = self.observed_call(
                backend, path, journal, events[2], gate=(4, 32), interleave=corrupt_old)
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(output), {"status": 106, "output": CANARY.hex()})
            self.assertEqual(physical(path)[0][2:], (3, rows[2][2]))
            self.prefix_state(path, journal, events, accepted=False)
            install_history(path, journal, events)
            self.cold_state(path, 3, rows[2][2], ((context["record"], 7),))

    def test_sigkill_readback_boundaries_and_actual_failed_commit(self):
        journal, rows, _, _ = self.journals[0]
        events = [row[1] for row in rows]
        key = statement_id(events[0][217:786])
        for backend, image in self.images.items():
            for action, phase in ((2, 20), (2, 28), (3, 19), (4, 32), (5, 19)):
                path, _ = self.database(f"{backend}-kill-{action}-{phase}", events[:2])
                code, output, trace = self.observed_call(backend, path, journal, events[2], kill=(action, phase))
                self.assertEqual((code, output), (-signal.SIGKILL, b""))
                self.assertEqual(trace[-1][:2], (action, phase))
                count = 3 if action >= 4 else 2
                self.assertEqual(physical(path)[1], rows[:count])
                self.cold_state(path, count, rows[count - 1][2], ((key, 7 if count == 3 else 3),))
                if count == 2:
                    self.append(image, path, journal, events[2], flags=((key, 7),))
                else:
                    self.refuse(image, path, journal, events[2])
            path, _ = self.database(backend + "-busy-commit", events[:2])
            with closing(sqlite3.connect(path)) as config:
                self.assertEqual(config.execute("PRAGMA journal_mode=DELETE").fetchone(), ("delete",))
            reader = sqlite3.connect(path)
            try:
                reader.execute("BEGIN")
                self.assertEqual(reader.execute("SELECT count(*) FROM native_generation_events_v2").fetchone(), (2,))
                code, output, trace = self.observed_call(backend, path, journal, events[2])
                self.assertEqual(code, 0)
                self.assertEqual(json.loads(output), {"status": 106, "output": CANARY.hex()})
                self.assertIn((3, 19, 9, 24, 0), trace)
                self.assertIn((4, 32, 7, 24, 5), trace)
                self.assertNotIn((5, 19, 9, 24, 0), trace)
            finally:
                reader.rollback()
                reader.close()
            self.assertEqual(physical(path)[1], rows[:2])
            self.cold_state(path, 2, rows[1][2], ((key, 3),))
            self.append(image, path, journal, events[2], flags=((key, 7),))

    def test_raw_history_refusals_configuration_and_real_capacity(self):
        baseline = [row[1] for row in self.journals[0][1]]
        events, context = fixture(baseline[0])
        for backend, image in self.images.items():
            path, journal = self.database(backend + "-refusals", baseline)
            for event in (events[0], events[1], events[2], events[7], b"\x08",
                          events[5] + b"x", changed(events[5], 1, b"?" * 32)):
                self.refuse(image, path, journal, event)
            self.refuse(image, path, journal, events[5], 100, config=changed(CONFIG, 0, b"!"))
            self.refuse(image, path, bytes(32), events[5], 100)
            for limit in (0, 4097):
                self.refuse(image, path, journal, events[5], 100,
                            config=CONFIG[:96] + struct.pack("<I", limit))
            request = frame(journal, CONFIG, events[5], path)
            self.refuse(image, path, journal, events[5], 100, raw=changed(request, 0, b"bad!"))
            self.refuse(image, path, journal, events[5], 100,
                        raw=changed(request, 136, struct.pack("<I", len(events[5]) + 1)))
            self.refuse(image, path, journal, events[5], 102, capacity=39)

            for label, history, status in (
                    ("unknown-id", [baseline[0], changed(baseline[1], 1, b"x" * 32)], 101),
                    ("duplicate-prepare", [baseline[0], baseline[0]], 101),
                    ("borsh-tag", [baseline[0], b"\x08" + baseline[1][1:]], 100)):
                corrupt, pin = self.database(backend + "-" + label, history)
                original_error = execute([self.cold, corrupt, "16"]).stdout
                self.assertEqual(original_error[:1], b"\1")
                self.refuse(image, corrupt, pin, events[5], status)
            corrupt, pin = self.database(backend + "-bad-hash", baseline)
            with closing(sqlite3.connect(corrupt)) as writer:
                with writer:
                    writer.execute("UPDATE native_generation_events_v2 SET payload=? WHERE sequence=2",
                                   (changed(baseline[1], 1, b"x" * 32),))
            self.refuse(image, corrupt, pin, events[5], 100)

            small = CONFIG[:96] + struct.pack("<I", 1)
            small_db, pin = self.database(backend + "-one-record", baseline[:1], config=small)
            second = changed(baseline[0], 218, b"z" * 32)
            self.refuse(image, small_db, pin, second, config=small)
            big = CONFIG[:96] + struct.pack("<I", 4096)
            wide, pin = self.database(backend + "-wide-map", config=big)
            self.append(image, wide, pin, baseline[0], config=big, flags=((context["record"], 1),))
            # A physically valid, original-accepted journal beyond the snapshot
            # image's capacity must fail explicitly, never truncate its maps.
            bound = ((1 << 20) - 4096 - 172) // (48 + len(baseline[0]))
            many = [changed(baseline[0], 218, (i + 100).to_bytes(32, "little"))
                    for i in range(bound + 1)]
            huge, pin = self.database(backend + "-snapshot-capacity", many, config=big)
            head = physical(huge)[0]
            self.cold_state(huge, head[2], head[3], limit=4096)
            self.refuse(image, huge, pin, events[5], 102, config=big)
