"""Private complete replay decisions from genuine HIA and an exact Rust prefix.

The default suite requires the actual pinned Rust original. Large observations
use owned live allocations and preserve the stock Direct fixture's span limit.
The displayed commit/reveal command strings are compared, never executed.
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
from hia.tests.worker_automatic_submission_replay_original import (
    PINS, compile_original, fixture_source, verify_original_current, CURRENT_READERS, current_graph)
from hia.tools.generate_worker_automatic_submission_replay import ALIASES, generate, generation_aliases

SOURCE = ROOT / "hia/src/worker_agent/automatic_submission_replay.hepta"
MAX, LIMIT = (1 << 64) - 1, 64 << 20
WORKER, RESULT, PROPOSED, RETAINED = b"worker", b"ab" * 32, b"12" * 32, b"CD" * 32
FILL, SCRATCH = b"\xa7", b"\x81"
LARGE = ("complete-64m-retained", "over-64m", "over-64m-worker-first",
         "100001-records", "100001-records-late-bad", "full-64m-utf8-precedes-identity")


def digest(raw):
    return sha256(raw).hexdigest()


def frame(task, worker, result, proposed, history):
    return b"WARPQ001" + struct.pack("<5Q", task, len(worker), len(result), len(proposed), len(history)) + worker + result + proposed + history


def decision(salt):
    return b"WARPD001" + struct.pack("<Q", salt is not None) + (b"\0" * 64 if salt is None else salt)


def record(task=7, worker=WORKER, result=RESULT, salt=RETAINED, *, timestamp=(1 << 128) - 1):
    commitment = sha256(str(task).encode() + b"|" + result + b"|" + salt + b"|" + worker).hexdigest()
    return {"ts_unix_ms": timestamp, "task_id": task, "worker": worker.decode(), "nonce": task,
            "commit_hash": commitment, "result_hash": result.decode(), "salt_hex": salt.decode(),
            "commit_cmd": template(1, task, task, worker, commitment.encode())[8:].decode(),
            "reveal_cmd": template(2, task, 0, result, salt)[8:].decode()}


def line(value, *, sequence=False):
    if sequence:
        value = list(value.values())
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"


def case(label, history=b"", status=0, salt=None, *, task=7, worker=WORKER, result=RESULT, proposed=PROPOSED):
    return {"label": label, "raw": frame(task, worker, result, proposed, history), "status": status,
            "salt": salt, "history_bytes": len(history), "history_lines": history.count(b"\n")}


def vectors():
    rows = [case("empty")]
    def add(label, history=b"", status=0, salt=None, **arguments):
        rows.append(case(label, history, status, salt, **arguments))
    base = record()
    single = line(base)
    foreign = {key: value for key, value in base.items()}
    foreign.update(task_id=99, worker="", nonce=None, commit_hash="not hex", result_hash="",
                   salt_hex="", commit_cmd="", reveal_cmd="")
    unrelated = line(foreign)
    add("retained", single, salt=RETAINED)
    add("unrelated-fields-not-selected", unrelated)
    add("all-matching-positions", unrelated + single + unrelated, salt=RETAINED)
    add("duplicate", single + single, salt=RETAINED)
    another_time = {**base, "ts_unix_ms": 0}
    add("duplicate-different-timestamp", single + line(another_time), salt=RETAINED)
    add("duplicate-conflict", single + line(record(salt=PROPOSED)), 11)
    add("duplicate-conflict-later", unrelated + single + unrelated + line(record(salt=PROPOSED)), 11)
    add("sequence-record", line(base, sequence=True), salt=RETAINED)
    add("sequence-unrelated", line(foreign, sequence=True))
    add("crlf", single[:-1] + b"\r\n", salt=RETAINED)
    add("json-whitespace", b" \t" + single[:-1] + b" \t\r\n", salt=RETAINED)
    add("double-cr-is-json-whitespace", single[:-1] + b"\r\r\n", salt=RETAINED)
    for history, status in ((b"\n", 7), (b"\r\n", 7), (b"\r\r\n", 8),
                            (b" \t\n", 8), (b"\0\n", 8), (single[:-1], 5),
                            (single + b"\n", 7), (b"null\n", 8), (b"{}\n", 8),
                            (single + b"{bad}\n", 8), (single + b"\xff\n", 6),
                            (single + b"\xff", 5)):
        add("line-domain-" + str(len(rows)), history, status)
    for field in ("worker", "result_hash"):
        changed = {**base, field: "different"}
        add("identity-" + field, line(changed), 9)
        add("identity-before-tamper-" + field, line({**changed, "commit_cmd": "bad"}), 9)
        add("late-identity-" + field, single + line(changed), 9)
    for field, values in {
            "nonce": (None, 0, MAX), "commit_hash": ("", "f" * 64, base["commit_hash"].upper()),
            "salt_hex": ("", "z" * 64, "c" * 63, "c" * 65),
            "commit_cmd": ("", base["commit_cmd"] + " ", base["commit_cmd"][:-1]),
            "reveal_cmd": ("", base["reveal_cmd"] + "\0", base["reveal_cmd"][:-1]),
    }.items():
        for index, value in enumerate(values):
            changed = {**base, field: value}
            add(f"tamper-{field}-{index}", line(changed), 10)
            add(f"late-tamper-{field}-{index}", single + line(changed), 10)
    for salt in (b"", b"z" * 64, b"c" * 63, b"c" * 65):
        add("commands-correct-salt-invalid-" + str(len(rows)), line(record(salt=salt)), 10)
    other_hash = "0" * 64
    changed = {**base, "commit_hash": other_hash,
               "commit_cmd": template(1, 7, 7, WORKER, other_hash.encode())[8:].decode()}
    add("matching-template-but-wrong-commitment", line(changed), 10)
    for field in base:
        changed = dict(base)
        del changed[field]
        add("missing-" + field, line(changed), 10 if field == "nonce" else 8)
        foreign_changed = {**changed, "task_id": 99}
        if field != "task_id":
            add("unrelated-missing-" + field, line(foreign_changed), 0 if field == "nonce" else 8)
    for field in base:
        for value in ([], {}, True):
            add("bad-typed-" + field + "-" + str(len(rows)), line({**foreign, field: value}), 8)
    for field in ("task_id", "nonce"):
        for value in (-1, 1 << 64, 0.5, "7"):
            add("u64-domain-" + field + "-" + str(len(rows)), line({**base, field: value}), 8)
    for value in (-1, 1 << 128, 0.5, "0"):
        add("u128-domain-" + str(len(rows)), line({**foreign, "ts_unix_ms": value}), 8)
    for field in base:
        duplicate = b"{" + json.dumps(field).encode() + b":" + json.dumps(base[field]).encode() + b"," + single[1:]
        add("duplicate-key-" + field, duplicate, 8)
    add("unknown-deep-value", single[:-2] + b',"extra":' + b"[" * 1024 + b"0" + b"]" * 1024 + b"}\n", salt=RETAINED)
    add("unknown-duplicate-keys", single[:-2] + b',"extra":{},"extra":[null,true,0]}\n', salt=RETAINED)
    add("unknown-invalid-value-late", single + unrelated[:-2] + b',"extra":[}\n', 8)
    add("late-utf8-precedes-identity", line({**base, "worker": "wrong"}) + b"\xff\n", 6)
    add("late-empty-after-conflict-keeps-order", line({**base, "worker": "wrong"}) + b"\n", 9)
    add("earlier-json-error-precedes-identity", b"{}\n" + line({**base, "worker": "wrong"}), 8)
    tasks = (0, 1, 9, 10, 99, 100, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, MAX)
    workers = [bytes([value]) for value in range(128)]
    workers += ["工🙂e\u0301é".encode(), b" \0'\r\n\\", b"'" * 4096,
                b"a" * 4096, "界".encode() * 1365 + b"x"]
    for index, worker in enumerate(workers):
        task = tasks[index % len(tasks)]
        selected = RETAINED if index % 2 else b"ab" * 32
        result = RESULT if index % 3 else b"EF" * 32
        add("worker-bytes-" + str(index), line(record(task, worker, result, selected)), salt=selected,
            task=task, worker=worker, result=result)
    for task in tasks:
        add("full-u64-" + str(task), line(record(task)), salt=RETAINED, task=task)
    rng = random.Random(0x57415250)
    alphabet = "aZ09_|'\0\\\n中🙂e\u0301"
    for index in range(48):
        worker = "".join(rng.choice(alphabet) for _ in range(rng.randrange(1, 50))).encode()
        task = rng.getrandbits(64)
        salt = bytes(rng.choice(b"0123456789abcdefABCDEF") for _ in range(64))
        first = record(task, worker, RESULT, salt)
        add("seeded-" + str(index), unrelated + line(first) + line(first), salt=salt, task=task, worker=worker)
    for worker in (b"", b"a" * 4097, "界".encode() * 1366):
        add("worker-length-" + str(len(worker)), worker=worker, status=1)
        add("worker-first-" + str(len(worker)), b"bad", 1, worker=worker, result=b"", proposed=b"")
    for argument in ("result", "proposed"):
        for size in (0, 1, 63, 65, 4097):
            add(argument + "-length-" + str(size), status=2 if argument == "result" else 3,
                **{argument: b"a" * size})
        for value in (b"g", b" ", b"\0", b"\n", b"/", b"G", "é".encode()):
            supplied = value + b"a" * (64 - len(value))
            add(argument + "-hex-" + str(len(rows)), b"bad", 2 if argument == "result" else 3,
                **{argument: supplied})
    add("result-before-salt", b"bad", 2, result=b"bad", proposed=b"bad")
    add("salt-before-history", b"bad", 3, proposed=b"bad")
    return rows


def large_case(label):
    if label in ("complete-64m-retained", "full-64m-utf8-precedes-identity"):
        first = line(record() if label == "complete-64m-retained" else {**record(), "worker": "wrong"})
        prefix = b'{"ts_unix_ms":0,"task_id":99,"worker":"","nonce":null,"commit_hash":"","result_hash":"","salt_hex":"","commit_cmd":"","reveal_cmd":"","padding":"'
        tail = b'"}\n'
        padding = LIMIT - len(first) - len(prefix) - len(tail)
        history = first + prefix + b"x" * padding + tail
        if label != "complete-64m-retained":
            history = history[:-4] + b"\xff" + history[-3:]
        return case(label, history, 0 if label == "complete-64m-retained" else 6,
                    RETAINED if label == "complete-64m-retained" else None)
    if label in ("over-64m", "over-64m-worker-first"):
        return case(label, b" " * LIMIT + b"\n", 4 if label == "over-64m" else 1,
                    worker=WORKER if label == "over-64m" else b"")
    if label in ("100001-records", "100001-records-late-bad"):
        unrelated = b'[0,99,"",null,"","","","",""]\n'
        history = unrelated * 100000 + line(record(task=MAX))
        if label.endswith("late-bad"):
            history += b'[0,99,"","wrong type","","","","",""]\n'
        return case(label, history, 8 if label.endswith("late-bad") else 0,
                    None if label.endswith("late-bad") else RETAINED, task=MAX)
    raise ValueError("Unknown fixed large replay case")


def large_worker():
    import ctypes
    import fcntl
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    request = json.load(sys.stdin)
    library_path = Path(request["library"])
    artifact = library_path.read_bytes()
    if digest(artifact) != request["sha256"]:
        raise AssertionError("Native replay artifact identity changed")
    fd = os.memfd_create("trnm-automatic-replay-" + request["sha256"], os.MFD_ALLOW_SEALING)
    at = 0
    while at < len(artifact):
        wrote = os.write(fd, artifact[at:])
        if wrote <= 0:
            raise OSError("Short private artifact capture")
        at += wrote
    os.fchmod(fd, 0o500)
    fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
    library = ctypes.CDLL("/proc/self/fd/" + str(fd))
    function = library.f0
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    row = large_case(request["case"])
    raw = row["raw"]
    owned = ctypes.create_string_buffer(raw, len(raw))
    capacity = request["capacity"]
    before = FILL * max(1, capacity)
    output = ctypes.create_string_buffer(before, len(before))
    scratch = ctypes.create_string_buffer(SCRATCH * 31, 31)
    started = time.monotonic()
    status = function(owned, len(raw), output, capacity, scratch, 31)
    elapsed = time.monotonic() - started
    want = row["status"] if row["status"] in range(1, 7) else (102 if capacity < 80 else row["status"])
    answer = before if want else decision(row["salt"]) + FILL * (capacity - 80)
    if (status != want or output.raw != answer or owned.raw != raw or scratch.raw != SCRATCH * 31
            or digest(library_path.read_bytes()) != request["sha256"]):
        raise AssertionError(("Complete large private replay differs", row["label"], status, want, output.raw.hex()))
    print(json.dumps({"case": row["label"], "capacity": capacity, "status": status,
          "input_bytes": len(raw), "input_sha256": digest(raw), "history_bytes": row["history_bytes"],
          "history_lines": row["history_lines"], "output_hex": output.raw.hex(),
          "seconds": elapsed, "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          "input_output_tail_scratch_preserved": True, "real_owned_allocations": True}))


class WorkerAutomaticSubmissionReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retained = os.environ.get("HIA_WORKER_AUTOMATIC_REPLAY_EVIDENCE")
        if retained:
            cls.directory = Path(retained)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-automatic-replay-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory = Path(cls.temporary.name)
        paths = [SOURCE, Path(__file__), ROOT / "hia/components.json", ROOT / "hia/toolchain.lock.json",
                 ROOT / "hia/src/worker_agent/automatic_submission_replay.md",
                 ROOT / "hia/tools/generate_worker_automatic_submission_replay.py",
                 ROOT / "hia/tools/generate_worker_commitment_hash.py", ROOT / "hia/tools/toolchain.py",
                 ROOT / "hia/tools/ml_dsa_original.py", ROOT / "hia/tests/native_support.py",
                 ROOT / "hia/tests/worker_automatic_submission_replay_original.py",
                 ROOT / "hia/tests/test_worker_commitment_hash.py", ROOT / "hia/tests/test_worker_workflow_templates.py",
                 ROOT / "hia/tests/test_worker_audit_active_scope.py", ROOT / "hia/tests/original_locked_graph.py",
                 ROOT / "rust-toolchain.toml", ROOT / "trillionnium/Cargo.toml", ROOT / "trillionnium/Cargo.lock",
                 ROOT / "trillionnium/crates/trnm-worker-agent/Cargo.toml", *(ROOT / path for path in PINS)]
        current = current_graph.capture(ROOT, "automatic-replay", CURRENT_READERS)
        paths.extend(ROOT / name for name in current["source_inputs"])
        cls.source_before = {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in paths}
        cls.rows, cls.modules, cls.observations, cls.large_observations = vectors(), {}, [], {}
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
                    raise AssertionError("Replay input changed between source capture and native builds: " + name)
                cls.source_before.setdefault(name, item["sha256"])
        save(cls.directory / "source-before.json", cls.source_before)

    @classmethod
    def tearDownClass(cls):
        current = {name: digest((ROOT / name).read_bytes()) for name in cls.source_before}
        save(cls.directory / "source-after.json", current)
        save(cls.directory / "observations.json", {"cases": cls.observations,
             "schema": "trnm.worker-automatic-replay-observations.v2",
             "current_reference": current_graph.capture(ROOT, "automatic-replay", CURRENT_READERS),
             "large": list(cls.large_observations.values()), "source_unchanged": current == cls.source_before,
             "private_replay_decision_only": True, "complete_original_function_qualified": False,
             "whole_worker_native": False, "production_activation": False})
        if current != cls.source_before:
            raise AssertionError("Automatic replay qualification source interval changed")

    def check_rows(self, rows, *, label, original=None):
        for backend, module in self.modules.items():
            for start in range(0, len(rows), 24):
                chunk = rows[start:start + 24]
                calls = [("f0", [row["raw"], FILL * (80 + index % 17), SCRATCH * 31]) for index, row in enumerate(chunk)]
                for index, (observed, row, call) in enumerate(zip(module.call_many(calls, timeout=60), chunk, calls, strict=True)):
                    with self.subTest(group=label, backend=backend, case=row["label"]):
                        status = row["status"]
                        body = FILL * 80 if status else decision(row["salt"])
                        if original is not None:
                            status, body = original[start + index]
                        result = observed.require_returned()
                        self.assertEqual(result.value, status)
                        self.assertEqual(result.arguments[0], row["raw"])
                        self.assertEqual(result.arguments[1], body + call[1][1][80:])
                        self.assertEqual(result.arguments[2], call[1][2])
                        self.observations.append({"group": label, "backend": backend, "case": row["label"],
                             "input_sha256": digest(row["raw"]), "status": result.value,
                             "output_hex": result.arguments[1].hex(), "complete_output_and_tails": True})

    def native_large(self, label, capacity=111):
        key = label + ":" + str(capacity)
        if key not in self.large_observations:
            module = self.modules["selfhost"]
            request = json.dumps({"library": str(module.library), "sha256": module.artifact_sha256,
                                  "case": label, "capacity": capacity}).encode()
            output, error = run_retained(self.directory, "native-large-" + label + "-" + str(capacity),
                [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--large-worker"],
                data=request, timeout=65)
            self.assertFalse(error)
            self.large_observations[key] = json.loads(output)
        return self.large_observations[key]

    def original_binary(self):
        if type(self).original is None:
            type(self).original = compile_original(self.directory / "original")
            checked = verify_original_current(self.directory / "original")
            self.assertFalse(checked["native_code_executed_by_readback"])
            save(self.directory / "original-readback.json", checked)
        return type(self).original

    def test_generated_sources_and_exact_composed_entries(self):
        self.assertEqual(SOURCE.read_text(), generate())
        for path, name, pin in ALIASES:
            source = (ROOT / "hia" / path).read_bytes()
            self.assertEqual(digest(source), pin)
            original, = re.findall(rb"(?ms)^fn f0\([^\n]*\n.*?^end(?:\n|$)", source)
            copied, = re.findall(rb"(?ms)^fn " + name.encode() + rb"\([^\n]*\n.*?^end(?:\n|$)", SOURCE.read_bytes())
            self.assertEqual(copied.replace(b"fn " + name.encode() + b"(", b"fn f0(", 1), original)
        for backend, module in self.modules.items():
            self.assertEqual(module.receipt["chain_migration"]["source_sha256"], digest(SOURCE.read_bytes()))
            self.assertEqual(module.receipt["chain_migration"]["backend"], backend)
            self.assertEqual(module.receipt["chain_migration"]["toolchain_revision"],
                             "f33d8da316de8fdf27b504371f1a5310997ff548")

    def test_complete_argument_history_and_replay_domains(self):
        self.check_rows(self.rows, label="ordinary")
        self.assertEqual({row["status"] for row in self.rows}, {0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11})

    def test_private_transport_capacity_and_atomic_refusal(self):
        valid = frame(MAX, WORKER, RESULT, PROPOSED, b"")
        malformed = [valid[:length] for length in range(len(valid))]
        malformed += [valid + b"\0", b"badmagic" + valid[8:]]
        for offset in (16, 24, 32, 40):
            for value in (MAX, 1 << 63, 0, 999):
                if value != struct.unpack_from("<Q", valid, offset)[0]:
                    malformed.append(valid[:offset] + struct.pack("<Q", value) + valid[offset + 8:])
        for invalid in (b"\x80", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xf0\x9f\x99"):
            for field in range(3):
                parts = [WORKER, RESULT, PROPOSED]
                parts[field] = invalid
                malformed.append(frame(MAX, *parts, b""))
        cases = [(raw, 111, 31, 100) for raw in malformed]
        cases += [(valid, size, 31, 102) for size in (0, 1, 7, 79)]
        cases += [(valid, 80, size, 0) for size in (0, 1, 31)]
        cases += [(frame(0, b"", b"", b"", b"bad"), 0, 0, 1),
                  (frame(0, WORKER, RESULT, PROPOSED, b"bad"), 0, 0, 5),
                  (frame(0, WORKER, RESULT, PROPOSED, b"bad\n"), 0, 0, 102)]
        for backend, module in self.modules.items():
            for start in range(0, len(cases), 24):
                chunk = cases[start:start + 24]
                calls = [("f0", [raw, FILL * capacity, SCRATCH * work]) for raw, capacity, work, _ in chunk]
                for observed, call, row in zip(module.call_many(calls), calls, chunk, strict=True):
                    result = observed.require_returned()
                    self.assertEqual(result.value, row[3])
                    want = list(call[1])
                    if not row[3]:
                        want[1] = decision(None)
                    self.assertEqual(result.arguments, want)
                    self.observations.append({"group": "atomic-transport", "backend": backend,
                         "input_sha256": digest(row[0]), "output_capacity": row[1],
                         "scratch_capacity": row[2], "status": row[3]})

    def test_full_owned_history_and_absent_record_count_cap(self):
        observations = [self.native_large(label) for label in LARGE]
        self.assertEqual(observations[0]["history_bytes"], LIMIT)
        self.assertEqual(observations[1]["history_bytes"], LIMIT + 1)
        self.assertEqual(observations[3]["history_lines"], 100001)
        self.assertEqual(observations[4]["history_lines"], 100002)
        self.assertTrue(all(row["real_owned_allocations"] and row["input_output_tail_scratch_preserved"] for row in observations))
        self.assertEqual(self.native_large("complete-64m-retained", 79)["status"], 102)

    def test_original_unchanged_prefix_and_full_ordinary_outputs(self):
        original = self.original_binary()
        data = b"".join(row["raw"] for row in self.rows)
        output, error = run_retained(self.directory, "original-ordinary", [original], data=data, timeout=60)
        self.assertFalse(error)
        self.assertEqual(len(output), len(self.rows) * 88)
        results = []
        for index, row in enumerate(self.rows):
            wire = output[88 * index:88 * (index + 1)]
            status, = struct.unpack_from("<Q", wire)
            body = wire[8:]
            self.assertEqual(status, row["status"], row["label"])
            self.assertEqual(body, FILL * 80 if status else decision(row["salt"]), row["label"])
            results.append((status, body))
        self.check_rows(self.rows, label="original-prefix", original=results)

    def test_original_full_extent_and_all_late_rows(self):
        original = self.original_binary()
        for label in LARGE:
            row = large_case(label)
            output, error = run_retained(self.directory, "original-large-" + label, [original], data=row["raw"], timeout=60)
            self.assertFalse(error)
            self.assertEqual(len(output), 88)
            status, = struct.unpack_from("<Q", output)
            native = self.native_large(label)
            self.assertEqual(status, native["status"])
            self.assertEqual(output[8:], bytes.fromhex(native["output_hex"])[:80])
            self.assertEqual(digest(row["raw"]), native["input_sha256"])
            self.observations.append({"group": "original-full-domain", "case": label,
                 "input_sha256": digest(row["raw"]), "status": status, "output_hex": output[8:].hex()})

    def test_source_guards_refuse_changed_originals_and_aliases(self):
        self.original_binary()
        retained = json.loads((self.directory / "original/receipt.json").read_bytes())
        legacy = json.loads(json.dumps(retained))
        legacy["schema"] = "trnm.worker-automatic-replay-prefix-original.v1"
        with self.assertRaisesRegex(ValueError, "namespace"):
            verify_original_current(self.directory / "original", override=legacy)
        missing = {key: value for key, value in retained.items() if key != "current_reference"}
        with self.assertRaisesRegex(ValueError, "source/profile"):
            verify_original_current(self.directory / "original", override=missing)
        stale = json.loads(json.dumps(retained))
        stale["current_reference"]["workspace_lock_profile"]["crates"]["serde_json"]["version"] = "1.0.149"
        with self.assertRaisesRegex(ValueError, "source/profile"):
            verify_original_current(self.directory / "original", override=stale)
        boolean_exit = json.loads(json.dumps(retained))
        boolean_exit["commands"]["build"]["exit_code"] = False
        with self.assertRaisesRegex(ValueError, "command receipt"):
            verify_original_current(self.directory / "original", override=boolean_exit)
        driver, declarations = fixture_source()
        self.assertIn(declarations["argument_guards"], driver)
        self.assertIn(declarations["retained_replay_prefix"], driver)
        self.assertNotIn(b"flock(", driver)
        self.assertNotIn(b"file.sync_all()", driver)
        with tempfile.TemporaryDirectory(prefix="trnm-replay-source-controls-") as temporary:
            copied = Path(temporary)
            for name in PINS:
                path = copied / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / name).read_bytes())
            self.assertEqual(fixture_source(copied), (driver, declarations))
            for name in PINS:
                path = copied / name
                raw = path.read_bytes()
                path.write_bytes(raw + b"\n")
                with self.assertRaisesRegex(ValueError, "Exact active original source changed"):
                    fixture_source(copied)
                path.write_bytes(raw)
                held = path.with_suffix(".held")
                path.rename(held)
                path.symlink_to(held)
                with self.assertRaisesRegex(ValueError, "missing or linked"):
                    fixture_source(copied)
                path.unlink()
                held.rename(path)
            for name, _, _ in ALIASES:
                path = copied / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / "hia" / name).read_bytes())
            self.assertEqual(generation_aliases(copied), generation_aliases())
            for name, _, _ in ALIASES:
                path = copied / name
                raw = path.read_bytes()
                path.write_bytes(raw.replace(b"fn f0(", b"fn replaced(", 1))
                with self.assertRaisesRegex(ValueError, "Pinned HIA entry source changed"):
                    generation_aliases(copied)
                path.write_bytes(raw)


if __name__ == "__main__":
    if sys.argv[1:] == ["--large-worker"]:
        large_worker()
    else:
        unittest.main()
