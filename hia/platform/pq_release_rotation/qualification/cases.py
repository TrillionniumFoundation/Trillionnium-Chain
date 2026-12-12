"""Construct genuine signed root histories and replay every actual transition.

Public fixture generation is infrastructure. Parallel signing has independent
native signer custody; all owner operations and their comparisons are serial.
No prepared state, successful verification or authority result is injected.
"""
from pathlib import Path
import argparse
import concurrent.futures
import copy
import hashlib
import json
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_owner.qualification.transport import wire, fixture_pin, fixture_message
from hia.platform.pq_release_rotation.qualification.api import buffer, data
from hia.platform.pq_release_rotation.qualification.session import Session


def next_checkpoint(previous, message, now):
    """Fixture input construction only; every output is checked against native."""
    return hashlib.sha256(b"TRNM/Release/PQ/Checkpoint/v1\0" + bytes.fromhex(previous)
        + now.to_bytes(8, "big") + len(message).to_bytes(8, "big") + message).hexdigest()


def generate(image, output, *, full_history=True):
    out = Path(output)
    out.mkdir()
    session = Session(image)
    api = session.api
    started = time.monotonic()
    keys, signers, seen = {}, {}, set()
    active_root, initial, accepted_events = None, None, []
    counts = {"rows": 0, "resets": 0, "rotations": 0, "accepts": 0, "checks": 0, "recoveries": 0,
              "accepted_rotations": 0, "accepted_releases": 0, "refused_operations": 0,
              "successful_recoveries": 0, "actual_signatures": 0,
              "natural_retired_keys": 0, "natural_limit_events": 0}
    corpus = (out / "corpus.jsonl").open("w")
    observations = (out / "development-native-observations.jsonl").open("w")
    public_keys = (out / "public-keys.jsonl").open("w")
    report = {"status": "FAIL", "full_history": full_history, "counts": counts,
              "private_state_injected": False, "independent_native_signing_threads": 8}

    def make_key(index):
        seed_bytes = hashlib.sha256(b"trnm-pq-rotation-public-fixture-v1" + index.to_bytes(8, "little")).digest()
        seed = api.pq["seed_copy"](buffer(seed_bytes), 32)
        assert seed.status == 0
        identity = api.pq["public_spki_from_seed"](seed.value)
        assert identity.status == 0 and api.pq["kind"](identity.value) == 100
        try:
            key_id = data(api.pq["identity_key_id"](identity.value))
            spki = data(api.pq["identity_spki"](identity.value))
            signer = api.pq["signing_from_owned_seed"](seed.value, buffer(key_id))
            assert signer.status == 0 and api.pq["kind"](signer.value) == 2
            return index, (key_id, spki), signer.value
        finally:
            assert api.pq["drop"](identity.value) == 0

    def prepare(indices):
        missing = [index for index in indices if index not in signers]
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            made = list(pool.map(make_key, missing))
        for index, key, signer in made:
            if index in keys:
                assert keys[index] == key
            else:
                keys[index] = key
                public_keys.write(json.dumps({"index": index, "key_id": key[0].hex(), "spki": key[1].hex()},
                                             sort_keys=True, separators=(",", ":")) + "\n")
            signers[index] = signer

    def retain_signers(indices):
        keep = set(indices)
        for index in list(signers):
            if index not in keep:
                assert api.pq["drop"](signers.pop(index)) == 0

    def sign_one(signer, key_id, message):
        result = api.pq["sign_exact_message"](signer, buffer(message), len(message))
        assert result.status == 0 and api.pq["kind"](result.value) == 101
        try:
            signature = data(api.pq["signature_bytes"](result.value))
            assert len(signature) == 3309
            return {"key_id": key_id.hex(), "signature": signature.hex()}
        finally:
            assert api.pq["drop"](result.value) == 0

    def sign(message, indices):
        prepare(indices)
        result = [sign_one(signers[index], keys[index][0], message) for index in indices]
        counts["actual_signatures"] += len(result)
        return result

    def root_small(start=0, *, expiry=10000):
        prepare(range(start, start + 8))
        return {"network": b"\x11" * 32, "generation": 1, "expiry": expiry, "previous": bytes(32),
                "offline": (2, [keys[start + n] for n in range(3)]),
                "roles": {1: (2, [keys[start + 3], keys[start + 4]]),
                          2: (1, [keys[start + 5]]), 3: (1, [keys[start + 6]]), 4: (1, [keys[start + 7]])}}

    def indices_for(role):
        return [index for index, pair in keys.items() if pair[0] in {key[0] for key in role[1]}][:role[0]]

    def emit(row, observed):
        assert row["id"] not in seen
        seen.add(row["id"])
        corpus.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
        observations.write(json.dumps(observed, sort_keys=True, separators=(",", ":")) + "\n")
        counts["rows"] += 1

    def reset(label, candidate=None, at=10):
        nonlocal active_root, initial, accepted_events
        candidate = root_small() if candidate is None else copy.deepcopy(candidate)
        raw, pin = wire(candidate), fixture_pin(candidate)
        row = {"id": label, "kind": "reset", "root": raw.hex(), "pin": pin.hex(), "at": at}
        observed = session.apply(row)
        assert observed["state"]["root_digest"] == pin.hex()
        emit(row, observed)
        counts["resets"] += 1
        active_root, initial, accepted_events = candidate, row, []

    def successor(candidate=None, **changes):
        result = copy.deepcopy(active_root if candidate is None else candidate)
        state = api.snapshot(session.owner)
        result.update(generation=state["generation"] + 1, previous=bytes.fromhex(state["root_digest"]))
        result.update(changes)
        return result

    def rotate(label, candidate=None, old=None, new=None, *, at=20, expected=None,
               old_indices=None, new_indices=None):
        nonlocal active_root
        candidate = successor() if candidate is None else copy.deepcopy(candidate)
        raw = wire(candidate)
        if old is None or new is None:
            message = api.root_message(raw)
            assert message == fixture_message(candidate)
            old = sign(message, indices_for(active_root["offline"]) if old_indices is None else old_indices) if old is None else old
            new = sign(message, indices_for(candidate["offline"]) if new_indices is None else new_indices) if new is None else new
        row = {"id": label, "kind": "rotate", "root": raw.hex(), "old_signatures": old,
               "new_signatures": new, "at": at, "expected_error": expected}
        before = api.snapshot(session.owner)
        observed = session.apply(row)
        if expected is None:
            checkpoint = next_checkpoint(before["checkpoint"], fixture_message(candidate), at)
            assert observed["result"] == {"checkpoint": checkpoint}, (label, observed)
            assert observed["state"]["root_digest"] == fixture_pin(candidate).hex()
            assert observed["state"]["generation"] == candidate["generation"]
            assert observed["state"]["versions"] == before["versions"]
            assert observed["state"]["current"] == before["current"]
            active_root = candidate
            accepted_events.append(label)
            counts["accepted_rotations"] += 1
        else:
            assert observed["result"].get("error") == expected, (label, observed)
            assert observed["state"] == before
            counts["refused_operations"] += 1
        counts["rotations"] += 1
        emit(row, observed)
        return row

    def metadata(role=2, content="44" * 32, *, expiry=1000, **changes):
        state = api.snapshot(session.owner)
        result = {"network": active_root["network"].hex(), "role": role, "generation": state["generation"],
                  "version": state["versions"][role - 1] + 1, "expiry": expiry,
                  "checkpoint": state["checkpoint"], "previous": state["current"][role - 1],
                  "content": content, "rollback": False}
        result.update(changes)
        return result

    def accept(label, meta=None, signatures=None, *, at=20, expected=None):
        meta = metadata() if meta is None else copy.deepcopy(meta)
        message = api.message(meta)
        rows = sign(message, indices_for(active_root["roles"][meta["role"]])) if signatures is None else signatures
        row = {"id": label, "kind": "accept", "metadata": meta, "signatures": rows,
               "at": at, "message": message.hex(), "expected_error": expected}
        before = api.snapshot(session.owner)
        observed = session.apply(row)
        if expected is None:
            assert observed["result"] == {"role": meta["role"], "version": meta["version"],
                "content": meta["content"], "checkpoint": next_checkpoint(before["checkpoint"], message, at)}, (label, observed)
            accepted_events.append(label)
            counts["accepted_releases"] += 1
        else:
            assert observed["result"].get("error") == expected, (label, observed)
            assert observed["state"] == before
            counts["refused_operations"] += 1
        counts["accepts"] += 1
        emit(row, observed)
        return row

    def check(label, role=2, *, at=20, expected=None, content=None, checkpoint=None):
        state = api.snapshot(session.owner)
        row = {"id": label, "kind": "check", "role": role, "at": at,
               "content": content if content is not None else state["current"][role - 1],
               "checkpoint": checkpoint if checkpoint is not None else state["checkpoint"], "expected_error": expected}
        observed = session.apply(row)
        assert observed["state"] == state
        assert observed["result"] == ({"ok": True} if expected is None else {
            "error": expected, "display": "PQ release rejected: " + expected}), (label, observed)
        counts["checks"] += 1
        if expected is not None:
            counts["refused_operations"] += 1
        emit(row, observed)

    def recover(label, *, event_ids=None, checkpoint=None, expected=None, install=False,
                initial_override=None, pin=None, at=None, overrides=None):
        state = api.snapshot(session.owner)
        row = {"id": label, "kind": "recover", "root": initial["root"] if initial_override is None else wire(initial_override).hex(),
               "pin": initial["pin"] if pin is None else pin, "at": initial["at"] if at is None else at,
               "events": list(accepted_events if event_ids is None else event_ids), "install": install,
               "checkpoint": state["checkpoint"] if checkpoint is None else checkpoint, "expected_error": expected}
        if overrides is not None:
            row["overrides"] = overrides
        observed = session.apply(row)
        if expected is not None:
            assert observed["result"].get("error") == expected and observed["state"] == state, (label, observed)
            counts["refused_operations"] += 1
        else:
            assert observed["result"]["state"]["checkpoint"] == row["checkpoint"], (label, observed)
            if install:
                assert observed["state"] == observed["result"]["state"]
            else:
                assert observed["state"] == state
            counts["successful_recoveries"] += 1
        counts["recoveries"] += 1
        emit(row, observed)

    try:
        prepare(range(24))
        reset("functional-initial")
        initial_checkpoint = api.snapshot(session.owner)["checkpoint"]
        candidate = successor(root_small(8))
        invalid = copy.deepcopy(candidate)
        invalid.update(network=bytes(32), generation=0, expiry=0, previous=b"\xff" * 32)
        rotate("rotation-clock-before-all-later-errors", invalid, [], [], at=9, expected="ClockRollback")
        rotate("rotation-header-before-sequence-and-signers", invalid, [], [], expected="InvalidRoot")
        for field, value in (("network", bytes(32)), ("generation", 0), ("expiry", 20), ("expiry", 0)):
            broken = copy.deepcopy(candidate); broken[field] = value
            rotate("invalid-root-" + field + "-" + str(value if isinstance(value, int) else 0), broken, [], [], expected="InvalidRoot")
        broken = copy.deepcopy(candidate); broken["offline"] = (0, broken["offline"][1]); broken["roles"] = {}
        rotate("offline-threshold-before-missing-roles", broken, [], [], expected="InvalidThreshold")
        broken = copy.deepcopy(candidate); broken["offline"] = (1, [(keys[8][0], b"bad-spki")]); broken["roles"] = {}
        rotate("offline-key-before-missing-roles", broken, [], [], expected="InvalidKey")
        broken = copy.deepcopy(candidate); del broken["roles"][4]
        rotate("missing-role-before-sequence", broken, [], [], expected="MissingRole")
        broken = copy.deepcopy(candidate); broken["roles"][1] = (1, [keys[8]])
        rotate("cross-role-key-before-sequence", broken, [], [], expected="CrossRoleKey")
        broken = copy.deepcopy(candidate); broken["roles"][1] = (1, [keys[8], (keys[9][0], b"bad-spki")])
        rotate("complete-role-key-before-cross-role", broken, [], [], expected="InvalidKey")
        for field, value in (("network", b"\x12" * 32), ("previous", bytes(32)), ("generation", 1),
                             ("generation", 3), ("generation", (1 << 64) - 1)):
            broken = copy.deepcopy(candidate); broken[field] = value
            rotate("sequence-" + field + "-" + str(value if isinstance(value, int) else value[0]), broken, [], [], expected="RootSequence")
        message = api.root_message(wire(candidate))
        old, new = sign(message, [0, 1]), sign(message, [8, 9])
        old_bad, new_bad = copy.deepcopy(old), copy.deepcopy(new)
        old_bad[0]["signature"] = "00" * 3309
        new_bad[0]["signature"] = "00" * 3309
        rotate("old-insufficient-before-new-errors", candidate, [], [], expected="InsufficientSignatures")
        rotate("old-over-limit-before-duplicate", candidate, [old[0]] * 17, new, expected="InsufficientSignatures")
        rotate("old-duplicate-signer", candidate, [old[0], old[0]], new, expected="DuplicateSigner")
        rotate("old-unknown-signer", candidate, [new[0], old[1]], new, expected="UnknownSigner")
        short = copy.deepcopy(old); short[0]["signature"] = ""
        rotate("old-shape-before-later-duplicate", candidate, [short[0], old[0]], new, expected="SignatureRejected")
        rotate("new-insufficient-before-old-equation", candidate, old_bad, [], expected="InsufficientSignatures")
        rotate("new-over-limit-before-old-equation", candidate, old_bad, [new[0]] * 17, expected="InsufficientSignatures")
        rotate("new-duplicate-before-old-equation", candidate, old_bad, [new[0], new[0]], expected="DuplicateSigner")
        rotate("new-unknown-before-old-equation", candidate, old_bad, [old[0], new[1]], expected="UnknownSigner")
        short = copy.deepcopy(new); short[0]["signature"] = "00"
        rotate("new-shape-complete-preflight", candidate, old_bad, short, expected="SignatureRejected")
        rotate("old-equation-rejected", candidate, old_bad, new, expected="SignatureRejected")
        rotate("new-equation-rejected", candidate, old, new_bad, expected="SignatureRejected")
        extra_old = sign(message, [0, 1, 2]); extra_old[-1]["signature"] = "00" * 3309
        extra_new = sign(message, [8, 9, 10]); extra_new[-1]["signature"] = "00" * 3309
        rotate("every-old-signer-beyond-threshold", candidate, extra_old, new, expected="SignatureRejected")
        rotate("every-new-signer-beyond-threshold", candidate, old, extra_new, expected="SignatureRejected")
        accept("before-role-move-release")
        moved = successor(); moved["roles"][1], moved["roles"][2] = moved["roles"][2], moved["roles"][1]
        rotate("same-global-keys-may-move-roles", moved)
        check("role-move-invalidates-old-generation", expected="WrongAuthority")
        accept("new-role-keys-authorize-after-move", metadata(content="55" * 32))
        restored = successor(root_small())
        rotate("role-move-does-not-retire-present-keys", restored)
        candidate = successor(root_small(8))
        rotate("both-quorums-and-all-extra-signers", candidate, old_indices=[0, 1, 2], new_indices=[8, 9, 10])
        retired = successor(); retired["offline"] = (1, [keys[0]])
        rotate("removed-offline-key-cannot-return", retired, [], [], expected="RetiredKey")
        retired = successor(); retired["roles"][2] = (1, [keys[5]])
        rotate("removed-online-key-cannot-return", retired, [], [], expected="RetiredKey")
        retired["generation"] += 1
        rotate("sequence-before-retired-history", retired, [], [], expected="RootSequence")
        accept("retained-content-needs-new-generation-approval", metadata(content="44" * 32), [], expected="RollbackApproval")
        accept("signed-content-rollback-after-rotation", metadata(content="44" * 32, rollback=True))
        recover("functional-full-recovery", install=True)
        rotate("recovery-retains-removed-online-key", successor(retired, generation=api.snapshot(session.owner)["generation"] + 1), [], [], expected="RetiredKey")
        recover("recovery-independent-final-pin", checkpoint="00" * 32, expected="CheckpointConflict")
        recover("recovery-truncated-journal", event_ids=accepted_events[:-1], expected="CheckpointConflict")
        recover("recovery-empty-history-at-initial-frontier", event_ids=[], checkpoint=initial_checkpoint)
        recover("recovery-empty-history-cannot-claim-live-frontier", event_ids=[], expected="CheckpointConflict")
        recover("recovery-independent-initial-pin", pin="00" * 32, expected="RootPin")
        recover("recovery-recorded-clock-rollback", overrides=[{"index": 0, "at": 9}], expected="ClockRollback")
        check("read-time-does-not-advance-recovered-floor", at=900)
        check("read-time-floor-still-at-accepted-event", at=20)

        reset("expired-initial-root", root_small(expiry=21))
        accept("historical-release-before-expiry", metadata(expiry=20), at=11)
        candidate = successor(root_small(8, expiry=100))
        rotate("expired-old-root-authorizes-fresh-successor", candidate, at=22)
        check("old-generation-wins-before-old-metadata-expiry", at=22, expected="WrongAuthority")
        accept("fresh-successor-publication", metadata(content="55" * 32, expiry=60), at=23)
        recover("historical-expiry-replayed-at-recorded-times", install=True)
        check("recovered-time-floor", at=22, expected="ClockRollback")
        check("recovered-current-expiry", at=60, expected="Expired")
        check("recovered-root-expiry", at=100, expected="Expired")
        recover("historical-initial-expiry-still-checked", at=21, expected="InvalidRoot")
        recover("rotation-historical-expiry-still-checked", overrides=[{"index": 1, "at": 100}], expected="InvalidRoot")
        recover("reordered-accepted-events-refuse", event_ids=[accepted_events[1], accepted_events[0], accepted_events[2]], expected="ClockRollback")

        if full_history:
            def maximal(indices):
                prepare(indices)
                return {"network": b"\x11" * 32, "generation": 1, "expiry": 1000000, "previous": bytes(32),
                        "offline": (1, [keys[n] for n in indices[:16]]),
                        "roles": {role: (1, [keys[n] for n in indices[role * 16:(role + 1) * 16]])
                                  for role in range(1, 5)}}
            current_indices = list(range(1000, 1080))
            reset("complete-retired-key-history", maximal(current_indices))
            retain_signers(current_indices)
            for turn in range(1, 52):
                next_indices = list(range(1000 + turn * 80, 1080 + turn * 80))
                candidate = successor(maximal(next_indices))
                rotate("retire-eighty-" + str(turn), candidate,
                       old_indices=[current_indices[0]], new_indices=[next_indices[0]])
                counts["natural_retired_keys"] += 80
                current_indices = next_indices
                retain_signers(current_indices)
                if turn % 10 == 0:
                    print(json.dumps({"retired_keys": counts["natural_retired_keys"], "seconds": time.monotonic() - started}), flush=True)
            next_indices = list(range(5160, 5176)) + current_indices[16:]
            candidate = successor(maximal(next_indices))
            rotate("retire-sixteen-to-exact-4096", candidate,
                   old_indices=[current_indices[0]], new_indices=[next_indices[0]])
            counts["natural_retired_keys"] += 16
            current_indices = next_indices
            retain_signers(current_indices)
            assert counts["natural_retired_keys"] == 4096 and len(accepted_events) == 52
            prepare([5176])
            over = successor(maximal([5176] + current_indices[1:]))
            rotate("retired-capacity-rejects-one-more-before-signatures", over, [], [], expected="HistoryFull")
            retired = successor(); retired["offline"] = (1, [keys[1000]])
            rotate("retired-intersection-before-capacity-and-signatures", retired, [], [], expected="RetiredKey")
            retain_signers(current_indices)

            # Construct only candidate bytes/checkpoint pins, then sign using
            # independent native key owners in eight threads. Serial native
            # accepts below recompute every checkpoint and verify every signature.
            count = 8192 - len(accepted_events)
            planned = []
            state = api.snapshot(session.owner)
            previous_checkpoint = state["checkpoint"]
            content = hashlib.sha256(b"release-rotation-event-limit-content-v1").hexdigest()
            for index in range(count):
                meta = {"network": "11" * 32, "role": 2, "generation": state["generation"],
                        "version": index + 1, "expiry": 1000, "checkpoint": previous_checkpoint,
                        "previous": content if index else None, "content": content, "rollback": False}
                message = api.message(meta)
                planned.append((meta, message))
                previous_checkpoint = next_checkpoint(previous_checkpoint, message, 20)
            signing_index = current_indices[32]
            def sign_chunk(worker):
                _, key, signer = make_key(signing_index)
                assert key == keys[signing_index]
                try:
                    return [(index, sign_one(signer, key[0], planned[index][1]))
                            for index in range(worker, len(planned), 8)]
                finally:
                    assert api.pq["drop"](signer) == 0
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                chunks = list(pool.map(sign_chunk, range(8)))
            signed = {index: signature for chunk in chunks for index, signature in chunk}
            assert set(signed) == set(range(count))
            counts["actual_signatures"] += count
            for index, (meta, _) in enumerate(planned):
                accept("event-fill-" + str(index), meta, [signed[index]])
                if (index + 1) % 1024 == 0:
                    print(json.dumps({"accepted_events": len(accepted_events), "seconds": time.monotonic() - started}), flush=True)
            assert api.snapshot(session.owner)["checkpoint"] == previous_checkpoint
            assert len(accepted_events) == 8192
            counts["natural_limit_events"] = len(accepted_events)
            invalid = successor(); invalid.update(network=bytes(32), generation=0, expiry=0)
            rotate("event-capacity-before-clock-and-invalid-next-root", invalid, [], [], at=0, expected="HistoryFull")
            rotate("event-capacity-before-otherwise-valid-rotation", successor(), [], [], expected="HistoryFull")
            check("event-capacity-leaves-current-readable")
            recover("full-8192-event-recovery", install=True)
            rotate("recovered-event-limit-before-clock", invalid, [], [], at=0, expected="HistoryFull")
            bad_initial = maximal(list(range(1000, 1080))); bad_initial["network"] = bytes(32)
            recover("recovery-8193-before-bootstrap-and-pin", event_ids=accepted_events + [accepted_events[-1]],
                    initial_override=bad_initial, pin="00" * 32, at=(1 << 64) - 1, expected="HistoryFull")
            check("full-recovery-restores-current-authorization")
        session.close()
        report.update(status="PASS", seconds=time.monotonic() - started, public_keys=len(keys),
                      native_image_sha256=api.sha256, owned_handles_remaining=0,
                      development_only_until_independent_original_comparison=True)
        return report
    except BaseException:
        report["traceback"] = traceback.format_exc()
        raise
    finally:
        session.close()
        for value in signers.values():
            assert api.pq["drop"](value) == 0
        corpus.close(); observations.close(); public_keys.close()
        report["seconds"] = time.monotonic() - started
        (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--development-short", action="store_true")
    args = parser.parse_args()
    print(json.dumps(generate(args.image, args.output, full_history=not args.development_short), sort_keys=True))
