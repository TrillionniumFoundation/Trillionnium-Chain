"""Actual native complete-state controls, without fabricated SHA collisions."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import tempfile
import time
from .fold_fixtures import (ANCHOR, JOURNAL, NAMESPACE, PROVIDER, configuration,
                            events, h, identity, statement, text, u64)
from .qualify_prepare import EVENTS, META, MechanicalObserver, word


def history():
    first = list(events(0, True))
    first[2] = first[2][:129] + text(b"j" * 512)
    first[4] = first[4][:281] + text(bytes(range(256)) * 16)
    record = identity(statement(0))
    payment = (b"\7" + record + ANCHOR + b"\2" + statement(0)[1:33]
               + record + PROVIDER + h("settlement-0") + u64(100) * 2)
    assert len(payment) == 354
    yield from first
    yield payment
    for index, consumed in ((1, u64(7) * 4), (2, None)):
        yield from list(events(index, True))[:3]
        record = identity(statement(index))
        failure = b"\1" + h(f"failure-{index}")
        failure += b"\0" if consumed is None else b"\1" + consumed
        yield b"\4" + record + failure
        yield b"\5" + record + h(f"cancel-{index}")


def append(connection, payload):
    count, prior = connection.execute("SELECT sequence,root FROM native_generation_meta_v2").fetchone()
    count += 1
    root = hashlib.sha256(NAMESPACE + JOURNAL + prior + u64(count) + u64(len(payload)) + payload).digest()
    connection.execute("INSERT INTO native_generation_events_v2 VALUES(?,?,?)", (count, payload, root))
    connection.execute("UPDATE native_generation_meta_v2 SET sequence=?,root=?", (count, root))
    return count, root


def database(path):
    connection = sqlite3.connect(str(path), isolation_level=None)
    connection.execute(META)
    connection.execute(EVENTS)
    connection.execute("PRAGMA application_id=1347307314")
    connection.execute("PRAGMA user_version=2")
    connection.execute("INSERT INTO native_generation_meta_v2 VALUES(1,?,?,0,?)",
                       (configuration(), JOURNAL, bytes(32)))
    connection.execute("BEGIN IMMEDIATE")
    for payload in history():
        append(connection, payload)
    connection.execute("COMMIT")
    return connection


class PrivateMutation(MechanicalObserver):
    def __init__(self, *args, mutation):
        super().__init__(*args)
        self.mutation = mutation
        self.mutated = False
        self.unchanged_head = None

    def io(self, op, raw):
        if not self.mutated and op == 1 and word(self.coordinate, 80) == 1:
            before = bytes(self.coordinate[2944:2984])
            kind, record, offset = self.mutation
            if kind in ("bank", "intent"):
                bank, slot = divmod(record, 180)
                self.banks[bank][64 + slot * 5800 + offset] ^= 2 if kind == "intent" else 1
            elif kind == "coordinate":
                self.coordinate[offset] ^= 1
            elif kind == "permutation":
                first, second = 64, 64 + 2 * 5800
                saved = bytes(self.banks[0][first:first + 5800])
                self.banks[0][first:first + 5800] = self.banks[0][second:second + 5800]
                self.banks[0][second:second + 5800] = saved
                first, second = 300000, 300128
                saved = bytes(self.coordinate[first:first + 64])
                self.coordinate[first:first + 64] = self.coordinate[second:second + 64]
                self.coordinate[second:second + 64] = saved
            else:
                raise ValueError("Unknown explicit control mutation")
            if bytes(self.coordinate[2944:2984]) != before:
                raise ValueError("Private-state control changed the invocation count or root")
            self.unchanged_head = before
            self.mutated = True
        return super().io(op, raw)


class LaterAppend(MechanicalObserver):
    def __init__(self, *args, path):
        super().__init__(*args)
        self.path = path
        self.appended = None

    def io(self, op, raw):
        response = super().io(op, raw)
        if op == 7 and raw == b"COMMIT" and self.appended is None:
            with sqlite3.connect(str(self.path), isolation_level=None) as writer:
                writer.execute("BEGIN IMMEDIATE")
                self.appended = append(writer, b"\5" + identity(statement(3)) + h("later-cancel"))
                writer.execute("COMMIT")
        return response


def retained_records(observer):
    def record(index):
        bank, slot = divmod(index, 180)
        start = 64 + slot * 5800
        return bytes(observer.banks[bank][start:start + 5800])
    for index in range(3):
        raw = record(index)
        if raw[:601] != identity(statement(index)) + statement(index):
            raise ValueError("Retained native identity/statement differs")
        if word(raw, 601) != 100:
            raise ValueError("Retained native obligation differs")
    zero = record(0)
    if word(zero, 648) != 512 or zero[656:1168] != b"j" * 512:
        raise ValueError("Retained native job omitted the original 512-byte identity")
    if zero[1168:1264] != h("receipt") + h("owned-execution") + u64(1) * 4:
        raise ValueError("Retained native verdict omitted a nonredundant field")
    if zero[609:641] != h("settlement-0") or word(zero, 1368) != 4096:
        raise ValueError("Retained native settlement operation/length differs")
    if zero[1376:5472] != bytes(range(256)) * 16:
        raise ValueError("Retained native settlement omitted exact wire bytes")
    if zero[5472:5793] != list(history())[5][33:]:
        raise ValueError("Retained native payment omitted a field")
    for index, consumed in ((1, u64(7) * 4), (2, None)):
        raw = record(index)
        failure = b"\1" + h(f"failure-{index}") + (b"\0" if consumed is None else b"\1" + consumed)
        if raw[1264:1264 + len(failure)] != failure:
            raise ValueError("Retained native failure differs")
        if raw[1336:1368] != h(f"cancel-{index}"):
            raise ValueError("Retained native cancellation reason differs")


def qualify(prepare, fold):
    controls = {
        "record_id": ("bank", 0, 0), "statement": ("bank", 0, 32),
        "funding": ("bank", 0, 601), "record_presence": ("bank", 0, 641),
        "intent_presence": ("intent", 0, 641),
        "job_length": ("bank", 0, 648), "job_last_byte": ("bank", 0, 1167),
        "receipt": ("bank", 0, 1168), "owned_execution": ("bank", 0, 1200),
        "consumed": ("bank", 0, 1232), "failure_kind": ("bank", 1, 1264),
        "failure_evidence": ("bank", 1, 1265), "failure_some": ("bank", 1, 1297),
        "failure_consumed": ("bank", 1, 1298), "failure_none": ("bank", 2, 1297),
        "cancel_reason": ("bank", 1, 1336), "settlement_operation": ("bank", 0, 609),
        "settlement_length": ("bank", 0, 1368), "settlement_last_byte": ("bank", 0, 5471),
        "payment_anchor": ("bank", 0, 5472), "payment_source": ("bank", 0, 5648),
        "payment_subject": ("bank", 0, 5681), "payment_beneficiary": ("bank", 0, 5713),
        "payment_operation": ("bank", 0, 5745), "payment_gross": ("bank", 0, 5777),
        "payment_credit": ("bank", 0, 5785), "anchor_present": ("coordinate", 0, 4320),
        "anchor_last_byte": ("coordinate", 0, 4503), "record_count": ("coordinate", 0, 4304),
        "operations_count": ("coordinate", 0, 4312), "task_mapping": ("coordinate", 0, 300032),
    }
    began = time.monotonic_ns()
    results = []
    with tempfile.TemporaryDirectory(prefix="trnm-v32-state-") as folder:
        path = Path(folder) / "generation.sqlite"
        connection = database(path)
        original = connection.execute("SELECT sequence,root FROM native_generation_meta_v2").fetchone()
        ordinary = MechanicalObserver(connection, prepare, fold)
        code, output = ordinary.run(statement(0))
        if code or ordinary.owner_calls != [18] or output[32:] != u64(original[0]) + original[1]:
            raise ValueError("Complete native state did not replay")
        retained_records(ordinary)
        total_calls = ordinary.native_calls
        for name, mutation in controls.items():
            observer = PrivateMutation(connection, prepare, fold, mutation=mutation)
            code, error = observer.run(statement(0))
            kind, detail = struct.unpack_from("<II", error, 8)
            if (code, kind, detail) != (1, 1, 5) or not observer.mutated:
                raise ValueError(f"Native complete-state control accepted or changed error: {name}")
            if observer.committed is not None or observer.owner_calls != [18]:
                raise ValueError("State rejection committed or repeated owner calls")
            current = connection.execute("SELECT sequence,root FROM native_generation_meta_v2").fetchone()
            if current != original or observer.unchanged_head != u64(original[0]) + original[1]:
                raise ValueError("Private state control changed physical history/count/root")
            total_calls += observer.native_calls
            results.append(name)
        permuted = PrivateMutation(connection, prepare, fold, mutation=("permutation", 0, 0))
        code, output = permuted.run(statement(0))
        if code or not permuted.mutated or output[32:] != u64(original[0]) + original[1]:
            raise ValueError("Equivalent record-map insertion order changed native state equality")
        total_calls += permuted.native_calls
        later = LaterAppend(connection, prepare, fold, path=path)
        code, output = later.run(statement(3))
        if code or later.appended is None or later.owner_calls != [16, 17, 18]:
            raise ValueError("Valid post-commit suffix prevented the native invocation from succeeding")
        if word(output, 32) + 1 != later.appended[0] or output[32:] != later.committed:
            raise ValueError("Post-commit suffix replaced this invocation's committed head")
        total_calls += later.native_calls
        connection.close()
        return {"status": "NATIVE_COMPLETE_STATE_CONTROLS_OBSERVED", "controls": results,
                "unchanged_count_root_controls": len(results), "later_legal_suffix": True, "equivalent_record_permutation": True,
                "job_bytes": 512, "settlement_wire_bytes": 4096,
                "record_bytes": 5800, "private_record_banks": 46,
                "native_calls": total_calls, "elapsed_ns": time.monotonic_ns() - began,
                "prepare_sha256": ordinary.prepare_sha, "fold_sha256": ordinary.fold_sha,
                "original_rust_compared": False, "public_node_qualified": False,
                "sha_collision_simulated": False, "production_activation": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-image", type=Path, required=True)
    parser.add_argument("--fold-image", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(qualify(args.prepare_image, args.fold_image), sort_keys=True))


if __name__ == "__main__":
    main()
