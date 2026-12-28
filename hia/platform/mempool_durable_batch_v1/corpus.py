"""Bounded live-owner value corpus; expected semantics come from original Rust."""
from __future__ import annotations
import random
import struct

MAGIC = b"LPBV1\0\0\0"


def group(identifier, status, *rows):
    return (identifier.to_bytes(32, "little"), status, tuple(rows))


def request(groups, *, limits=(256, 524288), batch=None):
    body = b"".join(identifier + struct.pack("<QQ", status, len(rows))
                    + b"".join(struct.pack("<Q", len(raw)) + raw for raw in rows)
                    for identifier, status, rows in groups)
    if batch is None:
        tail, op, nr, ng = b"", 0, 0, 0
    else:
        ids, rows = batch
        op, limits, ng, nr = 1, (0, 0), len(ids), len(rows)
        tail = b"".join(ids) + b"".join(struct.pack("<Q", len(raw)) + raw for raw in rows)
    return struct.pack("<8s7Q", MAGIC, op, *limits, len(groups), 64 + len(body), ng, nr) + body + tail


def projection(ids, rows):
    body = b"".join(ids) + b"".join(struct.pack("<Q", len(raw)) + raw for raw in rows)
    return struct.pack("<4Q", len(ids), len(rows), sum(map(len, rows)), 32 + len(body)) + body


def corpus():
    cases = [("empty-selection", request([])), ("empty-binding", request([], batch=([], [])))]
    fixture = [group(1, 0, b"abc", b"\0"), group(2, 2, b"expired"),
               group(3, 0, bytes(range(255)), b"four"), group(4, 1, b"consumed"),
               group(5, 3, b"blocked"), group(6, 0, b"z")]
    for records in (0, 1, 2, 3, 4, 5, 6, 255, 256, 257, (1 << 64) - 1):
        for size in (0, 1, 3, 4, 5, 258, 259, 260, 262, 263, 264, 524288, 524289):
            cases.append((f"limits-{records}-{size}", request(fixture, limits=(records, size))))
    # A blocked first queued group cannot be skipped to accept later smaller work.
    cases.append(("first-group-over-record-budget", request([group(1, 0, b"a", b"b"), group(2, 0, b"c")], limits=(1, 99))))
    cases.append(("first-group-over-byte-budget", request([group(1, 0, b"abcdef"), group(2, 0, b"a")], limits=(9, 5))))
    for status in range(4):
        cases.append((f"status-{status}", request([group(1, status, b"abc")], limits=(1, 3))))
    rng = random.Random(0x4C50425631)
    for trial in range(140):
        groups = [group(j + 1, rng.randrange(4), *(rng.randbytes(rng.randrange(1, 96))
                  for _ in range(rng.randrange(1, 5)))) for j in range(rng.randrange(1, 13))]
        records = rng.randrange(1, 49)
        size = rng.randrange(1, 1800)
        cases.append((f"random-select-{trial}", request(groups, limits=(records, size))))
        queued = [g for g in groups if g[1] == 0]
        count = rng.randrange(len(queued) + 1)
        ids = [g[0] for g in queued[:count]]
        raws = [raw for g in queued[:count] for raw in g[2]]
        cases.append((f"random-prefix-bind-{trial}", request(groups, batch=(ids, raws))))
        cases.append((f"excess-group-{trial}", request(groups, batch=([g[0] for g in queued] + [b"x" * 32], raws))))
        if ids:
            changed = [bytes([ids[0][0] ^ 128]) + ids[0][1:]] + ids[1:]
            cases.append((f"wrong-id-{trial}", request(groups, batch=(changed, raws))))
            cases.append((f"missing-row-{trial}", request(groups, batch=(ids, raws[:-1]))))
            changed_raws = [bytes([raws[0][0] ^ 1]) + raws[0][1:]] + raws[1:]
            cases.append((f"same-size-mutation-{trial}", request(groups, batch=(ids, changed_raws))))
            cases.append((f"empty-row-{trial}", request(groups, batch=(ids, [b""] + raws[1:]))))
            cases.append((f"extra-row-{trial}", request(groups, batch=(ids, raws + [b"a"]))))
            if len(raws) > 1:
                cases.append((f"merged-rows-{trial}", request(groups, batch=(ids, [raws[0] + raws[1]] + raws[2:]))))
            if len(ids) > 1:
                cases.append((f"reordered-groups-{trial}", request(groups, batch=(ids[::-1], raws))))
    many = [group(n + 1, 0, bytes([n % 256])) for n in range(256)]
    cases += [("256-single-record-groups", request(many)),
              ("256-single-record-binding", request(many, batch=([g[0] for g in many], [g[2][0] for g in many])))]
    return cases


def maximum_cases():
    groups = [group(g + 1, 0, *(bytes([(16 * g + r) % 256]) * 2048 for r in range(16))) for g in range(16)]
    ids = [g[0] for g in groups]
    rows = [r for g in groups for r in g[2]]
    expected = projection(ids, rows)
    singleton = [group(r + 1, 0, raw) for r, raw in enumerate(rows)]
    singleton_ids = [g[0] for g in singleton]
    singleton_expected = projection(singleton_ids, rows)
    return [("maximum-select", request(groups), expected),
            ("maximum-binding", request(groups, batch=(ids, rows)), expected),
            ("maximum-singleton-select", request(singleton), singleton_expected),
            ("maximum-singleton-binding", request(singleton, batch=(singleton_ids, rows)), singleton_expected)]
