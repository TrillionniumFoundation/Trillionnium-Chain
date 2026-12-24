"""Original private certificate decision versus strict native typed vote step."""
import hashlib
import json
from pathlib import Path
import random
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_vote_transcript import (
    ROOT, FIXTURE, LOCK, ORIGINAL, WORKSPACE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_vote_verify.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_vote_verify_reference.rs"
COMMITTEE = FIXTURE.with_name("committee.json")
MAGIC = b"RLFS0001"
ZERO = bytes(32)
SCRATCH = 140800


def frame(row, expected, members, previous=None):
    phase = {"availability": 0, "commit": 1}
    a, b = row["body"], expected
    previous_key = bytes.fromhex(previous["signer"]) if previous else ZERO
    raw = (
        MAGIC + bytes((phase[a["phase"]], phase[b["phase"]], int(previous is not None))) + bytes(5)
        + struct.pack("<Q", a["view"]) + bytes.fromhex(a["context"]) + bytes.fromhex(a["value"])
        + bytes.fromhex(b["context"]) + bytes.fromhex(b["value"]) + struct.pack("<Q", b["view"])
        + bytes.fromhex(row["signer"]) + previous_key + bytes.fromhex(row["signature"])
        + b"".join(bytes.fromhex(key) for key in members)
    )
    evidence = bytes.fromhex(previous["signature"]) if previous else b""
    return raw, raw + evidence


def cases(executable, env, bundle, members):
    for kind in ("availability", "commit"):
        cert = bundle[kind]
        enclosing, votes = cert["body"], cert["votes"]
        for row in votes:
            yield frame(row, enclosing, members)
        # Real, correctly signed distinct preceding votes as well as exact
        # original duplicate/reversed order controls, with both bodies pinned.
        yield frame(votes[-1], enclosing, members, votes[0])
        yield frame(votes[0], enclosing, members, votes[0])
        yield frame(votes[0], enclosing, members, votes[-1])
        row = votes[0]
        for mutation in (
            {"view": 0 if kind == "commit" else 1},
            {"view": (1 << 63) - 1},
            {"view": 1 << 63},
            {"view": (1 << 64) - 1},
            {"view": 99, "context": "fa" * 32},
            {"context": "fe" * 32},
            {"value": "ff" * 32},
            {"phase": "commit" if kind == "availability" else "availability"},
        ):
            yield frame({**row, "body": {**row["body"], **mutation}}, enclosing, members)
        yield frame({**row, "signer": "0f" * 32}, enclosing, members)
        yield frame(row, enclosing, [key for key in members if key != row["signer"]])
        signature = bytes.fromhex(row["signature"])
        for index in (0, 7, 31, 32, 58, 63):
            changed = bytearray(signature)
            changed[index] ^= 1
            yield frame({**row, "signature": changed.hex()}, enclosing, members)
        weak = b"\x01" + bytes(31)
        negative_zero = b"\x01" + bytes(30) + b"\x80"
        y_ge_p = ((1 << 255) - 19).to_bytes(32, "little")
        for point in (ZERO, weak, negative_zero, y_ge_p):
            yield frame({**row, "signature": (point + signature[32:]).hex()}, enclosing, members)
            # Typed roster prevalidation is normally upstream. A corrupt key
            # in that snapshot must still fail strict signature validation.
            yield frame({**row, "signer": point.hex()}, enclosing, [point.hex()])
        scalar_limit = (2 ** 252 + 27742317777372353535851937790883648493).to_bytes(32, "little")
        for scalar in (scalar_limit, b"\xff" * 32):
            yield frame({**row, "signature": (signature[:32] + scalar).hex()}, enclosing, members)

    rnd = random.Random(0x524C4653)
    requests = [(0, 0), (1, 9), (1, 10), (1, 1 << 32), (1, (1 << 63) - 1)]
    requests += [(i % 2, rnd.randrange(1, 1 << 63) if i % 2 else 0)
                 for i in range(12)]
    votes = [(tag, view, rnd.randbytes(32), rnd.randbytes(32)) for tag, view in requests]
    wire = "".join((bytes([tag]) + struct.pack("<Q", view) + ctx + val).hex() + "\n"
                   for tag, view, ctx, val in votes)
    synthetic = run([str(executable), "--sign-local-test-fixtures"], env=env, timeout=20, stdin=wire)
    if synthetic.stderr:
        raise ValueError(synthetic.stderr)
    for vote, line in zip(votes, synthetic.stdout.splitlines(), strict=True):
        tag, view, ctx, val = vote
        key, signature = line.split()
        body = dict(phase=("availability", "commit")[tag], view=view,
                    context=ctx.hex(), value=val.hex())
        row = dict(body=body, signer=key, signature=signature)
        yield frame(row, body, sorted(set([*members, key])))
        # Maximum bounded, sorted roster, selecting a key deep into the table.
        more = [rnd.randbytes(32).hex() for _ in range(31)]
        yield frame(row, body, sorted(set([*more, key])))
        changed = {**body, "value": rnd.randbytes(32).hex()}
        yield frame({**row, "body": changed}, changed, [key])


class ReleaseFinalityVoteVerifyTests(unittest.TestCase):
    def test_actual_original_certificate_and_both_pinned_native_backends(self):
        frozen = (ORIGINAL, REFERENCE, LOCK, WORKSPACE, FIXTURE, COMMITTEE)
        before = tuple(map(sha, frozen))
        bundle = json.loads(FIXTURE.read_bytes())
        members = json.loads(COMMITTEE.read_bytes())["members"]
        with tempfile.TemporaryDirectory(prefix="trnm-release-finality-verify-") as tmp:
            oracle, env, original_wire_sha, libraries = build_original(Path(tmp), reference=REFERENCE)
            examples = list(cases(oracle, env, bundle, members))
            request = "".join(evidence.hex() + "\n" for _, evidence in examples)
            observation = run([str(oracle)], env=env, timeout=30, stdin=request)
            digest = hashlib.sha256(observation.stdout.encode()).hexdigest()
            self.assertFalse(observation.stderr)
            statuses = [int(line) for line in observation.stdout.splitlines()]
            self.assertEqual(len(statuses), len(examples))
            self.assertEqual(set(statuses), {0, 16, 17, 18, 19})
            print(json.dumps({
                "original_source_sha256": before[0], "adapter_source_sha256": before[1],
                "cargo_lock_sha256": before[2], "bundle_fixture_sha256": before[4],
                "committee_fixture_sha256": before[5], "combined_source_sha256": original_wire_sha,
                "dependency_artifact_sha256": libraries, "oracle_sha256": sha(oracle),
                "oracle_output_sha256": digest,
            }, sort_keys=True), flush=True)
        self.assertEqual(before, tuple(map(sha, frozen)))

        baseline = examples[0][0]
        assert len(members) > 1
        invalid = [b"", baseline[:319], baseline[:-1], baseline+b"\0",
                   b"X"+baseline[1:], baseline[:8]+b"\x02"+baseline[9:],
                   baseline[:9]+b"\x02"+baseline[10:], baseline[:10]+b"\x02"+baseline[11:],
                   baseline[:11]+b"\x01"+baseline[12:], baseline + bytes(32 * 33)]
        unordered = baseline[:288] + baseline[320:352] + baseline[288:320] + baseline[352:]
        duplicate = baseline[:320] + baseline[288:320] + baseline[352:]
        controls = [(data, 1, SCRATCH) for data in invalid + [unordered, duplicate]]
        controls += [(baseline, 2, SCRATCH - 1), (baseline, 0, SCRATCH)]
        probes = [(native, status, SCRATCH) for (native, _), status
                  in zip(examples, statuses, strict=True)] + controls
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                for start in range(0, len(probes), 16):
                    tests = probes[start:start+16]
                    requests = [
                        ("f0", [value, b"O" * 31, b"S" * scratch + b"\x7f" * marker])
                        for value, code, scratch in tests
                        for marker in [0 if scratch < SCRATCH else 17]
                    ]
                    for got, (_, said), (_, status, scratch) in zip(
                        native.call_many(requests, timeout=45), requests, tests, strict=True
                    ):
                        self.assertEqual(got.require_returned().value, status)
                        self.assertEqual(got.arguments[:2], said[:2])
                        self.assertEqual(got.arguments[2][SCRATCH:], said[2][SCRATCH:])
                        if status not in (0, 19):
                            self.assertEqual(got.arguments[2], said[2])
                print(json.dumps({
                    "backend": backend, "artifact_sha256": native.artifact_sha256,
                    "original_compared": len(examples), "abi_controls": len(controls),
                    "original_passes": statuses.count(0),
                }, sort_keys=True), flush=True)
