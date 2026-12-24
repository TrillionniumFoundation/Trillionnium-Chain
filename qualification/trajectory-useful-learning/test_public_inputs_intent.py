"""Offline assertions by discovery, fresh native subprocesses by explicit invocation."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import capacity_v3 as history
import capacity_v3_finite as finite
import capacity_v3_intent as legacy
from capacity_v3_intent_experiment import broker, progress, restore, save
from capacity_v3_owner import _request
from capacity_v3_owner_experiment import OWNER, NativeRefusal, connect, fresh, operation, refused, root
from checkpoint_owner import PERMISSIONS
from checkpoint_transport import canonical, decode, decode_checkpoint
import public_inputs_intent as witness
import public_inputs_owner as catalogue
import public_inputs_v1 as guard
from test_capacity_v3_finite import fixture
from test_public_inputs_owner import catalog, wrapped
import useful_learning_gate as gate


HERE = Path(__file__).resolve().parent


def envelope(pin, request):
    return dict(schema=witness.NS + "/request", catalogue=pin, operation=request)


def wire(binary, directory, rows, pin, request, stage="normal", code=0):
    message = dict(rows=[asdict(row) for row in rows],
                   request={} if stage == "enroll" else envelope(pin, request))
    proc = subprocess.run([sys.executable, "-B", HERE / "public_inputs_intent.py",
                           binary, directory, stage, pin], input=canonical(message),
                          capture_output=True, timeout=30)
    gate.require(proc.returncode == code,
                 f"{stage} wanted {code}, got {proc.returncode} {proc.stdout[:300]} {proc.stderr[:500]}")
    if code not in (0, 2):
        gate.require(proc.stdout == b"", "acknowledged an interrupted operation")
        return None
    reply = decode(proc.stdout)
    gate.require(("refused" in reply) == (code == 2), "unexpected response")
    if code == 0:
        gate.require(reply["schema"] == witness.NS, "witness profile")
    return reply


def contents(directory):
    # Compare actual file sets and bytes including immutable objects and all exports.
    return {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def unchanged(directory, action, reason):
    before = contents(directory)
    error = action()
    gate.require(reason in (error["refused"], error["detail"]), f"wrong refusal {error}")
    gate.require(contents(directory) == before, f"rejection changed fixture for {reason}")
    return reason


def swap(manifest):
    def reordered(items):
        return (items[2], items[1], items[0]) + items[3:]
    return finite.Manifest(reordered(manifest.groups), reordered(manifest.outcome_roots))


def exercise(binary, mode):
    events, batch, draws = fixture(mode)
    opened, reserve, manifest = events
    data = json.loads((HERE / "public_inputs_v1.json").read_bytes())
    alt_asset = (root("other file"),)
    bad = [
        guard.Origin(root("teacher variant"), data["telecom_tasks"][0], alt_asset),
        guard.Origin(root("derived"), root("derived"), (data["assets"]["bitext"][0],)),
        guard.Origin(root("alias"), manifest.groups[1].exposure_root, alt_asset),
    ]
    # The directory can list possible sources. Only claimed entries are charged.
    rows = tuple(sorted((*catalog(events), *bad), key=lambda x: x.identity))
    changed = (replace(rows[0], assets=(root("substitute"),)),) + rows[1:]
    pin = catalogue.inventory(OWNER, rows)
    failures = {}
    with fresh(binary) as (directory, plain):
        def call(request, *args):
            return wire(binary, directory, rows, pin, request, *args)

        def block(name, request, reason, roster=rows, registered=pin):
            failures[name] = unchanged(directory, lambda: wire(
                binary, directory, roster, registered, request, code=2), reason)

        call({}, "enroll")
        start = _request(operation(0), None, opened, None)
        failures["legacy"] = unchanged(directory, lambda: broker(
            binary, directory, start, exit_code=2), "witness enrollment")
        head = call(start)["receipt"]["current_checkpoint"]
        block("unregistered_training", _request(operation(1), head, replace(
            reserve, training=(root("unregistered"),)), None), "source not registered")
        block("reused_id", _request(operation(0), head, reserve, None),
              "request ID reused with different content")
        block("old_head", _request(operation(1), None, reserve, None), "stale witness request")
        head = call(_request(operation(1), head, reserve, None))["receipt"]["current_checkpoint"]

        def proposal(event):
            return _request(operation(2), head, event, None)

        request = proposal(manifest)
        for name, fields, reason in [
            ("telecom", dict(exposure_root=bad[0].identity), "exposed origin"),
            ("archive", dict(exposure_root=bad[1].identity), "exposed origin"),
            ("alias", dict(exposure_root=bad[2].identity), "alias or contradictory lineage"),
            ("group", dict(group_root=data["telecom_tasks"][1]), "exposed origin"),
            ("unregistered_manifest", dict(exposure_root=root("absent")), "source not registered"),
        ]:
            groups = (replace(manifest.groups[0], **fields),) + manifest.groups[1:]
            block(name, proposal(replace(manifest, groups=groups)), reason)
        block("wrong_rows", request, "different issuer catalogue", changed)
        gate.require(progress(directory, plain)["intents"] == 2, "preflight left a pending entry")

        call(request, "exit-before-export", 81)
        state = progress(directory, plain)
        gate.require(state["exports"] == state["confirmed"] == 2 and state["intents"] == 3,
                     "unexpected export before recovery")
        with refused(NativeRefusal):
            wrapped(plain, rows).status()
        block("pending_id", dict(request, request_id=operation(99)), "exact pending request required")
        block("pending_order", proposal(swap(manifest)), "exact pending request required")
        block("new_pin", request, "wrong witness catalogue or profile", changed,
              catalogue.inventory(OWNER, changed))
        # The checked projection must also validate a pending history read from disk.
        marker = directory / "witness" / "3.intent"
        original = marker.read_bytes()
        tampered = decode(original)
        tampered["request"]["body"]["groups"][0]["exposure_root"] = bad[0].identity
        marker.write_bytes(canonical(tampered))
        block("pending_exposed_origin", request, "exposed origin")
        marker.write_bytes(original)
        # The expected full journal alone cannot make an unavailable state authoritative.
        checked = wrapped(plain, rows)
        target = decode_checkpoint(bytes.fromhex(decode(original)["target"]), checked.scope, checked.profile)
        obj = directory / "objects" / (target.state_root + ".json")
        obj.rename(directory / "held")
        block("missing_state", request, "FileNotFoundError")
        (directory / "held").rename(obj)

        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(call, (request, request)))
        routes = sorted(r["route"] for r in replies)
        gate.require(routes == ["already-confirmed", "target-verified"]
                     and replies[0]["receipt"] == replies[1]["receipt"], "concurrent recovery")
        head = replies[0]["receipt"]["current_checkpoint"]
        first, second = finite.Observe(batch[:16]), finite.Observe(batch[16:])
        draw = draws[15] if draws else None
        false_batch = (replace(batch[0], nonce=root("wrong")),) + batch[1:16]
        block("nonce", _request(operation(3), head, finite.Observe(false_batch), draw),
              "outcome or draw mismatch")
        if draws:
            block("no_draw", _request(operation(3), head, first, None), "independent draw head required")
            block("next_draw", _request(operation(3), head, first, draws[16]), "independent draw head required")
        recovered = []
        for i, event, slot, stage, code, route in (
            (3, first, draw, "after-intent", 84, "original-retried"),
            (4, second, draws[-1] if draws else None, "exit-after-export", 82, "target-verified"),
        ):
            req = _request(operation(i), head, event, slot)
            call(req, stage, code)
            reply = call(req)
            gate.require(reply["route"] == route, "unexpected recovery")
            recovered.append([stage, route])
            head = reply["receipt"]["current_checkpoint"]
        for i, event in enumerate((history.Stop(), history.Close()), 5):
            head = call(_request(operation(i), head, event, None))["receipt"]["current_checkpoint"]
        replay = call(request)
        gate.require(replay["route"] == "already-confirmed" and replay["receipt"]["current_checkpoint"] == head
                     and replay["receipt"]["operation_checkpoint"] == replies[0]["receipt"]["current_checkpoint"],
                     "changed historical receipt")
        with connect(binary, directory) as cold:
            with refused(ValueError):
                cold.status()
            status = wrapped(cold, rows).status()
        report = status["report"]
        end = progress(directory, plain)
        gate.require(end["exports"] == end["confirmed"] == end["intents"] == 7,
                     "lost or repeated operation")
        gate.require(status["checkpoint"] == head and report["spent_attempts"] == 1
                     and report["exposed_identities"] == 423, "owner mismatch")
        rights = {key: report[key] for key in (*PERMISSIONS, "credit_authorized",
                                                "adoption_authorized", "source_truth_authenticated")}
        gate.require(all(v is False for v in rights.values()), "unexpected authorization")
        prefix = report["last_attempt"]["prefix"]
        gate.require(prefix["current"] == "ruled_out", "terminal decision")
        return dict(mode=mode, catalogue=pin, unchanged_refusals=failures, concurrent_routes=routes,
                    after_unknown=state, recovered=recovered, final=end, checkpoint=head,
                    exposed=report["exposed_identities"], spent=report["spent_attempts"], rights=rights,
                    first_joint_group=prefix["first_joint_group"], terminal=prefix["current"])


def conflicts(binary):
    events, _, _ = fixture()
    rows = catalog(events)
    pin = catalogue.inventory(OWNER, rows)
    with fresh(binary) as (directory, plain):
        def call(request, *args):
            return wire(binary, directory, rows, pin, request, *args)
        call({}, "enroll")
        head = None
        for i, event in enumerate(events[:2]):
            head = call(_request(operation(i), head, event, None))["receipt"]["current_checkpoint"]
        request = _request(operation(2), head, events[2], None)
        call(request, "after-intent", 84)
        save(directory, ("custody", "native"))
        # Deliberate fixture-only bypass of the single-writer assumption.
        wrapped(plain, rows).apply(operation(2), head, swap(events[2]))
        def reject():
            return call(request, "normal", 2)
        newer = unchanged(directory, reject, "ordinary head not allowed by witness")
        restore(directory, ("custody",))
        older = unchanged(directory, reject, "neither journal verified")
        restore(directory, ("native",))
        # Replace only the precommitted successor by the genuine export from
        # the other branch, of the right length and count. Do not advance CAS.
        marker = directory / "witness" / "3.intent"
        original = marker.read_bytes()
        entry = decode(original)
        entry["next_pin"] = (directory / "after-custody" / "3.pin").read_bytes().hex()
        gate.require(canonical(entry) != original, "identical alternate branch")
        marker.write_bytes(canonical(entry))
        replaced = unchanged(directory, reject, "wrong precommitted export")
        marker.write_bytes(original)
        retry = call(request)
        gate.require(retry["route"] == "original-retried" and plain.client.count() == 3,
                     "corrected precommitment not retried")
    with fresh(binary) as (directory, _):
        broker(binary, directory, {}, "enroll")
        other = unchanged(directory, lambda: wire(binary, directory, rows, pin,
                          _request(operation(0), None, events[0], None), code=2),
                          "wrong witness catalogue or profile")
    return dict(newer_export=newer, old_export=older, legacy_enrollment=other,
                changed_precommitment=replaced, restored=retry["route"])


def altered_export_control(binary, checked):
    """Outside the trusted witness assumption, compare the same two Open events."""
    original, other = fixture(finite.FIXED)[0], fixture(finite.RANDOM)[0]
    rows = catalog(original)
    pin = catalogue.inventory(OWNER, rows)
    request = _request(operation(0), None, original[0], None)
    with fresh(binary) as (directory, plain):
        def call(*args):
            if checked:
                return wire(binary, directory, rows, pin, *args)
            return broker(binary, directory, *args)
        call({}, "enroll")
        call(request, "after-intent", 84)
        save(directory, ("native", "custody"))
        writer = wrapped(plain, rows) if checked else plain
        writer.apply(operation(0), None, other[0])
        restore(directory, ("native", "custody"))
        marker = directory / "witness" / "1.intent"
        entry = decode(marker.read_bytes())
        entry["next_pin"] = (directory / "after-custody" / "1.pin").read_bytes().hex()
        gate.require(canonical(entry) != marker.read_bytes(), "alternate export must differ")
        marker.write_bytes(canonical(entry))
        before = progress(directory, plain)
        files = contents(directory)
        response = call(request, "normal", 2)
        identical = files == contents(directory)
        if checked:
            gate.require(identical and response["detail"] == "wrong precommitted export",
                         "changed export allowed a write")
        return dict(before=before, after=progress(directory, plain), refused=response["refused"],
                    files_unchanged=identical)


class CatalogueIntentTests(unittest.TestCase):
    def test_typed_wire(self):
        rows = catalog(fixture()[0])
        values = decode(canonical([asdict(row) for row in rows]))
        self.assertEqual(witness._rows(values), rows)
        for bad in ([], tuple(values), [dict(values[0], unknown="x")],
                    [dict(values[0], assets=values[0]["identity"])]):
            with self.assertRaises(ValueError):
                witness._rows(bad)

    def test_envelope_checked_before_submit(self):
        rows = catalog(fixture()[0])
        pin = catalogue.inventory(OWNER, rows)
        instance = witness.CatalogueWitness(None, None, None, rows=rows, registered=pin)
        good = envelope(pin, {})
        with patch.object(legacy.Witness, "apply") as submit:
            for bad in (good["operation"], dict(good, catalogue=root("wrong")),
                        dict(good, schema=legacy.NS), dict(good, other=True)):
                with self.assertRaises(ValueError):
                    instance.apply(bad)
            submit.assert_not_called()
            instance.apply(good)
            submit.assert_called_once_with({})

    def test_recorded_native_controls(self):
        data = json.loads((HERE / "public_inputs_intent_results.json").read_bytes())
        self.assertEqual(data["schema"], witness.NS)
        self.assertEqual(data["inventory"], guard.LOCK)
        checked = data["altered_export_control"]["catalogue"]
        self.assertEqual(checked["before"], checked["after"])
        self.assertTrue(checked["files_unchanged"])
        self.assertEqual(data["conflicts"]["old_export"], "neither journal verified")
        self.assertEqual(data["conflicts"]["changed_precommitment"], "wrong precommitted export")
        self.assertEqual(data["conflicts"]["restored"], "original-retried")
        self.assertEqual([s["mode"] for s in data["runs"]], [finite.FIXED, finite.RANDOM])
        for s in data["runs"]:
            self.assertEqual(s["terminal"], "ruled_out")
            self.assertEqual(s["first_joint_group"], 14 if s["mode"] == finite.RANDOM else None)
            self.assertEqual(s["concurrent_routes"], ["already-confirmed", "target-verified"])
            self.assertEqual(s["final"]["confirmed"], 7)
            self.assertEqual((s["spent"], s["exposed"]), (1, 423))
            self.assertFalse(any(s["rights"].values()))
            self.assertIn("pending_exposed_origin", s["unchanged_refusals"])
            self.assertIn("missing_state", s["unchanged_refusals"])
            self.assertEqual("next_draw" in s["unchanged_refusals"], s["mode"] == finite.RANDOM)


if __name__ == "__main__":
    probe = Path(sys.argv[1]).resolve(strict=True)
    results = dict(schema=witness.NS, inventory=guard.LOCK, conflicts=conflicts(probe),
                   runs=[exercise(probe, mode) for mode in (finite.FIXED, finite.RANDOM)])
    results["altered_export_control"] = {
        "original": altered_export_control(probe, False),
        "catalogue": altered_export_control(probe, True),
    }
    print(json.dumps(results, sort_keys=True, indent=2))
