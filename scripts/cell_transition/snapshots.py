"""Bounded full-snapshot delivery. One coordinator per DB, Python 3.11+.

The caller supplies authorized canonical HCT1 catalogs and independent pins.
Writer calls are serialized. Reader objects have independent connections.
"""
from collections import Counter, deque
from hashlib import sha256
from pathlib import Path
import sqlite3
import struct
import threading

ROW = struct.Struct(">BH32s")


def catalog(wire, pin):
    if len(wire) != 356 or wire[:6] != b"HCT1\x00\x0a" or sha256(wire).hexdigest() != pin:
        raise ValueError("expected a pinned ten-member HCT1")
    rows = list(ROW.iter_unpack(wire[6:]))
    if any(i != j or not n for j, (i, n, _) in enumerate(rows)):
        raise ValueError("ordered nonempty members required")
    return tuple((key.hex(), n) for _, n, key in rows)


class Reader:
    """A lease captures an epoch once. Each call returns a bounded slice."""

    def __init__(self, store, epoch, pin, wire, rows):
        self.store, self.epoch, self.pin, self.wire = store, epoch, pin, wire
        self.rows = tuple(rows)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(store.path.as_uri() + "?mode=ro", uri=True,
                                  check_same_thread=False)
        self.copied = 0

    def read(self, member, offset, count):
        with self.lock:
            if not 0 <= member < len(self.rows):
                raise ValueError("member")
            row, n = self.rows[member]
            if not (0 < count <= self.store.chunk and 0 <= offset <= n - count):
                raise ValueError("bounded read")
            if self.db is None:
                raise RuntimeError("closed")
            with self.db.blobopen("objects", "payload", row, readonly=True) as blob:
                blob.seek(offset)
                value = blob.read(count)
            self.copied += len(value)
            return value

    def close(self):
        with self.lock:
            if self.db is not None:
                self.db.close()
                self.db = None
                self.store._release(self.pin, self.copied)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class Snapshots:
    """One active publication, any admitted preparations, bounded reader leases."""

    def __init__(self, path, *, capacity, chunk, slots, readers=3, preparing=2):
        if not all(type(n) is int and n > 0 for n in (capacity, chunk, slots, readers, preparing)):
            raise ValueError("positive limits")
        self.path = Path(path).resolve()
        self.capacity, self.chunk, self.slots = capacity, chunk, slots
        self.readers, self.preparing = readers, preparing
        self.leases = Counter()
        self.queue = deque()
        self.lock = threading.RLock()
        self.peak = Counter()
        self.tally = Counter()
        self.db = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
        self.db.executescript("""
            PRAGMA synchronous=FULL;
            PRAGMA journal_mode=DELETE;
            CREATE TABLE IF NOT EXISTS objects(
              k TEXT UNIQUE, n INTEGER, done INTEGER, payload BLOB);
            CREATE TABLE IF NOT EXISTS plans(pin TEXT PRIMARY KEY,wire BLOB,pending INTEGER);
            CREATE TABLE IF NOT EXISTS refs(pin TEXT,i INTEGER,k TEXT,PRIMARY KEY(pin,i));
            CREATE TABLE IF NOT EXISTS releases(epoch INTEGER PRIMARY KEY,pin TEXT,wire BLOB);
        """)
        with self._transaction():
            self._collect()
            if self._used() > capacity or self._waiting() > preparing:
                raise ValueError("reopen limits too small")
        self._sample()

    def _transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        return self.db

    def _used(self):
        return self.db.execute("SELECT coalesce(sum(n),0) FROM objects").fetchone()[0]

    def _waiting(self):
        return self.db.execute("SELECT count(*) FROM plans WHERE pending=1").fetchone()[0]

    def active(self):
        with self.lock:
            return self.db.execute(
                "SELECT epoch,pin FROM releases ORDER BY epoch DESC LIMIT 1").fetchone()

    def history(self):
        with self.lock:
            return self.db.execute("SELECT epoch,pin,wire FROM releases ORDER BY epoch").fetchall()

    def _collect(self):
        current = self.active()
        for pin, in self.db.execute("SELECT pin FROM plans WHERE pending=0").fetchall():
            if self.leases[pin] or (current and pin == current[1]):
                continue
            self.db.execute("DELETE FROM refs WHERE pin=?", (pin,))
            self.db.execute("DELETE FROM plans WHERE pin=?", (pin,))
        self.db.execute("DELETE FROM objects WHERE NOT EXISTS(SELECT 1 FROM refs WHERE refs.k=objects.k)")

    def _sample(self):
        reserved, saved = self.db.execute(
            "SELECT coalesce(sum(n),0),coalesce(sum(done),0) FROM objects").fetchone()
        queued = sum(len(b) for _, _, b in self.queue)
        state = dict(reserved=reserved, saved=saved, queued=queued, slots=len(self.queue),
                     combined=reserved+queued, readers=sum(self.leases.values()),
                     waiting=self._waiting(), db_bytes=self.path.stat().st_size)
        if (reserved > self.capacity or queued > self.slots*self.chunk or
                saved + queued > reserved or len(self.queue) > self.slots):
            raise RuntimeError("reservation invariant")
        self.peak |= Counter(state)
        return state

    def state(self):
        with self.lock:
            return self._sample()

    def prepare(self, pin, wire):
        """Reserve a union of complete objects before fetching any of them."""
        rows = catalog(wire, pin)
        with self.lock:
            with self._transaction():
                if self.active() and self.active()[1] == pin:
                    return True
                if self.db.execute("SELECT 1 FROM plans WHERE pin=? AND pending=1", (pin,)).fetchone():
                    return True
                if self._waiting() >= self.preparing:
                    return False
                extra = {}
                for key, n in rows:
                    found = self.db.execute("SELECT n FROM objects WHERE k=?", (key,)).fetchone()
                    if found is None:
                        if extra.setdefault(key, n) != n:
                            raise ValueError("inconsistent size")
                    elif found[0] != n:
                        raise ValueError("inconsistent size")
                if self._used() + sum(extra.values()) > self.capacity:
                    return False
                self.db.execute("INSERT OR REPLACE INTO plans VALUES(?,?,1)", (pin, wire))
                self.db.executemany("INSERT INTO objects VALUES(?,?,0,zeroblob(?))",
                                    [(key, n, n) for key, n in extra.items()])
                self.db.executemany("INSERT OR REPLACE INTO refs VALUES(?,?,?)",
                                    [(pin, i, key) for i, (key, _) in enumerate(rows)])
            self._sample()
            return True

    def prefetch(self, fetch):
        """At most slots buffered slices. fetch is synchronous and must not re-enter."""
        with self.lock:
            ends = {row: start+len(b) for row, start, b in self.queue}
            for row, key, n, done in self.db.execute(
                    "SELECT rowid,k,n,done FROM objects WHERE done<n ORDER BY rowid"):
                start = ends.get(row, done)
                while start < n and len(self.queue) < self.slots:
                    count = min(self.chunk, n-start)
                    value = fetch(key, start, count)
                    if type(value) is not bytes or len(value) != count:
                        raise ValueError("exact source slice")
                    self.queue.append((row, start, value))
                    self.tally["received"] += count
                    start += count
                if len(self.queue) == self.slots:
                    break
            self._sample()
            return len(self.queue)

    def commit_one(self):
        """Persist one queued slice. A final slice commits only after a complete readback."""
        with self.lock:
            if not self.queue:
                return False
            row, start, value = self.queue[0]
            end = start + len(value)
            with self._transaction():
                key, n, done = self.db.execute(
                    "SELECT k,n,done FROM objects WHERE rowid=?", (row,)).fetchone()
                if done != start or end > n:
                    raise RuntimeError("prefix")
                with self.db.blobopen("objects", "payload", row) as blob:
                    blob.seek(start)
                    blob.write(value)
                    if end == n:
                        blob.seek(0)
                        h = sha256()
                        for _ in range(0, n, self.chunk):
                            h.update(blob.read(self.chunk))
                        if h.hexdigest() != key:
                            raise ValueError("complete member digest")
                self.db.execute("UPDATE objects SET done=? WHERE rowid=?", (end, row))
            self.queue.popleft()
            self.tally["saved"] += len(value)
            self.tally["writes"] += 1
            if end == n:
                self.tally["verified"] += n
            self._sample()
            return True

    def _complete(self, pin):
        rows = self.db.execute(
            "SELECT o.rowid,o.n FROM refs r JOIN objects o ON o.k=r.k "
            "WHERE r.pin=? AND o.done=o.n ORDER BY r.i", (pin,)).fetchall()
        return rows if len(rows) == 10 else None

    def publish(self, pin):
        """Return the active epoch, or None if the selection is still preparing."""
        with self.lock:
            with self._transaction():
                active = self.active()
                if active and active[1] == pin:
                    return active[0]
                entry = self.db.execute(
                    "SELECT wire FROM plans WHERE pin=? AND pending=1", (pin,)).fetchone()
                if not entry or not self._complete(pin):
                    return None
                seq = self.db.execute(
                    "INSERT INTO releases(pin,wire) VALUES(?,?)", (pin, entry[0])).lastrowid
                self.db.execute("UPDATE plans SET pending=0 WHERE pin=?", (pin,))
                self._collect()
            self._sample()
            return seq

    def acquire(self):
        with self.lock:
            if sum(self.leases.values()) >= self.readers:
                return None
            current = self.active()
            if not current:
                return None
            epoch, pin = current
            wire, = self.db.execute("SELECT wire FROM plans WHERE pin=?", (pin,)).fetchone()
            reader = Reader(self, epoch, pin, wire, self._complete(pin))
            self.leases[pin] += 1
            self._sample()
            return reader

    def _release(self, pin, copied):
        with self.lock:
            self.leases[pin] -= 1
            if not self.leases[pin]:
                del self.leases[pin]
            self.tally["reader_bytes"] += copied
            with self._transaction():
                self._collect()
            self._sample()

    def close(self):
        with self.lock:
            if self.leases or self.queue:
                raise RuntimeError("finish readers and drain buffered slices")
            self.db.close()
