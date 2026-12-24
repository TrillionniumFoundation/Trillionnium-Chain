"""Disposable V3F research witness. No online enrollment, serving or effect rights."""
from contextlib import contextmanager
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import shutil
import sys
import tempfile
import uuid

import capacity_v3 as history
from capacity_v3_owner import FiniteOwner, _Projection, _event, _request
from capacity_v3_owner_experiment import NativeRefusal, Probe
from checkpoint_owner import closed
from checkpoint_transport import (
    CompareFailed, ImmutableObjects, MAX_OBJECT_BYTES, canonical, decode, identity,
)
from test_capacity_v3 import OWNER
import useful_learning_gate as gate


NS = "trajectory-useful-learning/v3f-native-intent-synthetic-v1"
PROTOCOL = "b99d795e5675dc88f8ef636d214bb47830b594a4ea1c8f8d492566ef098484ea"


def _validate(request):
    closed(request, "request_id expected kind body draws", "operation fields")
    proof = request["draws"]
    if proof is not None:
        closed(proof, "count root", "draw fields")
        proof = history.Pin(**proof)
    rebuilt = _request(request["request_id"], request["expected"],
                       _event(request["kind"], request["body"]), proof)
    gate.require(canonical(rebuilt) == canonical(request), "exact frozen request")
    return rebuilt


def _durable(path, raw):
    """Publish exactly once. Interruption may strand a non-authoritative temp file."""
    tmp = path.with_name(".pending-" + uuid.uuid4().hex)
    try:
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def _serialized(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


class MeteredProbe(Probe):
    def __init__(self, binary, base, meter, stage="ordinary"):
        super().__init__(binary, base, stage)
        self.meter = meter

    def _call(self, mode, pins, raw=b""):
        self.meter["native_calls"] += 1
        return super()._call(mode, pins, raw)


class _PinnedReader:
    """Open only against the independent precommitted successor pin."""

    def __init__(self, probe, path):
        self.probe, self.path = probe, path

    def load(self, scope):
        value = self.probe._call("load", (self.path,), bytes.fromhex(scope))
        return value or None


def _current_bytes(projection):
    return None if projection.checkpoint is None else projection.checkpoint.raw


def _confirmed(n, intent):
    return dict(schema=NS + "/confirmed", number=n, intent_digest=identity(intent),
                pin=intent["next_pin"], target=intent["target"])


class Witness:
    """Single-host process harness. An external service must supply real custody."""

    def __init__(self, probe, objects, directory):
        gate.require(sha256((history.HERE / "capacity_v3_intent_protocol.md").read_bytes()).hexdigest()
                     == PROTOCOL, "changed intent protocol")
        self.probe, self.objects, self.directory = probe, objects, directory
        self.owner = FiniteOwner(OWNER, probe, objects)

    def enroll_empty_fixture(self):
        # Explicit only. Never implicitly initialize a missing namespace on recovery.
        gate.require(self.probe.count() == 0 and self.probe.load(self.owner.scope) is None,
                     "empty synthetic fixture required")
        self.directory.mkdir(mode=0o700)
        genesis = dict(schema=NS + "/enrollment", protocol=PROTOCOL, profile=self.owner.profile,
                       scope=self.owner.scope, pin=self._ordinary(0), target=None)
        _durable(self.directory / "0.confirm", canonical(genesis))
        fd = os.open(self.directory.parent, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _ordinary(self, n):
        return (self.probe.custody / f"{n}.pin").read_bytes().hex()

    def _history(self):
        files = {p.name for p in self.directory.iterdir() if not p.name.startswith(".pending-")}
        confirmed = decode((self.directory / "0.confirm").read_bytes())
        files.remove("0.confirm")
        gate.require(confirmed == dict(schema=NS + "/enrollment", protocol=PROTOCOL,
                                       profile=self.owner.profile, scope=self.owner.scope,
                                       pin=self._ordinary(0), target=None), "witness enrollment")
        projection = _Projection(OWNER)
        pending = None
        n = 0
        while files:
            k = n + 1
            gate.require(f"{k}.intent" in files, "intent history gap")
            files.remove(f"{k}.intent")
            intent = decode((self.directory / f"{k}.intent").read_bytes())
            closed(intent, "schema number previous old_pin expected target next_pin request",
                   "intent fields")
            gate.integer(intent["number"], k, k, "intent number")
            gate.require(intent["schema"] == NS + "/intent"
                         and intent["previous"] == identity(confirmed)
                         and intent["expected"] == confirmed["target"]
                         and intent["old_pin"] == confirmed["pin"], "intent predecessor")
            projection.advance(_validate(intent["request"]), self.owner.scope, self.owner.profile)
            gate.require(projection.checkpoint.raw.hex() == intent["target"], "intent target")
            raw = bytes.fromhex(intent["next_pin"])
            gate.require(len(raw) == 84 and int.from_bytes(raw[12:20], "big") == k,
                         "intent pin count")
            if f"{k}.confirm" not in files:
                gate.require(not files, "unresolved intent followed by other events")
                pending = intent
                break
            files.remove(f"{k}.confirm")
            confirmed = decode((self.directory / f"{k}.confirm").read_bytes())
            gate.require(canonical(confirmed) == canonical(_confirmed(k, intent)), "confirmation mismatch")
            gate.require(self._ordinary(k) == confirmed["pin"], "custody history mismatch")
            n = k
        actual = self.probe.count()
        gate.require(actual == n or (pending is not None and actual == n + 1 and
                                      self._ordinary(n+1) == pending["next_pin"]),
                     "ordinary head not allowed by witness")
        return n, confirmed, pending, actual

    def _predict(self, n, expected, target):
        # Dry run on an isolated scratch copy, reopened against the independently
        # retained OLD pin, never against a sibling head inferred from this copy.
        with tempfile.TemporaryDirectory(prefix="v3f-predict-") as temporary:
            scratch = Path(temporary)
            shutil.copytree(self.probe.log.parent, scratch / "native")
            self.probe.meter["copied_bytes"] += sum(p.stat().st_size for p in (scratch / "native").iterdir())
            predicted = scratch / "counterfactual.pin"
            shadow = MeteredProbe(self.probe.binary, scratch, self.probe.meter)
            shadow._call("cas", (self.probe.custody / f"{n}.pin", predicted), (expected or b"") + target)
            return predicted.read_bytes().hex()

    def _at_target(self, intent):
        """Match the real native log to the independently prepared full journal pin."""
        with tempfile.TemporaryDirectory(prefix="v3f-expected-") as temporary:
            path = Path(temporary) / "prepared.pin"
            path.write_bytes(bytes.fromhex(intent["next_pin"]))
            client = _PinnedReader(self.probe, path)
            projection = FiniteOwner(OWNER, client, self.objects)._load()
        gate.require(_current_bytes(projection) == bytes.fromhex(intent["target"]),
                     "unexpected native target")
        receipt = projection.receipt(intent["request"])
        gate.require(receipt is not None and receipt["operation_checkpoint"] == projection.head,
                     "native request not current")
        return receipt

    def _finish(self, intent, receipt):
        k = intent["number"]
        if self.probe.count() == k - 1:
            # Only after validating the complete REAL native state and its objects.
            _durable(self.probe.custody / f"{k}.pin", bytes.fromhex(intent["next_pin"]))
        gate.require(self.probe.count() == k and self._ordinary(k) == intent["next_pin"],
                     "unexpected ordinary successor")
        _durable(self.directory / f"{k}.confirm", canonical(_confirmed(k, intent)))
        if self.probe.stage == "after-confirm":
            os._exit(85)
        return receipt

    def apply(self, supplied):
        request = _validate(supplied)
        with _serialized(self.directory):
            n, confirmed, pending, regular = self._history()
            if pending is not None:
                gate.require(canonical(pending["request"]) == canonical(request),
                             "exact pending request required")
                try:
                    receipt = self._at_target(pending)
                except NativeRefusal:
                    # A recorded export must not be erased or contradicted.
                    gate.require(regular == n, "newer export contradicts local journal")
                else:
                    return "target-verified", self._finish(pending, receipt)

            # A failed target check alone never authorizes another CAS. The
            # original full journal, owner projection and request must also match.
            projection = self.owner._load()
            expected = _current_bytes(projection)
            gate.require((None if expected is None else expected.hex()) == confirmed["target"],
                         "old target mismatch")
            prior = projection.receipt(request)
            if prior is not None:
                gate.require(pending is None, "pending request already in older history")
                return "already-confirmed", prior
            if request["expected"] != projection.head:
                raise CompareFailed("stale witness request")
            record, state = projection.advance(request, self.owner.scope, self.owner.profile)
            target = projection.checkpoint
            for obj, key in ((record, target.event_root), (state, target.state_root)):
                gate.require(self.objects.put(obj) == key and
                             canonical(self.objects.get(key)) == canonical(obj), "object mismatch")
            if pending is None:
                future_pin = self._predict(n, expected, target.raw)
                intent = dict(schema=NS + "/intent", number=n+1, previous=identity(confirmed),
                              old_pin=confirmed["pin"], expected=confirmed["target"],
                              target=target.raw.hex(), next_pin=future_pin, request=request)
                if self.probe.stage == "before-intent":
                    os._exit(83)
                _durable(self.directory / f"{n+1}.intent", canonical(intent))
                outcome = "new"
            else:
                gate.require(pending["target"] == target.raw.hex(), "different replay target")
                intent = pending
                outcome = "original-retried"
            if self.probe.stage == "after-intent":
                os._exit(84)
            self.objects.revalidate()
            self.probe.compare_and_advance(expected, target.raw)
            return outcome, self._finish(intent, self._at_target(intent))


def run(binary, base, stage, request):
    gate.require(stage in ("enroll", "ordinary-baseline", "normal", "before-intent",
                           "after-intent", "exit-before-export", "exit-after-export", "after-confirm"),
                 "unknown experiment phase")
    counters = dict(native_calls=0, copied_bytes=0)
    probe = MeteredProbe(binary, base, counters, stage)
    objects = ImmutableObjects(base / "objects")
    try:
        if stage == "ordinary-baseline":
            gate.require(not (base / "witness").exists(), "cannot bypass enrolled witness")
            owner = FiniteOwner(OWNER, probe, objects)
            draws = request["draws"]
            receipt = owner.apply(request["request_id"], request["expected"],
                                  _event(request["kind"], request["body"]),
                                  None if draws is None else history.Pin(**draws))
            route = "ordinary"
        else:
            witness = Witness(probe, objects, base / "witness")
            if stage == "enroll":
                gate.require(request == {}, "empty enrollment request")
                witness.enroll_empty_fixture()
                return dict(route="enrolled", **counters)
            route, receipt = witness.apply(request)
        return dict(route=route, receipt=receipt, **counters)
    finally:
        objects.close()


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("supply probe, disposable fixture path and phase")
    try:
        result = run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3],
                     decode(sys.stdin.buffer.read(MAX_OBJECT_BYTES + 1)))
    except (ValueError, CompareFailed, NativeRefusal, OSError) as exc:
        sys.stdout.buffer.write(canonical(dict(refused=type(exc).__name__, detail=str(exc))))
        raise SystemExit(2) from None
    sys.stdout.buffer.write(canonical(result))
