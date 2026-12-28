"""A separate, offline SQLite journal for complete TCV2 byte views."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from types import MappingProxyType
from typing import Callable

from cell_transition import Chunk, Receipt, View, _project, _readback, require


_APP_ID = 0x54434A31  # TCJ1, local research database only
_SCHEMA = (
    """CREATE TABLE tcj1_history (
        revision INTEGER PRIMARY KEY CHECK(revision > 0),
        previous_pin BLOB, pin BLOB NOT NULL CHECK(length(pin) = 64)
    )""",
    """CREATE TABLE tcj1_active (
        id INTEGER PRIMARY KEY CHECK(id = 1),
        revision INTEGER NOT NULL REFERENCES tcj1_history(revision), wire BLOB NOT NULL
    )""",
    """CREATE TABLE tcj1_chunks (
        size INTEGER NOT NULL, legacy BLOB NOT NULL, content BLOB NOT NULL,
        payload BLOB NOT NULL CHECK(length(payload) = size),
        PRIMARY KEY(size, legacy, content)
    ) WITHOUT ROWID""",
)


def _check_head(db, anchor):
    require(db.execute("PRAGMA application_id").fetchone() == (_APP_ID,)
            and db.execute("PRAGMA user_version").fetchone() == (1,), "journal namespace")
    revision, previous = 0, None
    for row, parent, pin in db.execute(
            "SELECT revision, previous_pin, pin FROM tcj1_history ORDER BY revision"):
        require(row == revision + 1 and parent == previous and type(pin) is bytes
                and len(pin) == 64, "journal history")
        revision, previous = row, pin
    require((revision, previous) == anchor, "stale revision or pin")
    active = db.execute("SELECT revision FROM tcj1_active WHERE id=1").fetchone()
    require(active == ((revision,) if revision else None), "active revision")


def _keys(members):
    return {key for member in members for key in member.chunks}


class Journal:
    """Use create for a new file or open with an independently approved anchor.

    switch and read have the Window call shape. Each transaction owns and
    closes its connection. Keep one handle per writer. A stale handle refuses
    instead of silently following a concurrent writer.
    """
    def __init__(self, path, max_bytes, revision, pin):
        require(type(max_bytes) is int and max_bytes > 0, "budget")
        require(type(revision) is int and revision >= 0 and
                (pin is None if revision == 0 else type(pin) is bytes and len(pin) == 64),
                "revision and pin")
        self._anchor = revision, pin
        self._budget = max_bytes
        self._path = Path(path).resolve()

    @contextmanager
    def _transaction(self, *, write=False):
        with closing(sqlite3.connect(self._path.as_uri() + "?mode=rw", uri=True,
                                     isolation_level=None, timeout=5)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            require(db.execute("PRAGMA journal_mode").fetchone() == ("delete",),
                    "rollback journal required")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    @classmethod
    def create(cls, path, max_bytes):
        obj = cls(path, max_bytes, 0, None)
        with obj._path.open("xb"):
            pass
        with obj._transaction(write=True) as db:
            db.execute(f"PRAGMA application_id={_APP_ID}")
            db.execute("PRAGMA user_version=1")
            for statement in _SCHEMA:
                db.execute(statement)
        return obj

    @classmethod
    def open(cls, path, max_bytes, revision, pin):
        obj = cls(path, max_bytes, revision, pin)
        obj._snapshot(obj._anchor)
        return obj

    def _snapshot(self, anchor):
        revision, pin = anchor
        with self._transaction() as db:
            _check_head(db, anchor)
            count = db.execute("SELECT count(*) FROM tcj1_chunks").fetchone()[0]
            if revision == 0:
                require(count == 0, "unexpected stored chunks")
                return (), {}
            wire = db.execute("SELECT wire FROM tcj1_active WHERE id=1").fetchone()[0]
            members = _project(wire, pin)
            keys = _keys(members)
            require(count == len(keys), "stored chunk count")
            require(sum(k.size for k in keys) <= self._budget, "stored byte budget")

            def load(key):
                row = db.execute("SELECT payload FROM tcj1_chunks "
                                 "WHERE size=? AND legacy=? AND content=?",
                                 (key.size, key.legacy, key.content)).fetchone()
                require(row is not None, "missing stored chunk")
                return row[0]

            resident = {}
            for member in members:
                _readback(member, resident, load)
            return members, resident

    @contextmanager
    def read(self):
        anchor = self._anchor
        require(anchor[0] > 0, "empty journal")
        members, resident = self._snapshot(anchor)
        files = {m.locator: tuple(resident[k] for k in m.chunks) for m in members}
        yield View(*anchor, MappingProxyType(files))

    def switch(self, expected: int, wire: bytes, pin: bytes,
               fetch: Callable[[Chunk], bytes]) -> Receipt:
        anchor = self._anchor
        require(type(expected) is int and expected == anchor[0], "stale revision")
        _, resident = self._snapshot(anchor)
        members = _project(wire, pin)
        target = _keys(members)
        missing = target - resident.keys()
        reusable = target & resident.keys()
        retired = resident.keys() - target
        peak = sum(k.size for k in resident.keys() | target)
        require(peak <= self._budget, "live union exceeds budget")
        for member in members:
            _readback(member, resident, fetch)

        # No external fetch is made while the SQLite writer lock is held.
        revision = expected + 1
        receipt = Receipt(revision, pin, len(missing), sum(k.size for k in missing),
                          sum(m.size for m in members), peak, anchor[1])
        with self._transaction(write=True) as db:
            _check_head(db, anchor)
            # The following rows will survive the commit. Recheck their
            # actual content against the verified bytes under the writer lock.
            for k in reusable:
                same = db.execute("SELECT 1 FROM tcj1_chunks "
                                  "WHERE size=? AND legacy=? AND content=? AND payload=?",
                                  (k.size, k.legacy, k.content, resident[k])).fetchone()
                require(same == (1,), "changed reusable chunk")
            db.execute("INSERT INTO tcj1_history VALUES(?,?,?)", (revision, anchor[1], pin))
            db.executemany("DELETE FROM tcj1_chunks WHERE size=? AND legacy=? AND content=?",
                           ((k.size, k.legacy, k.content) for k in retired))
            db.executemany("INSERT INTO tcj1_chunks VALUES(?,?,?,?)",
                           ((k.size, k.legacy, k.content, resident[k]) for k in missing))
            require(db.execute("SELECT count(*) FROM tcj1_chunks").fetchone() == (len(target),),
                    "unexpected staged chunk count")
            db.execute("DELETE FROM tcj1_active")
            db.execute("INSERT INTO tcj1_active VALUES(1,?,?)", (revision, wire))
        self._anchor = revision, pin
        return receipt
