"""Complete automatic new-record values, native backends and actual Rust.

Real-clock observations preserve the exact original selected branch. Arbitrary
u128 timestamps use a separately labeled value boundary. Ordinary owned large
spans do not widen the stock Direct fixture. Commands are compared, not run.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.tests.native_support import NativeModule
from hia.tests.test_worker_commitment_hash import run_retained, save
from hia.tests.test_worker_workflow_templates import expected as template
from hia.tests.worker_automatic_submission_record_original import (
    PINS, FRAGMENTS, compile_original, fixture_source, verify_original_current,
    CURRENT_READERS, CURRENT_PROFILE, current_graph)
from hia.tools.generate_worker_automatic_submission_record import ALIASES, generate

SOURCE = ROOT / "hia/src/worker_agent/automatic_submission_record.hepta"
MAX, LIMIT, U128 = (1 << 64) - 1, 64 << 20, (1 << 128) - 1
WORKER, RESULT, SALT = b"worker", b"aB" * 32, b"Cd" * 32
FILL, SCRATCH = b"\xa7", b"\x81"


def digest(raw):
    return sha256(raw).hexdigest()


def commitment(task, worker, result, salt):
    return sha256(str(task).encode() + b"|" + result + b"|" + salt + b"|" + worker).hexdigest().encode()


def frame(task=7, timestamp=0, initial=0, worker=WORKER, result=RESULT, salt=SALT, *, prepared=None):
    prepared = commitment(task, worker, result, salt) if prepared is None else prepared
    if len(prepared) != 64:
        raise ValueError("Private prepared commitment is exactly 64 bytes")
    return (b"WANSUB01" + struct.pack("<Q", task) + timestamp.to_bytes(16, "little")
            + struct.pack("<4Q", initial, len(worker), len(result), len(salt))
            + prepared + worker + result + salt)


def encoded(task, timestamp, worker, result, salt):
    commit = commitment(task, worker, result, salt)
    value = {"ts_unix_ms": timestamp, "task_id": task, "worker": worker.decode(), "nonce": task,
             "commit_hash": commit.decode(), "result_hash": result.decode(), "salt_hex": salt.decode(),
             "commit_cmd": template(1, task, task, worker, commit)[8:].decode(),
             "reveal_cmd": template(2, task, 0, result, salt)[8:].decode()}
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def wrapped(body):
    return b"WJLOGJ01" + struct.pack("<Q", len(body)) + body


def row(label, *, task=7, timestamp=0, initial=0, worker=WORKER, result=RESULT, salt=SALT,
        prepared=None, status=None):
    if status is None:
        status = (1 if not 1 <= len(worker) <= 4096 else
                  2 if len(result) != 64 or any(b not in b"0123456789abcdefABCDEF" for b in result) else
                  3 if len(salt) != 64 or any(b not in b"0123456789abcdefABCDEF" for b in salt) else 0)
        if not status and prepared not in (None, commitment(task, worker, result, salt)):
            status = 5
        if not status and initial + len(encoded(task, timestamp, worker, result, salt)) + 1 > LIMIT:
            status = 4
    body = encoded(task, timestamp, worker, result, salt) if status in (0, 4) else b""
    return {"label": label, "task": task, "timestamp": timestamp, "initial": initial,
            "worker": worker, "result": result, "salt": salt,
            "raw": frame(task, timestamp, initial, worker, result, salt, prepared=prepared),
            "status": status, "body": body}


def vectors():
    rows = [row("base")]
    tasks = sorted({0, 1, MAX, 1 << 63, (1 << 63) - 1, 1 << 32, (1 << 32) - 1,
                    *(v for k in range(1, 20) for v in (10 ** k - 1, 10 ** k, 10 ** k + 1))})
    times = sorted({0, 1, U128, 1 << 127, (1 << 127) - 1, 1 << 64, MAX,
                    *(v for k in range(1, 39) for v in (10 ** k - 1, 10 ** k, 10 ** k + 1))})
    for i, task in enumerate(tasks):
        rows.append(row("task-" + str(task), task=task, timestamp=times[i % len(times)]))
    for stamp in times:
        rows.append(row("timestamp-" + str(stamp), task=MAX, timestamp=stamp))
    workers = [bytes([v]) for v in range(128)]
    workers += [chr(cp).encode() for cp in (0x80, 0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff)]
    workers += [b"a" * 4096, b"'" * 4096, b"\0" * 4096, b"\\" * 4096,
                "界".encode() * 1365 + b"x", "a🙂e\u0301é'\n".encode(), b" \t\r\n\0'\\\"|"]
    for i, worker in enumerate(workers):
        rows.append(row("worker-" + str(i), task=tasks[i % len(tasks)], timestamp=times[i % len(times)], worker=worker))
    rng = random.Random(0x57414E31)
    alphabet = "aAz09|'\0\\\r\n中🙂e\u0301"
    for i in range(48):
        worker = "".join(rng.choice(alphabet) for _ in range(rng.randrange(1, 120))).encode()
        result = bytes(rng.choice(b"0123456789abcdefABCDEF") for _ in range(64))
        salt = bytes(rng.choice(b"0123456789abcdefABCDEF") for _ in range(64))
        rows.append(row("seeded-" + str(i), task=rng.getrandbits(64), timestamp=rng.getrandbits(128),
                        worker=worker, result=result, salt=salt))
    for worker in (b"", b"x" * 4097, "界".encode() * 1366):
        rows.append(row("worker-length-" + str(len(worker)), worker=worker))
        rows.append(row("worker-first-" + str(len(worker)), worker=worker, result=b"", salt=b"", initial=LIMIT))
    for field in ("result", "salt"):
        for value in (b"", b"a" * 63, b"a" * 65, b"G" * 64, b"g" + b"a" * 63,
                      b"\0" + b"a" * 63, b"\n" + b"a" * 63, b"\xc3\xa9" + b"a" * 62):
            rows.append(row(field + "-invalid-" + str(len(rows)), **{field: value}))
    rows.append(row("result-before-salt", result=b"", salt=b"", initial=LIMIT))
    return rows


def original_observations(raw, count):
    rows, at = [], 0
    for _ in range(count):
        if raw[at:at + 8] != b"WANOBS01" or len(raw) - at < 112:
            raise ValueError("Incomplete actual original observation")
        status, initial, low, high, size = struct.unpack_from("<5Q", raw, at + 8)
        commit = raw[at + 48:at + 112]
        body = raw[at + 112:at + 112 + size]
        if len(body) != size or status not in range(5):
            raise ValueError("Invalid actual original frame")
        rows.append({"status": status, "initial": initial, "timestamp": low | high << 64,
                     "commitment": commit, "body": body})
        at += 112 + size
    if at != len(raw):
        raise ValueError("Trailing original observation bytes")
    return rows


def large_row(label):
    if label == "full-worker-refusal":
        return row(label, worker=b"a" * LIMIT)
    if label == "over-full-worker-refusal":
        return row(label, worker=b"a" * (LIMIT + 1))
    if label == "full-result-refusal":
        return row(label, result=b"a" * LIMIT)
    if label in ("full-output-tail", "exact-journal-boundary", "over-journal-boundary"):
        value = row(label, task=MAX, timestamp=U128, worker=b"\0'" * 2048)
        if label != "full-output-tail":
            value = row(label, task=MAX, timestamp=U128, worker=b"\0'" * 2048,
                        initial=LIMIT - len(value["body"]) - (1 if label == "exact-journal-boundary" else 0))
        return value
    raise ValueError("Unknown owned domain case")


def large_worker():
    import ctypes
    import fcntl
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    request = json.load(sys.stdin)
    path = Path(request["library"])
    artifact = path.read_bytes()
    if digest(artifact) != request["sha256"]:
        raise AssertionError("Native new-record artifact changed")
    fd = os.memfd_create("trnm-automatic-record-" + request["sha256"], os.MFD_ALLOW_SEALING)
    at = 0
    while at < len(artifact):
        wrote = os.write(fd, artifact[at:])
        if wrote <= 0:
            raise OSError("Short native artifact capture")
        at += wrote
    os.fchmod(fd, 0o500)
    fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
    library = ctypes.CDLL("/proc/self/fd/" + str(fd))
    function = library.f0
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    item = large_row(request["case"])
    raw = item["raw"]
    supplied = ctypes.create_string_buffer(raw, len(raw))
    size = LIMIT + 17 if request["case"] == "full-output-tail" else len(item["body"]) + 47
    out = ctypes.create_string_buffer(FILL * size, size)
    work = ctypes.create_string_buffer(SCRATCH * 31, 31)
    started = time.monotonic()
    status = function(supplied, len(raw), out, size, work, 31)
    elapsed = time.monotonic() - started
    want = wrapped(item["body"]) if status == 0 else b""
    if (status != item["status"] or supplied.raw != raw or work.raw != SCRATCH * 31
            or out.raw != want + FILL * (size - len(want)) or digest(path.read_bytes()) != request["sha256"]):
        raise AssertionError(("Complete owned new-record observation differs", request["case"], status))
    print(json.dumps({"case": request["case"], "status": status, "input_bytes": len(raw), "input_sha256": digest(raw),
                      "output_bytes": size, "output_sha256": digest(out.raw), "json_bytes": len(item["body"]),
                      "json_sha256": digest(item["body"]), "seconds": elapsed,
                      "owned_input_output_tail_and_scratch_preserved": True}))


class WorkerAutomaticSubmissionRecord(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retained = os.environ.get("HIA_WORKER_AUTOMATIC_RECORD_EVIDENCE")
        if retained:
            cls.directory = Path(retained)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-automatic-record-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory = Path(cls.temporary.name)
        paths = [SOURCE, Path(__file__), ROOT / "hia/src/worker_agent/automatic_submission_record.md",
                 ROOT / "hia/tools/generate_worker_automatic_submission_record.py",
                 ROOT / "hia/tests/worker_automatic_submission_record_original.py",
                 ROOT / "hia/tests/worker_automatic_submission_replay_original.py",
                 ROOT / "hia/tools/generate_worker_automatic_submission_replay.py",
                 ROOT / "hia/tools/generate_worker_commitment_hash.py", ROOT / "hia/tools/toolchain.py",
                 ROOT / "hia/tools/ml_dsa_original.py", ROOT / "hia/tests/native_support.py",
                 ROOT / "hia/tests/test_worker_commitment_hash.py", ROOT / "hia/tests/test_worker_workflow_templates.py",
                 ROOT / "hia/tests/test_worker_audit_active_scope.py", ROOT / "hia/tests/test_worker_audit_report.py",
                 ROOT / "hia/tests/test_worker_audit_text.py", ROOT / "hia/tests/original_locked_graph.py",
                 ROOT / "hia/components.json", ROOT / "hia/toolchain.lock.json", ROOT / "rust-toolchain.toml",
                 ROOT / "trillionnium/Cargo.toml", ROOT / "trillionnium/Cargo.lock",
                 ROOT / "trillionnium/crates/trnm-worker-agent/Cargo.toml", *(ROOT / path for path in PINS)]
        current = current_graph.capture(ROOT, CURRENT_PROFILE, CURRENT_READERS)
        paths.extend(ROOT / name for name in current["source_inputs"])
        cls.source_before = {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in paths}
        cls.rows, cls.modules, cls.observations, cls.large = vectors(), {}, [], {}
        cls.original = None
        for backend in ("direct", "selfhost"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.modules[backend] = module
            shutil.copyfile(module.library, cls.directory / (backend + ".so"))
            save(cls.directory / (backend + "-receipt.json"), module.receipt)
            save(cls.directory / (backend + "-core.json"), module.document)
            for item in module.receipt["chain_migration"]["inputs"]:
                name = "hia/" + item["path"]
                if name in cls.source_before and cls.source_before[name] != item["sha256"]:
                    raise AssertionError("New-record source changed before native build: " + name)
                cls.source_before.setdefault(name, item["sha256"])
        save(cls.directory / "source-before.json", cls.source_before)

    @classmethod
    def tearDownClass(cls):
        after = {name: digest((ROOT / name).read_bytes()) for name in cls.source_before}
        save(cls.directory / "source-after.json", after)
        save(cls.directory / "observations.json", {"cases": cls.observations, "large": list(cls.large.values()),
             "schema": "trnm.worker-automatic-record-observations.v2",
             "current_reference": current_graph.capture(ROOT, CURRENT_PROFILE, CURRENT_READERS),
             "source_unchanged": after == cls.source_before, "timestamp_supplied_value_kernel": True,
             "complete_original_function_qualified": False, "private_filesystem_owner_qualified": False,
             "whole_worker_native": False, "production_activation": False})
        if after != cls.source_before:
            raise AssertionError("New-record qualification source interval changed")

    def check_rows(self, rows, group):
        for backend, module in self.modules.items():
            for start in range(0, len(rows), 16):
                chunk = rows[start:start + 16]
                calls = [("f0", [item["raw"], FILL * (len(item["body"]) + 16 + i % 17), SCRATCH * 31])
                         for i, item in enumerate(chunk)]
                for item, call, observed in zip(chunk, calls, module.call_many(calls, timeout=60), strict=True):
                    with self.subTest(group=group, backend=backend, case=item["label"]):
                        answer = observed.require_returned()
                        self.assertEqual(answer.value, item["status"])
                        body = wrapped(item["body"]) if item["status"] == 0 else b""
                        self.assertEqual(answer.arguments, [item["raw"], body + FILL * (len(call[1][1]) - len(body)), call[1][2]])
                        self.observations.append({"group": group, "backend": backend, "case": item["label"],
                             "input_sha256": digest(item["raw"]), "status": item["status"],
                             "output_hex": answer.arguments[1].hex(), "complete_bytes_and_tails": True})

    def original_binary(self):
        if type(self).original is None:
            type(self).original = compile_original(self.directory / "original")
            checked = verify_original_current(self.directory / "original")
            self.assertFalse(checked["native_code_executed_by_readback"])
            save(self.directory / "original-readback.json", checked)
        return type(self).original

    def observe_original(self, rows, label, *, real):
        binary = self.original_binary()
        raw, error = run_retained(self.directory, label,
            [binary, "--real-clock" if real else "--timestamp-value", self.directory / (label + ".metadata-file")],
            data=b"".join(item["raw"] for item in rows), timeout=60)
        self.assertFalse(error)
        observations = original_observations(raw, len(rows))
        adapted = []
        for item, result in zip(rows, observations, strict=True):
            self.assertEqual(result["initial"], item["initial"])
            values = (item["task"], result["timestamp"], item["initial"], item["worker"], item["result"], item["salt"])
            bound = commitment(item["task"], item["worker"], item["result"], item["salt"])
            if result["status"] in (0, 4):
                self.assertEqual(result["commitment"], bound)
                self.assertEqual(result["body"], encoded(item["task"], result["timestamp"], item["worker"], item["result"], item["salt"]))
                if not real:
                    self.assertEqual(result["timestamp"], item["timestamp"])
            else:
                self.assertEqual(result["body"], b"")
                self.assertEqual(result["commitment"], b"\0" * 64)
            adapted.append({**item, "raw": frame(*values, prepared=bound), "timestamp": result["timestamp"],
                            "status": result["status"], "body": result["body"]})
        return adapted, observations

    def test_generated_sources_and_exact_original_boundaries(self):
        self.assertEqual(SOURCE.read_text(), generate())
        for path, name, pin in ALIASES:
            raw = (ROOT / "hia" / path).read_bytes()
            self.assertEqual(digest(raw), pin)
            original, = re.findall(rb"(?ms)^fn f0\([^\n]*\n.*?^end(?:\n|$)", raw)
            alias, = re.findall(rb"(?ms)^fn " + name.encode() + rb"\([^\n]*\n.*?^end(?:\n|$)", SOURCE.read_bytes())
            self.assertEqual(alias.replace(b"fn " + name.encode() + b"(", b"fn f0(", 1), original)
        driver, fragments = fixture_source()
        for name, expected in FRAGMENTS.items():
            self.assertEqual((len(fragments[name]), digest(fragments[name])), expected)
        self.assertEqual(driver.count(fragments["now_ms"]), 1)
        self.assertEqual(driver.count(fragments["new_record_construction"]), 1)
        self.assertEqual(driver.count(fragments["late_capacity"]), 2)
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            for name in PINS:
                destination = base / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((ROOT / name).read_bytes())
            self.assertEqual(fixture_source(base), (driver, fragments))
            for name in PINS:
                path = base / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                with self.assertRaisesRegex(ValueError, "Exact original source differs"):
                    fixture_source(base)
                path.write_bytes(original)
        for backend, module in self.modules.items():
            self.assertEqual(module.receipt["chain_migration"]["backend"], backend)
            self.assertEqual(module.receipt["chain_migration"]["source_sha256"], digest(SOURCE.read_bytes()))
            self.assertEqual(module.receipt["chain_migration"]["toolchain_revision"], "f33d8da316de8fdf27b504371f1a5310997ff548")

        # Source/evidence controls retain all original method bodies and case budgets.
        self.original_binary()
        retained = json.loads((self.directory / "original/receipt.json").read_bytes())
        legacy = json.loads(json.dumps(retained))
        legacy["schema"] = "trnm.worker-automatic-record-original.v1"
        with self.assertRaisesRegex(ValueError, "namespace"):
            verify_original_current(self.directory / "original", override=legacy)
        missing = {key: value for key, value in retained.items() if key != "current_reference"}
        with self.assertRaisesRegex(ValueError, "source/profile"):
            verify_original_current(self.directory / "original", override=missing)
        stale = json.loads(json.dumps(retained))
        stale["current_reference"]["workspace_lock_profile"]["crates"]["serde_json"]["version"] = "1.0.149"
        with self.assertRaisesRegex(ValueError, "source/profile"):
            verify_original_current(self.directory / "original", override=stale)
        expanded = json.loads(json.dumps(retained))
        expanded["complete_original_function_qualified"] = True
        with self.assertRaisesRegex(ValueError, "scope expanded"):
            verify_original_current(self.directory / "original", override=expanded)
        boolean_exit = json.loads(json.dumps(retained))
        boolean_exit["commands"]["build"]["exit_code"] = False
        with self.assertRaisesRegex(ValueError, "command receipt"):
            verify_original_current(self.directory / "original", override=boolean_exit)
        timeout = json.loads(json.dumps(retained))
        timeout["commands"]["build"]["timed_out"] = True
        with self.assertRaisesRegex(ValueError, "command receipt"):
            verify_original_current(self.directory / "original", override=timeout)

    def test_complete_u64_u128_utf8_templates_and_json(self):
        self.check_rows(self.rows, "ordinary")
        self.assertEqual({item["status"] for item in self.rows}, {0, 1, 2, 3})

    def test_atomic_transport_binding_and_output_capacity(self):
        valid = row("valid", task=MAX, timestamp=U128)
        malformed = [valid["raw"][:n] for n in range(len(valid["raw"]))]
        malformed += [valid["raw"] + b"\0", b"badmagic" + valid["raw"][8:]]
        for at in (40, 48, 56):
            for value in (MAX, 1 << 63, 0, 999):
                if value != struct.unpack_from("<Q", valid["raw"], at)[0]:
                    malformed.append(valid["raw"][:at] + struct.pack("<Q", value) + valid["raw"][at + 8:])
        for value in (b"\x80", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xf0\x9f\x99"):
            for key in ("worker", "result", "salt"):
                malformed.append(frame(**{key: value}))
        cases = [(raw, 73, 31, 100, b"") for raw in malformed]
        for at in (8, 64, 95, 127, 128):
            raw = bytearray(valid["raw"])
            raw[at] ^= 1
            cases.append((bytes(raw), 73, 31, 5, b""))
        required = len(valid["body"]) + 16
        cases += [(valid["raw"], size, 31, 102, b"") for size in (0, 1, 15, required - 1)]
        cases += [(valid["raw"], required, size, 0, wrapped(valid["body"])) for size in (0, 1, 31)]
        cases += [(frame(worker=b"", result=b"", salt=b"", prepared=b"!" * 64), 0, 0, 1, b""),
                  (frame(initial=LIMIT), 0, 0, 4, b""),
                  (frame(initial=MAX), 0, 0, 4, b""),
                  (frame(initial=LIMIT, prepared=b"!" * 64), 0, 0, 5, b"")]
        for backend, module in self.modules.items():
            for start in range(0, len(cases), 24):
                chunk = cases[start:start + 24]
                calls = [("f0", [raw, FILL * capacity, SCRATCH * scratch]) for raw, capacity, scratch, _, _ in chunk]
                for case, call, observed in zip(chunk, calls, module.call_many(calls, timeout=60), strict=True):
                    raw, capacity, scratch, status, body = case
                    answer = observed.require_returned()
                    self.assertEqual(answer.value, status)
                    self.assertEqual(answer.arguments, [raw, body + FILL * (capacity - len(body)), call[1][2]])
                    self.observations.append({"group": "private-transport", "backend": backend,
                         "input_sha256": digest(raw), "capacity": capacity, "scratch": scratch, "status": status})

    def test_full_journal_capacity_and_checked_addition(self):
        rows = []
        for stamp in (0, MAX, 1 << 64, U128):
            for worker in (WORKER, b"'" * 4096, b"\0" * 4096):
                base = row("measure", timestamp=stamp, task=MAX, worker=worker)
                exact = LIMIT - len(base["body"]) - 1
                for initial in (0, exact - 1, exact, exact + 1, LIMIT, LIMIT + 1, 1 << 63, MAX):
                    rows.append(row("capacity-" + str(len(rows)), timestamp=stamp, task=MAX, worker=worker, initial=initial))
        self.check_rows(rows, "late-capacity")
        points = sorted({0, 1, LIMIT - 1, LIMIT, LIMIT + 1, (1 << 63) - 1, 1 << 63, MAX - 1, MAX})
        cases = [(initial, encoded_size) for initial in points for encoded_size in points]
        direct = self.modules["direct"]
        answers = direct.call_many([("wan_capacity", list(values)) for values in cases], timeout=60)
        for values, answer in zip(cases, answers, strict=True):
            self.assertEqual(answer.require_returned().value, 0 if sum(values) + 1 <= LIMIT else 4)
        self.observations.append({"group": "direct-full-u64-checked-capacity", "cases": len(cases)})

    def test_actual_original_real_clock_new_record_branch(self):
        rows = self.rows + [row("real-full-capacity", initial=LIMIT)]
        adapted, observed = self.observe_original(rows, "real-clock-all", real=True)
        self.check_rows(adapted, "actual-original-real-clock")
        self.assertTrue(all(item["timestamp"] > 0 for item in observed if item["status"] in (0, 4)))

    def test_actual_original_explicit_u128_value_boundary(self):
        rows = self.rows[:]
        for stamp in (0, MAX, 1 << 64, U128):
            base = row("bound", task=MAX, timestamp=stamp, worker=b"\0'" * 2048)
            for delta in (-1, 0, 1):
                rows.append(row("exact-value-boundary-" + str(len(rows)), task=MAX, timestamp=stamp,
                                worker=b"\0'" * 2048, initial=LIMIT - len(base["body"]) - 1 + delta))
        adapted, _ = self.observe_original(rows, "timestamp-value-all", real=False)
        self.check_rows(adapted, "actual-original-explicit-timestamp")

    def test_actual_owned_full_spans_and_original_refusals(self):
        labels = ("full-worker-refusal", "over-full-worker-refusal", "full-result-refusal",
                  "full-output-tail", "exact-journal-boundary", "over-journal-boundary")
        module = self.modules["selfhost"]
        for label in labels:
            request = json.dumps({"library": str(module.library), "sha256": module.artifact_sha256, "case": label}).encode()
            raw, error = run_retained(self.directory, "native-owned-" + label,
                [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--large-worker"], data=request, timeout=60)
            self.assertFalse(error)
            observed = json.loads(raw)
            self.large[label] = observed
            item = large_row(label)
            _, original = self.observe_original([item], "original-owned-" + label, real=False)
            self.assertEqual(original[0]["status"], observed["status"])
            self.assertEqual(digest(original[0]["body"]), observed["json_sha256"])
            self.assertEqual(len(item["raw"]), observed["input_bytes"])
            del item
        self.assertGreater(self.large["over-full-worker-refusal"]["input_bytes"], LIMIT)
        self.assertGreater(self.large["full-output-tail"]["output_bytes"], LIMIT)


if __name__ == "__main__":
    if sys.argv[1:] == ["--large-worker"]:
        large_worker()
    else:
        unittest.main()
