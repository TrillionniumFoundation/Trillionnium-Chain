"""Complete original typed-domain and filesystem cases with original limits."""
import json
import os
from hia.platform.worker_journal_append import fixtures
from hia.platform.worker_private_manual_append import cases as raw_cases
from hia.tests.test_worker_workflow_templates import expected as template_value
from .contract import request

SECONDS = 1770000000
NANOS = 123456789
MAX_BYTES = 64 << 20
DEFAULT = (b"worker", b"unvalidated-commit", b"unvalidated-result", b"unvalidated-salt")


def specimen(name, fields=DEFAULT, *, task=7, history=None, expect=0, clock_calls=1, **options):
    value = fixtures.case(name, b"", history, expect=expect, **options)
    value.update(task=task, fields=[part if isinstance(part, dict) else fixtures.literal(part) for part in fields],
                 clock_calls=clock_calls, seconds=options.get("seconds", SECONDS),
                 nanoseconds=options.get("nanoseconds", NANOS), clock_mode=options.get("clock_mode", 1))
    return value


def arguments(specification):
    if "private_request_hex" in specification:
        return bytes.fromhex(specification["private_request_hex"])
    return request(specification["task"], *(fixtures.materialize(value) for value in specification["fields"]))


def independent_json(specification):
    """Independent value observation only, never a runtime/original substitute."""
    worker, commitment, result, salt = [fixtures.materialize(value) for value in specification["fields"]]
    task = specification["task"]
    commit_command = template_value(1, task, task, worker, commitment)[8:]
    reveal_command = template_value(2, task, 0, result, salt)[8:]
    millis = max(0, specification["seconds"] * 1000 + specification["nanoseconds"] // 1000000)
    record = {"ts_unix_ms": millis, "task_id": task, "worker": worker.decode(), "nonce": task,
              "commit_hash": commitment.decode(), "result_hash": result.decode(), "salt_hex": salt.decode(),
              "commit_cmd": commit_command.decode(), "reveal_cmd": reveal_command.decode()}
    return json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode()


def values():
    rows = [specimen("ordinary"), specimen("all-empty", (b"",) * 4),
            specimen("controls-and-quote", (b"\0\r\n", b"'\\\"", b"\x01\x1f\t", "中文🙂".encode())),
            specimen("manual-worker-over-4096", (b"w" * 4097, b"", b"f", b"nothex")),
            specimen("manual-every-field-over-64k", (b"'" * 65537, b"C" * 65538, b"R" * 65539, b"S" * 65540)),
            specimen("opaque-invalid-history", history=b"\xff\0\r\n"),
            specimen("opaque-non-json-history", history=b"{\nnot JSON\n"),
            specimen("100001-opaque-rows", history=fixtures.repeated(b"", b"\xff\n", 100001)),
            specimen("100001-empty-rows", history=fixtures.repeated(b"", b"\n", 100001)),
            specimen("clock-before-epoch", seconds=-1, nanoseconds=999999999),
            specimen("clock-beyond-u64-ms", seconds=(1 << 63) - 1, nanoseconds=999999999),
            specimen("clock-nanosecond-truncation", seconds=0, nanoseconds=999999)]
    ids = (0, 1, 9, 10, 99, 100, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, (1 << 64) - 1)
    rows += [specimen("task-" + str(task), task=task) for task in ids]
    rows += [specimen("byte-" + str(byte), tuple(bytes(((byte + offset) % 128,)) for offset in range(4)),
                      task=ids[byte % len(ids)]) for byte in range(128)]
    rows += [specimen("unicode-" + str(value), (chr(value).encode(),) * 4)
             for value in (0x7f, 0x80, 0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff)]
    return rows


def ordinary(euid=None):
    euid = os.geteuid() if euid is None else euid
    rows = values()
    keep = {"existing-empty-history", "incomplete-tail", "cr-only-tail", "bare-relative-filename",
            "explicit-dot-parent", "raw-unix-path", "parent-components", "dot-components", "empty-path",
            "current-directory-path", "filename-nul", "parent-nul", "parent-is-file", "owned-directory",
            "owned-fifo", "owned-symlink", "owned-hardlink", "group-readable", "other-readable",
            "owner-read-only", "owner-executable-allowed", "readonly-parent"}
    for raw in raw_cases.ordinary(euid):
        if raw["name"] not in keep:
            continue
        options = {key: value for key, value in raw.items() if key not in ("name", "line", "history", "path", "expect")}
        rows.append(specimen(raw["name"], history=raw["history"], path=bytes.fromhex(raw["path"]),
                             expect=raw["expect"], **options))
    return rows


def private_frames():
    base = arguments(specimen("base"))
    inputs = [b"", base[:47], b"wrongtag" + base[8:], base + b"x", base[:-1],
              request(7, b"\xff", b"", b"", b""), request(7, b"", b"\xed\xa0\x80", b"", b"")]
    import struct
    for at in (16, 24, 32, 40):
        raw = bytearray(base); struct.pack_into("<Q", raw, at, (1 << 64) - 1); inputs.append(bytes(raw))
    rows = []
    for index, raw in enumerate(inputs):
        row = specimen("private-frame-" + str(index), expect=(4 << 32) | 2, clock_calls=0)
        row["private_request_hex"] = raw.hex(); rows.append(row)
    return rows


def faults():
    rows = []
    for raw in raw_cases.faults():
        if raw["name"] in ("empty-line-write-zero", "cr-before-mkdir-error"):
            continue
        options = {key: value for key, value in raw.items() if key not in ("name", "line", "history", "path", "expect")}
        rows.append(specimen(raw["name"], history=raw["history"], path=bytes.fromhex(raw["path"]),
                             expect=raw["expect"], **options))
    return rows


def capacity():
    line = independent_json(specimen("measure"))
    rows = []
    for delta in (-1, 0, 1):
        initial = MAX_BYTES + delta - len(line) - 1
        rows.append(specimen("complete-total-" + str(delta),
            history=fixtures.repeated(b"", b"\0", initial - 1, b"\n"),
            expect=0 if delta <= 0 else raw_cases.domain(4)))
    rows += [specimen("capacity-before-invalid-tail", history=fixtures.repeated(b"", b"x", MAX_BYTES),
                      fault=6, expect=raw_cases.domain(4)),
             specimen("privacy-before-capacity", history=fixtures.repeated(b"", b"x", MAX_BYTES - 1, b"\n"),
                      mode=0o640, expect=raw_cases.domain(2))]
    giant = (fixtures.repeated(b"", b"w", MAX_BYTES // 2), *DEFAULT[1:])
    rows += [specimen("oversized-json-creates-file", giant, expect=raw_cases.domain(4)),
             specimen("oversized-json-privacy-first", giant, history=b"opaque\n", mode=0o640,
                      expect=raw_cases.domain(2))]
    return rows
