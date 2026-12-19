"""Exact typed release context/statement binding against original Rust."""
from collections import Counter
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

SOURCE = ROOT / "hia/src/consensus/release_finality_bindings.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_bindings_reference.rs"
COMMITTEE = FIXTURE.with_name("committee.json")
CONTEXT = FIXTURE.with_name("context.json")
MAGIC = b"RLFB0001"
PREFIX = b"TRNM-RELEASE-FINALITY-V2\0"
PROFILE = "trnm-release-finality-v2"
NUMMAX = (1 << 63) - 1
SCRATCH = 2304


def identity(obj):
    # Input construction only; Rust is the actual differential oracle.
    canonical = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(PREFIX + canonical).hexdigest()


def packed_context(obj):
    ids = ("genesis", "committee", "parent", "parent_model")
    return (b"".join(bytes.fromhex(obj[key]) for key in ids)
            + struct.pack("<QQ", obj["epoch"], obj["height"]))


def frame(committee, trusted, presented, statement, *, committee_id=None):
    next_id = statement["next_committee"]
    bound_committee = bytes.fromhex(identity(committee)) if committee_id is None else committee_id
    return (
        MAGIC + bytes((trusted["profile"] == PROFILE, presented["profile"] == PROFILE,
                       next_id is not None)) + bytes(5)
        + bytes.fromhex(committee["genesis"]) + bound_committee
        + struct.pack("<Q", committee["epoch"]) + packed_context(trusted) + packed_context(presented)
        + b"".join(bytes.fromhex(statement[key])
                   for key in ("context", "model", "evaluation", "availability"))
        + struct.pack("<Q", statement["retention_height"])
        + bytes.fromhex(statement["state_root"])
        + (bytes.fromhex(next_id) if next_id is not None else bytes(32))
    )


def corpus(m, c, s):
    yield frame(m, c, c, s)
    alter = "ab" * 32
    for field in ("genesis", "committee", "parent", "parent_model", "epoch", "height", "profile"):
        updated = {**c}
        updated[field] = {
            "epoch": 7, "height": 0, "profile": "not-release-finality-v2",
        }.get(field, alter)
        yield frame(m, c, updated, s)
    for updates in (
        {"profile": "not-release-finality-v2"}, {"genesis": alter},
        {"epoch": 1}, {"epoch": NUMMAX+1}, {"height": 0}, {"height": NUMMAX+1},
        {"committee": alter}, {"genesis": alter, "epoch": NUMMAX+1},
        {"committee": alter, "epoch": NUMMAX+1}, {"committee": alter, "height": 0},
        {"height": 0, "parent": alter},
    ):
        yield frame(m, {**c, **updates}, c, s)
    for updates in (
        {"context": alter}, {"retention_height": 0}, {"retention_height": NUMMAX+1},
        {"context": alter, "retention_height": 0},
        {"next_committee": "00" * 32}, {"next_committee": alter},
        {"model": "00" * 32}, {"evaluation": "00" * 32}, {"availability": "00" * 32},
        {"state_root": "00" * 32}, {"retention_height": c["height"]},
        {"retention_height": NUMMAX},
    ):
        yield frame(m, c, c, {**s, **updates})
    for updates in (
        {"epoch": NUMMAX+1}, {"epoch": (1 << 64)-1}, {"epoch": NUMMAX}, {"genesis": alter},
    ):
        yield frame({**m, **updates}, c, c, s)
    for width in range(1, 19):
        for value in (10 ** width - 1, 10 ** width, 10 ** width + 1):
            new_m = {**m, "epoch": value}
            new_c = {**c, "epoch": value, "committee": identity(new_m), "height": value}
            new_s = {**s, "context": identity(new_c), "retention_height": value}
            yield frame(new_m, new_c, new_c, new_s)
    rng = random.Random(0x524c4642)
    for _ in range(96):
        new_m = {**m, "genesis": rng.randbytes(32).hex(), "epoch": rng.randrange(NUMMAX+1)}
        new_c = {**c, "genesis": new_m["genesis"], "epoch": new_m["epoch"],
                 "committee": identity(new_m), "height": rng.randrange(1, NUMMAX+1),
                 "parent": rng.randbytes(32).hex(), "parent_model": rng.randbytes(32).hex()}
        new_s = {
            "context": identity(new_c), "model": rng.randbytes(32).hex(),
            "evaluation": rng.randbytes(32).hex(), "availability": rng.randbytes(32).hex(),
            "state_root": rng.randbytes(32).hex(),
            "retention_height": rng.randrange(new_c["height"], NUMMAX+1),
            "next_committee": rng.randbytes(32).hex() if rng.getrandbits(1) else None,
        }
        yield frame(new_m, new_c, new_c, new_s)


class ReleaseFinalityBindingsTests(unittest.TestCase):
    def test_exact_original_context_and_statement_on_both_native_emitters(self):
        source = (ORIGINAL, REFERENCE, LOCK, WORKSPACE, FIXTURE, COMMITTEE, CONTEXT)
        pinned = tuple(map(sha, source))
        committee, context, bundle = (
            json.loads(item.read_bytes()) for item in (COMMITTEE, CONTEXT, FIXTURE)
        )
        samples = list(corpus(committee, context, bundle["statement"]))
        samples[0] = frame(committee, context, bundle["context"], bundle["statement"])
        wire = "".join(value.hex() + "\n" for value in samples)
        with tempfile.TemporaryDirectory(prefix="trnm-release-finality-bindings-") as raw:
            oracle, env, combined, dependencies = build_original(Path(raw), reference=REFERENCE)
            ref = run([str(oracle), str(COMMITTEE)], env=env, timeout=40, stdin=wire)
            self.assertFalse(ref.stderr)
            expected = []
            for row in ref.stdout.splitlines():
                parts = row.split()
                code = int(parts[0])
                self.assertEqual(len(parts), 2 if code == 0 else 1)
                value = bytes.fromhex(parts[1]) if code == 0 else b""
                self.assertEqual(len(value), 64 if code == 0 else 0)
                expected.append((code, value))
            self.assertEqual(len(expected), len(samples))
            self.assertEqual(set(code for code, _ in expected), {0, 16, 17, 18})
            self.assertEqual(expected[0], (
                0, bytes.fromhex(bundle["statement"]["context"])
                + bytes.fromhex(bundle["availability"]["body"]["value"]),
            ))
            print(json.dumps({
                "original_source_sha256": pinned[0], "adapter_source_sha256": pinned[1],
                "cargo_lock_sha256": pinned[2], "bundle_fixture_sha256": pinned[4],
                "committee_fixture_sha256": pinned[5], "trusted_context_sha256": pinned[6],
                "combined_source_sha256": combined, "dependency_artifact_sha256": dependencies,
                "oracle_sha256": sha(oracle),
                "oracle_stdout_sha256": hashlib.sha256(ref.stdout.encode()).hexdigest(),
            }, sort_keys=True), flush=True)
        self.assertEqual(pinned, tuple(map(sha, source)))
        baseline = samples[0]
        out, scratch = b"O"*97, b"S"*SCRATCH+b"\x7f"*19
        invalid = [b"", baseline[:-1], baseline+b"x", b"X"+baseline[1:]]
        invalid.extend(baseline[:i]+b"\x02"+baseline[i+1:] for i in (8, 9, 10, 11, 15))
        local = [(bad, out, scratch, 1, b"", True) for bad in invalid] + [
            (baseline, out, scratch[:SCRATCH-1], 3, b"", True),
            (baseline, out[:63], scratch, 2, b"", False),
            (baseline, out[:64], scratch[:SCRATCH], *expected[0], False),
            (samples[1], b"", b"", 17, b"", True),
            (baseline[:544] + b"\xab"*32, out, scratch, *expected[0], False),
        ]
        vectors = [(data, out, scratch, code, want, code == 17)
                   for data, (code, want) in zip(samples, expected, strict=True)] + local
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                got = native.call_many([
                    ("f0", [data, out_buf, work]) for data, out_buf, work, _, _, _ in vectors
                ])
                for actual, (data, out_buf, work, code, value, untouched) in zip(
                    got, vectors, strict=True
                ):
                    self.assertEqual(actual.require_returned().value, code)
                    self.assertEqual(actual.arguments[:2], [data, value + out_buf[len(value):]])
                    self.assertEqual(actual.arguments[2][SCRATCH:], work[SCRATCH:])
                    if untouched:
                        self.assertEqual(actual.arguments[2], work)
                print(json.dumps({
                    "backend": backend, "artifact_sha256": native.artifact_sha256,
                    "actual_original_comparisons": len(expected), "local_abi_controls": len(local),
                    "status_counts": dict(Counter(code for code, _ in expected)),
                }, sort_keys=True), flush=True)
