"""Disposable one-key inbox on the existing research checkpoint. No external dispatch."""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import os
import sys

import public_shadow_epoch as prior
import public_shadow_wire as wire
from capacity_v3_intent import _serialized
from checkpoint_transport import ImmutableObjects, ZERO, canonical, checkpoint_bytes, decode, decode_checkpoint, identity
from useful_learning_gate import require, root


NS = "trajectory-useful-learning/offline-shadow-delivery-v1"
PLAN = "4324ce72c8af82e224643503d6c79d592ca2e183"
PROTOCOL = "5410154136c7a0368b44138e74e211c2c57a6ab57931ce41c4a1c018adba2f01"
DESTINATION = "local-top-two-margin-counter-v1"
OPEN = ((), ("queue",), ("queue", "accept"))
TERMINAL = ("withdraw", "expire")
VALID = (*OPEN, *(trace+(op,) for trace in OPEN for op in TERMINAL))


def profile(domain, snapshot, query, scorer):
    bound = prior.registration(domain, snapshot, query, scorer)
    return dict(bound, schema=NS, plan=PLAN, destination=DESTINATION)


def operation(config):
    # One immutable opportunity regardless of process, retry number or result bytes.
    return identity([NS, "logical-delivery", config])


@dataclass(frozen=True)
class Record:
    trace: tuple = ()
    batch: str | None = None
    receipt: str | None = None

    @property
    def status(self):
        return self.trace[-1] if self.trace else "empty"

    def validate(self):
        require(self.trace in VALID, "invalid delivery trace")
        for action, key in (("queue", self.batch), ("accept", self.receipt)):
            if action in self.trace:
                root(key)
            else:
                require(key is None, "unselected object")

    def next(self, action, obj=None):
        require(action in ("queue", "accept", *TERMINAL), "unknown mutation")
        require(obj is None or action not in TERMINAL, "unexpected terminal payload")
        updated = Record(self.trace+(action,), obj if action == "queue" else self.batch,
                         obj if action == "accept" else self.receipt)
        updated.validate()
        return updated


def history(config, record):
    """Rebuild every permitted prefix. Active references vanish on close."""
    record.validate()
    scope = identity([NS, config["domain"], DESTINATION])
    key = operation(config)
    before = None
    for n, action in enumerate(("register", *record.trace)):
        trace = record.trace[:n]
        queued, accepted = "queue" in trace, "accept" in trace
        event = dict(schema=NS+"/event", operation=key, trace=trace,
                     batch=record.batch if queued else None,
                     receipt=record.receipt if accepted else None)
        state = dict(schema=NS+"/inbox", operation=key, consumed=queued, accepted=accepted,
                     pending=record.batch if action == "queue" else None,
                     current=record.receipt if action == "accept" else None,
                     closed=action if action in TERMINAL else None)
        raw = checkpoint_bytes(scope, identity(config), n, ZERO if before is None else before.raw[640:],
                               identity(state), identity(event))
        before = decode_checkpoint(raw, scope, identity(config))
        yield before, state, event


def summarize(domain, raw):
    rows = wire.decode(raw, domain, prior.ROWS[domain])
    edges, ties, total = [0, 0], 0, 0
    for edge, highest, logits in rows:
        first, second = sorted(logits, reverse=True)[:2]
        edges[edge] += 1
        ties += int(highest == 255)
        total += first-second
    return dict(rows=len(rows), ties=ties, routes=edges, summed_top_two_margin_q24=total)


class Inbox:
    def __init__(self, path, config, native):
        self.base, self.config = path, config
        self.path, self.local = path/"authority", path/"local"
        self.scope = identity([NS, config["domain"], DESTINATION])
        self.key = operation(config)
        self.probe = prior.Probe(native, self.path)
        self.mirror = self.local/"observed"

    def enroll(self):
        self.path.mkdir(mode=0o700)
        self.probe.register()
        with _serialized(self.path):
            require(self.probe.count() == 0 and self.probe.load(self.scope) is None, "not empty")
            self._write(None, Record(), "")

    def _load(self):
        raw = self.probe.load(self.scope)
        require(raw is not None, "missing checkpoint")
        cp = decode_checkpoint(raw, self.scope, identity(self.config))
        with closing(ImmutableObjects(self.path/"objects")) as store:
            event = store.get(cp.event_root)
            rec = Record(tuple(event["trace"]), event["batch"], event["receipt"])
            entries = list(history(self.config, rec))
            require(entries[-1][0].raw == raw and len(entries) == self.probe.count(), "unexpected head")
            for step, value, op in entries:
                require(canonical(store.get(step.state_root)) == canonical(value)
                        and canonical(store.get(step.event_root)) == canonical(op), "history mismatch")
        # A lagging local copy is harmless only if it is an ancestor of the
        # checkpoint opened against the held full-journal pin. Never infer the latter.
        require(self.mirror.read_bytes() in {step.raw for step, _, _ in entries}, "observed rollback")
        return rec

    def _write(self, old, updated, mode):
        entries = list(history(self.config, updated))
        cp, state, event = entries[-1]
        previous = None if old is None else list(history(self.config, old))[-1][0].raw
        require((previous is None and len(entries) == 1) or
                (len(entries) > 1 and entries[-2][0].raw == previous), "wrong parent")
        with closing(ImmutableObjects(self.path/"objects")) as store:
            for data in (event, state):
                require(canonical(store.get(store.put(data))) == canonical(data), "readback")
        if mode == "prepared":
            os._exit(73)
        if mode == "unexported":
            self.probe.stage = "exit-before-export"
        self.probe.compare_and_advance(previous, cp.raw)
        if mode == "committed":
            os._exit(74)
        wire.durable(self.mirror, cp.raw)
        require(self._load() == updated, "wrong selected successor")
        if mode == "ack-lost":
            os._exit(75)
        return updated.status

    def _live(self, now):
        rec = self._load()
        if rec.status in TERMINAL:
            return rec
        require(type(now) is int and now >= 29, "invalid clock")
        if now >= 30:
            expired = rec.next("expire")
            self._write(rec, expired, "")
            return expired
        if rec.status in ("queue", "accept"):
            selected = rec.batch if rec.status == "queue" else rec.receipt
            with closing(ImmutableObjects(self.path/"objects")) as store:
                require(store.get(selected)["operation"] == self.key, "current inbox unavailable")
        return rec

    def _scores(self, scorer):
        raw = (self.local/"query").read_bytes()
        require(prior.digest(raw) == self.config["batch"]
                and prior.digest(scorer.read_bytes()) == self.config["scorer"], "wrong input")
        for file in ("expected", "cached"):
            require(prior.digest((self.local/file).read_bytes()) == self.config["model"], "wrong model")
        scores = wire.process(scorer, self.local, raw)[0]
        wire.decode(scores, self.config["domain"], self.config["rows"])
        return dict(schema=NS+"/scores", operation=self.key, scores=scores.hex())

    def _receipt(self, store, rec):
        require(rec.status == "queue", "no active batch")
        batch = store.get(rec.batch)
        require(set(batch) == {"schema", "operation", "scores"} and batch["schema"] == NS+"/scores"
                and batch["operation"] == self.key, "wrong batch binding")
        raw = bytes.fromhex(batch["scores"])
        require(raw.hex() == batch["scores"], "batch encoding")
        return dict(schema=NS+"/receipt", operation=self.key, batch=rec.batch,
                    result=summarize(self.config["domain"], raw))

    def apply(self, action, requested, scorer, *, clock, mode=""):
        require(requested == self.key and action in ("withdraw", "queue", "accept"), "wrong request")
        with _serialized(self.path):
            if action == "withdraw":
                rec = self._load()
                return rec.status if rec.status in TERMINAL else self._write(rec, rec.next("withdraw"), mode)
            rec = self._live(clock())
            if rec.status != {"queue": "empty", "accept": "queue"}[action]:
                return "already-"+rec.status
        with closing(ImmutableObjects(self.path/"objects")) as store:
            # Private preparation can repeat. Only a checked CAS makes the
            # pending record or the receiving application's aggregate visible.
            obj = self._scores(scorer) if action == "queue" else self._receipt(store, rec)
            key = store.put(obj)
            require(canonical(store.get(key)) == canonical(obj), "wrong prepared object")
        if mode == "pause":
            prior.barrier("prepared")
        with _serialized(self.path):
            current = self._live(clock())
            if current != rec:
                return "already-"+current.status
            with closing(ImmutableObjects(self.path/"objects")) as store:
                require(canonical(store.get(key)) == canonical(obj), "missing candidate")
            return self._write(current, current.next(action, key), mode)

    def inspect(self, requested, now):
        """Trusted readback of the selected aggregate, not another dispatch."""
        require(requested == self.key, "identity")
        with _serialized(self.path):
            rec = self._live(now)
            if rec.status != "accept":
                return None
            with closing(ImmutableObjects(self.path/"objects")) as store:
                data = store.get(rec.receipt)
                require(data["schema"] == NS+"/receipt" and data["operation"] == requested
                        and data["batch"] == rec.batch, "receipt mismatch")
                return data["result"]


def actor(path, native, scorer, expected, action, mode):
    raw = (path/"registration").read_bytes()
    require(prior.digest(raw) == expected, "changed enrollment")
    inbox = Inbox(path, decode(raw), native)
    ticks = iter((30 if mode == "expired" else 29, 30 if mode == "late" else 29))
    key = "0"*64 if mode == "alias" else inbox.key
    return inbox.apply(action, key, scorer, clock=lambda: next(ticks), mode=mode)


if __name__ == "__main__":
    try:
        value = actor(*map(Path, sys.argv[1:4]), *sys.argv[4:])
    except (ValueError, prior.NativeRefusal, OSError):
        value = "refused"
    print(value, flush=True)
