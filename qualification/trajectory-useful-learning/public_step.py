"""A two-transition audit profile on isolated V2 checkpoints, without rewards."""
from dataclasses import dataclass

from checkpoint_transport import (
    ZERO, CompareFailed, canonical, checkpoint_bytes, decode, decode_checkpoint, identity,
)
from useful_learning_gate import integer, require, root

SCHEMA = "research.ordered-model-evidence.v1"


@dataclass(frozen=True)
class Trial:
    scope: str
    episode: str
    parent: str
    candidate: str

    def profile(self):
        for value in (self.scope, self.episode, self.parent, self.candidate):
            root(value)
        require(self.parent != self.candidate, "identical parties")
        return identity([SCHEMA, self.scope, self.episode, self.parent, self.candidate])

    def request(self, i, logical, evidence):
        integer(i, 0, 1, "step index")
        pair = [self.parent, self.candidate]
        return dict(episode=self.episode, index=i, before=pair[i], after=pair[1-i],
                    logical=logical, evidence=evidence, terminal=True)

    def validate(self, req):
        require(type(req) is dict and set(req) == {
            "episode", "index", "before", "after", "logical", "evidence", "terminal"
        }, "step fields")
        root(req["logical"])
        root(req["evidence"])
        expected = self.request(req["index"], req["logical"], req["evidence"])
        require(req["terminal"] is True and canonical(req) == canonical(expected),
                "incomplete or unexpected transition")


def report(trial, rows):
    current = rows[-1][0]["after"] if rows else trial.parent
    return dict(schema=SCHEMA, episode=trial.episode, model=current, steps=len(rows),
                execution_authenticated=False, independent_benefit=False, disclosure=False,
                reward=False, consensus=False, activation=False)


def append(trial, rows, request):
    trial.validate(request)
    n = len(rows)
    require(request["index"] == n, "step out of order")
    require(all(request["logical"] != r["logical"] and request["evidence"] != r["evidence"]
                for r, _ in rows), "reused operation or evidence")
    parent = rows[-1][1] if rows else None
    event = dict(schema=SCHEMA+"/event", request=request,
                 previous=parent.raw.hex() if parent else None)
    state = report(trial, rows+[(request, None)])
    raw = checkpoint_bytes(trial.scope, trial.profile(), n,
                           parent.raw[640:] if parent else ZERO, identity(state), identity(event))
    return decode_checkpoint(raw, trial.scope, trial.profile()), event, state


class Consumer:
    def __init__(self, trial, client, objects):
        self.trial = trial
        self.profile = trial.profile()
        self.client = client
        self.objects = objects

    def history(self):
        chain = []
        raw = self.client.load(self.trial.scope)
        while raw is not None:
            require(len(chain) < 2, "step capacity")
            cp = decode_checkpoint(raw, self.trial.scope, self.profile)
            event = self.objects.get(cp.event_root)
            require(type(event) is dict and set(event) == {"schema", "request", "previous"},
                    "event format")
            chain.append((cp, event))
            prev = event["previous"]
            require(prev is None or (type(prev) is str and len(prev) == 2*len(raw)),
                    "predecessor")
            raw = None if prev is None else bytes.fromhex(prev)
        rows = []
        for cp, event in reversed(chain):
            req = event["request"]
            expected, body, state = append(self.trial, rows, req)
            require(cp.raw == expected.raw and canonical(event) == canonical(body),
                    "inconsistent event")
            require(canonical(self.objects.get(cp.state_root)) == canonical(state),
                    "state replay")
            rows.append((req, cp))
        self.objects.revalidate()
        return rows

    def status(self):
        return report(self.trial, self.history())

    def apply(self, request):
        request = decode(canonical(request))
        self.trial.validate(request)
        rows = self.history()
        for original, cp in rows:
            if original["logical"] == request["logical"]:
                require(original == request, "conflicting logical ID")
                return "duplicate", cp.generation+1
        if len(rows) != request["index"]:
            return "stale", None
        target, event, state = append(self.trial, rows, request)
        for obj, key in ((event, target.event_root), (state, target.state_root)):
            require(self.objects.put(obj) == key and
                    canonical(self.objects.get(key)) == canonical(obj), "object readback")
        self.objects.revalidate()
        outcome = "applied"
        try:
            self.client.compare_and_advance(rows[-1][1].raw if rows else None, target.raw)
        except CompareFailed:
            outcome = "duplicate"
        # Other errors are uncertain and must propagate to the caller.
        observed = self.history()
        for original, cp in observed:
            if original["logical"] == request["logical"]:
                require(original == request and cp.raw == target.raw, "concurrent conflict")
                return outcome, cp.generation+1
        require(outcome == "duplicate" and len(observed) > len(rows), "unconfirmed compare")
        return "stale", None
