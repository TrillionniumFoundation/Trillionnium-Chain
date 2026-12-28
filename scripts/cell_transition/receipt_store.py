"""Experimental local publication and read receipts in a new SQLite file.

One writer. Authorization and catalog freshness are the caller's responsibility.
The operations below require an independently approved release and request.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sqlite3

from cell_transition import View, _project, _readback, require
from history_store import SCHEMA, _check, _lookup, _usage, _view

APP_ID = 0x54524331  # TRC1, separate from TCH1
EVENTS = """
CREATE TABLE trc1_done(
    ordinal INTEGER PRIMARY KEY CHECK(ordinal>0),
    request_id BLOB UNIQUE NOT NULL CHECK(length(request_id)=32),
    kind TEXT NOT NULL CHECK(kind IN ('publish','read')),
    revision INTEGER NOT NULL REFERENCES tch1_log(revision),
    pin BLOB NOT NULL REFERENCES tch1_metadata(pin) CHECK(length(pin)=64),
    context BLOB NOT NULL CHECK(length(context)=32),
    view_tag BLOB NOT NULL CHECK(length(view_tag)=32),
    new_parts INTEGER NOT NULL CHECK(new_parts>=0),
    new_bytes INTEGER NOT NULL CHECK(new_bytes>=0),
    completed INTEGER NOT NULL CHECK(completed=1))
"""


def _blob(value, n):
    return type(value) is bytes and len(value) == n


@dataclass(frozen=True)
class Request:
    identifier: bytes
    revision: int
    pin: bytes
    context: bytes

    def __post_init__(self):
        require(_blob(self.identifier, 32) and _blob(self.context, 32), "request identity")
        require(type(self.revision) is int and 1 <= self.revision < 2**63, "publication ordinal")
        require(_blob(self.pin, 64), "complete publication pin")


@dataclass(frozen=True)
class Receipt:
    ordinal: int
    request: Request
    kind: str
    view_tag: bytes
    new_parts: int
    new_bytes: int
    completed: bool


@dataclass(frozen=True)
class Outcome:
    view: View
    receipt: Receipt
    inserted: bool

    @property
    def request_units(self):
        return int(self.inserted)

    @property
    def publications(self):
        return int(self.inserted and self.receipt.kind == "publish")


def _tag(view):
    result = sha256(b"TRC1/checked-view" + view.pin + view.revision.to_bytes(8, "big"))
    for locator, parts in sorted(view.files.items()):
        result.update(locator)
        result.update(sum(map(len, parts)).to_bytes(8, "big"))
        for part in parts:
            result.update(part)
    return result.digest()

class Store:
    """Bound payload plus metadata, publication positions and completed requests."""

    def __init__(self, path, max_bytes, max_versions, max_requests):
        limits = (max_bytes, max_versions, max_requests)
        require(all(type(n) is int and 0 < n < 2**63 for n in limits), "positive limits")
        self.path = Path(path).resolve()
        self.max_bytes, self.max_versions, self.max_requests = limits

    @contextmanager
    def _db(self, *, write=False, create=False):
        uri = self.path.as_uri() + ("?mode=rw" if write else "?mode=ro")
        with closing(sqlite3.connect(uri, uri=True, isolation_level=None)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            require(db.execute("PRAGMA journal_mode").fetchone() == ("delete",), "rollback journal")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                if not create:
                    require(db.execute("PRAGMA application_id").fetchone() == (APP_ID,), "TRC1")
                    require(db.execute("PRAGMA user_version").fetchone() == (1,), "version 1")
                    require(_usage(db) <= self.max_bytes, "content limit")
                    require(db.execute("SELECT count(*) FROM tch1_log").fetchone()[0]
                            <= self.max_versions, "version limit")
                    require(self._count(db) <= self.max_requests, "request limit")
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    @classmethod
    def create(cls, path, max_bytes, max_versions, max_requests):
        store = cls(path, max_bytes, max_versions, max_requests)
        with store.path.open("xb"):
            pass
        with store._db(write=True, create=True) as db:
            db.execute(f"PRAGMA application_id={APP_ID}")
            db.execute("PRAGMA user_version=1")
            for sql in (*SCHEMA, EVENTS):
                db.execute(sql)
        return store

    @staticmethod
    def _count(db):
        return db.execute("SELECT count(*) FROM trc1_done").fetchone()[0]

    @staticmethod
    def _existing(db, kind, request):
        row = db.execute(
            "SELECT ordinal,kind,revision,pin,context,view_tag,new_parts,new_bytes,completed "
            "FROM trc1_done WHERE request_id=?", (request.identifier,)).fetchone()
        if row is None:
            return None
        ordinal, old_kind, revision, pin, context, tag, parts, size, done = row
        require((old_kind, revision, pin, context, done) ==
                (kind, request.revision, request.pin, request.context, 1), "same completed request")
        view = _view(db, revision, pin)
        require(_tag(view) == tag, "stored receipt")
        return Outcome(view, Receipt(ordinal, request, kind, tag, parts, size, True), False)

    def _finish(self, db, kind, request, parts=0, size=0):
        ordinal = self._count(db) + 1
        require(ordinal <= self.max_requests, "request limit")
        view = _view(db, request.revision, request.pin)
        tag = _tag(view)
        db.execute("INSERT INTO trc1_done VALUES(?,?,?,?,?,?,?,?,?,1)",
                   (ordinal, request.identifier, kind, request.revision, request.pin,
                    request.context, tag, parts, size))
        return Outcome(view, Receipt(ordinal, request, kind, tag, parts, size, True), True)

    def completed(self, kind, request):
        """Read-only recovery of a completed operation and its verified view."""
        require(kind in ("publish", "read"), "operation")
        with self._db() as db:
            item = self._existing(db, kind, request)
            require(item is not None, "completed operation required")
            return item

    def read(self, request):
        """Record a fresh successful read, or replay its original completion."""
        with self._db(write=True) as db:
            return self._existing(db, "read", request) or self._finish(db, "read", request)

    @staticmethod
    def _prior_completion(db, request, prior, wire):
        existing = Store._existing(db, "publish", request)
        if existing is not None:
            rows = db.execute("SELECT pin FROM tch1_log WHERE revision<? ORDER BY revision",
                              (request.revision,))
            require(tuple(row[0] for row in rows) == prior, "original publication prefix")
            row = db.execute("SELECT wire FROM tch1_metadata WHERE pin=?", (request.pin,)).fetchone()
            require(row == (wire,), "original publication bytes")
        return existing

    def publish(self, request, prior, wire, fetch):
        """Append one explicitly approved publication and its first completed read."""
        prior = tuple(prior)
        require(request.revision == len(prior) + 1 <= self.max_versions, "next publication")
        require(all(_blob(pin, 64) for pin in prior), "exact prior pins")
        members = _project(wire, request.pin)
        keys = dict.fromkeys(k for member in members for k in member.chunks)
        with self._db() as db:
            existing = self._prior_completion(db, request, prior, wire)
            if existing is not None:
                return existing
            _check(db, prior)
            require(self._count(db) < self.max_requests, "request limit")
            if request.pin in prior:
                row = db.execute("SELECT wire FROM tch1_metadata WHERE pin=?", (request.pin,)).fetchone()
                require(row == (wire,), "same declaration")
            held = {k: v for k in keys if (v := _lookup(db, k)) is not None}
            fresh = [k for k in keys if k not in held]
            size = sum(k.size for k in fresh)
            usage = _usage(db) + size + (0 if request.pin in prior else len(wire))
            require(usage <= self.max_bytes, "content limit")

        # Fetch and verify outside any database transaction.
        for member in members:
            _readback(member, held, fetch)

        with self._db(write=True) as db:
            existing = self._prior_completion(db, request, prior, wire)
            if existing is not None:
                return existing
            _check(db, prior)
            if request.pin not in prior:
                db.execute("INSERT INTO tch1_metadata VALUES(?,?)", (request.pin, wire))
            db.executemany("INSERT INTO tch1_parts VALUES(?,?,?,?)",
                           ((k.size, k.legacy, k.content, held[k]) for k in fresh))
            db.execute("INSERT INTO tch1_log VALUES(?,?)", (request.revision, request.pin))
            _check(db, prior + (request.pin,))
            require(_usage(db) == usage, "stored byte count")
            return self._finish(db, "publish", request, len(fresh), size)
