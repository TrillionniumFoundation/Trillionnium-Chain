"""Typed operation cases; actual expected observations come from original Rust."""
from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass
import itertools
import random
import struct
from hia.tests import test_request_status as states
from hia.tests import test_worker_journal_ingress_encode as typed

MAGIC = b"WJIGFU01"
TARGETS = (3, 4, 6)
MAX_U64 = (1 << 64) - 1


@dataclass
class Case:
    name: str
    records: list
    task: int = 17
    target: int = 3
    commit: str | None = "new-commit"
    reveal: str | None = "new-reveal"
    reason: str = "reason"
    group: str = "typed"

    def request(self):
        commit = b"" if self.commit is None else self.commit.encode()
        reveal = b"" if self.reveal is None else self.reveal.encode()
        reason = self.reason.encode()
        raw = typed.wire(self.records)
        mask = int(self.commit is not None) | int(self.reveal is not None) << 1
        return (struct.pack("<8s11Q", MAGIC, 96, self.task, self.target, mask,
                            len(commit), len(reveal), len(reason), len(raw), 0, 0, 0)
                + commit + reveal + reason + raw)

    def matching(self):
        return sum(row["task_id"] == self.task for row in self.records)

    def successful_wire(self):
        """Additional preservation check, only after actual original success."""
        rows = deepcopy(self.records)
        for row in rows:
            if row["task_id"] == self.task:
                row.update(status=states.NAMES[self.target], commit_tx_hash=self.commit,
                           reveal_tx_hash=self.reveal, resolution_code=self.reason,
                           verifier_status={3: "accepted", 4: "rejected", 6: "failed"}[self.target])
        return typed.wire(rows)

    def first_error(self):
        """Independent metadata check; error display is compared to real Rust."""
        for index, row in enumerate(self.records):
            if row["task_id"] != self.task:
                continue
            parsed = states.expected_parse(row["status"])
            kind, source = struct.unpack_from("<QQ", parsed, 8)
            if kind:
                return 2, index, 255, parsed
            transition = states.expected_transition(source, self.target)
            if struct.unpack_from("<Q", transition, 8)[0]:
                return 3, index, source, transition
        return None


def sentinel(index=0, *, status="COMMIT_QUEUED", task=17):
    row = typed.base_record()
    for name, kind in typed.FIELDS:
        if kind in {"string", "option_string"}:
            row[name] = f"{index}:{name}:\0\n\t\r\"\\/链é\U0001f9e0"
        elif kind in {"u128", "option_u128"}:
            row[name] = (1 << 128) - 1 - index
        elif kind == "option_i32":
            row[name] = -(1 << 31) if index % 2 == 0 else (1 << 31) - 1
        elif kind == "option_provenance":
            row[name] = {key: f"{key}:{index}:\0链" for key in typed.PROVENANCE_FIELDS}
    row.update(task_id=task, status=status)
    return row


def public_cases():
    rows = [Case("empty", []), Case("unmatched-invalid-state", [sentinel(status="unknown", task=18)]),
            Case("unmatched-terminal", [sentinel(status="OPEN", task=18)], target=6)]
    for source, target, variant in itertools.product(range(7), TARGETS, range(3)):
        value = (None, "", "tx:\0链\n")[variant]
        rows.append(Case(f"matrix-{source}-{target}-{variant}",
                         [sentinel(source, status=states.NAMES[source])], target=target,
                         commit=value, reveal=value, reason="reason:\0链", group="state-matrix"))
    for number, (request, _) in enumerate(states.public_cases()):
        if request[4] != 0:
            continue
        text = request[16:].decode()
        for target in TARGETS:
            record = typed.base_record(); record.update(task_id=17, status=text)
            rows.append(Case(f"original-status-{number}-{target}", [record], target=target,
                             group="original-status-corpus"))
    choices = (None, "", "new:\0\n\t\"\\链é")
    for target, commit, reveal, reason in itertools.product(TARGETS, choices, choices, ("", "why:\0链")):
        rows.append(Case(f"replacement-options-{len(rows)}", [sentinel()], target=target,
                         commit=commit, reveal=reveal, reason=reason, group="replacement-options"))
    for bits, target in itertools.product(range(32), TARGETS):
        record = sentinel(bits)
        record["llm_provenance"] = {
            key: (f"{key}:\0链" if bits & (1 << i) else None)
            for i, key in enumerate(typed.PROVENANCE_FIELDS)}
        rows.append(Case(f"provenance-{bits}-{target}", [record], target=target, group="all-provenance-options"))
    for field, kind in typed.FIELDS:
        if kind.startswith("option_"):
            record = sentinel(); record[field] = None
            rows.append(Case("absent-" + field, [record], group="all-optional-fields"))
            if kind == "option_string":
                record = sentinel(); record[field] = ""
                rows.append(Case("empty-" + field, [record], group="all-optional-fields"))
    for task, stamp, delta in itertools.product(
            (0, 1, (1 << 63) - 1, 1 << 63, MAX_U64),
            (0, 1, (1 << 64) - 1, 1 << 64, 1 << 127, (1 << 128) - 1),
            (-(1 << 31), -1, 0, 1, (1 << 31) - 1)):
        record = sentinel(task=task)
        record.update(created_at_unix_ms=stamp, assigned_at_unix_ms=stamp, reputation_delta=delta)
        rows.append(Case(f"integers-{task}-{stamp}-{delta}", [record], task=task, group="full-width-integers"))
    for target in TARGETS:
        patterns = (("COMMIT_QUEUED",) * 4, ("OPEN", "bad"), ("bad", "OPEN"),
                    ("COMMIT_QUEUED", "OPEN", "bad", "COMMIT_QUEUED"),
                    ("COMMIT_QUEUED", "bad", "OPEN", "COMMIT_QUEUED"),
                    (states.NAMES[target], "COMMIT_QUEUED", states.NAMES[target]))
        for index, pattern in enumerate(patterns):
            records = [sentinel(90, status="never-parse-this", task=18)]
            for position, state in enumerate(pattern):
                records.extend((sentinel(position, status=state),
                                sentinel(position + 20, status="unrelated\0bad", task=MAX_U64)))
            rows.append(Case(f"first-error-{target}-{index}", records, target=target, group="order-and-duplicates"))
    append_large_and_random(rows)
    assert len({row.name for row in rows}) == len(rows)
    return rows


def append_large_and_random(rows):
    for target in TARGETS:
        for label, status in (("ascii", "x" * 262144), ("unicode", "链" * 100000),
                              ("trim", "\u2000" * 50000 + "commit-queued" + "\u202f" * 50000)):
            record = typed.base_record(); record.update(task_id=17, status=status)
            rows.append(Case(f"long-state-{label}-{target}", [record], target=target, group="unbounded-state"))
        record = typed.base_record(); record.update(task_id=17, status="COMMIT_QUEUED")
        rows.append(Case(f"long-replacements-{target}", [record], target=target,
                         commit="c" * 80000, reveal="链" * 20000, reason="r" * 262144,
                         group="unbounded-replacements"))
    rng = random.Random(0x574A494746553031)
    alphabet = "abcXYZ_- \n\r\t\0\"\\链é\u00a0\u202f\U0010ffff"
    for number in range(128):
        records = []
        for index in range(rng.randrange(1, 6)):
            record = sentinel(index, task=rng.choice((17, 18, MAX_U64)),
                              status=rng.choice((*states.NAMES, "unknown", " commit-queued ")))
            for field, kind in typed.FIELDS:
                if field != "status" and kind in {"string", "option_string"}:
                    record[field] = "".join(rng.choice(alphabet) for _ in range(rng.randrange(30)))
                    if kind.startswith("option_") and rng.randrange(3) == 0:
                        record[field] = None
            records.append(record)
        rows.append(Case(f"deterministic-typed-{number}", records, target=rng.choice(TARGETS), group="deterministic-typed"))


def private_cases():
    """Inputs outside Rust's already typed producer domain."""
    case = Case("base", [sentinel()], commit="commit", reveal="reveal", reason="reason")
    raw = case.request(); wire_at = 96 + 18
    rows = [(f"truncated-{at}", raw[:at]) for at in range(len(raw))]

    def changed(label, offset, value):
        data = bytearray(raw); data[offset:offset + len(value)] = value
        rows.append((label, bytes(data)))

    for at in range(8):
        changed(f"magic-{at}", at, bytes([raw[at] ^ 1]))
        changed(f"wire-magic-{at}", wire_at + at, bytes([raw[wire_at + at] ^ 1]))
    for target in (*range(256), MAX_U64):
        if target not in TARGETS:
            changed(f"target-{target}", 24, struct.pack("<Q", target))
    for offset, values in ((8, (0, 95, 97, MAX_U64)), (32, (4, 7, MAX_U64)),
                           (40, (MAX_U64,)), (48, (MAX_U64,)), (56, (MAX_U64,)),
                           (64, (0, 1, len(raw) - wire_at - 1, len(raw) - wire_at + 1, MAX_U64)),
                           (72, (1, MAX_U64)), (80, (1, MAX_U64)), (88, (1, MAX_U64))):
        for value in values:
            changed(f"header-{offset}-{value}", offset, struct.pack("<Q", value))
    changed("absent-commit-payload", 32, struct.pack("<Q", 2))
    changed("absent-reveal-payload", 32, struct.pack("<Q", 1))
    for value in (100001, MAX_U64):
        changed(f"record-count-{value}", wire_at + 8, struct.pack("<Q", value))
    for byte in (b"\0", b"x", b"\xff"):
        data = bytearray(raw + byte)
        struct.pack_into("<Q", data, 64, len(raw) - wire_at + 1)
        rows.append(("trailing-" + byte.hex(), bytes(data)))
    for at, label in ((96, "commit"), (102, "reveal"), (108, "reason")):
        changed("utf8-replacement-" + label, at, b"\xff")
    position = wire_at + 16
    for name, kind in typed.FIELDS:
        value = case.records[0][name]
        encoded = typed.encode_field(kind, value)
        if kind.startswith("option_"):
            for tag in (2, 255):
                changed(f"option-{name}-{tag}", position, bytes([tag]))
        if kind in {"string", "option_string"}:
            tag = int(kind.startswith("option_"))
            changed("string-length-" + name, position + tag, struct.pack("<Q", MAX_U64))
            if value:
                changed("utf8-field-" + name, position + tag + 8, b"\xff")
        if kind == "option_provenance":
            nested = position + 1
            for key in typed.PROVENANCE_FIELDS:
                for tag in (2, 255):
                    changed(f"provenance-tag-{key}-{tag}", nested, bytes([tag]))
                changed("provenance-utf8-" + key, nested + 9, b"\xff")
                nested += len(typed.encode_field("option_string", value[key]))
        position += len(encoded)
    assert position == len(raw)
    return rows
