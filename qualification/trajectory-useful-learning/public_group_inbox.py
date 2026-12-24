"""Ephemeral, single-history SQLite experiment. The controller and its inventory are trusted."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
import sqlite3

from public_group import N, PROTOCOL, check
from public_split import _signature

MAX_SLOTS = 109
MAX_ROWS = 7725


def digest(obj):
    return sha256(json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()).hexdigest()


def shard(j):
    return 2*(j % N)+(j//N % 2)


@dataclass(frozen=True)
class Delivery:
    source: str
    owner: int
    rows: tuple


@dataclass(frozen=True)
class Scope:
    version: str
    slots: int

    def __post_init__(self):
        check(type(self.version) is str and len(self.version) == 64 and type(self.slots) is int
              and 0 < self.slots <= MAX_SLOTS, "invalid scope")

    @property
    def full(self):
        return (1 << self.slots)-1


class Catalogue:
    """The controller constructs this from its own checked rows, never from a proposed batch."""

    def __init__(self, domains, history):
        mapping, slots, base, ids = {}, [], [], set()
        for domain, roster, rows in domains:
            check(tuple(roster) == tuple(sorted(set(roster))) and len(roster), "noncanonical roster")
            by_task = {s: [] for s in roster}
            for row in rows:
                sig = _signature(row)
                check(sig[0] not in ids and row.source in by_task, "duplicate or unknown event")
                ids.add(sig[0])
                if row.teacher == "gpt":
                    base.append((domain, sig))
                else:
                    by_task[row.source].append(row)
            for j, key in enumerate(roster):
                check(type(key) is str and key and key not in mapping, "overlapping tasks")
                packet = Delivery(key, j % N, tuple(by_task[key]))
                signatures = tuple(sorted(_signature(r) for r in packet.rows))
                mapping[key] = (len(slots), domain, shard(j), signatures)
                slots.append(packet)
        check(0 < len(slots) <= MAX_SLOTS and 0 < len(ids) <= MAX_ROWS, "inventory bounds")
        self._mapping, self.packets = mapping, tuple(slots)
        self.scope = Scope(digest([PROTOCOL, history, sorted(base), mapping]), len(slots))

    def physical(self, source):
        return self._mapping[source][2]

    def validate(self, packets):
        check(type(packets) is tuple and 0 < len(packets) <= MAX_SLOTS, "request limit")
        bits, count = 0, 0
        for p in packets:
            check(type(p) is Delivery and type(p.source) is str and p.source in self._mapping
                  and type(p.owner) is int and type(p.rows) is tuple, "unknown delivery")
            i, _, piece, expected = self._mapping[p.source]
            count += len(p.rows)
            check(count <= MAX_ROWS and p.owner == piece//2 and len(p.rows) == len(expected)
                  and tuple(sorted(map(_signature, p.rows))) == expected, "changed event or assignment")
            bits |= 1 << i
        return bits


def _encode(n):
    return n.to_bytes(14, "little")


def initialize(path, scope):
    check(type(scope) is Scope and type(scope.slots) is int and 0 < scope.slots <= MAX_SLOTS,
          "invalid inventory")
    # Creation is an explicit test fixture action. Reopening never creates a missing database.
    with path.open("xb"):
        pass
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE run (id INTEGER PRIMARY KEY CHECK(id=1), "
                   "version TEXT, slots INTEGER, seen BLOB, withdrawn INTEGER, result TEXT)")
        db.execute("INSERT INTO run VALUES (1, ?, ?, ?, 0, NULL)", (scope.version, scope.slots, _encode(0)))


@contextmanager
def transaction(path, scope):
    check(path.is_file() and not path.is_symlink(), "missing progress")
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=rw", uri=True, timeout=15)) as db, db:
        db.execute("PRAGMA synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        (row,) = db.execute("SELECT version, slots, seen, withdrawn, result FROM run WHERE id=1")
        version, slots, blob, withdrawn, result = row
        check(type(scope) is Scope and (version, slots) == (scope.version, scope.slots),
              "wrong scope or history")
        check(type(blob) is bytes and len(blob) == 14 and withdrawn == 0, "withdrawn or malformed")
        seen = int.from_bytes(blob, "little")
        check(seen <= scope.full and (result is None or seen == scope.full), "invalid coverage")
        yield db, seen, result


def accept(path, catalogue, packets):
    bits = catalogue.validate(packets)
    with transaction(path, catalogue.scope) as (db, seen, _):
        new = bits & ~seen
        if new:
            db.execute("UPDATE run SET seen=? WHERE id=1", (_encode(bits | seen),))
        return new.bit_count()


def ready(path, scope):
    with transaction(path, scope) as (_, seen, _):
        check(seen == scope.full, "incomplete")
        return True


def complete(path, scope, result):
    """Only the trusted evaluator submits a digest of its deterministic aggregate comparison."""
    check(type(result) is str and len(result) == 64 and all(c in "0123456789abcdef" for c in result),
          "invalid report digest")
    with transaction(path, scope) as (db, seen, old):
        check(seen == scope.full and old in (None, result), "incomplete or conflicting report")
        if old is None:
            db.execute("UPDATE run SET result=? WHERE id=1", (result,))
        return old is None


def withdraw(path, scope):
    with transaction(path, scope) as (db, _, _):
        db.execute("UPDATE run SET withdrawn=1 WHERE id=1")
