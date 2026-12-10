"""Produce signed typed fixtures through real public native PQ operations.

The generator is test infrastructure. The independent original Rust caller reads
the same complete inputs; it does not receive these expected outcomes as policy.
"""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_release_transition.qualification.api import Api, buffer, data
from hia.platform.pq_release_owner.qualification.transport import wire, fixture_pin


def generate(image, output, *, full_history=True):
    out = Path(output)
    out.mkdir()
    api = Api(image)
    started = time.monotonic()
    keys, signers = [], []
    authority = None
    counts = {"rows": 0, "resets": 0, "accepts": 0, "checks": 0, "accepted": 0, "refused": 0,
              "actual_signatures": 0, "unique_history_accepts": 0, "retained_content_renewals": 0}
    names = set()
    original_outputs = out / "development-native-observations.jsonl"
    corpus_file = (out / "corpus.jsonl").open("w")
    observed_file = original_outputs.open("w")
    def emit(row, observed):
        assert row["id"] not in names
        names.add(row["id"])
        corpus_file.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
        observed_file.write(json.dumps(observed, sort_keys=True, separators=(",", ":")) + "\n")
        counts["rows"] += 1
    try:
        for index in range(20):
            seed = api.pq["seed_copy"](buffer(bytes([index + 1]) * 32), 32)
            assert seed.status == 0
            identity = api.pq["public_spki_from_seed"](seed.value)
            assert identity.status == 0 and api.pq["kind"](identity.value) == 100
            key_id = data(api.pq["identity_key_id"](identity.value))
            spki = data(api.pq["identity_spki"](identity.value))
            key = api.pq["signing_from_owned_seed"](seed.value, buffer(key_id))
            assert key.status == 0 and api.pq["kind"](key.value) == 2
            signers.append(key.value)
            keys.append((key_id, spki))
            assert api.pq["drop"](identity.value) == 0
        (out / "public-keys.json").write_text(json.dumps(
            [{"key_id": key.hex(), "spki": spki.hex()} for key, spki in keys], sort_keys=True) + "\n")
        base = {"network": bytes([17]) * 32, "generation": 1, "expiry": 10000, "previous": bytes(32),
                "offline": (1, [keys[0]]),
                "roles": {1: (2, keys[1:17]), 2: (1, [keys[17]]), 3: (1, [keys[18]]), 4: (1, [keys[19]])}}
        def reset(label, expiry=10000, now=10):
            nonlocal authority
            if authority is not None:
                api.drop(authority)
            candidate = copy.deepcopy(base)
            candidate["expiry"] = expiry
            raw, pin = wire(candidate), fixture_pin(candidate)
            authority = api.bootstrap(raw, pin, now)
            assert api.t["kind"](authority) == 1
            row = {"id": label, "kind": "reset", "root": raw.hex(), "pin": pin.hex(), "at": now}
            emit(row, {"id": label, "state": api.snapshot(authority)})
            counts["resets"] += 1
        def metadata(role=1, content="22" * 32, expiry=1000, **changes):
            state = api.snapshot(authority)
            meta = {"network": base["network"].hex(), "role": role, "generation": 1,
                    "version": state["versions"][role - 1] + 1, "expiry": expiry,
                    "checkpoint": state["checkpoint"], "previous": state["current"][role - 1],
                    "content": content, "rollback": False}
            meta.update(changes)
            return meta
        def signed(meta, indices=None):
            selected = indices if indices is not None else ([1, 2] if meta["role"] == 1 else [meta["role"] + 15])
            message = api.message(meta)
            result = []
            for index in selected:
                observed = api.pq["sign_exact_message"](signers[index], buffer(message), len(message))
                assert observed.status == 0 and api.pq["kind"](observed.value) == 101
                try:
                    signature = data(api.pq["signature_bytes"](observed.value))
                    assert len(signature) == 3309
                    result.append({"key_id": keys[index][0].hex(), "signature": signature.hex()})
                    counts["actual_signatures"] += 1
                finally:
                    assert api.pq["drop"](observed.value) == 0
            return result
        def accept(label, meta=None, signatures=None, expected=None, at=20):
            meta = metadata() if meta is None else copy.deepcopy(meta)
            signatures = signed(meta) if signatures is None else signatures
            row = {"id": label, "kind": "accept", "metadata": meta, "signatures": signatures,
                   "at": at, "message": api.message(meta).hex(), "expected_error": expected}
            before = api.snapshot(authority)
            observed = api.operation(authority, row)
            if expected is not None:
                assert observed["result"].get("error") == expected, (label, observed)
                assert observed["state"] == before, (label, "failed transition mutated owner")
                counts["refused"] += 1
            else:
                assert observed["result"].get("content") == meta["content"], (label, observed)
                assert observed["result"]["role"] == meta["role"] and observed["result"]["version"] == meta["version"]
                counts["accepted"] += 1
            emit(row, observed)
            counts["accepts"] += 1
            return row
        def check(label, role=1, content=None, at=20, checkpoint=None, expected=None):
            state = api.snapshot(authority)
            row = {"id": label, "kind": "check", "role": role,
                   "content": content if content is not None else (state["current"][role - 1] or "22" * 32),
                   "checkpoint": checkpoint if checkpoint is not None else state["checkpoint"],
                   "at": at, "expected_error": expected}
            observed = api.operation(authority, row)
            assert observed["state"] == state
            assert observed["result"] == ({"ok": True} if expected is None else {
                "error": expected, "display": "PQ release rejected: " + expected}), (label, observed)
            emit(row, observed)
            counts["checks"] += 1

        reset("initial-normal")
        check("initial-not-current", expected="NotCurrent")
        check("current-checkpoint-before-clock", checkpoint="00" * 32, at=0, expected="CheckpointConflict")
        check("current-clock-before-absence", at=9, expected="ClockRollback")
        check("current-root-expiry-before-absence", at=10000, expected="Expired")
        invalid = metadata(network="00" * 32, generation=0, version=0, expiry=0, content="00" * 32, rollback=True)
        accept("clock-before-every-later-error", invalid, [], expected="ClockRollback", at=9)
        for expiry in (0, 19, 20, 10001, (1 << 64) - 1):
            accept("expiry-" + str(expiry), metadata(expiry=expiry, network="00" * 32), [], expected="Expired")
        accept("network-before-checkpoint", metadata(network="00" * 32, checkpoint="00" * 32), [], expected="WrongAuthority")
        for generation in (0, 2, (1 << 64) - 1):
            accept("generation-" + str(generation), metadata(generation=generation), [], expected="WrongAuthority")
        for byte in range(32):
            pin = bytearray.fromhex(metadata()["checkpoint"])
            pin[byte] ^= 1
            accept("checkpoint-byte-" + str(byte), metadata(checkpoint=pin.hex(), version=0), [], expected="CheckpointConflict")
        accept("previous-before-version", metadata(previous="33" * 32, version=0), [], expected="CheckpointConflict")
        for version in (0, 2, (1 << 64) - 1):
            accept("version-" + str(version), metadata(version=version, content="00" * 32), [], expected="VersionRollback")
        accept("content-before-rollback", metadata(content="00" * 32, rollback=True), [], expected="InvalidContent")
        accept("fresh-rollback-before-signatures", metadata(rollback=True), [], expected="RollbackApproval")
        accept("activation-without-manifest", metadata(role=4), [], expected="UnpublishedActivation")
        meta = metadata()
        good = signed(meta, [1, 2, 3])
        accept("below-threshold-zero", meta, [], expected="InsufficientSignatures")
        accept("below-threshold-one", meta, good[:1], expected="InsufficientSignatures")
        accept("above-signature-limit", meta, good[:1] * 17, expected="InsufficientSignatures")
        accept("duplicate-signer", meta, [good[0], good[0]], expected="DuplicateSigner")
        unknown = {"key_id": "00" * 32, "signature": ""}
        accept("unknown-before-signature-width", meta, [unknown, good[1]], expected="UnknownSigner")
        bad = copy.deepcopy(good[0])
        wrong = bytearray.fromhex(bad["signature"])
        wrong[0] ^= 1
        bad["signature"] = wrong.hex()
        accept("complete-preflight-unknown-before-bad-equation", meta, [bad, unknown], expected="UnknownSigner")
        accept("complete-preflight-duplicate-before-bad-equation", meta, [bad, bad], expected="DuplicateSigner")
        short = {"key_id": good[0]["key_id"], "signature": good[0]["signature"][:-2]}
        accept("width-before-later-duplicate", meta, [short, short], expected="SignatureRejected")
        for width in (0, 1, 3308, 3310, 4096):
            sig = bytes.fromhex(good[0]["signature"])
            sig = sig[:width] if width <= len(sig) else sig + bytes(width - len(sig))
            accept("signature-width-" + str(width), meta,
                   [{"key_id": good[0]["key_id"], "signature": sig.hex()}, good[1]], expected="SignatureRejected")
        for byte in (0, 1, 31, 32, 47, 48, 1024, 2048, 3290, 3308):
            changed = bytearray.fromhex(good[1]["signature"])
            changed[byte] ^= 1
            accept("signature-bit-" + str(byte), meta,
                   [good[0], {"key_id": good[1]["key_id"], "signature": changed.hex()}], expected="SignatureRejected")
        changed = copy.deepcopy(good[2])
        changed["signature"] = "00" * 3309
        accept("extra-signature-beyond-threshold-rejected", meta, good[:2] + [changed], expected="SignatureRejected")
        first = accept("first-two-key-release", meta, good[:2])
        accept("exact-replay-checkpoint-refused", meta, good[:2], expected="CheckpointConflict")
        check("current-first-release")
        check("wrong-content-not-current", content="ff" * 32, expected="NotCurrent")
        check("old-checkpoint-refused", checkpoint=first["metadata"]["checkpoint"], expected="CheckpointConflict")
        check("read-does-not-advance-floor", at=100)
        renew = metadata()
        accept("all-sixteen-supplied-signatures", renew, signed(renew, list(range(1, 17))), at=21)
        check("current-expiry-edge", at=1000, expected="Expired")
        accept("same-content-other-role", metadata(role=2), at=22)
        accept("second-content", metadata(content="33" * 32), at=23)
        accept("rollback-needs-explicit-approval", metadata(content="22" * 32), [], expected="RollbackApproval", at=24)
        accept("rollback-with-explicit-approval", metadata(content="22" * 32, rollback=True), at=24)
        accept("current-content-not-a-rollback", metadata(rollback=True), [], expected="RollbackApproval", at=25)
        accept("current-content-renewal", metadata(), at=25)
        failed = metadata(content="44" * 32)
        sigs = signed(failed)
        sigs[0]["signature"] = "00" * 3309
        accept("failed-later-time-does-not-advance-floor", failed, sigs, expected="SignatureRejected", at=200)
        accept("valid-earlier-than-failed-time", metadata(content="44" * 32), at=100)
        check("post-success-clock-rollback", at=99, expected="ClockRollback")
        check("read-before-later-accept", at=500)
        accept("accept-before-last-read-time", metadata(content="55" * 32), at=101)

        reset("activation-lifecycle")
        accept("publish-manifest-a", metadata(role=3, expiry=50), at=20)
        accept("activate-manifest-a", metadata(role=4, expiry=100), at=20)
        check("activation-current", role=4, at=49)
        check("manifest-expiry-invalidates-live-activation", role=4, at=50, expected="UnpublishedActivation")
        accept("expired-manifest-cannot-renew-activation", metadata(role=4, expiry=100), [],
               expected="UnpublishedActivation", at=50)
        accept("publish-manifest-b", metadata(role=3, content="33" * 32, expiry=200), at=60)
        check("changed-manifest-invalidates-old-activation", role=4, at=60, expected="UnpublishedActivation")
        accept("activate-manifest-b", metadata(role=4, content="33" * 32, expiry=200), at=60)
        check("renewed-activation-current", role=4, at=60)

        reset("unsigned-time-boundary", expiry=(1 << 64) - 1, now=0)
        accept("largest-valid-time", metadata(role=2, expiry=(1 << 64) - 1), at=(1 << 64) - 2)
        check("largest-valid-current-time", role=2, at=(1 << 64) - 2)
        accept("u64-max-is-expired", metadata(role=2, expiry=(1 << 64) - 1), [], expected="Expired", at=(1 << 64) - 1)
        check("u64-max-current-expired", role=2, at=(1 << 64) - 1, expected="Expired")

        if full_history:
            reset("complete-bounded-history")
            for index in range(4096):
                content = hashlib.sha256(b"release-history-fixture-v1" + index.to_bytes(8, "little")).hexdigest()
                accept("history-unique-" + str(index), metadata(role=2, content=content), at=20)
                counts["unique_history_accepts"] += 1
                if (index + 1) % 512 == 0:
                    print(json.dumps({"unique_history": index + 1, "seconds": time.monotonic() - started}), flush=True)
            accept("history-full-new-content", metadata(role=2, content="ff" * 32), [], expected="HistoryFull")
            for index in range(4096):
                accept("history-renewal-" + str(index), metadata(role=2, content=api.snapshot(authority)["current"][1]), at=20)
                counts["retained_content_renewals"] += 1
                if (index + 1) % 512 == 0:
                    print(json.dumps({"renewals": index + 1, "seconds": time.monotonic() - started}), flush=True)
            accept("event-limit-before-clock-and-shape", metadata(role=2, expiry=0, version=0), [], expected="HistoryFull", at=0)
            accept("event-limit-before-otherwise-valid", metadata(role=2, content=api.snapshot(authority)["current"][1]), [], expected="HistoryFull")
            check("event-limit-still-current-readable", role=2)
        api.drop(authority)
        authority = None
        assert not api.live
        report = {"status": "PASS", "full_history": full_history, "counts": counts,
                  "public_keys": len(keys), "seconds": time.monotonic() - started,
                  "native_image_sha256": api.sha256, "owned_handles_remaining": len(api.live),
                  "development_only_until_independent_original_comparison": True}
        (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        return report
    finally:
        if authority is not None:
            api.drop(authority)
        for signer in signers:
            assert api.pq["drop"](signer) == 0
        corpus_file.close()
        observed_file.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--development-short", action="store_true")
    args = parser.parse_args()
    print(json.dumps(generate(args.image, args.output, full_history=not args.development_short), sort_keys=True))
