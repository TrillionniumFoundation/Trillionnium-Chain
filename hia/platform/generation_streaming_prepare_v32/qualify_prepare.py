"""Observe actual HIA prepare/SQLite commands; Rust differential qualification is separate."""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import tempfile
import time

from .fold_fixtures import (ANCHOR, CHECKPOINT, JOURNAL, OWNER, PROVIDER, configuration,
                            final_head, identity, journal_rows, statement, u64)

META = "CREATE TABLE native_generation_meta_v2(singleton INTEGER PRIMARY KEY CHECK(singleton=1),configuration BLOB NOT NULL,journal BLOB NOT NULL CHECK(length(journal)=32),sequence INTEGER NOT NULL,root BLOB NOT NULL CHECK(length(root)=32)) STRICT"
EVENTS = "CREATE TABLE native_generation_events_v2(sequence INTEGER PRIMARY KEY,payload BLOB NOT NULL CHECK(length(payload) BETWEEN 1 AND 16384),root BLOB NOT NULL CHECK(length(root)=32)) STRICT"


def word(raw, at=0):
    return struct.unpack_from("<Q", raw, at)[0]


def function(image):
    library = ctypes.CDLL(str(Path(image).resolve(strict=True)))
    fn = library.f0
    fn.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    fn.restype = ctypes.c_uint64
    return library, fn


class MechanicalObserver:
    """Testing carrier only: performs HIA-selected I/O, without making a prepare decision."""

    def __init__(self, connection, native_prepare, native_fold):
        self.connection = connection
        self.prepare_lib, self.prepare = function(native_prepare)
        self.fold_lib, self.fold = function(native_fold)
        self.prepare_sha = hashlib.sha256(Path(native_prepare).read_bytes()).hexdigest()
        self.fold_sha = hashlib.sha256(Path(native_fold).read_bytes()).hexdigest()
        self.coordinate = (ctypes.c_ubyte * 1048576)()
        self.state = (ctypes.c_ubyte * 1048576)()
        self.banks = [(ctypes.c_ubyte * 1048576)() for _ in range(46)]
        self.slots = {}
        self.column = b""
        self.observation = None
        self.owner_calls = []
        self.actions = {}
        self.commands = []
        self.native_calls = 0
        self.closed = False
        self.expired = False
        self.fault = None
        self.committed = None
        self.codec_errors = []

    def call(self, fn, packet, left, right):
        captured = (ctypes.c_ubyte * len(packet)).from_buffer_copy(packet)
        result = fn(captured, len(captured), left, len(left), right, len(right))
        self.native_calls += 1
        if result >> 32:
            raise ValueError(f"Foreign byte ABI refused {result:#x}")
        return result

    def io(self, op, raw):
        if op == 12:
            if len(raw) != 24:
                raise ValueError("Malformed native codec constructor request")
            self.codec_errors.append(tuple(word(raw, at) for at in (0, 8, 16)))
            return u64(1) + u64(4)
        if op == 13:
            if raw:
                raise ValueError("Cleanup marker carries unexpected bytes")
            return u64(0)
        if op == 1:
            slot, sql = word(raw), raw[8:].decode()
            if slot in self.slots:
                raise ValueError("HIA reused a live statement")
            self.slots[slot] = {"sql": sql, "bindings": {}, "cursor": None, "row": None}
            return u64(0)
        if op == 2:
            slot, index, kind = (word(raw, at) for at in (0, 8, 16))
            data = raw[24:]
            value = None
            if kind == 1:
                value = struct.unpack("<q", data)[0]
            elif kind == 2:
                value = word(data)
            elif kind == 3:
                value = data
            elif kind == 4:
                value = data.decode()
            elif kind != 0:
                raise ValueError("Unknown bind type")
            self.slots[slot]["bindings"][index] = value
            return u64(0)
        if op in (3, 6):
            row = self.slots[word(raw)]
            values = tuple(value for _, value in sorted(row["bindings"].items()))
            cursor = self.connection.execute(row["sql"], values)
            if op == 6:
                changed = cursor.rowcount
                cursor.close()
                return u64(0) + u64(changed)
            row["cursor"] = cursor
            return u64(0)
        if op in (4, 11):
            row = self.slots[word(raw)]
            row["row"] = row["cursor"].fetchone()
            if row["row"] is None and op == 11:
                raise ValueError("Observed required query produced no row")
            return u64(0) + u64(row["row"] is not None)
        if op == 5:
            slot, index, kind = (word(raw, at) for at in (0, 8, 16))
            value = self.slots[slot]["row"][index]
            present = value is not None
            if value is None:
                if kind not in (5, 6):
                    raise ValueError("Observed required SQLite value is NULL")
                data = b""
            elif kind in (1, 2):
                if not isinstance(value, int):
                    raise ValueError("Observed SQLite integer type differs")
                data = struct.pack("<q" if kind == 1 else "<Q", value)
            elif kind in (3, 5):
                if not isinstance(value, bytes):
                    raise ValueError("Observed SQLite blob type differs")
                data = value
            elif kind in (4, 6):
                if not isinstance(value, str):
                    raise ValueError("Observed SQLite text type differs")
                data = value.encode()
            else:
                raise ValueError("Observed column kind differs")
            self.column = data
            return u64(0) + u64(present) + u64(len(data))
        if op == 7:
            sql = raw.decode()
            self.commands.append(sql)
            self.connection.execute(sql)
            return u64(0)
        if op == 8:
            row = self.slots.pop(word(raw), None)
            if row and row["cursor"]:
                row["cursor"].close()
            return u64(0)
        if op == 9:
            return u64(0) + u64(not self.connection.in_transaction)
        if op == 10:
            offset, count = word(raw), word(raw, 8)
            part = self.column[offset:offset+count]
            return u64(0) + u64(len(part)) + u64(len(self.column)) + part
        raise ValueError(f"Unimplemented testing I/O observation {op}")

    def owner(self, op, raw):
        self.owner_calls.append(op)
        if op == 16:
            now = CHECKPOINT if not self.expired else CHECKPOINT[:32] + u64(999999)
            return u64(0) + now
        if op == 17:
            self.observation = {"status": "spent" if self.closed else "reserved", "output": None,
                                "owner": OWNER.hex(), "provider": PROVIDER.hex(),
                                "remaining": 100, "deadline": 20}
            return u64(0) + ANCHOR + raw + u64(1)
        if op == 18:
            if raw != bytes(self.coordinate[512:1081]) + JOURNAL:
                raise ValueError("Native claim request differs from original statement/journal")
            return u64(0)
        raise ValueError("Unknown actual owner action")

    def field(self, raw):
        key = raw.decode()
        if self.observation is None:
            raise ValueError("Native field lookup precedes owner observation")
        if key not in self.observation:
            return u64(0) + u64(0) + u64(0)
        value = self.observation[key]
        if value is None:
            return u64(0) + u64(1) + u64(0)
        if isinstance(value, str):
            data = value.encode()
            return u64(0) + u64(2) + u64(len(data)) + data[:64]
        if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 1 << 64:
            return u64(0) + u64(3) + u64(value)
        return u64(0) + u64(4) + u64(0)

    def run(self, raw_statement, expected=None):
        ctypes.memset(self.coordinate, 0, len(self.coordinate))
        ctypes.memset(self.state, 0, len(self.state))
        for bank in self.banks:
            ctypes.memset(bank, 0, len(bank))
        self.owner_calls.clear()
        self.commands.clear()
        self.actions.clear()
        self.committed = None
        just_committed = False
        if self.slots or self.connection.in_transaction:
            raise ValueError("Previous call did not release its transaction/statements")
        fence = u64(0) + bytes(72) if expected is None else u64(1) + u64(expected[0]) + expected[1]
        response = b"GS32\1\0\0\0" + JOURNAL + configuration() + raw_statement + fence
        for turn in range(5000000):
            result = self.call(self.prepare, response, self.coordinate, self.state)
            if result in (0, 1):
                if self.connection.in_transaction or self.slots:
                    raise ValueError("HIA finished with a live transaction/statement")
                return result, bytes(self.coordinate[4096:4168] if result == 0 else self.coordinate[4200:4264])
            if result != 198:
                raise ValueError(f"Native prepare protocol failed: {result}; pc={word(self.coordinate)} diagnostic={word(self.coordinate,64)}")
            op, n = word(self.coordinate, 8), word(self.coordinate, 16)
            request = bytes(self.coordinate[8192:8192+n])
            self.actions[op] = self.actions.get(op, 0) + 1
            previous_commit = just_committed
            just_committed = False
            if op <= 13:
                response = self.io(op, request)
                if op == 7 and request == b"COMMIT" and response == u64(0):
                    just_committed = True
            elif op in (16, 17, 18):
                response = self.owner(op, request)
            elif op == 20:
                response = self.field(request)
            elif op == 32:
                code = self.call(self.fold, request, self.state, self.banks[0])
                if code == 198:
                    selected = word(self.state, 456)
                    if selected >= len(self.banks):
                        raise ValueError("Native fold selected an absent bank")
                    code = self.call(self.fold, u64(3), self.state, self.banks[selected])
                response = u64(code)
            elif op == 33:
                if not previous_commit or self.committed is not None or len(request) != 40:
                    raise ValueError("Native commit side observation lacks its preceding real COMMIT")
                self.committed = request
                response = u64(0)
            elif op == 34:
                if len(request) != 24:
                    raise ValueError("Malformed native private-bank read")
                bank, offset, count = (word(request, at) for at in (0, 8, 16))
                if bank >= len(self.banks) or count > 1048576 - 8 or offset + count > 1048576:
                    raise ValueError("Native private-bank read exceeds its allocation")
                response = u64(0) + bytes(self.banks[bank][offset:offset+count])
            else:
                raise ValueError(f"Unknown HIA command {op}")
        raise ValueError("Native prepare did not terminate within the observation guard")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-image", type=Path, required=True)
    parser.add_argument("--fold-image", type=Path, required=True)
    parser.add_argument("--history-records", type=int, default=0)
    args = parser.parse_args()
    if not 0 <= args.history_records < 4096:
        raise ValueError("Fresh prepare needs a slot in the original 4096-record domain")
    began = time.monotonic_ns()
    with tempfile.TemporaryDirectory(prefix="trnm-v32-observed-") as folder:
        connection = sqlite3.connect(str(Path(folder)/"generation.sqlite"), isolation_level=None)
        connection.execute(META)
        connection.execute(EVENTS)
        connection.execute("PRAGMA application_id=1347307314")
        connection.execute("PRAGMA user_version=2")
        count, root = final_head(args.history_records)
        connection.execute("INSERT INTO native_generation_meta_v2 VALUES(1,?,?,?,?)", (configuration(), JOURNAL, count, root))
        connection.execute("BEGIN IMMEDIATE")
        for row in journal_rows(args.history_records):
            connection.execute("INSERT INTO native_generation_events_v2 VALUES(?,?,?)", (word(row), row[48:], row[8:40]))
        connection.execute("COMMIT")
        observer = MechanicalObserver(connection, args.prepare_image, args.fold_image)
        raw = statement(args.history_records)
        code, first = observer.run(raw)
        if code or first[:32] != identity(raw) or observer.owner_calls != [16, 17, 18]:
            raise ValueError(f"Fresh native prepare differs: {code} {first.hex()} calls={observer.owner_calls}")
        if observer.commands != ["BEGIN IMMEDIATE", "COMMIT", "BEGIN DEFERRED", "COMMIT"]:
            raise ValueError("Native transaction order differs")
        head = connection.execute("SELECT sequence,root FROM native_generation_meta_v2").fetchone()
        if first[32:] != u64(head[0]) + head[1]:
            raise ValueError("Native success does not retain this invocation's head")
        observer.closed = observer.expired = True
        code, replay = observer.run(raw)
        if code or replay != first or observer.owner_calls != [18]:
            raise ValueError("Native replay called clock/funding or changed committed head")
        connection.close()
        print(json.dumps({"status": "NATIVE_SQLITE_PREPARE_OBSERVED", "history_records": args.history_records,
                          "fresh_owner_calls": [16, 17, 18], "replay_owner_calls": observer.owner_calls,
                          "event_count": head[0], "prepare_sha256": observer.prepare_sha,
                          "fold_sha256": observer.fold_sha, "native_calls": observer.native_calls,
                          "elapsed_ns": time.monotonic_ns()-began, "original_rust_compared": False,
                          "public_node_qualified": False, "production_activation": False}, sort_keys=True))


if __name__ == "__main__":
    main()
