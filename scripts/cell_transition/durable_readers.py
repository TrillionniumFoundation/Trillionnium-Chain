"""Explicit cross-process reader leases for a dedicated experiments database.

Use one coordinator at a time. Readers may remain open during a clean
coordinator restart. Callers own all authorization. No expiry or recovery
of abandoned leases. Never mount a file created by another profile.
"""
from collections import Counter
from contextlib import closing
from pathlib import Path
import sqlite3

from snapshots import Reader, Snapshots

PROFILE = 0x54525331  # TRS1


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _settings(db):
    _require(db.execute("PRAGMA application_id").fetchone()[0] == PROFILE,
             "expected a dedicated TRS1 database")
    return db.execute("SELECT capacity,chunk,slots,readers,preparing FROM trs1_config").fetchone()


def _init(path, limits):
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master").fetchone():
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("PRAGMA application_id=0x54525331")
                db.execute("CREATE TABLE trs1_config(capacity,chunk,slots,readers,preparing)")
                db.execute("INSERT INTO trs1_config VALUES(?,?,?,?,?)", limits)
                db.execute("CREATE TABLE trs1_hold(id INTEGER PRIMARY KEY,epoch,pin,closed_bytes)")
        _require(_settings(db) == limits, "use the same storage and queue limits on reopen")


def _connect(path, mode):
    return sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True)


class _Lease:
    def __init__(self, path, chunk, lease):
        self.path, self.chunk, self.lease = path, chunk, lease

    def _release(self, pin, copied):
        with closing(_connect(self.path, "rw")) as db, db:
            db.execute("BEGIN IMMEDIATE")
            op = db.execute("UPDATE trs1_hold SET closed_bytes=? WHERE id=? "
                            "AND pin=? AND closed_bytes IS NULL", (copied, self.lease, pin))
            _require(op.rowcount == 1, "expected a live lease")


def acquire(path):
    """Capture the current epoch and reserve it before completing the transaction.

    Only registration and release update local lease records. The returned
    reader obtains bytes through its own separate read-only connection.
    """
    path = Path(path).resolve()
    with closing(_connect(path, "rw")) as db, db:
        db.execute("BEGIN IMMEDIATE")
        _, chunk, _, readers, _ = _settings(db)
        count, = db.execute("SELECT count(*) FROM trs1_hold WHERE closed_bytes IS NULL").fetchone()
        active = db.execute("SELECT epoch,pin,wire FROM releases ORDER BY epoch DESC LIMIT 1").fetchone()
        if count >= readers or not active:
            return None
        epoch, pin, wire = active
        rows = db.execute("SELECT o.rowid,o.n FROM refs r JOIN objects o ON o.k=r.k "
                          "WHERE r.pin=? AND o.done=o.n ORDER BY r.i", (pin,)).fetchall()
        _require(len(rows) == 10, "complete published snapshot required")
        lease = db.execute("INSERT INTO trs1_hold(epoch,pin) VALUES(?,?)", (epoch, pin)).lastrowid
    return Reader(_Lease(path, chunk, lease), epoch, pin, wire, rows)


class Coordinator(Snapshots):
    """Single coordinating process. Collection is explicit or on publish/open."""

    def __init__(self, path, *, capacity, chunk, slots, readers=3, preparing=2):
        limits = (capacity, chunk, slots, readers, preparing)
        _require(all(type(x) is int and x > 0 for x in limits), "positive limits")
        _init(path, limits)
        super().__init__(path, capacity=capacity, chunk=chunk, slots=slots,
                         readers=readers, preparing=preparing)

    def acquire(self):
        return acquire(self.path)

    def _collect(self):
        # Called inside the same immediate transaction as the base publication.
        local = self.leases
        try:
            rows = self.db.execute("SELECT pin FROM trs1_hold WHERE closed_bytes IS NULL")
            self.leases = Counter(pin for pin, in rows)
            super()._collect()
        finally:
            self.leases = local

    def collect(self):
        with self.lock:
            with self._transaction():
                self._collect()
            return self._sample()["reserved"]


def inventory(path):
    """Inspect retained payloads without opening a coordinator or collecting."""
    with closing(_connect(Path(path).resolve(), "ro")) as db:
        db.execute("BEGIN")
        capacity, *_ = _settings(db)
        records = db.execute("SELECT epoch,pin FROM releases ORDER BY epoch").fetchall()
        leases = db.execute("SELECT epoch,pin,closed_bytes FROM trs1_hold ORDER BY id").fetchall()
        open_pins = {p for _, p, n in leases if n is None}
        current = {records[-1][1]} if records else set()
        waiting = {p for p, in db.execute("SELECT pin FROM plans WHERE pending=1")}
        refs = db.execute("SELECT pin,k FROM refs").fetchall()

        def keys(pins):
            return {k for p, k in refs if p in pins}

        active = keys(current)
        prepared = keys(waiting) - active
        retained = keys(open_pins) - active - prepared
        groups = {"active": 0, "preparing": 0, "retained": 0, "reclaimable": 0}
        saved = 0
        for k, n, done in db.execute("SELECT k,n,done FROM objects"):
            saved += done
            group = ("active" if k in active else "preparing" if k in prepared
                     else "retained" if k in retained else "reclaimable")
            groups[group] += n
        return dict(epoch=records[-1][0] if records else 0, active_pin=records[-1][1] if records else None,
                    held=[e for e, _, n in leases if n is None],
                    closed=[[e, n] for e, _, n in leases if n is not None],
                    capacity=capacity, saved=saved, reserved=sum(groups.values()), **groups)
