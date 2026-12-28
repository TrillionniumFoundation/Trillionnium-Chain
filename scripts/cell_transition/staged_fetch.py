"""Resumable offline multi-source fetch for the existing Window / TCJ1 owners.

Caller supplies an admitted TCV2 wire and independently pinned root. Local
directories contain raw chunks named by lowercase SHA-256. This scratch store
cannot publish a version, grant use, or infer availability from file names.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256, sha512
from pathlib import Path
import sqlite3

from cell_transition import _project, require

_APP_ID = 0x54534631  # TSF1. Separate from the TCJ1 journal and Rust stores.
_MAX_INT = 2**63 - 1


@dataclass(frozen=True)
class Limits:
    probes: int
    reserved: int
    retained: int

    def __post_init__(self):
        for n in (self.probes, self.reserved, self.retained):
            require(type(n) is int and 0 < n <= _MAX_INT, "positive finite budget")


@dataclass(frozen=True)
class Usage:
    probes: int
    reserved: int
    retained: int
    chunks: int


def _matches(key, data):
    if type(data) is not bytes or len(data) != key.size:
        return False
    h = sha512(b"TRNM/Cell/ChunkContent/v2\0" + key.size.to_bytes(4, "big"))
    h.update(data)
    return sha256(data).digest() == key.legacy and h.digest() == key.content


def _read_source(directory, key):
    path = directory / key.legacy.hex()
    if not path.is_file():
        return None
    with path.open("rb", buffering=0) as stream:
        return stream.read(key.size + 1)


class Stage:
    """One private database per transfer campaign. No automatic reset or GC."""

    def __init__(self, path, wire, pin, limits):
        require(isinstance(limits, Limits), "limits")
        _project(wire, pin)
        self._wire = wire
        self._config = (pin, limits.probes, limits.reserved, limits.retained)
        self._uri = Path(path).resolve().as_uri() + "?mode=rw"

    @contextmanager
    def _transaction(self, *, initializing=False):
        with closing(sqlite3.connect(self._uri, uri=True, isolation_level=None,
                                     timeout=5)) as db:
            db.execute("PRAGMA synchronous=FULL")
            require(db.execute("PRAGMA journal_mode").fetchone() == ("delete",),
                    "rollback journal required")
            with db:
                db.execute("BEGIN IMMEDIATE")
                if not initializing:
                    require(db.execute("PRAGMA application_id").fetchone() == (_APP_ID,)
                            and db.execute("PRAGMA user_version").fetchone() == (1,),
                            "stage namespace")
                    config = db.execute("SELECT pin, max_probes, max_reserved, "
                                        "max_retained FROM campaign WHERE id=1").fetchone()
                    require(config == self._config, "stage pin or limits")
                yield db

    @classmethod
    def create(cls, path, wire, pin, limits):
        stage = cls(path, wire, pin, limits)
        with Path(path).open("xb"):
            pass
        with stage._transaction(initializing=True) as db:
            db.execute(f"PRAGMA application_id={_APP_ID}")
            db.execute("PRAGMA user_version=1")
            db.execute("""CREATE TABLE campaign (
                id INTEGER PRIMARY KEY CHECK(id=1), pin BLOB NOT NULL,
                max_probes INTEGER NOT NULL, max_reserved INTEGER NOT NULL,
                max_retained INTEGER NOT NULL,
                probes INTEGER NOT NULL CHECK(probes BETWEEN 0 AND max_probes),
                reserved INTEGER NOT NULL CHECK(reserved BETWEEN 0 AND max_reserved),
                retained INTEGER NOT NULL CHECK(retained BETWEEN 0 AND max_retained)
            )""")
            db.execute("INSERT INTO campaign VALUES(1,?,?,?,?,0,0,0)", stage._config)
            db.execute("""CREATE TABLE chunks (
                legacy BLOB NOT NULL, content BLOB NOT NULL, size INTEGER NOT NULL,
                payload BLOB NOT NULL CHECK(length(payload) = size),
                PRIMARY KEY(legacy, content, size)
            ) WITHOUT ROWID""")
        return stage

    @classmethod
    def open(cls, path, wire, pin, limits):
        stage = cls(path, wire, pin, limits)
        stage.usage()
        return stage

    def usage(self):
        with self._transaction() as db:
            probes, reserved, retained = db.execute(
                "SELECT probes, reserved, retained FROM campaign WHERE id=1").fetchone()
            count, actual = db.execute(
                "SELECT count(*), coalesce(sum(size),0) FROM chunks").fetchone()
            require(retained == actual, "stage retained accounting")
            return Usage(probes, reserved, retained, count)

    @staticmethod
    def _lookup(db, key):
        row = db.execute("SELECT payload FROM chunks WHERE legacy=? AND content=? AND size=?",
                         (key.legacy, key.content, key.size)).fetchone()
        if row is None:
            return None
        require(_matches(key, row[0]), "staged chunk readback")
        return row[0]

    def _fetch(self, directories, key):
        # A probe reservation commits before any source I/O, even for a miss.
        # Reopening this transfer after an interruption never refunds it.
        for directory in directories:
            with self._transaction() as db:
                cached = self._lookup(db, key)
                if cached is not None:
                    return cached
                updated = db.execute(
                    "UPDATE campaign SET probes=probes+1, reserved=reserved+? "
                    "WHERE id=1 AND probes<max_probes AND ?<=max_reserved-reserved "
                    "AND ?<=max_retained-retained",
                    (key.size + 1, key.size + 1, key.size))
                require(updated.rowcount == 1, "stage budget")
            try:
                data = _read_source(directory, key)
            except OSError:
                continue
            if not _matches(key, data):
                continue
            with self._transaction() as db:
                cached = self._lookup(db, key)
                if cached is not None:
                    return cached
                updated = db.execute(
                    "UPDATE campaign SET retained=retained+? "
                    "WHERE id=1 AND ?<=max_retained-retained", (key.size, key.size))
                require(updated.rowcount == 1, "stage retained budget")
                db.execute("INSERT INTO chunks VALUES(?,?,?,?)",
                           (key.legacy, key.content, key.size, data))
            return data
        raise FileNotFoundError("no matching local chunk: " + key.legacy.hex())

    def switch(self, owner, expected, sources):
        """Let the existing owner control admission, full readback and publication."""
        require(type(sources) in (list, tuple) and 1 <= len(sources) <= 8,
                "supply one to eight local roots")
        directories = tuple(Path(d).resolve() for d in sources)
        require(len(set(directories)) == len(directories), "duplicate source")
        return owner.switch(expected, self._wire, self._config[0],
                            lambda key: self._fetch(directories, key))
