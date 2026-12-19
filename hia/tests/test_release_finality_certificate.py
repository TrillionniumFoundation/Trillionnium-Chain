"""Unchanged Rust phase certificate vs. the typed HIA certificate path."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_vote_transcript import (
    ROOT, FIXTURE, LOCK, ORIGINAL, WORKSPACE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_certificate.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_certificate_reference.rs"
COMMITTEE = FIXTURE.with_name("committee.json")
MAGIC = b"RLFC0001"
SCRATCH = 140800
PHASES = {"availability": 0, "commit": 1}


def body_bytes(body):
    return (struct.pack("<Q", body["view"]) + bytes.fromhex(body["context"])
            + bytes.fromhex(body["value"]))


def frame(body, votes, members, quorum, *, expected_phase=None, context=None, value=None):
    expect = body["phase"] if expected_phase is None else expected_phase
    context = body["context"] if context is None else context
    value = body["value"] if value is None else value
    return (
        MAGIC + bytes((PHASES[body["phase"]], PHASES[expect])) + bytes(6)
        + body_bytes(body) + bytes.fromhex(context) + bytes.fromhex(value)
        + struct.pack("<QQQ", quorum, len(members), len(votes))
        + b"".join(bytes.fromhex(member) for member in members)
        + b"".join(
            bytes([PHASES[row["body"]["phase"]]]) + bytes(7) + body_bytes(row["body"])
            + bytes.fromhex(row["signer"]) + bytes.fromhex(row["signature"])
            for row in votes
        )
    )


def changed_signature(row, at, bit):
    signature = bytearray.fromhex(row["signature"])
    signature[at] ^= bit
    return {**row, "signature": signature.hex()}


def corpus(executable, env, bundle, committee):
    keys, quorum = committee["members"], committee["quorum"]
    for kind in ("availability", "commit"):
        info = bundle[kind]
        body, votes = info["body"], info["votes"]
        yield frame(body, votes, keys, quorum)
        yield frame(body, votes[:quorum], keys, quorum)
        yield frame(body, votes[:1], keys, 1)
        yield frame(body, votes[:quorum - 1], keys, quorum)
        yield frame(body, [], keys, quorum)
        yield frame(body, [*votes, votes[-1]], keys, quorum)
        yield frame(body, votes[::-1], keys, quorum)
        yield frame(body, [votes[0], votes[0], *votes[2:]], keys, quorum)
        yield frame(body, votes, keys, quorum, context="ce" * 32)
        yield frame(body, votes, keys, quorum, value="ba" * 32)
        opposite = "commit" if kind == "availability" else "availability"
        yield frame(body, votes, keys, quorum, expected_phase=opposite)
        yield frame({**body, "view": 1 << 63}, [], keys, quorum)
        yield frame({**body, "view": 0 if kind == "commit" else 1}, [], keys, quorum)
        yield frame(body, [*votes[:-1], changed_signature(votes[-1], 0, 1)], keys, quorum)
        yield frame(body, [changed_signature(votes[0], 58, 8), *votes[1:]], keys, quorum)
        yield frame(body, [*votes[:-1], {**votes[-1], "signer": "0f" * 32}], keys, quorum)
        for edit in (
            {"context": "fe" * 32}, {"value": "f1" * 32}, {"phase": opposite},
            {"view": 1 << 63}, {"view": 0 if kind == "commit" else 1},
            {"view": 2},
        ):
            mutated = {**votes[-1], "body": {**votes[-1]["body"], **edit}}
            yield frame(body, [*votes[:-1], mutated], keys, quorum)
        # Original walk precedence: an invalid earlier signature wins over a
        # mismatched nested body later; reversing that sequence returns the
        # first nested-body error without claiming partial success.
        mismatch = {**votes[-1], "body": {**body, "view": 1 << 63}}
        corrupt = changed_signature(votes[0], 13, 2)
        yield frame(body, [corrupt, *votes[1:-1], mismatch], keys, quorum)
        yield frame(body, [mismatch, *votes[1:-1], corrupt], keys, quorum)

    max_body = {
        "phase": "commit", "view": (1 << 63) - 1,
        "context": bytes(range(32)).hex(), "value": bytes(range(224, 256)).hex(),
    }
    wire = (bytes([1]) + body_bytes(max_body)).hex() + "\n"
    signed = run([str(executable), "--signed-test-roster"], env=env, timeout=20, stdin=wire)
    if signed.stderr:
        raise ValueError(signed.stderr)
    roster = sorted(line.split() for line in signed.stdout.splitlines())
    if len(roster) != 32 or len({row[0] for row in roster}) != 32:
        raise ValueError("Expected the maximum valid distinct signed roster")
    max_keys = [pub for pub, _ in roster]
    max_votes = [dict(body=max_body, signer=pub, signature=sig) for pub, sig in roster]
    yield frame(max_body, max_votes, max_keys, 22)
    yield frame(max_body, max_votes[10:], max_keys, 22)
    yield frame(max_body, max_votes[11:], max_keys, 22)
    yield frame(max_body, [*max_votes[:-1], changed_signature(max_votes[-1], 63, 128)], max_keys, 22)


class ReleaseFinalityCertificateTests(unittest.TestCase):
    def test_full_original_certificate_and_both_native_backends(self):
        inputs = (ORIGINAL, REFERENCE, LOCK, WORKSPACE, FIXTURE, COMMITTEE)
        frozen = tuple(map(sha, inputs))
        bundle = json.loads(FIXTURE.read_bytes())
        committee = json.loads(COMMITTEE.read_bytes())
        with tempfile.TemporaryDirectory(prefix="trnm-release-finality-certificate-") as raw:
            oracle, env, combined, dependencies = build_original(Path(raw), reference=REFERENCE)
            samples = list(corpus(oracle, env, bundle, committee))
            wire = "".join(value.hex() + "\n" for value in samples)
            ref = run([str(oracle)], env=env, timeout=40, stdin=wire)
            self.assertFalse(ref.stderr)
            expected = []
            for row in ref.stdout.splitlines():
                parts = list(map(int, row.split()))
                self.assertEqual(len(parts), 3 if parts[0] == 0 else 1)
                expected.append((parts[0], struct.pack("<QQ", *parts[1:])
                                 if parts[0] == 0 else b""))
            self.assertEqual(len(expected), len(samples))
            self.assertEqual(set(code for code, _ in expected), {0, 16, 17, 18, 19})
            self.assertEqual(expected[-4:], [
                (0, struct.pack("<QQ", (1 << 63) - 1, 32)),
                (0, struct.pack("<QQ", (1 << 63) - 1, 22)),
                (18, b""), (19, b""),
            ])
            print(json.dumps({
                "original_source_sha256": frozen[0], "adapter_source_sha256": frozen[1],
                "cargo_lock_sha256": frozen[2], "bundle_fixture_sha256": frozen[4],
                "committee_fixture_sha256": frozen[5], "compiled_source_sha256": combined,
                "dependency_artifact_sha256": dependencies, "oracle_sha256": sha(oracle),
                "oracle_stdout_sha256": hashlib.sha256(ref.stdout.encode()).hexdigest(),
            }, sort_keys=True), flush=True)
        self.assertEqual(frozen, tuple(map(sha, inputs)))

        baseline = samples[0]
        scratch = b"S" * SCRATCH + b"\x7f" * 17
        output = b"O" * 37
        mutate = lambda at, word: baseline[:at] + struct.pack("<Q", word) + baseline[at + 8:]
        malformed = [
            b"", baseline[:207], baseline[:-1], baseline+b"x", b"x"+baseline[1:],
            mutate(8, 2), mutate(152, 0), mutate(152, 33), mutate(160, 0), mutate(160, 33),
            mutate(168, 0), mutate(168, 33), mutate(168, (1 << 64) - 1),
            baseline[:176] + baseline[208:240] + baseline[176:208] + baseline[240:],
            baseline[:208] + baseline[176:208] + baseline[240:],
        ]
        nested_offset = 176 + 32 * len(committee["members"])
        malformed_nested = [mutate(nested_offset, 2), mutate(nested_offset, 256)]
        probes = [(s, output, scratch, code, result, False)
                  for s, (code, result) in zip(samples, expected, strict=True)]
        local = [(bad, output, scratch, 1, b"", True) for bad in malformed + malformed_nested]
        local += [
            (baseline, output, scratch[:SCRATCH - 1], 3, b"", True),
            (baseline, output[:15], scratch, 2, b"", False),
            (baseline, output[:16], scratch, *expected[0], False),
            (samples[3], b"", b"", 18, b"", True),
            (samples[11], b"", b"", 16, b"", True),
        ]
        probes.extend(local)
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                for first in range(0, len(probes), 10):
                    batch = probes[first:first + 10]
                    results = native.call_many(
                        [("f0", [data, out, work]) for data, out, work, _, _, _ in batch],
                        timeout=55,
                    )
                    for got, (data, out, work, want, emitted, unchanged) in zip(
                        results, batch, strict=True
                    ):
                        self.assertEqual(got.require_returned().value, want)
                        self.assertEqual(got.arguments[:2], [data, emitted+out[len(emitted):]])
                        self.assertEqual(got.arguments[2][SCRATCH:], work[SCRATCH:])
                        if unchanged:
                            self.assertEqual(got.arguments[2], work)
                print(json.dumps({
                    "backend": backend, "artifact_sha256": native.artifact_sha256,
                    "original_compared": len(expected), "local_controls": len(local),
                    "status_counts": dict(Counter(code for code, _ in expected)),
                }, sort_keys=True), flush=True)
