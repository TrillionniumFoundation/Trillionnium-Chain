"""TCH1, a bounded local history of already owner-checked TCV2 releases.

One writer. An offline archive has no active-version selector. The caller supplies
the entire approved prefix when appending and the exact revision and pin to read.
This is deliberately separate from TCJ1, the current-only journal.
"""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
import sqlite3
from types import MappingProxyType

from cell_transition import View, _project, _readback, require

APP_ID = 0x54434831
SCHEMA = (
    """CREATE TABLE tch1_metadata(
       pin BLOB PRIMARY KEY CHECK(length(pin)=64), wire BLOB NOT NULL
       ) WITHOUT ROWID""",
    """CREATE TABLE tch1_log(
       revision INTEGER PRIMARY KEY CHECK(revision>0),
       pin BLOB NOT NULL REFERENCES tch1_metadata(pin))""",
    """CREATE TABLE tch1_parts(
       size INTEGER NOT NULL, legacy BLOB NOT NULL, content BLOB NOT NULL,
       data BLOB NOT NULL CHECK(length(data)=size),
       PRIMARY KEY(size,legacy,content)) WITHOUT ROWID""",
)


@dataclass(frozen=True)
class Added:
    first: int
    last: int
    new_parts: int
    new_bytes: int
    new_wire_bytes: int
    total_logical_bytes: int


def _lookup(db, key):
    row = db.execute(
        "SELECT data FROM tch1_parts WHERE size=? AND legacy=? AND content=?",
        (key.size, key.legacy, key.content)).fetchone()
    return row[0] if row else None


def _view(db, revision, pin, resident=None):
    row = db.execute(
        "SELECT wire FROM tch1_log JOIN tch1_metadata USING(pin) "
        "WHERE revision=? AND pin=?", (revision, pin)).fetchone()
    require(row is not None, "requested revision and pin")
    files = {}
    if resident is None:
        resident = {}
    for m in _project(row[0], pin):
        _readback(m, resident, lambda key: _lookup(db, key))
        files[m.locator] = tuple(resident[k] for k in m.chunks)
    return View(revision, pin, MappingProxyType(files))


def _usage(db):
    meta = db.execute("SELECT coalesce(sum(length(wire)),0) FROM tch1_metadata").fetchone()[0]
    data = db.execute("SELECT coalesce(sum(size),0) FROM tch1_parts").fetchone()[0]
    return meta + data


def _check(db, pins):
    rows = db.execute("SELECT revision,pin FROM tch1_log ORDER BY revision")
    require(list(rows) == list(enumerate(pins, 1)), "approved prefix")


class History:
    """Bound unique payload plus TCV2 bytes and the number of recorded positions.

    Limits are logical. Callers budget process memory, SQL overhead and fetch
    deadlines separately. The path must be a private local file.
    """

    def __init__(self, path, max_bytes, max_positions):
        self.path = Path(path).resolve()
        require(all(type(x) is int and x > 0 for x in (max_bytes, max_positions)), "bounds")
        self.max_bytes, self.max_positions = max_bytes, max_positions

    @contextmanager
    def _db(self, *, write=False, new=False):
        uri = self.path.as_uri() + ("?mode=rw" if write else "?mode=ro")
        with closing(sqlite3.connect(uri, uri=True, isolation_level=None, timeout=5)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            require(db.execute("PRAGMA journal_mode").fetchone() == ("delete",), "rollback mode")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                if not new:
                    require(db.execute("PRAGMA application_id").fetchone() == (APP_ID,)
                            and db.execute("PRAGMA user_version").fetchone() == (1,), "TCH1")
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    @classmethod
    def create(cls, path, max_bytes, max_positions):
        h = cls(path, max_bytes, max_positions)
        with h.path.open("xb"):
            pass
        with h._db(write=True, new=True) as db:
            db.execute(f"PRAGMA application_id={APP_ID}")
            db.execute("PRAGMA user_version=1")
            for sql in SCHEMA:
                db.execute(sql)
        return h

    def read(self, revision, pin):
        """An independent snapshot. Repeated content retains separate ordinals."""
        require(type(revision) is int and 1 <= revision <= self.max_positions, "ordinal")
        require(type(pin) is bytes and len(pin) == 64, "pin")
        with self._db() as db:
            require(_usage(db) <= self.max_bytes, "logical limit")
            return _view(db, revision, pin)

    def read_many(self, requests):
        """Read an ordered, bounded group of (revision, pin) pairs together.

        Inputs are already authorized by the caller. Views leave this method
        only after complete readback and closing the shared read transaction.
        Shared chunks are immutable and scoped to this one snapshot.
        """
        require(type(requests) in (list, tuple) and 0 < len(requests) <= self.max_positions,
                "read count")
        pairs = tuple((i, p) for i, p in requests)
        if len(pairs) == 1:
            return (self.read(*pairs[0]),)
        for revision, pin in pairs:
            require(type(revision) is int and 1 <= revision <= self.max_positions, "ordinal")
            require(type(pin) is bytes and len(pin) == 64, "pin")
        with self._db() as db:
            require(_usage(db) <= self.max_bytes, "logical limit")
            resident = {}
            return tuple(_view(db, i, p, resident) for i, p in pairs)

    def append(self, prior, entries, fetch):
        """Append a nonempty sequence of (wire, pin) pairs as one transaction."""
        require(0 < len(entries) <= self.max_positions - len(prior), "position limit")
        prior, entries = tuple(prior), tuple(entries)
        require(all(type(p) is bytes and len(p) == 64 for p in prior), "prior pins")
        first, last = len(prior) + 1, len(prior) + len(entries)
        wires, members, keys = {}, [], {}
        for wire, pin in entries:
            require(type(wire) is bytes and type(pin) is bytes, "wire and pin")
            require(wires.setdefault(pin, wire) == wire, "one wire per pin")
            for m in _project(wire, pin):
                members.append(m)
                keys.update(dict.fromkeys(m.chunks))
        with self._db() as db:
            _check(db, prior)
            before = _usage(db)
            old_pins = set(prior)
            for pin in wires.keys() & old_pins:
                require(db.execute("SELECT wire FROM tch1_metadata WHERE pin=?", (pin,)).fetchone()
                        == (wires[pin],), "prior declaration")
            resident = {k: part for k in keys if (part := _lookup(db, k)) is not None}
        fresh = [k for k in keys if k not in resident]
        delta = {p: wire for p, wire in wires.items() if p not in old_pins}
        data_bytes = sum(k.size for k in fresh)
        wire_bytes = sum(map(len, delta.values()))
        expected = before + data_bytes + wire_bytes
        require(expected <= self.max_bytes, "logical limit")
        # No database handle or writer lock during external reads.
        for m in members:
            _readback(m, resident, fetch)
        with self._db(write=True) as db:
            _check(db, prior)
            db.executemany("INSERT INTO tch1_metadata VALUES(?,?)", delta.items())
            db.executemany("INSERT INTO tch1_parts VALUES(?,?,?,?)",
                           ((k.size, k.legacy, k.content, resident[k]) for k in fresh))
            pins = [pin for _, pin in entries]
            db.executemany("INSERT INTO tch1_log VALUES(?,?)", enumerate(pins, first))
            _check(db, prior + tuple(pins))
            require(_usage(db) == expected, "stored byte count")
            for index, pin in enumerate(pins, first):
                _view(db, index, pin)
        return Added(first, last, len(fresh), data_bytes, wire_bytes, expected)
