"""One-shot offline score custody. Only for disposable fixtures under the trusted test controller.

The count sink is part of the experiment. No authority listens for requests.
"""
from contextlib import closing
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import sys

from capacity_v3_intent import _serialized
from capacity_v3_owner_experiment import NativeRefusal, Probe
from checkpoint_transport import (ImmutableObjects, ZERO, canonical, checkpoint_bytes,
                                  decode, decode_checkpoint, identity)
import public_shadow_wire as wire
from public_shadow_wire import require


NS = "trajectory-useful-learning/offline-shadow-epoch-v1"
PLAN = "a508103854456026628cbec434958a9fc5ec4003"
PROTOCOL = "03e1f04c36b7a57da9f5e8eff0a29406a96fd757252d958dab30b8a6a73cd111"
# No caller-chosen request identity. One exact opportunity per preselected scope.
TRACES = ((), ("read",), ("withdraw",), ("read", "withdraw"))
ROWS = {"airline": 649, "retail": 1881}


def digest(raw):
    return sha256(raw).hexdigest()


def registration(domain, snapshot, query, scorer):
    rows = ROWS[domain]
    require(len(query) == 99+64*rows and query[:4] == b"HQS1" and snapshot[:4] == b"HQA1"
            and query[wire.BINDING] == snapshot[wire.BINDING]
            and snapshot[4:7] == bytes([wire.DOMAINS.index(domain), 2, 1])
            and wire.revision(snapshot) == 1 and snapshot[95] == 0, "not the original candidate")
    return dict(schema=NS, plan=PLAN, domain=domain, rows=rows, role="candidate", epoch=1,
                batch=digest(query), model=digest(snapshot), scorer=digest(scorer.read_bytes()))


def history(profile, trace):
    """There are only four permitted histories. Reconstruct the entire selected chain."""
    require(trace in TRACES, "unavailable transition")
    scope = identity([NS, profile["domain"], "frozen-candidate"])
    policy = identity(profile)
    previous = None
    for generation, action in enumerate(("register", *trace)):
        done = trace[:generation]
        event = dict(schema=NS+"/transition", action=action, profile=policy,
                     before=None if previous is None else previous.head)
        state = dict(schema=NS+"/state", profile=policy, spent="read" in done,
                     epoch=2 if "withdraw" in done else 1, withdrawn="withdraw" in done)
        predecessor = ZERO if previous is None else bytes.fromhex(previous.head)
        raw = checkpoint_bytes(scope, policy, generation, predecessor, identity(state), identity(event))
        previous = decode_checkpoint(raw, scope, policy)
        yield previous, state, event


class Custody:
    """All mutation and the only test delivery run under the same stable directory lock."""
    def __init__(self, path, native, profile):
        self.path, self.profile = path, profile
        self.scope = identity([NS, profile["domain"], "frozen-candidate"])
        self.probe = Probe(native, path)

    def enroll(self):
        self.path.mkdir(mode=0o700)
        self.probe.register()
        with _serialized(self.path):
            require(self.probe.count() == 0 and self.probe.load(self.scope) is None, "not fresh")
            self._commit(None, ())

    def _match(self):
        raw = self.probe.load(self.scope)
        require(raw is not None, "no enrollment")
        for trace in TRACES:
            chain = list(history(self.profile, trace))
            if raw != chain[-1][0].raw:
                continue
            require(self.probe.count() == len(chain), "wrong native sequence")
            with closing(ImmutableObjects(self.path/"objects")) as store:
                for cp, state, event in chain:
                    require(canonical(store.get(cp.state_root)) == canonical(state)
                            and canonical(store.get(cp.event_root)) == canonical(event), "wrong evidence")
            return trace
        raise ValueError("unrecognized checkpoint")

    def _commit(self, previous, trace, fault=""):
        require((previous is None and trace == ()) or (previous is not None and previous == trace[:-1]
                and trace != ()), "non-adjacent checkpoint")
        chain = list(history(self.profile, trace))
        cp, state, event = chain[-1]
        with closing(ImmutableObjects(self.path/"objects")) as store:
            for obj in (state, event):
                key = store.put(obj)
                require(canonical(store.get(key)) == canonical(obj), "object readback")
        if fault == "before":
            os._exit(70)
        if fault == "unexported":
            self.probe.stage = "exit-before-export"
        self.probe.compare_and_advance(None if previous is None else chain[-2][0].raw, cp.raw)
        if fault == "committed":
            os._exit(71)
        require(self._match() == trace, "commit readback")

    def withdraw(self, local, *, fault=""):
        with _serialized(self.path):
            trace = self._match()
            if "withdraw" not in trace:
                self._commit(trace, (*trace, "withdraw"), fault)
            # Conservative extra denial if only custody is restored to a stale copy.
            # The native withdrawal is already final even if this mirror is unavailable.
            wire.durable(local/"epoch", b"2")
            return "withdrawn" if "withdraw" not in trace else "already-withdrawn"

    def _live(self, local):
        trace = self._match()
        if "withdraw" in trace:
            return "withdrawn"
        if "read" in trace:
            return "spent"
        require((local/"epoch").read_bytes() == b"1", "local epoch")
        for name, key in (("cached", "model"), ("expected", "model"), ("query", "batch")):
            require(digest((local/name).read_bytes()) == self.profile[key], "fixture binding")
        return "available"

    def read(self, local, scorer, *, mode="", clock):
        with _serialized(self.path):
            state = self._live(local)
            if state != "available":
                return state
            query = (local/"query").read_bytes()
            require(digest(query) == self.profile["batch"] and digest(scorer.read_bytes()) == self.profile["scorer"],
                    "wrong scoring input")
        # Stdout from the Rust scorer is a private pipe into this trusted process.
        # Neither the caller nor the count sink has received an output yet.
        scores, _ = wire.process(scorer, local, query)
        wire.decode(scores, self.profile["domain"], self.profile["rows"])
        if mode == "pause":
            barrier("computed")
        with _serialized(self.path):
            state = self._live(local)
            if state != "available":
                return state
            start = clock()
            if type(start) is not int or not 29 <= start < 30:
                return "expired"
            self._commit((), ("read",), mode)
            if mode == "hold":
                barrier("consumed")
            finish = clock()
            if type(finish) is not int or not start <= finish < 30:
                return "expired-consumed"
            wire.durable(local/"epoch", b"spent")
            sink(self.path.parent/"count", self.profile, scores)
            if mode == "delivered":
                os._exit(72)
            return "delivered"


def sink(path, profile, scores):
    # The sink never returns a decision. Appending makes duplicates observable.
    count = len(wire.decode(scores, profile["domain"], profile["rows"]))
    with path.open("ab") as f:
        f.write(str(count).encode()+b"\n")
        f.flush()
        os.fsync(f.fileno())


def barrier(name):
    print(name, flush=True)
    require(sys.stdin.buffer.readline(4) == b"go\n", "missing synchronization")


def actor(path, native, scorer, expected, operation, mode):
    """Process boundary for the controlled experiment. No production service."""
    raw = (path/"registration").read_bytes()
    require(digest(raw) == expected, "registration changed")
    owner = Custody(path/"authority", native, decode(raw))
    if operation == "withdraw":
        if mode == "pause":
            barrier("ready")
        if mode == "contended":
            fd = os.open(owner.path, os.O_RDONLY | os.O_DIRECTORY)
            try:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    print("contended", flush=True)
                else:
                    raise ValueError("expected a held delivery lock")
            finally:
                os.close(fd)
        return owner.withdraw(path/"local", fault=mode)
    require(operation == "read", "wrong operation")
    ticks = iter((30 if mode == "expired" else 29, 30 if mode == "expires-after" else 29))
    return owner.read(path/"local", scorer, mode=mode, clock=lambda: next(ticks))


if __name__ == "__main__":
    try:
        result = actor(*map(Path, sys.argv[1:4]), *sys.argv[4:])
    except (ValueError, NativeRefusal, OSError):
        result = "refused"
    print(result, flush=True)
