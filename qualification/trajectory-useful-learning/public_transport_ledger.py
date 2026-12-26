"""A local withdrawal authority with an independently retained rollback floor."""
from contextlib import contextmanager
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from public_transport_source import canonical, digest, require

PLAN = "0a8bdd8d30cc52f784b9e725a56d0a7a9947d69f106a67a22fd7602f5d1e3ad4"
BASE = "a3c6d9b160a4f5c0f185cfab31ef8b917b3b4dcda7fcf4f34f90b3533aff509b"
SOURCE = "trnm.public.transport.withdrawal.v1"
NOTICES = {"first":1, "owner3":2, "owner7":4}
FRONTIER = (0, 1, 3, 7, 7)


def approved(index, bans):
    return not ((index == 0 and bans & 1) or (index % 8 == 3 and bans & 2)
                or (index % 8 == 7 and bans & 4))


def live_set(count, bans):
    return tuple(i for i in range(count) if approved(i, bans))


def is_digest(text):
    return type(text) is str and len(text) == 64 and all(x in "0123456789abcdef" for x in text)


@dataclass(frozen=True)
class State:
    height: int
    head: str
    bans: int = 0
    stage: int = -1
    ticket: str = ""
    promised: str = ""
    accepted: str = ""
    models: tuple = ()


def advance(state, count, event):
    """Reapply the same checks on every restart, including the complete grant set."""
    require(type(event) is list and event, "event")
    height = state.height + 1
    head = digest(canonical([SOURCE, height, state.head, event]))
    if event[0] == "withdraw":
        require(len(event) == 2 and event[1] in NOTICES, "unknown withdrawal")
        mask = NOTICES[event[1]]
        require(not state.bans & mask, "duplicate journal entry")
        return State(height, head, state.bans | mask)
    if event[0] == "begin":
        require(len(event) == 2 and type(event[1]) is int and 0 <= event[1] < 5, "stage")
        step = event[1]
        require(FRONTIER[step] == state.bans and not (step == 3 and state.stage == 4),
                "wrong frontier")
        return State(height, head, state.bans, step, head)
    require(event[0] in ("plan", "release") and len(event) == 4 and state.ticket and
            not state.accepted and state.ticket == event[1] and is_digest(event[2]), "stale ticket")
    owners = sorted({i % 8 for i in live_set(count, state.bans)})
    require(type(event[3]) is list and len(event[3]) == len(owners), "owner count")
    for row, owner in zip(event[3], owners, strict=True):
        require(type(row) is list and len(row) == 2 and type(row[0]) is int and
                row[0] == owner and is_digest(row[1]), "recipient set")
    promise = digest(canonical(event[1:]))
    if event[0] == "plan":
        require(not state.promised, "previous plan exists")
        return replace(state, height=height, head=head, promised=promise)
    require(promise == state.promised, "unapproved receipt")
    return replace(state, height=height, head=head, accepted=event[2],
                   models=tuple(tuple(row) for row in event[3]))


class Journal:
    """Trusted local control. A fresh connection serializes each transition or read.

    Both databases must be local files in DELETE journal mode. They participate
    in the same SQLite transaction. The host must retain the floor independently
    when restoring the event log. Simultaneous rollback is outside this fixture.
    """
    def __init__(self, root, scope, count, *, create=False):
        require(type(scope) is bytes and len(scope) == 32 and type(count) is int
                and 16 <= count <= 512, "authority scope")
        self.count = count
        self.initial = State(0, digest(canonical([SOURCE, PLAN, BASE, scope.hex(), count])))
        self.root = Path(root).resolve()
        self.history = self.root / "events.sqlite"
        self.floor = self.root / "floor.sqlite"
        if create:
            self.root.mkdir(mode=0o700, exist_ok=False)
            self.history.touch(mode=0o600, exist_ok=False)
            self.floor.touch(mode=0o600, exist_ok=False)
            with self._transaction() as con:
                con.execute("CREATE TABLE events(n INTEGER PRIMARY KEY, prior TEXT NOT NULL,"
                            " payload BLOB NOT NULL, head TEXT NOT NULL)")
                con.execute("CREATE TABLE anchor.current(id INTEGER PRIMARY KEY CHECK(id=1),"
                            " n INTEGER NOT NULL, head TEXT NOT NULL)")
                con.execute("INSERT INTO anchor.current VALUES(1,0,?)", (self.initial.head,))
        self.snapshot()

    @contextmanager
    def _transaction(self):
        con = sqlite3.connect(self.history.as_uri()+"?mode=rw", uri=True, isolation_level=None,
                              timeout=15)
        try:
            con.execute("ATTACH DATABASE ? AS anchor", (self.floor.as_uri()+"?mode=rw",))
            for name in ("main", "anchor"):
                require(con.execute(f"PRAGMA {name}.journal_mode").fetchone() == ("delete",),
                        "requires file backed rollback journal")
                con.execute(f"PRAGMA {name}.synchronous=FULL")
            con.execute("BEGIN IMMEDIATE")
            try:
                yield con
                con.commit()
            except BaseException:
                con.rollback()
                raise
        finally:
            con.close()

    def _verify(self, con):
        state = self.initial
        for n, prior, payload, head in con.execute("SELECT n,prior,payload,head FROM events ORDER BY n"):
            require(n == state.height+1 and prior == state.head and type(payload) is bytes
                    and len(payload) <= 2048, "history boundary")
            event = json.loads(payload)
            require(canonical(event) == payload, "noncanonical event")
            state = advance(state, self.count, event)
            require(head == state.head, "history changed")
        require(con.execute("SELECT n,head FROM anchor.current").fetchall() ==
                [(state.height, state.head)], "history rollback or damaged floor")
        return state

    def snapshot(self):
        with self._transaction() as con:
            return self._verify(con)

    def _append(self, event):
        with self._transaction() as con:
            old = self._verify(con)
            if event[0] == "withdraw" and old.bans & NOTICES[event[1]]:
                return old
            state = advance(old, self.count, event)
            con.execute("INSERT INTO events VALUES(?,?,?,?)",
                        (state.height, old.head, canonical(event), state.head))
            changed = con.execute("UPDATE anchor.current SET n=?,head=? WHERE n=? AND head=?",
                                  (state.height, state.head, old.height, old.head))
            require(changed.rowcount == 1, "floor conflict")
            return state

    def withdraw(self, notice):
        require(type(notice) is str and notice in NOTICES, "notice")
        return self._append(["withdraw", notice])

    def begin(self, step):
        return self._append(["begin", step])

    def _receipt(self, action, ticket, response, models):
        require(type(ticket) is str and type(response) is bytes and response, "receipt")
        grants = [[owner, digest(payload)] for owner, payload in sorted(models.items())]
        return self._append([action, ticket, digest(response), grants])

    def plan(self, ticket, expected_response, expected_models):
        return self._receipt("plan", ticket, expected_response, expected_models)

    def release(self, ticket, response, models):
        return self._receipt("release", ticket, response, models)

    @contextmanager
    def delivery(self, ticket, owner, payload):
        # Serialize the actual delivery with withdrawal. A stalled peer must be
        # bounded by its local socket timeout. Never resume on a new lease.
        with self._transaction() as con:
            current = self._verify(con)
            require(current.ticket == ticket and current.accepted and type(owner) is int and
                    dict(current.models).get(owner) == sha256(payload).hexdigest(), "stale use")
            yield current
