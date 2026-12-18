"""Execute genuine read-only reobservation HIA across separate SQLite snapshots."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
import hashlib
from pathlib import Path
import sqlite3
import tempfile

from hia.platform.generation_streaming_prepare_v32.error_abi import (
    CommitPhase, INVALID_REASONS, Kind, decode_error)
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import (
    ANCHOR, JOURNAL, NAMESPACE, configuration, events, h, identity, statement, u64)
from hia.platform.generation_streaming_prepare_v32.qualify_prepare import MechanicalObserver, word
from hia.platform.generation_streaming_local_mutation_v33.qualify_local import append, database, expected_fence
from hia.platform.generation_streaming_payment_v41.observe import altered, image, payment

CASE_COUNT = 64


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
    body: bytes = field(default_factory=lambda: statement(0))
    recorded: bytes = field(default_factory=payment)
    observed: bytes = field(default_factory=payment)
    error: str | None = None
    callbacks: tuple[int, ...] = (18,)
    callback_failure: bool = False
    callback_append: tuple[bytes, ...] = ()
    fence_mode: str | None = None

    def query(self):
        return self.recorded[176:305] + u64(100)

    def fence(self):
        expected = expected_fence(self, history_head(self.history))
        return bytes(80) if expected is None else u64(1) + u64(expected[0]) + expected[1]


class ReobserveObserver(MechanicalObserver):
    def __init__(self, connection, reobserve_image, fold_image, case, path):
        super().__init__(connection, reobserve_image, fold_image)
        self.case, self.path, self.first = case, path, True

    def call(self, fn, packet, left, right):
        if fn is self.prepare and self.first:
            self.first = False
            packet = (b"GR43\1\0\0\0" + JOURNAL + configuration() + u64(8)
                      + self.case.record + self.case.fence())
        return super().call(fn, packet, left, right)

    def owner(self, op, raw):
        self.owner_calls.append(op)
        need(not self.connection.in_transaction, "Reobservation owner overlaps the original snapshot")
        need(self.commands == ["BEGIN DEFERRED", "COMMIT"], "Original snapshot did not finish before owner")
        need(op == 18 and raw == self.case.query(), "Actual original-payment query differs")
        if self.case.callback_append:
            with sqlite3.connect(str(self.path), isolation_level=None) as other:
                other.execute("BEGIN IMMEDIATE")
                for payload in self.case.callback_append:
                    append(other, payload)
                other.execute("COMMIT")
        if self.case.callback_failure:
            return u64(7) + u64(Kind.CALLBACK)
        need(len(self.case.observed) == 321, "Fixture observation is not its typed wire")
        return u64(0) + self.case.observed

    def run(self, body):
        status, packet = super().run(body)
        if status == 0:
            need(word(self.coordinate, 24) == 321, "Successful reobservation has another width")
            packet = bytes(self.coordinate[4096:4417])
        return status, packet


def cases():
    history = tuple(events(0, True))
    record = identity(statement(0))
    paid = history + (b"\7" + record + payment(),)
    base = Case("same_payment_observation", paid, record)
    yield base
    yield replace(base, name="current_recovery_fence", fence_mode="current")
    yield replace(base, name="unknown", record=h("unknown"), error="GENERATION_UNKNOWN", callbacks=())
    yield replace(base, name="fence_before_unknown", record=h("unknown"), fence_mode="wrong-root",
                  error="GENERATION_RECOVERY_TRANSACTION_HEAD", callbacks=())
    yield replace(base, name="stale_fence", fence_mode="wrong-root",
                  error="GENERATION_RECOVERY_TRANSACTION_HEAD", callbacks=())
    yield replace(base, name="owner_failure", callback_failure=True)
    for prefix in range(1, 6):
        yield replace(base, name=f"unrecorded_{prefix}", history=history[:prefix],
                      error="GENERATION_PAYMENT_UNRECORDED", callbacks=())
    for tag, task in ((0, base.body[1:33]), (1, base.body[1:33]),
                      (3, base.body[1:33]), (2, h("different-task"))):
        yield replace(base, name=f"source_{tag}", observed=altered(payment(), 176, bytes([tag]) + task),
                      error="GENERATION_CANONICAL_PAYMENT_BINDING")
    for name, offset, error in (("subject", 209, "GENERATION_CANONICAL_PAYMENT_BINDING"),
                                ("beneficiary", 241, "GENERATION_CANONICAL_PAYMENT_BINDING"),
                                ("operation", 273, "GENERATION_PAYMENT_REOBSERVATION")):
        yield replace(base, name=name, observed=altered(payment(), offset, h("different")), error=error)
    for name, offset in (("gross", 305), ("credit", 313)):
        for amount in (0, 99, 101, (1 << 64) - 1):
            yield replace(base, name=f"{name}_{amount}", observed=altered(payment(), offset, u64(amount)),
                          error="GENERATION_CANONICAL_PAYMENT_BINDING")
    for name, offset in (("network", 0), ("parameters", 32), ("genesis", 64)):
        yield replace(base, name=name, observed=altered(payment(), offset, h("foreign")),
                      error="GENERATION_NATIVE_CONTEXT")
    for name, offset, value in (("block", 96, h("changed")), ("state_root", 128, h("changed")),
                                ("height", 160, u64(2)), ("older_generation", 168, u64(0))):
        yield replace(base, name=name, observed=altered(payment(), offset, value),
                      error="GENERATION_STALE_OWNER_SNAPSHOT")
    for height in (0, 2, 20, 10001):
        yield replace(base, name=f"later_generation_height_{height}",
                      observed=payment(anchor=ANCHOR[:160] + u64(height) + u64(2)))
    yield replace(base, name="maximum_generation", observed=payment(anchor=ANCHOR[:160] + u64((1 << 64) - 1) * 2))
    bad_subject = altered(payment(), 209, h("bad-subject"))
    bad_operation = altered(payment(), 273, h("bad-operation"))
    for name, observed, error in (
            ("binding_before_operation", altered(bad_subject, 273, h("bad-operation")), "GENERATION_CANONICAL_PAYMENT_BINDING"),
            ("source_before_operation", altered(bad_operation, 176, b"\1"), "GENERATION_CANONICAL_PAYMENT_BINDING"),
            ("context_before_binding", altered(bad_subject, 0, h("foreign")), "GENERATION_NATIVE_CONTEXT"),
            ("stale_before_binding", altered(bad_subject, 96, h("changed")), "GENERATION_STALE_OWNER_SNAPSHOT"),
            ("context_before_operation", altered(bad_operation, 0, h("foreign")), "GENERATION_NATIVE_CONTEXT"),
            ("stale_before_operation", altered(bad_operation, 96, h("changed")), "GENERATION_STALE_OWNER_SNAPSHOT")):
        yield replace(base, name=name, observed=observed, error=error)
    late = payment(anchor=ANCHOR[:160] + u64(10001) + u64(2))
    late_case = replace(base, name="later_than_recorded_observation", history=history + (b"\7" + record + late,),
                        recorded=late, observed=payment(anchor=ANCHOR[:160] + u64(0) + u64(3)))
    yield late_case
    yield replace(late_case, name="older_than_recorded_observation", observed=payment(),
                  error="GENERATION_STALE_OWNER_SNAPSHOT")
    concurrent = (next(events(1)),)
    yield replace(base, name="same_generation_append", callback_append=concurrent,
                  error="GENERATION_PAYMENT_JOURNAL_CHANGED")
    yield replace(base, name="two_same_generation_appends", callback_append=concurrent + (next(events(2)),),
                  error="GENERATION_PAYMENT_JOURNAL_CHANGED")
    yield replace(base, name="fence_before_changed_head", fence_mode="current", callback_append=concurrent,
                  error="GENERATION_RECOVERY_TRANSACTION_HEAD")
    yield replace(base, name="full_second_replay_unknown_record", callback_append=(b"\5" + h("unknown") + h("reason"),),
                  error="GENERATION_UNKNOWN")
    yield replace(base, name="full_second_replay_foreign_context", callback_append=(altered(next(events(1)), 1, h("foreign")),),
                  error="GENERATION_NATIVE_CONTEXT")
    yield replace(base, name="binding_before_changed_head", callback_append=concurrent, observed=bad_subject,
                  error="GENERATION_CANONICAL_PAYMENT_BINDING")
    yield replace(base, name="operation_before_changed_head", callback_append=concurrent, observed=bad_operation,
                  error="GENERATION_PAYMENT_REOBSERVATION")
    yield replace(base, name="context_before_changed_head", callback_append=concurrent,
                  observed=altered(payment(), 0, h("foreign")), error="GENERATION_NATIVE_CONTEXT")
    yield replace(base, name="owner_failure_after_external_append", callback_append=concurrent, callback_failure=True)
    yield replace(base, name="owner_failure_before_observation_validation", callback_failure=True,
                  observed=altered(payment(), 0, h("foreign")))
    yield replace(base, name="current_fence_unrecorded", history=history, fence_mode="current",
                  error="GENERATION_PAYMENT_UNRECORDED", callbacks=())
    yield replace(base, name="current_fence_bad_binding", fence_mode="current", observed=bad_subject,
                  error="GENERATION_CANONICAL_PAYMENT_BINDING")
    yield replace(base, name="stale_before_changed_head", callback_append=concurrent,
                  observed=altered(payment(), 168, u64(0)), error="GENERATION_STALE_OWNER_SNAPSHOT")
    record180 = identity(statement(180))
    bank = replace(base, name="record_bank_boundary", history=tuple(next(events(i)) for i in range(180))
                   + tuple(events(180, True)) + (b"\7" + record180 + payment(180),),
                   record=record180, body=statement(180), recorded=payment(180), observed=payment(180))
    yield bank
    yield replace(bank, name="bank_second_snapshot_append", callback_append=(next(events(181)),),
                  error="GENERATION_PAYMENT_JOURNAL_CHANGED")
    yield replace(bank, name="bank_current_fence", fence_mode="current")
    yield replace(bank, name="bank_bad_credit", observed=altered(payment(180), 313, u64(99)),
                  error="GENERATION_CANONICAL_PAYMENT_BINDING")
    yield replace(bank, name="bank_stale_fence", fence_mode="wrong-root", callbacks=(),
                  error="GENERATION_RECOVERY_TRANSACTION_HEAD")


def fixture_rows():
    for case in cases():
        yield {"name": case.name, "history": [raw.hex() for raw in case.history],
               "record": case.record.hex(), "body": case.body.hex(), "query": case.query().hex(),
               "observed": case.observed.hex(), "callback_failure": case.callback_failure,
               "callback_append": [raw.hex() for raw in case.callback_append],
               "stale_fence": case.fence_mode == "wrong-root", "fence": case.fence().hex()}


def observe(reobserve_image, fold_image, progress=None):
    inventory = list(cases())
    need(len(inventory) == len({case.name for case in inventory}) == CASE_COUNT, "Declared reobservation inventory differs")
    results, calls = [], 0
    with tempfile.TemporaryDirectory(prefix="trnm-g43-observe-") as directory:
        for index, case in enumerate(inventory):
            path = Path(directory) / f"case-{index}.sqlite"
            connection = database(path, case.history)
            try:
                before = image(connection)
                provider = ReobserveObserver(connection, reobserve_image, fold_image, case, path)
                status, packet = provider.run(case.body)
                after = image(connection)
                need(tuple(provider.owner_calls) == case.callbacks, case.name + ": callback order differs")
                need(provider.committed is None and 6 not in provider.actions and 33 not in provider.actions,
                     case.name + ": read-only operation emitted a write or committed checkpoint")
                if case.error is not None or case.callback_failure:
                    need(status == 1, case.name + ": refused operation accepted")
                    error = decode_error(packet)
                    need(error.commit_phase == CommitPhase.NOT_ATTEMPTED, case.name + ": read-only commit phase differs")
                    if case.callback_failure:
                        need(error.kind == Kind.CALLBACK and error.arg0 == 7, case.name + ": callback cause differs")
                    else:
                        need(error.kind == Kind.INVALID and INVALID_REASONS[error.detail] == case.error,
                             case.name + ": original error differs: " + repr(error))
                else:
                    need(status == 0 and packet == case.observed and len(packet) == 321,
                         case.name + ": complete returned observation differs")
                    need(provider.commands == ["BEGIN DEFERRED", "COMMIT", "BEGIN DEFERRED", "COMMIT"],
                         case.name + ": separate snapshot lifecycle differs")
                external = case.callback_append if provider.owner_calls else ()
                expected_rows = list(before[1])
                count, root = before[0][0][3:5]
                for event in external:
                    count += 1
                    root = hashlib.sha256(NAMESPACE + JOURNAL + root + u64(count) + u64(len(event)) + event).digest()
                    expected_rows.append((count, event, root))
                expected_meta = before[0][0][:3] + (count, root)
                need(after == ([expected_meta], expected_rows), case.name + ": own operation changed durable state")
                calls += provider.native_calls
                row = {"name": case.name, "status": status, "packet": packet.hex(),
                       "callbacks": provider.owner_calls, "commands": provider.commands,
                       "metadata": {"singleton": after[0][0][0], "configuration": after[0][0][1].hex(),
                                    "journal": after[0][0][2].hex(), "sequence": count, "root": root.hex()},
                       "journal": [{"sequence": n, "payload": p.hex(), "root": r.hex()} for n, p, r in after[1]],
                       "native_calls": provider.native_calls}
                results.append(row)
                if progress is not None:
                    progress(row)
            finally:
                connection.close()
    return {"cases": results, "native_calls": calls, "native_executed": True,
            "original_rust_compared": False, "production_activation": False}
