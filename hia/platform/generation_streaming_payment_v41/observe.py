"""Exercise genuine payment machine code with the retained mechanical SQLite I/O."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
import tempfile

from hia.platform.generation_streaming_prepare_v32.error_abi import (
    CommitPhase, INVALID_REASONS, Kind, decode_error)
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import (
    ANCHOR, JOURNAL, configuration, events, h, identity, statement, u64)
from hia.platform.generation_streaming_prepare_v32.qualify_prepare import MechanicalObserver
from hia.platform.generation_streaming_local_mutation_v33.qualify_local import database


def need(condition, message):
    if not condition:
        raise ValueError(message)


def payment(index=0, anchor=ANCHOR):
    body = statement(index)
    return (anchor + b"\2" + body[1:33] + identity(body) + body[65:97]
            + h(f"settlement-{index}") + u64(100) + u64(100))


def fence(stale):
    return u64(1) + u64(1) + h("stale-fence") * 2 if stale else bytes(80)


@dataclass(frozen=True)
class Case:
    name: str
    history: tuple[bytes, ...]
    record: bytes
    body: bytes = field(default_factory=lambda: statement(0))
    observed: bytes = field(default_factory=payment)
    operation: bytes = field(default_factory=lambda: h("settlement-0"))
    error: str | None = None
    callbacks: tuple[int, ...] = (18,)
    replay: bool = False
    callback_failure: bool = False
    stale_fence: bool = False

    def query(self):
        return (b"\2" + self.body[1:33] + self.record + self.body[65:97]
                + self.operation + u64(100))


class PaymentObserver(MechanicalObserver):
    def __init__(self, connection, payment_image, fold_image, case):
        super().__init__(connection, payment_image, fold_image)
        self.case, self.first = case, True

    def call(self, fn, packet, left, right):
        if fn is self.prepare and self.first:
            self.first = False
            packet = (b"GP41\1\0\0\0" + JOURNAL + configuration() + u64(7)
                      + self.case.record + fence(self.case.stale_fence))
        return super().call(fn, packet, left, right)

    def owner(self, op, raw):
        self.owner_calls.append(op)
        need(self.connection.in_transaction, "Payment owner left the write transaction")
        need(op == 18 and raw == self.case.query(), "Actual payment owner query differs")
        if self.case.callback_failure:
            return u64(7) + u64(Kind.CALLBACK)
        need(len(self.case.observed) == 321, "Fixture payment is not its typed wire")
        return u64(0) + self.case.observed


def image(connection):
    return (connection.execute("SELECT * FROM native_generation_meta_v2").fetchall(),
            connection.execute("SELECT * FROM native_generation_events_v2 ORDER BY sequence").fetchall())


def altered(raw, offset, replacement):
    return raw[:offset] + replacement + raw[offset + len(replacement):]


def cases():
    history = tuple(events(0, True))
    record = identity(statement(0))
    base = Case("new_payment", history, record)
    paid = history + (b"\7" + record + payment(),)
    yield base
    yield replace(base, name="payment_replay", history=paid, callbacks=(), replay=True)
    yield replace(base, name="replay_ignores_owner_failure", history=paid, callbacks=(),
                  replay=True, callback_failure=True)
    yield replace(base, name="unknown", record=h("unknown"), error="GENERATION_UNKNOWN", callbacks=())
    yield replace(base, name="recovery_fence", stale_fence=True,
                  error="GENERATION_RECOVERY_TRANSACTION_HEAD", callbacks=())
    yield replace(base, name="owner_failure", callback_failure=True)
    for prefix in range(1, 5):
        yield replace(base, name=f"settlement_unknown_{prefix}", history=history[:prefix],
                      error="GENERATION_SETTLEMENT_UNKNOWN", callbacks=())
    for tag, task in ((0, base.body[1:33]), (1, base.body[1:33]),
                      (3, base.body[1:33]), (2, h("different-task"))):
        yield replace(base, name=f"source_{tag}", observed=altered(payment(), 176, bytes([tag]) + task),
                      error="GENERATION_CANONICAL_PAYMENT_BINDING")
    for name, offset, error in (("subject", 209, "GENERATION_CANONICAL_PAYMENT_BINDING"),
                                ("beneficiary", 241, "GENERATION_CANONICAL_PAYMENT_BINDING"),
                                ("operation", 273, "GENERATION_PAYMENT_FENCE")):
        yield replace(base, name=name, observed=altered(payment(), offset, h("different")), error=error)
    for name, offset in (("gross", 305), ("credit", 313)):
        for amount in (0, 99, 101):
            yield replace(base, name=f"{name}_{amount}", observed=altered(payment(), offset, u64(amount)),
                          error="GENERATION_CANONICAL_PAYMENT_BINDING")
    for name, offset in (("network", 0), ("parameters", 32), ("genesis", 64)):
        yield replace(base, name=name, observed=altered(payment(), offset, h("foreign")),
                      error="GENERATION_NATIVE_CONTEXT")
    for name, offset, value in (("block", 96, h("changed")), ("state_root", 128, h("changed")),
                                ("height", 160, u64(2)), ("older_generation", 168, u64(0))):
        yield replace(base, name=name, observed=altered(payment(), offset, value),
                      error="GENERATION_STALE_OWNER_SNAPSHOT")
    for height in (2, 20, 10001):
        anchor = ANCHOR[:160] + u64(height) + u64(2)
        yield replace(base, name=f"later_owner_height_{height}", observed=payment(anchor=anchor))
    maximum = (1 << 64) - 1
    yield replace(base, name="maximum_owner_generation", observed=payment(anchor=ANCHOR[:160] + u64(maximum) * 2))
    bad_subject = altered(payment(), 209, h("bad-subject"))
    bad_operation = altered(payment(), 273, h("bad-operation"))
    for name, observed, error in (
            ("context_before_binding", altered(bad_subject, 0, h("foreign")), "GENERATION_NATIVE_CONTEXT"),
            ("stale_before_binding", altered(bad_subject, 96, h("changed")), "GENERATION_STALE_OWNER_SNAPSHOT"),
            ("operation_before_binding", altered(bad_subject, 273, h("bad-operation")), "GENERATION_PAYMENT_FENCE"),
            ("context_before_operation", altered(bad_operation, 0, h("foreign")), "GENERATION_NATIVE_CONTEXT")):
        yield replace(base, name=name, observed=observed, error=error)
    bank_history = tuple(next(events(i)) for i in range(180)) + tuple(events(180, True))
    yield replace(base, name="record_bank_boundary", history=bank_history,
                  record=identity(statement(180)), body=statement(180),
                  observed=payment(180), operation=h("settlement-180"))
    late = payment(anchor=ANCHOR[:160] + u64(10001) + u64(2))
    yield replace(base, name="late_payment_replay", history=history + (b"\7" + record + late,),
                  observed=bad_subject, replay=True, callbacks=())


def fixture_rows():
    for case in cases():
        yield {"name": case.name, "history": [raw.hex() for raw in case.history],
               "record": case.record.hex(), "body": case.body.hex(), "query": case.query().hex(),
               "observed": case.observed.hex(), "callback_failure": case.callback_failure,
               "stale_fence": case.stale_fence, "fence": fence(case.stale_fence).hex()}


def observe(payment_image, fold_image, progress=None):
    results, calls = [], 0
    with tempfile.TemporaryDirectory(prefix="trnm-g41-observe-") as directory:
        for index, case in enumerate(cases()):
            connection = database(Path(directory) / f"case-{index}.sqlite", case.history)
            try:
                before = image(connection)
                provider = PaymentObserver(connection, payment_image, fold_image, case)
                status, packet = provider.run(case.body)
                after = image(connection)
                need(tuple(provider.owner_calls) == case.callbacks, case.name + ": callback order differs")
                refused = case.error is not None or (case.callback_failure and not case.replay)
                if refused:
                    need(status == 1, case.name + ": refused operation accepted")
                    error = decode_error(packet)
                    need(error.commit_phase == CommitPhase.NOT_ATTEMPTED, case.name + ": commit phase differs")
                    if case.callback_failure:
                        need(error.kind == Kind.CALLBACK and error.arg0 == 7, case.name + ": callback token differs")
                    else:
                        need(error.kind == Kind.INVALID and INVALID_REASONS[error.detail] == case.error,
                             case.name + ": error differs: " + repr(error))
                    need(after == before and provider.committed is None, case.name + ": refusal changed state")
                else:
                    need(status == 0 and len(packet) == 72 and packet[:32] == case.record,
                         case.name + ": success record differs")
                    need(provider.committed == packet[32:72], case.name + ": acknowledged head differs")
                    need(provider.commands == ["BEGIN IMMEDIATE", "COMMIT", "BEGIN DEFERRED", "COMMIT"],
                         case.name + ": transaction lifecycle differs")
                    if case.replay:
                        need(after == before, case.name + ": replay changed state")
                    else:
                        expected = b"\7" + case.record + case.observed
                        need(after[1][:-1] == before[1] and after[1][-1][1] == expected,
                             case.name + ": Payment bytes or original prefix differ")
                    count, root = connection.execute("SELECT sequence,root FROM native_generation_meta_v2").fetchone()
                    need(packet[32:72] == u64(count) + root, case.name + ": durable head differs")
                calls += provider.native_calls
                row = {"name": case.name, "status": status, "packet": packet.hex(),
                       "callbacks": provider.owner_calls, "commands": provider.commands,
                       "metadata": {"singleton": after[0][0][0],
                                    "configuration": after[0][0][1].hex(),
                                    "journal": after[0][0][2].hex(),
                                    "sequence": after[0][0][3], "root": after[0][0][4].hex()},
                       "journal": [{"sequence": n, "payload": p.hex(), "root": r.hex()} for n, p, r in after[1]],
                       "native_calls": provider.native_calls}
                results.append(row)
                if progress is not None:
                    progress(row)
            finally:
                connection.close()
    return {"cases": results, "native_calls": calls, "native_executed": True,
            "original_rust_compared": False, "production_activation": False}
