"""Observe actual HIA BEGIN using the unchanged V32 testing I/O transport."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
import tempfile

from hia.platform.generation_streaming_prepare_v32.error_abi import (
    CommitPhase, INVALID_REASONS, Kind, decode_error)
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import (
    ANCHOR, CHECKPOINT, JOURNAL, OWNER, PROVIDER, configuration, events, h,
    identity, statement, u64)
from hia.platform.generation_streaming_prepare_v32.qualify_prepare import MechanicalObserver, word
from hia.platform.generation_streaming_local_mutation_v33.qualify_local import database


def need(condition, message):
    if not condition:
        raise ValueError(message)


def funding():
    return {"status": "reserved", "output": None, "owner": OWNER.hex(),
            "provider": PROVIDER.hex(), "remaining": 100, "deadline": 20}


@dataclass(frozen=True)
class Case:
    name: str
    history: tuple[bytes, ...]
    record: bytes
    body: bytes = field(default_factory=lambda: statement(0))
    decision: int | None = 0
    error: str | None = None
    callbacks: tuple[int, ...] = (16, 17, 18)
    clock: bytes = CHECKPOINT
    anchor: bytes = ANCHOR
    row: dict | None = field(default_factory=funding)
    source: bytes | None = None
    callback_failure: int | None = None
    stale_fence: bool = False


class DispatchObserver(MechanicalObserver):
    """Reuse only mechanical action handling; replace the initial input wire."""
    def __init__(self, connection, dispatch_image, fold_image, case):
        super().__init__(connection, dispatch_image, fold_image)
        self.case, self.first = case, True

    def call(self, fn, packet, left, right):
        if fn is self.prepare and self.first:
            self.first = False
            fence = u64(int(self.case.stale_fence)) + bytes(72)
            packet = (b"GD40\1\0\0\0" + JOURNAL + configuration() + u64(1)
                      + self.case.record + fence)
        return super().call(fn, packet, left, right)

    def owner(self, op, raw):
        self.owner_calls.append(op)
        need(self.connection.in_transaction, "Owner left the original write transaction")
        if self.case.callback_failure == op:
            return u64(7) + u64(Kind.CALLBACK)
        if op == 16:
            need(not raw, "Clock received a nonempty request")
            return u64(0) + self.case.clock
        if op == 17:
            need(raw == b"\2" + self.case.body[1:33], "Funding task differs")
            self.observation = self.case.row
            source = raw if self.case.source is None else self.case.source
            return u64(0) + self.case.anchor + source + u64(self.case.row is not None)
        if op == 18:
            need(raw == self.case.body + JOURNAL, "Actual statement/journal claim differs")
            return u64(0)
        raise ValueError("Unknown owner action")


def image(connection):
    return (connection.execute("SELECT * FROM native_generation_meta_v2").fetchall(),
            connection.execute("SELECT * FROM native_generation_events_v2 ORDER BY sequence").fetchall())


def cases():
    body, history = statement(0), tuple(events(0, True))
    record = identity(body)
    base = Case("new_intent", history[:1], record)
    yield base
    for name, prefix, decision in (("pending", 2, 1), ("pending_bound", 3, 1), ("verified", 4, 2)):
        yield replace(base, name=name, history=history[:prefix], decision=decision, callbacks=())
    cancelled = b"\5" + record + h("cancel")
    for prefix in (1, 2):
        yield replace(base, name=f"cancel_overrides_intent_{prefix}",
                      history=history[:prefix] + (cancelled,), decision=2, callbacks=())
    for kind in range(4):
        failed = b"\4" + record + bytes([kind]) + h("failure") + b"\0"
        yield replace(base, name=f"failure_{kind}_overrides_pending",
                      history=history[:2] + (failed,), decision=2, callbacks=())
    yield replace(base, name="unknown", record=h("unknown"), decision=None,
                  error="GENERATION_UNKNOWN", callbacks=())
    yield replace(base, name="recovery_fence", stale_fence=True, decision=None,
                  error="GENERATION_RECOVERY_TRANSACTION_HEAD", callbacks=())
    yield replace(base, name="clock_epoch", clock=h("other-clock") + u64(200),
                  decision=None, error="GENERATION_CLOCK_CONTINUITY_UNKNOWN", callbacks=(16,))
    for now in (99, 10000, (1 << 64) - 1):
        yield replace(base, name=f"expired_{now}", clock=CHECKPOINT[:32] + u64(now),
                      decision=None, error="GENERATION_ORIGINAL_DEADLINE", callbacks=(16,))
    for now in (100, 9999):
        yield replace(base, name=f"valid_clock_{now}", clock=CHECKPOINT[:32] + u64(now))
    yield replace(base, name="source_changed", source=b"\2" + h("other-task"),
                  decision=None, error="GENERATION_NATIVE_SOURCE", callbacks=(16, 17))
    yield replace(base, name="missing_row", row=None, decision=None,
                  error="GENERATION_NATIVE_SOURCE_MISSING", callbacks=(16, 17))
    yield replace(base, name="receipt", row={**funding(), "status": "receipt", "output": record.hex()})
    for name, row, reason in (
            ("closed_status", {**funding(), "status": "spent"}, "GENERATION_NATIVE_SOURCE_CLOSED"),
            ("reserved_output", {**funding(), "output": record.hex()}, "GENERATION_NATIVE_OUTPUT"),
            ("receipt_output", {**funding(), "status": "receipt", "output": h("wrong").hex()}, "GENERATION_NATIVE_OUTPUT"),
            ("bad_owner", {**funding(), "owner": 3}, "GENERATION_NATIVE_ROW"),
            ("changed_owner", {**funding(), "owner": h("changed").hex()}, "GENERATION_NATIVE_PIN"),
            ("changed_provider", {**funding(), "provider": h("changed").hex()}, "GENERATION_NATIVE_PIN"),
            ("bad_remaining", {**funding(), "remaining": "100"}, "GENERATION_NATIVE_ROW"),
            ("zero_remaining", {**funding(), "remaining": 0}, "GENERATION_NATIVE_PIN"),
            ("repin", {**funding(), "remaining": 99}, "GENERATION_NATIVE_REPIN"),
            ("bad_deadline", {**funding(), "deadline": None}, "GENERATION_NATIVE_ROW"),
            ("changed_deadline", {**funding(), "deadline": 21}, "GENERATION_NATIVE_PIN")):
        yield replace(base, name=name, row=row, decision=None, error=reason, callbacks=(16, 17))
    yield replace(base, name="chain_deadline", anchor=ANCHOR[:160] + u64(20) + ANCHOR[168:],
                  decision=None, error="GENERATION_NATIVE_PIN", callbacks=(16, 17))
    yield replace(base, name="context_after_claim", anchor=h("foreign") + ANCHOR[32:],
                  decision=None, error="GENERATION_NATIVE_CONTEXT")
    yield replace(base, name="stale_anchor_after_claim", anchor=ANCHOR[:96] + h("block2") + ANCHOR[128:],
                  decision=None, error="GENERATION_STALE_OWNER_SNAPSHOT")
    for op in (16, 17, 18):
        yield replace(base, name=f"callback_failure_{op}", decision=None, callback_failure=op,
                      callbacks=tuple(x for x in (16, 17, 18) if x <= op))
    second = statement(1)
    second = second[:473] + body[473:505] + second[505:]
    prepared = b"\0" + ANCHOR + CHECKPOINT + second + OWNER + PROVIDER + u64(100) + u64(20)
    yield replace(base, name="operation_conflict_after_claim", body=second, record=identity(second),
                  history=history[:2] + (prepared,), decision=None, error="GENERATION_DISPATCH_FENCE")
    yield replace(base, name="record_bank_boundary", history=tuple(next(events(i)) for i in range(181)),
                  record=identity(statement(180)), body=statement(180))


def observe(dispatch_image, fold_image, progress=None):
    results, calls = [], 0
    with tempfile.TemporaryDirectory(prefix="trnm-g40-observe-") as directory:
        for index, case in enumerate(cases()):
            connection = database(Path(directory) / f"case-{index}.sqlite", case.history)
            try:
                before = image(connection)
                provider = DispatchObserver(connection, dispatch_image, fold_image, case)
                status, packet = provider.run(case.body)
                if status == 0:
                    packet += bytes(provider.coordinate[4168:4176])
                after = image(connection)
                need(tuple(provider.owner_calls) == case.callbacks, case.name + ": callback order differs")
                if case.decision is None:
                    need(status == 1, case.name + ": refused operation accepted")
                    error = decode_error(packet)
                    need(error.commit_phase == CommitPhase.NOT_ATTEMPTED, case.name + ": commit phase differs")
                    if case.callback_failure is not None:
                        need(error.kind == Kind.CALLBACK and error.arg0 == 7, case.name + ": callback token differs")
                    else:
                        need(error.kind == Kind.INVALID and INVALID_REASONS[error.detail] == case.error,
                             case.name + ": error differs: " + repr(error))
                    need(after == before and provider.committed is None, case.name + ": refusal wrote state")
                else:
                    need(status == 0 and packet[:32] == case.record and word(packet, 72) == case.decision,
                         case.name + ": dispatch result differs")
                    need(provider.committed == packet[32:72], case.name + ": acknowledged head differs")
                    need(provider.commands == ["BEGIN IMMEDIATE", "COMMIT", "BEGIN DEFERRED", "COMMIT"],
                         case.name + ": transaction lifecycle differs")
                    if case.decision == 0:
                        expected = b"\1" + case.record + case.anchor + case.clock
                        need(after[1][:-1] == before[1] and after[1][-1][1] == expected,
                             case.name + ": Intent bytes/prefix differ")
                    else:
                        need(after == before, case.name + ": replay changed complete state")
                    count, root = connection.execute("SELECT sequence,root FROM native_generation_meta_v2").fetchone()
                    need(packet[32:72] == u64(count) + root, case.name + ": durable head differs")
                calls += provider.native_calls
                row = {"name": case.name, "status": status, "packet": packet.hex(),
                       "callbacks": provider.owner_calls, "commands": provider.commands,
                       "journal": [{"sequence": n, "payload": p.hex(), "root": r.hex()} for n, p, r in after[1]],
                       "native_calls": provider.native_calls}
                results.append(row)
                if progress is not None:
                    progress(row)
            finally:
                connection.close()
    return {"cases": results, "native_calls": calls, "native_executed": True,
            "original_rust_compared": False, "production_activation": False}
