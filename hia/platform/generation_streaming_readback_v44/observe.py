"""Run native single-snapshot readback against physical SQLite and record banks.

Fixtures are raw journal inputs. The observer never replays the journal in
Python and never calculates a resource charge or other public readback field.
The separate frozen Rust caller supplies the independent public result.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
from pathlib import Path
import tempfile

from hia.platform.generation_streaming_prepare_v32.error_abi import (
    CommitPhase, INVALID_REASONS, Kind, decode_error)
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import (
    JOURNAL, NAMESPACE, configuration, events, h, identity, statement, text, u64)
from hia.platform.generation_streaming_prepare_v32.qualify_prepare import MechanicalObserver, word
from hia.platform.generation_streaming_local_mutation_v33.qualify_local import append, database, expected_fence
from hia.platform.generation_streaming_payment_v41.observe import image, payment
from hia.platform.generation_streaming_readback_v44 import wire

CASE_COUNT = 60


def need(condition, message):
    if not condition:
        raise ValueError(message)


def history_head(history):
    root = bytes(32)
    for sequence, event in enumerate(history, 1):
        root = hashlib.sha256(NAMESPACE + JOURNAL + root + u64(sequence) + u64(len(event)) + event).digest()
    return len(history), root


@dataclass(frozen=True)
class Case:
    name: str
    history: tuple[bytes, ...]
    record: bytes
    error: str | None = None
    append_before_read: tuple[bytes, ...] = ()
    fence_mode: str | None = None

    def fence(self):
        expected = expected_fence(self, history_head(self.history + self.append_before_read))
        return bytes(80) if expected is None else u64(1) + u64(expected[0]) + expected[1]


class ReadbackObserver(MechanicalObserver):
    def __init__(self, connection, readback_image, fold_image, case):
        super().__init__(connection, readback_image, fold_image)
        self.case, self.first = case, True

    def call(self, fn, packet, left, right):
        if fn is self.prepare and self.first:
            self.first = False
            packet = (wire.REQUEST_MAGIC + JOURNAL + configuration() + u64(9)
                      + self.case.record + self.case.fence())
        return super().call(fn, packet, left, right)

    def owner(self, op, raw):
        raise ValueError("Public readback must not invoke an owner callback")

    def run(self):
        status, packet = super().run(statement(0))
        if status == 0:
            n = word(self.coordinate, 24)
            need(720 <= n <= wire.MAX_PUBLICATION, "Native publication width differs")
            packet = bytes(self.coordinate[4096:4096 + n])
        return status, packet


def cases():
    record = identity(statement(0))
    history = tuple(events(0, True))
    paid = history + (b"\7" + record + payment(),)
    base = Case("paid", paid, record)
    yield Case("empty_unknown", (), record, "GENERATION_UNKNOWN")
    for prefix in range(1, 7):
        yield replace(base, name=f"public_fields_prefix_{prefix}", history=paid[:prefix])
    for prefix in (1, 3, 6):
        yield replace(base, name=f"current_fence_prefix_{prefix}", history=paid[:prefix], fence_mode="current")
    yield replace(base, name="unknown_after_full_replay", record=h("unknown"), error="GENERATION_UNKNOWN")
    yield replace(base, name="stale_fence", fence_mode="wrong-root", error="GENERATION_RECOVERY_TRANSACTION_HEAD")
    yield replace(base, name="stale_fence_precedes_unknown", record=h("unknown"), fence_mode="wrong-root",
                  error="GENERATION_RECOVERY_TRANSACTION_HEAD")
    yield replace(base, name="empty_stale_fence_precedes_unknown", history=(), fence_mode="wrong-root",
                  error="GENERATION_RECOVERY_TRANSACTION_HEAD")
    for kind, label in enumerate(("invalid_proof", "failed", "unknown", "resource_overrun")):
        measured = (("none", None),) if kind == 2 else (
            ("none", None), ("zero", bytes(32)), ("overrun", u64((1 << 64) - 1) * 4))
        for amount, resources in measured:
            failure = bytes([kind]) + h("failure-evidence") + (b"\0" if resources is None else b"\1" + resources)
            failed = history[:3] + (b"\4" + record + failure,)
            yield replace(base, name=f"failure_{label}_{amount}", history=failed)
            yield replace(base, name=f"cancel_keeps_failure_{label}_{amount}",
                          history=failed + (b"\5" + record + h("cancel"),))
    for prefix in (1, 2, 3, 4):
        yield replace(base, name=f"cancel_keeps_fields_prefix_{prefix}",
                      history=history[:prefix] + (b"\5" + record + h("cancel"),))
    for label, raw in (("one_byte", b"x"), ("ascii_limit", b"j" * 512),
                       ("utf8_limit", "界".encode() * 170 + b"xy"),
                       ("mixed_utf8", "工单-é-Ω-🙂".encode()),
                       ("combining", "e\u0301".encode() * 100)):
        job = history[2][:129] + text(raw)
        yield replace(base, name="job_" + label, history=history[:2] + (job,) + paid[3:])
    for label, raw in (("one_byte", b"x"), ("maximum", bytes(range(256)) * 16),
                       ("embedded_zero", b"prefix\0middle\xffsuffix")):
        settlement = history[4][:281] + text(raw)
        yield replace(base, name="settlement_wire_" + label, history=history[:4] + (settlement,) + paid[5:])
    for label, resources in (("zero", bytes(32)), ("cap", statement(0)[537:]),
                             ("unequal", u64(2) + u64(7) + u64(17) + u64(31))):
        verified = history[3][:-32] + resources
        yield replace(base, name="verified_resources_" + label,
                      history=history[:3] + (verified,) + paid[4:])
    last = identity(statement(180))
    large = tuple(next(events(i)) for i in range(180)) + tuple(events(180, True)) + (b"\7" + last + payment(180),)
    bank = replace(base, name="bank_181_last", history=large, record=last)
    yield bank
    yield replace(bank, name="bank_181_first", record=identity(statement(0)))
    yield replace(bank, name="bank_181_middle", record=identity(statement(90)))
    yield replace(bank, name="bank_181_unknown", record=h("unknown"), error="GENERATION_UNKNOWN")
    yield replace(bank, name="bank_181_current_fence", fence_mode="current")
    yield replace(bank, name="bank_181_stale_fence", fence_mode="wrong-root", error="GENERATION_RECOVERY_TRANSACTION_HEAD")
    yield replace(base, name="duplicate_prepare_replayed_before_record_lookup",
                  append_before_read=(history[0],), error="GENERATION_TASK_REPLAY")
    yield replace(base, name="unknown_measurement_cannot_claim_zero", history=history[:3],
                  append_before_read=(b"\4" + record + b"\2" + h("failure") + b"\1" + bytes(32),),
                  error="GENERATION_UNKNOWN_FULL_RESERVATION")
    yield replace(base, name="empty_job_identity", history=history[:2],
                  append_before_read=(history[2][:129] + text(b""),), error="GENERATION_PROVIDER_IDENTITY")
    yield replace(base, name="control_job_identity", history=history[:2],
                  append_before_read=(history[2][:129] + text(b"job\n"),), error="GENERATION_PROVIDER_IDENTITY")
    yield replace(base, name="oversized_job_identity", history=history[:2],
                  append_before_read=(history[2][:129] + text(b"j" * 513),), error="GENERATION_PROVIDER_IDENTITY")


def fixture_rows():
    for case in cases():
        yield {"name": case.name, "history": [raw.hex() for raw in case.history],
               "append_before_read": [raw.hex() for raw in case.append_before_read],
               "record": case.record.hex(), "fence": case.fence().hex()}


def observe(readback_image, fold_image, progress=None):
    inventory = list(cases())
    need(len(inventory) == len({case.name for case in inventory}) == CASE_COUNT, "Declared public readback inventory differs")
    results, calls = [], 0
    with tempfile.TemporaryDirectory(prefix="trnm-g44-observe-") as directory:
        for index, case in enumerate(inventory):
            path = Path(directory) / f"case-{index}.sqlite"
            connection = database(path, case.history)
            try:
                if case.append_before_read:
                    connection.execute("BEGIN IMMEDIATE")
                    for event in case.append_before_read:
                        append(connection, event)
                    connection.execute("COMMIT")
                before = image(connection)
                provider = ReadbackObserver(connection, readback_image, fold_image, case)
                status, packet = provider.run()
                after = image(connection)
                need(before == after, case.name + ": readback changed durable data")
                need(not provider.owner_calls and provider.committed is None
                     and 6 not in provider.actions and 33 not in provider.actions,
                     case.name + ": readback performed a write or owner operation")
                fields = None
                if case.error is not None:
                    need(status == 1, case.name + ": invalid readback accepted")
                    error = decode_error(packet)
                    need(error.kind == Kind.INVALID and INVALID_REASONS[error.detail] == case.error,
                         case.name + ": original error order differs: " + repr(error))
                    need(error.commit_phase == CommitPhase.NOT_ATTEMPTED, case.name + ": read-only commit phase differs")
                    if case.error == "GENERATION_UNKNOWN":
                        need(provider.commands == ["BEGIN DEFERRED", "COMMIT"],
                             case.name + ": unknown record was reported before the read COMMIT")
                else:
                    need(status == 0, case.name + ": valid readback refused")
                    count, root = before[0][0][3:5]
                    fields = wire.publication(packet, journal=JOURNAL, record=case.record,
                                              sequence=count, root=root)
                    need(provider.commands == ["BEGIN DEFERRED", "COMMIT"],
                         case.name + ": public readback performed another snapshot")
                calls += provider.native_calls
                row = {"name": case.name, "status": status, "packet": packet.hex(),
                       "fields": None if fields is None else {name: value.hex() for name, value in fields.items()},
                       "callbacks": provider.owner_calls, "commands": provider.commands,
                       "metadata": {"singleton": after[0][0][0], "configuration": after[0][0][1].hex(),
                                    "journal": after[0][0][2].hex(), "sequence": after[0][0][3],
                                    "root": after[0][0][4].hex()},
                       "journal": [{"sequence": n, "payload": p.hex(), "root": r.hex()} for n, p, r in after[1]],
                       "native_calls": provider.native_calls}
                results.append(row)
                if progress is not None:
                    progress(row)
            finally:
                connection.close()
    return {"cases": results, "native_calls": calls, "native_executed": True,
            "original_rust_compared": False, "production_activation": False}
