"""Offline release-v2 reader with a local, resumable, content-addressed SQLite history.

Trusted local storage, one owner. Uses the existing reference readers without changing
wire data or votes. No installation, serving, policy decisions or external side effects.
"""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import sqlite3

from protocol import MAX_WIRE, canonical, check_context, decode, integer, require
from read_sequence import read_sequence


def _hash(data):
    return sha256(data).hexdigest()


def _pins(out):
    return canonical(out["next_context"]), canonical(out["next_committee"])


def _parts(chunks):
    total = 0
    for part in chunks:
        require(type(part) is bytes and part, "NONEMPTY_ARCHIVE_PART")
        total += len(part)
        require(total <= MAX_WIRE, "ARCHIVE_BODY_LIMIT")
        yield part


class ReadArchive:
    """A dedicated test database. Open with externally pinned initial bytes every time."""

    def __init__(self, path, context_bytes, committee_bytes, *, create=False):
        initial = decode(context_bytes)
        check_context(initial, decode(committee_bytes))
        self.first = initial["height"]
        self.start = context_bytes, committee_bytes
        mode = "rwc" if create else "rw"
        url = Path(path).resolve().as_uri() + "?mode=" + mode
        self.db = sqlite3.connect(url, uri=True, isolation_level=None)
        try:
            self.db.execute("PRAGMA synchronous=FULL")
            require(self.db.execute("PRAGMA synchronous").fetchone() == (2,), "ARCHIVE_SYNC")
            require(self.db.execute("PRAGMA journal_mode").fetchone() == ("delete",), "ARCHIVE_JOURNAL")
            with self._transaction(create):
                if create:
                    self._create()
                stored = self.db.execute("SELECT ctx, committee FROM read_v1_origin").fetchall()
                require(stored == [self.start], "ARCHIVE_ORIGIN")
        except BaseException:
            self.close()
            raise

    def _create(self):
        for table, fields in (
            ("origin", "id INTEGER PRIMARY KEY CHECK(id=1), ctx BLOB NOT NULL, committee BLOB NOT NULL"),
            ("piece", "pin TEXT PRIMARY KEY, body BLOB NOT NULL"),
            ("layout", "height INTEGER, seq INTEGER, pin TEXT NOT NULL, PRIMARY KEY(height, seq)"),
            ("entry", "height INTEGER PRIMARY KEY, wire BLOB NOT NULL, "
                      "ctx BLOB NOT NULL, committee BLOB NOT NULL"),
        ):
            self.db.execute(f"CREATE TABLE IF NOT EXISTS read_v1_{table} ({fields})")
        self.db.execute("INSERT OR IGNORE INTO read_v1_origin VALUES(1,?,?)", self.start)

    def close(self):
        self.db.close()

    @contextmanager
    def _transaction(self, write):
        self.db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def _next(self):
        row = self.db.execute("SELECT height, ctx, committee FROM read_v1_entry "
                              "ORDER BY height DESC LIMIT 1").fetchone()
        return (self.first, *self.start) if row is None else (row[0]+1, row[1], row[2])

    def next_height(self):
        return self._next()[0]

    def _row(self, height):
        row = self.db.execute("SELECT wire, ctx, committee FROM read_v1_entry WHERE height=?",
                              (height,)).fetchone()
        require(row is not None, "ARCHIVE_HEIGHT")
        return row

    def _body(self, height):
        rows = self.db.execute(
            "SELECT seq, p.pin, p.body FROM read_v1_layout l "
            "LEFT JOIN read_v1_piece p ON p.pin=l.pin WHERE height=? ORDER BY seq", (height,))
        parts = []
        for seq, pin, part in rows:
            require(seq == len(parts) and part is not None and _hash(part) == pin, "ARCHIVE_PART")
            parts.append(part)
        return b"".join(_parts(parts))

    def append(self, height, wire, chunks):
        """Commit one read checkpoint or recognize an exact prior delivery. Return after commit."""
        integer(height, self.first)
        parts = list(_parts(chunks))
        body = b"".join(parts)
        with self._transaction(True):
            following, ctx, committee = self._next()
            require(height <= following, "ARCHIVE_SEQUENCE")
            fresh = height == following
            if fresh:
                out = read_sequence(ctx, committee, height, [(wire, body)])
                for seq, part in enumerate(parts):
                    pin = _hash(part)
                    self.db.execute("INSERT OR IGNORE INTO read_v1_piece VALUES(?,?)", (pin, part))
                    self.db.execute("INSERT INTO read_v1_layout VALUES(?,?,?)", (height, seq, pin))
                require(self._body(height) == body, "ARCHIVE_ROUND_TRIP")
                self.db.execute("INSERT INTO read_v1_entry VALUES(?,?,?,?)",
                                (height, wire, *_pins(out)))
            else:
                require(type(wire) is bytes and wire == self._row(height)[0] and
                        body == self._body(height), "ARCHIVE_REPLAY")
        return fresh

    def read(self, height):
        """Recheck one materialized record from its preceding locally trusted checkpoint."""
        integer(height, self.first)
        with self._transaction(False):
            begin = self.start if height == self.first else self._row(height-1)[1:]
            wire, ctx, committee = self._row(height)
            body = self._body(height)
            out = read_sequence(*begin, height, [(wire, body)])
            require(_pins(out) == (ctx, committee), "ARCHIVE_CHECKPOINT")
        return body, out

    def verify(self, last_height):
        """Recompute every checkpoint from the external origin and check the exact endpoint."""
        integer(last_height, self.first)
        with self._transaction(False):
            require(self._next()[0] == last_height+1, "ARCHIVE_ENDPOINT")
            pins = self.start
            changes = 0
            for height in range(self.first, last_height+1):
                wire, ctx, committee = self._row(height)
                out = read_sequence(*pins, height, [(wire, self._body(height))])
                pins = _pins(out)
                require(pins == (ctx, committee), "ARCHIVE_CHECKPOINT")
                changes += out["changes"]
        return dict(out, first=self.first, changes=changes)
