"""Bounded wire fixtures; their construction grants no Node or funding authority."""
from __future__ import annotations
import hashlib
import struct

NAMESPACE = b"pon-native-owner-w1-generation-budget-v2"
PROFILE = b"trnm-w1-risc0-3.0.6-poseidon2-join-v2"
u64 = lambda value: struct.pack("<Q", value)
u32 = lambda value: struct.pack("<I", value)


def h(label):
    return hashlib.sha256(label.encode()).digest()


NETWORK, PARAMETERS, GENESIS = h("network"), h("parameters"), h("genesis")
JOURNAL, OWNER, PROVIDER, CLOCK = h("journal"), h("owner"), h("provider"), h("clock")
ANCHOR = NETWORK + PARAMETERS + GENESIS + h("block") + h("state-root") + u64(1) + u64(1)
CHECKPOINT = CLOCK + u64(200)


def configuration(maximum=4096):
    return NETWORK + PARAMETERS + GENESIS + u32(maximum)


def text(raw):
    return u32(len(raw)) + raw


def statement(index):
    hashes = [h(f"task-{index}"), OWNER, PROVIDER, h("input"), h("header"),
              h("artifacts"), h("journal-expectation"), h("work")]
    image = u32(5) * 8
    result = (b"\0" + b"".join(hashes) + image + h("guest") + h("verifier")
              + h("execution-source") + CLOCK + u64(100) + u64(10000) + u64(20)
              + h("namespace") + h(f"operation-{index}") + h(f"request-{index}")
              + u64(1000) + u64(1000) + u64(4096) + u64(4096))
    assert len(result) == 569
    return result


def identity(raw):
    domain = b"native-w1-generation-statement-v2"
    return hashlib.sha256(u64(len(domain)) + domain + u64(len(raw)) + raw).digest()


def events(index, complete=False):
    raw = statement(index)
    record = identity(raw)
    prepare = b"\0" + ANCHOR + CHECKPOINT + raw + OWNER + PROVIDER + u64(100) + u64(20)
    assert len(prepare) == 866
    yield prepare
    if complete:
        yield b"\1" + record + ANCHOR + CHECKPOINT
        job = h("namespace") + h(f"operation-{index}") + h(f"request-{index}") + text(b"owned-job")
        yield b"\2" + record + job
        verdict = (h("receipt") + h("header") + h("artifacts") + h("journal-expectation")
                   + h("work") + u32(5) * 8 + text(PROFILE) + text(b"3.0.6")
                   + h("verifier") + h("owned-execution") + u64(1) * 4)
        yield b"\3" + record + ANCHOR + CHECKPOINT + verdict
        yield b"\6" + record + ANCHOR + CHECKPOINT + h(f"settlement-{index}") + text(b"exact-wire")


def journal_rows(records, complete=False):
    previous = bytes(32)
    sequence = 0
    for index in range(records):
        for event in events(index, complete):
            sequence += 1
            root = hashlib.sha256(NAMESPACE + JOURNAL + previous + u64(sequence) + u64(len(event)) + event).digest()
            yield u64(sequence) + root + u64(len(event)) + event
            previous = root


def final_head(records, complete=False):
    count, root = 0, bytes(32)
    for row in journal_rows(records, complete):
        count, root = struct.unpack_from("<Q", row)[0], row[8:40]
    return count, root
