"""Complete ordinary record and file-state inputs for the new composition."""
import itertools
import random
from hia.platform.worker_journal_append import fixtures as files
from hia.platform.worker_journal_log_encode.qualification.cases import DEFAULTS, U64, json_line, mutate, packet

CAP = 64 << 20


def records():
    result = []
    times = (0, (1 << 53) + 1, U64, 1 << 64, 1 << 127, (1 << 128) - 1)
    for kind in (1, 2):
        for ts, task in itertools.product(times, (0, U64)):
            extra = {"commit_rc": -(1 << 31), "reveal_rc": (1 << 31) - 1} if kind == 1 else {}
            result.append((kind, packet(kind, ts, task, **extra)))
        for text in ("", '"\\/\b\t\n\f\r\x00', "汉🙂\u2028", "".join(chr(i) for i in range(32))):
            for index in range(len(DEFAULTS[kind])):
                values = list(DEFAULTS[kind]); values[index] = text
                result.append((kind, packet(kind, (1 << 128) - 1, U64, values)))
        for order in itertools.permutations(range(len(DEFAULTS[kind]))):
            result.append((kind, packet(kind, order=order)))
    rng = random.Random(0xA99E20261212)
    for kind in (1, 2):
        for _ in range(16):
            values = ["".join(rng.choice(['x', '"', '\\', '\x00', '\n', '汉', '🙂'])
                              for _ in range(rng.randrange(40))) for _ in DEFAULTS[kind]]
            extra = {"commit_rc": rng.randrange(-(1 << 31), 1 << 31),
                     "reveal_rc": rng.randrange(-(1 << 31), 1 << 31)} if kind == 1 else {}
            result.append((kind, packet(kind, rng.getrandbits(128), rng.getrandbits(64), values, **extra)))
    return result


def invalid_records():
    result = []
    for kind in (1, 2):
        raw = packet(kind)
        result.extend((kind, raw[:n]) for n in (0, 1, 23, 24, 255, len(raw) - 1))
        result.extend((kind, mutate(raw, word, U64)) for word in (0, 1, 3, 4, 5, 7, 15, 16, 17, 28, 29))
        result.append((kind, raw + b"x"))
        result.append((kind, packet(3)))
        result.append((kind, packet(3 - kind)))
        values = list(DEFAULTS[kind]); values[0] = b"\xff"
        result.append((kind, packet(kind, strings=values)))
    return result


def filesystem_cases():
    names = (
        "fresh-object", "existing-array", "empty-record-history", "bare-filename", "raw-unix-path",
        "parent-components", "trailing-components", "empty-path", "trailing-slash", "path-nul", "parent-nul",
        "unicode-blank-history", "crlf-history", "crlf-string-eof", "crcrlf-string-control",
        "unicode-leading-history", "incomplete-history", "incomplete-before-utf8", "utf8-history",
        "utf8-split-scalar", "invalid-history-value", "duplicate-value-overflow-history", "surrogate-history",
        "nested-127-history", "nested-128-history", "owned-directory", "owned-fifo", "owned-symlink",
        "owned-hardlink", "group-writable", "read-only-file", "readonly-parent", "parent-is-file",
        "lock-deadline", "lock-release-within-deadline",
    )
    originals = {row["name"]: row for row in files.cases()}
    return [dict(originals[name], record_kind=1 + (index % 2)) for index, name in enumerate(names)]


def full_record(kind, target, *, escape=False):
    values = list(DEFAULTS[kind]); values[-1] = ""
    extra = {"commit_rc": -(1 << 31), "reveal_rc": (1 << 31) - 1} if kind == 1 else {}
    base = len(json_line(kind, (1 << 128) - 1, U64, values, **extra))
    count, tail = divmod(target - base, 6 if escape else 1)
    values[-1] = ("\x01" if escape else "z") * count + "z" * tail
    raw = packet(kind, (1 << 128) - 1, U64, values, **extra)
    return raw


def capacity_cases():
    result = []
    for kind in (1, 2):
        for target in (CAP - 1, CAP, CAP + 1):
            result.append(dict(files.case(f"kind-{kind}-encoded-{target}"), record_kind=kind,
                               encoded_bytes=target, expect_status=0 if target == CAP - 1 else (3 << 32) | 8,
                               expect_empty_created=target >= CAP))
    result += [
        dict(files.case("escaped-size-before-late-cap"), record_kind=1, encoded_bytes=CAP + 1,
             escape=True, expect_status=(3 << 32) | 8, expect_empty_created=True),
        dict(files.case("oversized-history-json-precedence", history=b"x\n"), record_kind=2,
             encoded_bytes=CAP + 1, expect_status=(9 << 32) | 9),
        dict(files.case("oversized-history-count-precedence", history=files.repeated(b"", b"0\n", 100000)),
             record_kind=1, encoded_bytes=CAP + 1, expect_status=(3 << 32) | 10),
    ]
    selected = ("record-99999", "record-100000", "history-json-before-append-count",
                "reader-count-before-history-json", "metadata-byte-cap", "full-valid-history-byte-cap",
                "full-invalid-history-before-byte-cap", "full-blank-history-byte-cap")
    originals = {row["name"]: row for row in files.cases()}
    result.extend(dict(originals[name], record_kind=1 + (index % 2)) for index, name in enumerate(selected))
    return result
