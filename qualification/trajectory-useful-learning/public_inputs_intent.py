"""Catalogue-bound V3F witness on disposable native fixtures only.

Keep the native checkpoint and base intent encodings intact. The distinct
registration, owner profile and request envelope bind the entire lineage.
"""
import os
from pathlib import Path
import sys
import tempfile

import capacity_v3_intent as intent
from capacity_v3_owner_experiment import NativeRefusal
from checkpoint_owner import closed
from checkpoint_transport import (
    CompareFailed, ImmutableObjects, MAX_OBJECT_BYTES, canonical, decode, identity,
)
import public_inputs_owner as catalogue
import public_inputs_v1 as guard
import useful_learning_gate as gate


NS = "trajectory-useful-learning/finite-research-origin-witness-v1"


class CatalogueWitness(intent.Witness):
    """Same serialized submit/retry/confirmation rules, with a checked history at both ends."""

    def __init__(self, probe, objects, directory, *, rows, registered):
        super().__init__(probe, objects, directory)
        self.rows, self.registered = rows, registered
        self.owner = self._checked_owner(probe)

    def _checked_owner(self, client):
        return catalogue.CatalogueOwner(intent.OWNER, client, self.objects,
                                        rows=self.rows, registered=self.registered)

    def _registration(self):
        return dict(schema=NS + "/enrollment", protocol=intent.PROTOCOL,
                    profile=self.owner.profile, scope=self.owner.scope,
                    catalogue=self.registered, inventory=guard.LOCK,
                    pin=self._ordinary(0), target=None)

    def enroll_empty_fixture(self):
        gate.require(self.probe.count() == 0 and self.probe.load(self.owner.scope) is None,
                     "empty synthetic fixture required")
        guard.load()
        self.directory.mkdir(mode=0o700)
        intent._durable(self.directory / "0.confirm", canonical(self._registration()))
        fd = os.open(self.directory.parent, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _history(self):
        files = {p.name for p in self.directory.iterdir() if not p.name.startswith(".pending-")}
        confirmed = decode((self.directory / "0.confirm").read_bytes())
        gate.require(confirmed == self._registration(), "wrong witness catalogue or profile")
        files.remove("0.confirm")
        # Verify the catalogue at every prefix including any unresolved successor.
        projection = self.owner._new_projection()
        n, pending = 0, None
        while files:
            k = n + 1
            name = f"{k}.intent"
            gate.require(name in files, "intent history gap")
            files.remove(name)
            entry = decode((self.directory / name).read_bytes())
            closed(entry, "schema number previous old_pin expected target next_pin request",
                   "intent fields")
            gate.integer(entry["number"], k, k, "intent number")
            gate.require(entry["schema"] == intent.NS + "/intent"
                         and entry["previous"] == identity(confirmed)
                         and entry["expected"] == confirmed["target"]
                         and entry["old_pin"] == confirmed["pin"], "intent predecessor")
            projection.advance(intent._validate(entry["request"]), self.owner.scope, self.owner.profile)
            gate.require(projection.checkpoint.raw.hex() == entry["target"], "catalogue target mismatch")
            gate.require(type(entry["next_pin"]) is str and len(entry["next_pin"]) == 168,
                         "intent pin encoding")
            raw = bytes.fromhex(entry["next_pin"])
            gate.require(raw.hex() == entry["next_pin"] and int.from_bytes(raw[12:20], "big") == k,
                         "intent pin count")
            marker = f"{k}.confirm"
            if marker not in files:
                gate.require(not files, "unresolved intent followed by other events")
                pending = entry
                break
            files.remove(marker)
            confirmed = decode((self.directory / marker).read_bytes())
            gate.require(canonical(confirmed) == canonical(intent._confirmed(k, entry)),
                         "confirmation mismatch")
            gate.require(self._ordinary(k) == confirmed["pin"], "custody history mismatch")
            n = k
        regular = self.probe.count()
        gate.require(regular == n or (pending is not None and regular == n + 1
                                      and self._ordinary(n+1) == pending["next_pin"]),
                     "ordinary head not allowed by witness")
        return n, confirmed, pending, regular

    def _at_target(self, entry):
        # A matching native journal is insufficient. Check every actual referenced
        # state and every catalogue-bound source before repairing a missing export.
        with tempfile.TemporaryDirectory(prefix="v3f-catalogue-") as tmp:
            path = Path(tmp) / "prepared.pin"
            path.write_bytes(bytes.fromhex(entry["next_pin"]))
            try:
                projection = self._checked_owner(intent._PinnedReader(self.probe, path))._load()
            except NativeRefusal:
                # The base witness interprets this exception as a potential pre-CAS
                # interruption. Before allowing that path, recompute the prepared
                # successor on a disposable copy using the independently held old pin.
                # A different but well-formed export at the same count must not let
                # a retry advance the real journal and only then fail confirmation.
                n = entry["number"] - 1
                if self.probe.count() == n:
                    previous = entry["expected"]
                    try:
                        issued = self._predict(n, None if previous is None else bytes.fromhex(previous),
                                               bytes.fromhex(entry["target"]))
                    except NativeRefusal as error:
                        raise CompareFailed("neither journal verified") from error
                    gate.require(issued == entry["next_pin"], "wrong precommitted export")
                raise
        gate.require(intent._current_bytes(projection) == bytes.fromhex(entry["target"]),
                     "different native target")
        receipt = projection.receipt(entry["request"])
        gate.require(receipt is not None and receipt["operation_checkpoint"] == projection.head,
                     "native request not current")
        return receipt

    def apply(self, supplied):
        closed(supplied, "schema catalogue operation", "catalogue request fields")
        gate.require(supplied["schema"] == NS + "/request"
                     and supplied["catalogue"] == self.registered, "request catalogue mismatch")
        return super().apply(supplied["operation"])


def _rows(values):
    gate.require(type(values) is list and 0 < len(values) <= gate.MAX_EXPOSURE_ROOTS,
                 "catalogue size")
    rows = []
    for row in values:
        closed(row, "identity unit assets", "origin fields")
        gate.require(type(row["assets"]) is list, "asset list")
        rows.append(guard.Origin(row["identity"], row["unit"], tuple(row["assets"])))
    return tuple(rows)


def run(binary, base, stage, registered, message):
    """Supply the independently expected catalogue separately from the origin rows."""
    gate.require(stage in ("enroll", "normal", "after-intent", "exit-before-export",
                           "exit-after-export"), "unknown phase")
    closed(message, "rows request", "catalogue message")
    meter = dict(native_calls=0, copied_bytes=0)
    probe = intent.MeteredProbe(binary, base, meter, stage)
    objects = ImmutableObjects(base / "objects")
    try:
        witness = CatalogueWitness(probe, objects, base / "witness",
                                   rows=_rows(message["rows"]), registered=registered)
        if stage == "enroll":
            gate.require(message["request"] == {}, "empty enrollment request")
            witness.enroll_empty_fixture()
            return dict(schema=NS, route="enrolled")
        route, receipt = witness.apply(message["request"])
        return dict(schema=NS, route=route, receipt=receipt)
    finally:
        objects.close()


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit("supply native probe, disposable fixture, phase and pinned catalogue")
    try:
        value = run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4],
                    decode(sys.stdin.buffer.read(MAX_OBJECT_BYTES + 1)))
    except (ValueError, OSError, CompareFailed, NativeRefusal) as error:
        sys.stdout.buffer.write(canonical(dict(refused=type(error).__name__, detail=str(error))))
        raise SystemExit(2) from None
    sys.stdout.buffer.write(canonical(value))
