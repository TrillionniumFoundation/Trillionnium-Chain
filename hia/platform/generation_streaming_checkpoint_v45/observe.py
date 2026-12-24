"""Execute the HIA checkpoint against physical SQLite and complete native banks.

This fixture carrier does not replay events or calculate a successful checkpoint.
SHA-512 below constructs only external recovery-fence test inputs. The separate
frozen public Rust caller supplies the independent checkpoint result.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
from pathlib import Path
import sqlite3
import struct
import tempfile

from hia.platform.generation_streaming_prepare_v32.error_abi import (
    CommitPhase, INVALID_REASONS, Kind, decode_error)
from hia.platform.generation_streaming_prepare_v32.fold_fixtures import (
    JOURNAL, NAMESPACE, configuration, events, h, identity, statement, text, u64)
from hia.platform.generation_streaming_prepare_v32.qualify_prepare import (
    EVENTS, META, MechanicalObserver, word)
from hia.platform.generation_streaming_payment_v41.observe import payment
from hia.platform.generation_streaming_checkpoint_v45 import wire

CASE_COUNT = 96


def need(condition, message):
    if not condition:
        raise ValueError(message)


def fixture_head(history, journal):
    root = bytes(32)
    for sequence, event in enumerate(history, 1):
        root = hashlib.sha256(NAMESPACE + journal + root + u64(sequence) + u64(len(event)) + event).digest()
    return len(history), root


@dataclass(frozen=True)
class Case:
    name: str
    history: tuple[bytes, ...]
    error: str | None = None
    append_before_read: tuple[bytes, ...] = ()
    mutations: tuple[tuple[str, tuple], ...] = ()
    encoded_configuration: bytes = configuration()
    journal_identity: bytes = JOURNAL
    fence_mode: str | None = None
    fence_before_append: bool = False

    def fence(self):
        if self.fence_mode is None:
            return bytes(80)
        history = self.history if self.fence_before_append else self.history + self.append_before_read
        count, head = fixture_head(history, self.journal_identity)
        config = self.encoded_configuration
        context = hashlib.sha512(b"TRNM/M12/full-generation-recovery/context/v3\0"
            + len(config).to_bytes(8, "big") + config + self.journal_identity).digest()
        sequence = count + 1
        root = hashlib.sha512(b"TRNM/M12/full-generation-recovery/checkpoint/v3\0"
            + context + sequence.to_bytes(8, "big") + head).digest()
        if self.fence_mode == "wrong-root":
            root = bytes([root[0] ^ 1]) + root[1:]
        elif self.fence_mode == "wrong-sequence":
            sequence += 17
        elif self.fence_mode == "foreign-context":
            root = hashlib.sha512(b"foreign-checkpoint-context").digest()
        elif self.fence_mode == "maximum-sequence":
            sequence = (1 << 64) - 1
        else:
            need(self.fence_mode == "current", "Unknown external fence fixture")
        return u64(1) + u64(sequence) + root


def sql_value(value):
    if isinstance(value, bytes):
        return {"blob": value.hex()}
    if type(value) is int:
        return {"integer": value}
    if type(value) is str:
        return {"text": value}
    if value is None:
        return {"null": True}
    if type(value) is float:
        return {"real_bits": struct.pack("<d", value).hex()}
    raise ValueError("Unknown physical SQLite value")


def image(connection):
    def rows(sql):
        return [[sql_value(value) for value in row] for row in connection.execute(sql)]
    return {"application_id": connection.execute("PRAGMA application_id").fetchone()[0],
            "user_version": connection.execute("PRAGMA user_version").fetchone()[0],
            "schema": rows("SELECT type,name,tbl_name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name,tbl_name"),
            "metadata": rows("SELECT * FROM native_generation_meta_v2 ORDER BY singleton"),
            "journal": rows("SELECT * FROM native_generation_events_v2 ORDER BY sequence")}


def append_raw(connection, payload):
    journal, count, prior = connection.execute(
        "SELECT journal,sequence,root FROM native_generation_meta_v2 WHERE singleton=1").fetchone()
    count += 1
    root = hashlib.sha256(NAMESPACE + journal + prior + u64(count) + u64(len(payload)) + payload).digest()
    connection.execute("INSERT INTO native_generation_events_v2 VALUES(?,?,?)", (count, payload, root))
    connection.execute("UPDATE native_generation_meta_v2 SET sequence=?,root=? WHERE singleton=1", (count, root))


def database(path, case):
    connection = sqlite3.connect(path, isolation_level=None)
    connection.execute(META)
    connection.execute(EVENTS)
    connection.execute("PRAGMA application_id=1347307314")
    connection.execute("PRAGMA user_version=2")
    connection.execute("INSERT INTO native_generation_meta_v2 VALUES(1,?,?,0,?)",
                       (case.encoded_configuration, case.journal_identity, bytes(32)))
    connection.execute("BEGIN IMMEDIATE")
    for event in case.history:
        append_raw(connection, event)
    connection.execute("COMMIT")
    return connection


class CheckpointObserver(MechanicalObserver):
    def __init__(self, connection, checkpoint_image, fold_image, case):
        super().__init__(connection, checkpoint_image, fold_image)
        self.case, self.first = case, True

    def call(self, fn, packet, left, right):
        if fn is self.prepare and self.first:
            self.first = False
            packet = (wire.REQUEST_MAGIC + self.case.journal_identity
                      + self.case.encoded_configuration + u64(wire.OPERATION))
            need(len(packet) == wire.REQUEST_BYTES, "Checkpoint request width differs")
        return super().call(fn, packet, left, right)

    def owner(self, op, raw):
        raise ValueError("Public checkpoint must not invoke an owner callback")

    def run(self):
        status, packet = super().run(statement(0))
        if status == 0:
            need(word(self.coordinate, 24) == wire.PUBLICATION_BYTES, "Checkpoint publication width differs")
        return status, packet


def cases():
    record = identity(statement(0))
    history = tuple(events(0, True))
    paid = history + (b"\7" + record + payment(),)
    base = Case("paid", paid)
    for prefix in range(7):
        yield replace(base, name=f"lifecycle_prefix_{prefix}", history=paid[:prefix])
    for mode in ("current", "wrong-root"):
        for prefix in (0, 1, 3, 6):
            yield replace(base, name=f"ignored_{mode}_fence_prefix_{prefix}", history=paid[:prefix], fence_mode=mode)
    for mode in ("wrong-sequence", "foreign-context", "maximum-sequence"):
        yield replace(base, name="ignored_" + mode, fence_mode=mode)
    for index, label in enumerate(("network", "parameters", "genesis")):
        config = bytearray(configuration())
        config[index * 32:(index + 1) * 32] = h("other-" + label)
        yield replace(base, name="empty_context_" + label, history=(), encoded_configuration=bytes(config))
    for maximum in (1, 32):
        yield replace(base, name=f"empty_limit_{maximum}", history=(), encoded_configuration=configuration(maximum))
    yield replace(base, name="one_record_limit_one", history=paid[:1], encoded_configuration=configuration(1))
    for prefix in (0, 6):
        yield replace(base, name=f"journal_context_{prefix}", history=paid[:prefix], journal_identity=h("other-journal"))
    for prefix in (1, 3, 5):
        yield replace(base, name=f"external_append_ignores_prior_fence_{prefix}", history=paid[:prefix],
                      append_before_read=paid[prefix:], fence_mode="current", fence_before_append=True)
    for kind, label in enumerate(("invalid_proof", "failed", "unknown", "resource_overrun")):
        amounts = (("none", None),) if kind == 2 else (("none", None), ("zero", bytes(32)),
                    ("overrun", u64((1 << 64) - 1) * 4))
        for amount, resources in amounts:
            failure = bytes([kind]) + h("failure") + (b"\0" if resources is None else b"\1" + resources)
            failed = history[:3] + (b"\4" + record + failure,)
            yield replace(base, name=f"failure_{label}_{amount}", history=failed)
            yield replace(base, name=f"cancel_failure_{label}_{amount}", history=failed + (b"\5" + record + h("cancel"),))
    for prefix in (1, 2, 3, 4):
        yield replace(base, name=f"cancel_prefix_{prefix}", history=history[:prefix] + (b"\5" + record + h("cancel"),))
    yield replace(base, name="utf8_job_512", history=history[:2]
                  + (history[2][:129] + text("界".encode() * 170 + b"xy"),) + paid[3:])
    yield replace(base, name="settlement_wire_4096", history=history[:4]
                  + (history[4][:281] + text(bytes(range(256)) * 16),) + paid[5:])
    last = identity(statement(180))
    large = tuple(next(events(i)) for i in range(180)) + tuple(events(180, True)) + (b"\7" + last + payment(180),)
    yield replace(base, name="bank_181", history=large)
    yield replace(base, name="bank_181_ignored_stale_fence", history=large, fence_mode="wrong-root")

    def meta(column, value):
        return (f"UPDATE native_generation_meta_v2 SET {column}=? WHERE singleton=1", (value,))

    def event(column, value):
        return (f"UPDATE native_generation_events_v2 SET {column}=? WHERE sequence=1", (value,))

    foreign = "GENERATION_FOREIGN_DATABASE"
    schema = "GENERATION_STORE_SCHEMA"
    journal = "GENERATION_JOURNAL_IDENTITY"
    config = "GENERATION_STORE_CONFIGURATION"
    root_size = "GENERATION_JOURNAL_ROOT_SIZE"
    sequence = "GENERATION_JOURNAL_SEQUENCE"
    event_size = "GENERATION_EVENT_SIZE"
    journal_root = "GENERATION_JOURNAL_ROOT"
    invalid = [
        ("foreign_application", foreign, (("PRAGMA application_id=1", ()),)),
        ("foreign_version", foreign, (("PRAGMA user_version=3", ()),)),
        ("application_before_journal", foreign, (("PRAGMA application_id=1", ()), meta("journal", b""))),
        ("extra_table", schema, (("CREATE TABLE checkpoint_noise(value BLOB)", ()),)),
        ("extra_index", schema, (("CREATE INDEX checkpoint_noise ON native_generation_events_v2(root)", ()),)),
        ("schema_before_journal", schema, (("CREATE TABLE checkpoint_noise(value BLOB)", ()), meta("journal", b""))),
        ("journal_empty", journal, (meta("journal", b""),)),
        ("journal_31", journal, (meta("journal", bytes(31)),)),
        ("journal_33", journal, (meta("journal", bytes(33)),)),
        ("journal_changed", journal, (meta("journal", h("foreign-journal")),)),
        ("journal_before_meta_root", journal, (meta("journal", bytes(31)), meta("root", b""))),
        ("configuration_99", config, (meta("configuration", configuration()[:-1]),)),
        ("configuration_changed", config, (meta("configuration", h("foreign-network") + configuration()[32:]),)),
        ("meta_root_31", root_size, (meta("root", bytes(31)),)),
        ("meta_root_33", root_size, (meta("root", bytes(33)),)),
        ("meta_root_empty", root_size, (meta("root", b""),)),
        ("meta_root_before_configuration", root_size, (meta("root", bytes(31)), meta("configuration", b""))),
        ("metadata_count_limit", config, (meta("sequence", 4096 * 12 + 1),)),
        ("journal_sequence_gap", sequence, (event("sequence", 9),)),
        ("event_16385", event_size, (event("payload", bytes(16385)),)),
        ("configuration_16385", config, (meta("configuration", bytes(16385)),)),
        ("event_root_31", root_size, (event("root", bytes(31)),)),
        ("event_root_corruption", journal_root, (event("root", h("wrong-root")),)),
    ]
    for name, error, mutations in invalid:
        yield replace(base, name=name, error=error, mutations=mutations)
    for table, declaration in (("meta", META), ("events", EVENTS)):
        name = "native_generation_" + table + "_v2"
        altered = declaration.replace("(", "( ", 1)
        yield replace(base, name="exact_schema_" + table, error=schema, mutations=(
            ("ALTER TABLE " + name + " RENAME TO checkpoint_saved", ()), (altered, ()),
            ("INSERT INTO " + name + " SELECT * FROM checkpoint_saved", ()),
            ("DROP TABLE checkpoint_saved", ())))
    for name, error, mutations in (
        ("head_count", "GENERATION_JOURNAL_HEAD", (meta("sequence", len(paid) + 1),)),
        ("head_root", "GENERATION_JOURNAL_HEAD", (meta("root", h("wrong-head")),)),
        ("missing_tail", "GENERATION_JOURNAL_HEAD", (("DELETE FROM native_generation_events_v2 WHERE sequence=?", (len(paid),)),)),
        ("count_before_payload", sequence, (meta("sequence", 0), event("payload", bytes(16385)))),
        ("payload_before_row_root", event_size, (event("payload", bytes(16385)), event("root", bytes(31)))),
        ("row_root_before_codec", root_size, (event("payload", b""), event("root", bytes(31)))),
        ("journal_root_before_codec", journal_root, (event("payload", b""),)),
    ):
        yield replace(base, name=name, error=error, mutations=mutations)
    yield replace(base, name="duplicate_prepare", error="GENERATION_TASK_REPLAY", append_before_read=(history[0],))
    for label, value in (("empty", b""), ("513", b"j" * 513)):
        yield replace(base, name="invalid_job_" + label, history=history[:2],
                      append_before_read=(history[2][:129] + text(value),), error="GENERATION_PROVIDER_IDENTITY")
    yield replace(base, name="unknown_cannot_claim_measurement", history=history[:3],
                  append_before_read=(b"\4" + record + b"\2" + h("failure") + b"\1" + bytes(32),),
                  error="GENERATION_UNKNOWN_FULL_RESERVATION")
    yield replace(base, name="settlement_4097", history=history[:4],
                  append_before_read=(history[4][:281] + text(b"w" * 4097),), error="GENERATION_SETTLEMENT_FENCE")
    yield replace(base, name="foreign_event_context", history=(),
                  append_before_read=(history[0][:1] + h("foreign-network") + history[0][33:],),
                  error="GENERATION_NATIVE_CONTEXT")
    yield replace(base, name="stale_fence_cannot_mask_root_error", error=journal_root,
                  mutations=(event("root", h("wrong-root")),), fence_mode="wrong-root")


def fixture_rows():
    for case in cases():
        yield {"name": case.name, "history": [raw.hex() for raw in case.history],
               "append_before_read": [raw.hex() for raw in case.append_before_read],
               "configuration": case.encoded_configuration.hex(), "journal_identity": case.journal_identity.hex(),
               "mutations": [{"sql": sql, "params": [sql_value(value) for value in values]}
                             for sql, values in case.mutations], "fence": case.fence().hex()}


def observe(checkpoint_image, fold_image, progress=None):
    inventory = list(cases())
    need(len(inventory) == len({case.name for case in inventory}) == CASE_COUNT, "Declared checkpoint inventory differs")
    results, calls = [], 0
    with tempfile.TemporaryDirectory(prefix="trnm-g45-observe-") as directory:
        for index, case in enumerate(inventory):
            connection = database(Path(directory) / f"case-{index}.sqlite", case)
            try:
                connection.execute("BEGIN IMMEDIATE")
                for raw in case.append_before_read:
                    append_raw(connection, raw)
                connection.execute("COMMIT")
                # These fixtures model restored bytes that bypassed CHECK constraints;
                # the actual public scanner still has to reject them itself.
                connection.execute("PRAGMA ignore_check_constraints=ON")
                for sql, params in case.mutations:
                    connection.execute(sql, params)
                connection.execute("PRAGMA ignore_check_constraints=OFF")
                before = image(connection)
                provider = CheckpointObserver(connection, checkpoint_image, fold_image, case)
                status, packet = provider.run()
                after = image(connection)
                need(before == after, case.name + ": checkpoint changed durable data")
                need(not provider.owner_calls and provider.committed is None
                     and 6 not in provider.actions and 33 not in provider.actions
                     and 34 not in provider.actions, case.name + ": checkpoint performed a forbidden action")
                point = None
                if case.error is None:
                    need(status == 0, case.name + ": valid checkpoint refused")
                    point = wire.checkpoint(packet)
                    need(point["sequence"] == before["metadata"][0][3]["integer"] + 1,
                         case.name + ": checkpoint sequence differs from the full snapshot")
                    need(provider.commands == ["BEGIN DEFERRED", "COMMIT"], case.name + ": checkpoint used another snapshot")
                else:
                    need(status == 1, case.name + ": invalid checkpoint accepted")
                    error = decode_error(packet)
                    need(error.kind == Kind.INVALID and INVALID_REASONS[error.detail] == case.error,
                         case.name + ": original error priority differs: " + repr(error))
                    need(error.commit_phase == CommitPhase.NOT_ATTEMPTED,
                         case.name + ": read-only error reported a durable COMMIT phase")
                    need(provider.commands == ["BEGIN DEFERRED", "ROLLBACK"],
                         case.name + ": refused checkpoint failed to release its read transaction")
                calls += provider.native_calls
                row = {"name": case.name, "status": status, "packet": packet.hex(), "checkpoint": point,
                       "callbacks": provider.owner_calls, "commands": provider.commands,
                       "database": after, "read_only_database_unchanged": True,
                       "native_calls": provider.native_calls}
                results.append(row)
                if progress is not None:
                    progress(row)
            finally:
                connection.close()
    return {"cases": results, "native_calls": calls, "native_executed": True,
            "original_rust_compared": False, "production_activation": False}
