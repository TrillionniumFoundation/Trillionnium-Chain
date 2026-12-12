"""One private native SQLite owner: raw journal replay, append and physical CAS."""
from contextlib import ExitStack, closing
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unittest

from hia.platform.generation_sqlite_owner_v2.build import LinkedOwner, ENTRY
from hia.platform.generation_sqlite_owner_v2.fixture_host import frame
from hia.platform.generation_sqlite_owner_v2.link_readback import Image, check_linked_provider
from hia.platform.task_kernel.readback_provider import Reader, check_provider, elf_object
from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.test_settlement_generation_event_root_v2 import NAMESPACE, original
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import PINS, expected as checkpoint_expected
from hia.tests.test_settlement_generation_replay_dispatch_v2 import (
    REFERENCE as DISPATCH_REFERENCE, changed, fixture, frame as projection, observe, statement_id,
)
from hia.tests.test_settlement_generation_replay_local_v2 import reference
from hia.tests.test_settlement_generation_sqlite_observation_v2 import (
    CONFIG, ROOT, provider_dependencies,
)
from hia.tests.test_task_operation_binding_v2 import execute

REFERENCE = Path(__file__).with_name("rust_generation_sqlite_owner_v2_reference.rs")
CANARY = b"\xa5" * 64


def cold_reference(folder):
    for source, digest in PINS.items():
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError("Original generation source changed")
    rustc, cargo = os.environ.get("TRNM_HIA_RUSTC", "rustc"), os.environ.get("TRNM_HIA_CARGO", "cargo")
    _, rows = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                package="trnm-service-settlement", execute=execute)
    [crate] = [row for row in rows if row["reason"] == "compiler-artifact"
               and row["target"]["name"] == "trnm_service_settlement" and not row["profile"]["test"]]
    [lib] = [Path(path) for path in crate["filenames"] if path.endswith(".rlib")]
    [sqlite] = [row for row in rows if row["reason"] == "build-script-executed"
                and row["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sqlite["linked_paths"]
    if sqlite["linked_libs"] != ["static=sqlite3"] or not native.startswith("native="):
        raise ValueError("Original cold owner did not use locked SQLite")
    binary = folder / "cold-original-owner"
    execute([rustc, "--edition=2024", "-Dwarnings", "--extern", f"trnm_service_settlement={lib}",
             "-L", f"dependency={lib.parent / 'deps'}", "-L", native, REFERENCE, "-o", binary])
    return binary


def root_after(journal, previous, sequence, event):
    return hashlib.sha256(NAMESPACE + journal + previous + struct.pack("<QQ", sequence, len(event))
                          + event).digest()


def physical(path):
    with closing(sqlite3.connect(path)) as connection:
        metadata = connection.execute(
            "SELECT journal,configuration,sequence,root FROM native_generation_meta_v2").fetchone()
        rows = connection.execute(
            "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence").fetchall()
    return metadata, rows


def install_history(path, journal, events, config=CONFIG):
    previous, rows = bytes(32), []
    for sequence, event in enumerate(events, 1):
        previous = root_after(journal, previous, sequence, event)
        rows.append((sequence, event, previous))
    with closing(sqlite3.connect(path)) as connection:
        with connection:
            connection.execute("DELETE FROM native_generation_events_v2")
            connection.executemany("INSERT INTO native_generation_events_v2 VALUES(?,?,?)", rows)
            connection.execute("UPDATE native_generation_meta_v2 SET configuration=?,sequence=?,root=?",
                               (config, len(rows), previous))
    return struct.pack("<Q", len(rows)) + previous


class GenerationSqliteOwnerV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stack = ExitStack()
        cls.addClassCleanup(cls.stack.close)
        cls.folder = Path(cls.stack.enter_context(tempfile.TemporaryDirectory(prefix="m12-sqlite-owner-"))).resolve()
        cls.journals = original(cls.folder)
        cls.cold = cold_reference(cls.folder)
        oracle_dir = cls.folder / "oracle"
        oracle_dir.mkdir()
        cls.oracle = reference(oracle_dir, adapter=DISPATCH_REFERENCE)
        dependency = provider_dependencies()
        cls.provider = cls.folder / "provider"
        clean = dict(os.environ)
        clean.pop("LD_LIBRARY_PATH", None)
        built = subprocess.run([sys.executable, "-B", "-m", "hia.platform.task_kernel.build_provider",
                                "--dependency", str(dependency), "--output", str(cls.provider)],
                               cwd=ROOT, env=clean, capture_output=True, timeout=120, check=True)
        if built.stderr or json.loads(built.stdout)["status"] != "PASS":
            raise ValueError("Clean actual provider build did not pass")
        reader = Reader()
        check_provider(reader.read, cls.provider, ROOT)
        cls.images = {backend: cls.stack.enter_context(LinkedOwner(backend, cls.provider))
                      for backend in ("selfhost", "direct")}
        cls.observed = {backend: cls.stack.enter_context(LinkedOwner(backend, cls.provider, observed=True))
                        for backend in ("selfhost", "direct")}
        cls.calls = 0
        print(json.dumps({"generation_owner": "actual_provider_and_four_linked_images",
                          "images": {name: image.artifact_sha256 for name, image in cls.images.items()},
                          "operations": {name: image.receipt["units"]["step"]["operations"]
                                         for name, image in cls.images.items()}}), flush=True)

    def database(self, label, history=(), *, config=CONFIG, journal_index=0):
        path = self.folder / (label + ".sqlite")
        shutil.copyfile(self.folder / f"events-{journal_index + 1}.sqlite", path)
        journal = self.journals[journal_index][0]
        install_history(path, journal, history, config)
        return path, journal

    def request(self, image, path, journal, event, config=CONFIG, *, raw=None, capacity=64):
        return {"directory": str(self.folder), "database": str(path),
                "image": [str(image.library), image.artifact_sha256], "capacity": capacity,
                "input": (frame(journal, config, event, path) if raw is None else raw).hex()}

    def invoke(self, image, path, journal, event, config=CONFIG, *, raw=None, capacity=64):
        message = self.request(image, path, journal, event, config, raw=raw, capacity=capacity)
        done = subprocess.run([sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v2.fixture_host"],
                              cwd=ROOT, input=json.dumps(message), text=True, capture_output=True,
                              timeout=45, check=True)
        self.assertEqual(done.stderr, "")
        type(self).calls += 1
        result = json.loads(done.stdout)
        result["output"] = bytes.fromhex(result["output"])
        return result

    def cold_state(self, path, count, root, flags=(), *, limit=16):
        args = [self.cold, path, str(limit), *(key.hex() for key, _ in flags)]
        actual = execute(args).stdout
        journal, config, _, _ = physical(path)[0]
        context = hashlib.sha512(b"TRNM/M12/full-generation-recovery/context/v3\0"
                                 + len(config).to_bytes(8, "big") + config + journal).digest()
        point = checkpoint_expected(context, count, root)
        # The original public recovery checkpoint has sequence=events+1 and a
        # SHA-512 root. It is distinct from the journal's (count, SHA-256 head).
        expected = (b"\0" + point[:8][::-1] + point[8:]
                    + b"".join(k + bytes([f]) for k, f in flags))
        self.assertEqual(actual, expected)

    def append(self, image, path, journal, event, *, config=CONFIG, flags=()):
        metadata, old_rows = physical(path)
        old_count, old_root = metadata[2:]
        expected_root = root_after(journal, old_root, old_count + 1, event)
        got = self.invoke(image, path, journal, event, config)
        self.assertEqual(got, {"status": 0, "output": struct.pack("<Q", old_count + 1)
                              + expected_root + CANARY[40:]})
        stored_meta, stored_rows = physical(path)
        self.assertEqual(stored_meta, (journal, config, old_count + 1, expected_root))
        self.assertEqual(stored_rows, old_rows + [(old_count + 1, event, expected_root)])
        self.cold_state(path, old_count + 1, expected_root, flags,
                        limit=struct.unpack_from("<I", config, 96)[0])

    def refuse(self, image, path, journal, event, status=101, *, config=CONFIG, raw=None, capacity=64):
        before = physical(path)
        got = self.invoke(image, path, journal, event, config, raw=raw, capacity=capacity)
        self.assertEqual(got, {"status": status, "output": CANARY})
        self.assertEqual(physical(path), before)

    def test_all_eight_events_replay_complete_original_histories(self):
        for index, (_, rows, _, _) in enumerate(self.journals):
            events, context = fixture(rows[0][1])
            events[:3] = [row[1] for row in rows]
            key = context["record"]
            for branch, tags, flags in (("payment", (0, 1, 2, 3, 6, 7), (1, 3, 7, 15, 79, 207)),
                                        ("failure", (0, 1, 2, 4, 5), (1, 3, 7, 23, 55)),
                                        ("cancel", (0, 5), (1, 33))):
                history = [events[tag] for tag in tags]
                original_results = observe(self.oracle, [projection(e, cfg=CONFIG[:96], cap=16)
                                                         for e in history], history=True)
                self.assertTrue(all(code == 0 for code, _ in original_results))
                for backend, image in self.images.items():
                    with self.subTest(journal=index, branch=branch, backend=backend):
                        path, journal = self.database(f"{backend}-{index}-{branch}", journal_index=index)
                        for event, bits in zip(history, flags, strict=True):
                            self.append(image, path, journal, event, flags=((key, bits),))
                        self.refuse(image, path, journal, history[-1])

    def test_multiple_records_task_and_operation_census(self):
        prepare = self.journals[0][1][0][1]
        def variants(task, operation):
            changed_prepare = changed(prepare, 218, bytes([task]) * 32)
            changed_prepare = changed(changed_prepare, 217 + 473, bytes([operation]) * 32)
            return fixture(changed_prepare)
        a, ac = variants(40, 70)
        b, bc = variants(41, 70)
        c, cc = variants(42, 72)
        history = [a[0], b[0], c[0], a[1], a[2], a[3], c[1], c[2], c[4], c[5]]
        original_results = observe(self.oracle, [projection(e, cfg=CONFIG[:96], cap=16)
                                                 for e in history], history=True)
        self.assertTrue(all(code == 0 for code, _ in original_results))
        for backend, image in self.images.items():
            with self.subTest(backend=backend):
                path, journal = self.database(backend + "-multiple")
                for event in history:
                    self.append(image, path, journal, event)
                self.refuse(image, path, journal, b[1])
                self.refuse(image, path, journal, changed(a[6], 249, ac["statement"][473:505]))
                self.refuse(image, path, journal, changed(a[6], 249, cc["statement"][473:505]))
                self.refuse(image, path, journal, a[0])
                same_task = changed(a[0], 217 + 473, b"t" * 32)
                self.refuse(image, path, journal, same_task)
                self.append(image, path, journal, a[6])
                self.append(image, path, journal, a[7], flags=((ac["record"], 207),
                                                            (bc["record"], 1), (cc["record"], 55)))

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

    def observed_call(self, backend, path, journal, event, *, kill=None, interleave=None):
        image = self.observed[backend]
        message = self.request(image, path, journal, event)
        trace_read, trace_write = os.pipe()
        gate_read, gate_write = os.pipe() if interleave else (None, None)
        env = dict(os.environ)
        env["TRNM_GPO_TRACE_FD"] = str(trace_write)
        for key in ("TRNM_GPO_KILL_PHASE", "TRNM_GPO_GATE_FD"):
            env.pop(key, None)
        if kill is not None:
            env["TRNM_GPO_KILL_PHASE"] = str(kill)
        if interleave:
            env["TRNM_GPO_GATE_FD"] = str(gate_read)
        passed = (trace_write,) if gate_read is None else (trace_write, gate_read)
        child = subprocess.Popen(
            [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v2.fixture_host"],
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
                    self.assertGreater(deadline, time.monotonic(), "Snapshot close was not observed")
                    ready, _, _ = select.select([trace_read], [], [], min(1, deadline - time.monotonic()))
                    if not ready:
                        self.assertIsNone(child.poll(), "Child exited before held-snapshot interleave")
                        continue
                    chunk = os.read(trace_read, 4096)
                    self.assertTrue(chunk, "Trace ended before its physical close")
                    transcript.extend(chunk)
                    complete = len(transcript) // 40 * 40
                    rows = list(struct.iter_unpack("<5Q", transcript[:complete]))
                    if (1, 23, 3, 24, 0) in rows:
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

    def test_actual_sigkill_before_and_after_commit_with_cold_retry(self):
        journal, rows, _, _ = self.journals[0]
        events = [row[1] for row in rows]
        key = statement_id(events[0][217:786])
        for backend in self.images:
            for phase in (20, 28, 32):
                with self.subTest(backend=backend, phase=phase):
                    path, _ = self.database(f"{backend}-sigkill-{phase}", events[:2])
                    code, output, trace = self.observed_call(backend, path, journal, events[2], kill=phase)
                    self.assertEqual((code, output), (-signal.SIGKILL, b""))
                    self.assertEqual(trace[-1], (2, phase, 7, 24, 101))
                    count = 3 if phase == 32 else 2
                    self.cold_state(path, count, rows[count - 1][2], ((key, 7 if count == 3 else 3),))
                    self.assertEqual(physical(path)[1], rows[:count])
                    if phase == 32:
                        self.refuse(self.images[backend], path, journal, events[2])
                    else:
                        self.append(self.images[backend], path, journal, events[2], flags=((key, 7),))

    def test_stale_snapshot_cas_and_actual_failed_commit_are_not_publication(self):
        journal, rows, _, _ = self.journals[0]
        events = [row[1] for row in rows]
        key = statement_id(events[0][217:786])
        for backend in self.images:
            with self.subTest(backend=backend):
                stale, _ = self.database(backend + "-stale-cas", events[:2])
                code, output, trace = self.observed_call(
                    backend, stale, journal, events[2],
                    interleave=lambda: install_history(stale, journal, events))
                self.assertEqual(code, 0)
                self.assertEqual(json.loads(output), {"status": 100, "output": CANARY.hex()})
                self.assertNotIn((2, 20, 7, 24, 101), trace)
                self.cold_state(stale, 3, rows[2][2], ((key, 7),))
                self.assertEqual(physical(stale)[1], rows)

                busy, _ = self.database(backend + "-commit-busy", events[:2])
                with closing(sqlite3.connect(busy)) as configuration:
                    self.assertEqual(configuration.execute("PRAGMA journal_mode=DELETE").fetchone(), ("delete",))
                reader = sqlite3.connect(busy)
                try:
                    reader.execute("BEGIN")
                    self.assertEqual(reader.execute("SELECT count(*) FROM native_generation_events_v2").fetchone(), (2,))
                    code, output, trace = self.observed_call(backend, busy, journal, events[2])
                    self.assertEqual(code, 0)
                    self.assertEqual(json.loads(output), {"status": 106, "output": CANARY.hex()})
                    self.assertIn((2, 32, 7, 24, 5), trace)
                    self.assertIn((2, 20, 7, 24, 101), trace)
                    self.assertIn((2, 28, 7, 24, 101), trace)
                finally:
                    reader.rollback()
                    reader.close()
                self.cold_state(busy, 2, rows[1][2], ((key, 3),))
                self.assertEqual(physical(busy)[1], rows[:2])
                self.append(self.images[backend], busy, journal, events[2], flags=((key, 7),))

    def test_static_provider_binding_rejects_instruction_and_call_substitution(self):
        provider = (self.provider / "provider.o").read_bytes()
        witness = (self.provider / "witness.o").read_bytes()
        sqlite = (self.provider / "sqlite.o").read_bytes()
        profile = elf_object(provider)
        for backend, image in self.images.items():
            raw = image.library.read_bytes()
            linked = Image(raw, 3)
            targets = check_linked_provider(raw, provider, witness, sqlite)
            self.assertEqual(targets, image.receipt["sqlite_direct_targets"])
            def mutate(address, value):
                [section] = [s for s in linked.sections if s[1] == 1 and s[2] & 4
                             and s[3] <= address and address + len(value) <= s[3] + s[5]]
                offset = section[4] + address - section[3]
                return raw[:offset] + value + raw[offset + len(value):]
            for name in ("trnm_task_provider", "trnm_io_witness_layout", targets[0]):
                with self.subTest(backend=backend, mutation=name):
                    address = linked.function(name)[1]
                    byte = linked.extract(address, 1)
                    with self.assertRaises(ValueError):
                        check_linked_provider(mutate(address, bytes([byte[0] ^ 1])), provider, witness, sqlite)
            offset, target = next((offset, target) for offset, target in profile["relocations"]
                                  if target in targets)
            name, (start, _size) = next((name, pos) for name, pos in profile["functions"].items()
                                      if pos[0] <= offset < pos[0] + pos[1])
            site = linked.function(name)[1] + offset - start
            replacement = next(name for name in targets if name != target)
            wrong = struct.pack("<i", linked.function(replacement)[1] - site - 4)
            with self.assertRaisesRegex(ValueError, "another SQLite function"):
                check_linked_provider(mutate(site, wrong), provider, witness, sqlite)
