"""Execute settlement HIA against SQLite and complete public-method fixtures."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
import tempfile

from hia.platform.generation_streaming_prepare_v32.error_abi import (
    CommitPhase, INVALID_REASONS, Kind, decode_error)
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import (
    ANCHOR, CHECKPOINT, JOURNAL, OWNER, PROVIDER, configuration, events, h,
    identity, statement, u32, u64)
from hia.platform.generation_streaming_prepare_v32.qualify_prepare import MechanicalObserver, word
from hia.platform.generation_streaming_local_mutation_v33.qualify_local import database

CASE_COUNT = 80


def need(condition, message):
    if not condition:
        raise ValueError(message)


def funding(body=None):
    body = statement(0) if body is None else body
    return {"status": "receipt", "output": identity(body).hex(), "owner": OWNER.hex(),
            "provider": PROVIDER.hex(), "remaining": 100, "deadline": 20}


def altered(raw, offset, replacement):
    return raw[:offset] + replacement + raw[offset + len(replacement):]


def fence(stale):
    return u64(1) + u64(1) + h("stale-fence") * 2 if stale else bytes(80)


@dataclass(frozen=True)
class Case:
    name: str
    history: tuple[bytes, ...]
    record: bytes
    body: bytes = field(default_factory=lambda: statement(0))
    exact_wire: bytes = b"exact-wire"
    operation: bytes = field(default_factory=lambda: h("settlement-0"))
    returned_query: bytes | None = None
    decision: int | None = 0
    error: str | None = None
    callbacks: tuple[int, ...] = (16, 17, 18)
    clock: bytes = CHECKPOINT
    anchor: bytes = ANCHOR
    row: dict | None = field(default_factory=funding)
    source: bytes | None = None
    callback_failure: int | None = None
    stale_fence: bool = False

    def query(self):
        if self.returned_query is not None:
            return self.returned_query
        return (b"\2" + self.body[1:33] + self.record + self.body[65:97]
                + self.operation + u64(100))


class SettlementObserver(MechanicalObserver):
    def __init__(self, connection, settlement_image, fold_image, case):
        super().__init__(connection, settlement_image, fold_image)
        self.case, self.first = case, True

    def call(self, fn, packet, left, right):
        if fn is self.prepare and self.first:
            self.first = False
            wire = self.case.exact_wire
            packet = (b"GS42\1\0\0\0" + JOURNAL + configuration() + u64(6)
                      + self.case.record + fence(self.case.stale_fence)
                      + u64(len(wire)) + wire[:4096])
        return super().call(fn, packet, left, right)

    def owner(self, op, raw):
        self.owner_calls.append(op)
        need(self.connection.in_transaction, "Settlement owner left the original write transaction")
        if op == 16:
            need(not raw, "Clock received a nonempty request")
        elif op == 17:
            need(raw == b"\2" + self.case.body[1:33], "Funding task differs")
        elif op == 18:
            need(raw == self.case.body + u64(len(self.case.exact_wire)),
                 "Settlement owner statement or complete wire length differs")
        else:
            raise ValueError("Unknown owner action")
        if self.case.callback_failure == op:
            return u64(7) + u64(Kind.CALLBACK)
        if op == 16:
            return u64(0) + self.case.clock
        if op == 17:
            self.observation = self.case.row
            source = raw if self.case.source is None else self.case.source
            return u64(0) + self.case.anchor + source + u64(self.case.row is not None)
        query = self.case.query()
        need(len(query) == 137, "Settlement result is not its typed query wire")
        return u64(0) + query


def image(connection):
    return (connection.execute("SELECT * FROM native_generation_meta_v2").fetchall(),
            connection.execute("SELECT * FROM native_generation_events_v2 ORDER BY sequence").fetchall())


def cases():
    body, history = statement(0), tuple(events(0, True))
    record = identity(body)
    base = Case("new_settlement", history[:4], record)
    query = base.query()
    yield base
    for size in (1, 4095, 4096):
        yield replace(base, name=f"wire_size_{size}", exact_wire=bytes(i % 251 for i in range(size)))
    for size in (0, 4097, 8192):
        yield replace(base, name=f"wire_size_{size}", exact_wire=bytes(i % 251 for i in range(size)),
                      decision=None, error="GENERATION_SETTLEMENT_FENCE")
    yield replace(base, name="pending_replay", history=history, decision=1, callbacks=())
    yield replace(base, name="replay_ignores_owner_failure", history=history, decision=1,
                  callbacks=(), callback_failure=18, clock=h("wrong-clock") + u64(0))
    paid = history + (b"\7" + record + ANCHOR + query + u64(100),)
    yield replace(base, name="paid_replay", history=paid, decision=2, callbacks=())
    for name, wire in (("different_replay", b"exact-wirX"), ("empty_replay", b""),
                       ("oversized_replay", b"exact-wire" + bytes(4097))):
        yield replace(base, name=name, history=history, exact_wire=wire, callbacks=(),
                      decision=None, error="GENERATION_SETTLEMENT_REPLAY")
    yield replace(base, name="unknown", record=h("unknown"), decision=None,
                  error="GENERATION_UNKNOWN", callbacks=())
    yield replace(base, name="recovery_fence", stale_fence=True, decision=None,
                  error="GENERATION_RECOVERY_TRANSACTION_HEAD", callbacks=())
    for prefix in (1, 2, 3):
        yield replace(base, name=f"unverified_{prefix}", history=history[:prefix], callbacks=(),
                      decision=None, error="GENERATION_SETTLEMENT_FENCE")
    yield replace(base, name="cancelled", history=history[:4] + (b"\5" + record + h("cancel"),),
                  callbacks=(), decision=None, error="GENERATION_SETTLEMENT_FENCE")
    failed = b"\4" + record + b"\0" + h("failure") + b"\0"
    yield replace(base, name="failed", history=history[:2] + (failed,), callbacks=(),
                  decision=None, error="GENERATION_SETTLEMENT_FENCE")
    yield replace(base, name="clock_epoch", clock=h("other-clock") + u64(200),
                  decision=None, error="GENERATION_CLOCK_CONTINUITY_UNKNOWN", callbacks=(16,))
    for now in (99, 10000, (1 << 64) - 1):
        yield replace(base, name=f"expired_{now}", clock=CHECKPOINT[:32] + u64(now),
                      decision=None, error="GENERATION_ORIGINAL_DEADLINE", callbacks=(16,))
    for now in (100, 9999):
        yield replace(base, name=f"valid_clock_{now}", clock=CHECKPOINT[:32] + u64(now))
    for tag in (0, 1, 3):
        yield replace(base, name=f"funding_source_{tag}", source=bytes([tag]) + body[1:33],
                      decision=None, error="GENERATION_NATIVE_SOURCE", callbacks=(16, 17))
    yield replace(base, name="funding_other_task", source=b"\2" + h("other-task"),
                  decision=None, error="GENERATION_NATIVE_SOURCE", callbacks=(16, 17))
    yield replace(base, name="missing_row", row=None, decision=None,
                  error="GENERATION_NATIVE_SOURCE_MISSING", callbacks=(16, 17))
    for name, row, reason in (
            ("reserved", {**funding(), "status": "reserved", "output": None}, "GENERATION_NATIVE_SOURCE_CLOSED"),
            ("closed", {**funding(), "status": "spent"}, "GENERATION_NATIVE_SOURCE_CLOSED"),
            ("output", {**funding(), "output": h("wrong").hex()}, "GENERATION_NATIVE_OUTPUT"),
            ("malformed_output", {**funding(), "output": "bad"}, "GENERATION_NATIVE_ROW"),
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
    for name, offset in (("network", 0), ("parameters", 32), ("genesis", 64)):
        yield replace(base, name=name, anchor=altered(ANCHOR, offset, h("foreign")),
                      decision=None, error="GENERATION_NATIVE_CONTEXT")
    for name, offset, value in (("block", 96, h("other")), ("state_root", 128, h("other")),
                                ("height", 160, u64(2)), ("older_generation", 168, u64(0))):
        yield replace(base, name=name, anchor=altered(ANCHOR, offset, value),
                      decision=None, error="GENERATION_STALE_OWNER_SNAPSHOT")
    for height in (1, 2, 19):
        yield replace(base, name=f"later_generation_height_{height}",
                      anchor=ANCHOR[:160] + u64(height) + u64(2))
    yield replace(base, name="maximum_generation", anchor=ANCHOR[:168] + u64((1 << 64) - 1))
    for tag in (0, 1, 3):
        yield replace(base, name=f"query_source_{tag}", returned_query=bytes([tag]) + query[1:],
                      decision=None, error="GENERATION_SETTLEMENT_WIRE")
    for name, offset in (("query_task", 1), ("query_subject", 33), ("query_beneficiary", 65)):
        yield replace(base, name=name, returned_query=altered(query, offset, h("different")),
                      decision=None, error="GENERATION_SETTLEMENT_WIRE")
    for amount in (0, 99, 101):
        yield replace(base, name=f"query_amount_{amount}", returned_query=query[:129] + u64(amount),
                      decision=None, error="GENERATION_SETTLEMENT_WIRE")
    yield replace(base, name="zero_operation", returned_query=altered(query, 97, bytes(32)))
    yield replace(base, name="operation_already_used", returned_query=altered(query, 97, h("operation-0")),
                  decision=None, error="GENERATION_SETTLEMENT_FENCE")
    for op in (16, 17, 18):
        yield replace(base, name=f"callback_failure_{op}", decision=None, callback_failure=op,
                      callbacks=tuple(x for x in (16, 17, 18) if x <= op))
    bad_query = altered(query, 33, h("wrong"))
    foreign, stale = altered(ANCHOR, 0, h("foreign")), altered(ANCHOR, 96, h("stale"))
    yield replace(base, name="query_before_context", anchor=foreign, returned_query=bad_query,
                  decision=None, error="GENERATION_SETTLEMENT_WIRE")
    yield replace(base, name="query_before_stale", anchor=stale, returned_query=bad_query,
                  decision=None, error="GENERATION_SETTLEMENT_WIRE")
    for size in (0, 4097):
        wire = b"x" * size
        yield replace(base, name=f"context_before_size_{size}", exact_wire=wire, anchor=foreign,
                      decision=None, error="GENERATION_NATIVE_CONTEXT")
        yield replace(base, name=f"stale_before_size_{size}", exact_wire=wire, anchor=stale,
                      decision=None, error="GENERATION_STALE_OWNER_SNAPSHOT")
        yield replace(base, name=f"query_before_size_{size}", exact_wire=wire, returned_query=bad_query,
                      decision=None, error="GENERATION_SETTLEMENT_WIRE")
        yield replace(base, name=f"callback_before_size_{size}", exact_wire=wire,
                      decision=None, callback_failure=18)
    bank_body = statement(180)
    bank_history = tuple(next(events(i)) for i in range(180)) + tuple(events(180, True))[:4]
    yield replace(base, name="record_bank_boundary", history=bank_history,
                  record=identity(bank_body), body=bank_body, row=funding(bank_body),
                  operation=h("settlement-180"), exact_wire=bytes(i % 251 for i in range(4096)))


def fixture_rows():
    for case in cases():
        yield {"name": case.name, "history": [raw.hex() for raw in case.history],
               "record": case.record.hex(), "body": case.body.hex(),
               "exact_wire": case.exact_wire.hex(), "query": case.query().hex(),
               "clock": case.clock.hex(), "anchor": case.anchor.hex(), "row": case.row,
               "source": (b"\2" + case.body[1:33] if case.source is None else case.source).hex(),
               "callback_failure": case.callback_failure, "stale_fence": case.stale_fence,
               "fence": fence(case.stale_fence).hex()}


def observe(settlement_image, fold_image, progress=None):
    results, calls = [], 0
    declared = list(cases())
    need(len(declared) == CASE_COUNT and len({c.name for c in declared}) == CASE_COUNT,
         "Declared settlement case inventory changed")
    with tempfile.TemporaryDirectory(prefix="trnm-g42-observe-") as directory:
        for index, case in enumerate(declared):
            connection = database(Path(directory) / f"case-{index}.sqlite", case.history)
            try:
                before = image(connection)
                provider = SettlementObserver(connection, settlement_image, fold_image, case)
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
                        need(error.kind == Kind.CALLBACK and error.arg0 == 7, case.name + ": callback identity differs")
                    else:
                        need(error.kind == Kind.INVALID and INVALID_REASONS[error.detail] == case.error,
                             case.name + ": error differs: " + repr(error))
                    need(after == before and provider.committed is None, case.name + ": refusal changed state")
                else:
                    need(status == 0 and len(packet) == 80 and packet[:32] == case.record
                         and word(packet, 72) == case.decision, case.name + ": decision differs")
                    need(provider.committed == packet[32:72], case.name + ": acknowledged head differs")
                    need(provider.commands == ["BEGIN IMMEDIATE", "COMMIT", "BEGIN DEFERRED", "COMMIT"],
                         case.name + ": transaction lifecycle differs")
                    if case.decision == 0:
                        wire = case.exact_wire
                        expected = (b"\6" + case.record + case.anchor + case.clock
                                    + case.query()[97:129] + u32(len(wire)) + wire)
                        need(after[1][:-1] == before[1] and after[1][-1][1] == expected,
                             case.name + ": Settlement bytes or original prefix differ")
                    else:
                        need(after == before, case.name + ": replay changed state")
                    count, root = connection.execute("SELECT sequence,root FROM native_generation_meta_v2").fetchone()
                    need(packet[32:72] == u64(count) + root, case.name + ": durable head differs")
                calls += provider.native_calls
                row = {"name": case.name, "status": status, "packet": packet.hex(),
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
