"""One native invocation owns committee, bindings and both signed phases."""
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import packed_context
from hia.tests.test_release_finality_certificate import PHASES, body_bytes, changed_signature
from hia.tests.test_release_finality_committee import frame as committee_frame
from hia.tests.test_release_finality_vote_transcript import (
    ROOT, FIXTURE, LOCK, ORIGINAL, WORKSPACE, build_original, run, sha,
)


SOURCE = ROOT / "hia/src/consensus/release_finality_bundle.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_bundle_reference.rs"
COMMITTEE = FIXTURE.with_name("committee.json")
CONTEXT = FIXTURE.with_name("context.json")
MAGIC = b"RLFU0001"
PROFILE = "trnm-release-finality-v2"
SCRATCH = 140800
MAX_NUMBER = (1 << 63) - 1


def phase_bytes(certificate):
    body = certificate["body"]
    return (
        struct.pack("<Q", PHASES[body["phase"]]) + body_bytes(body)
        + b"".join(
            struct.pack("<Q", PHASES[vote["body"]["phase"]]) + body_bytes(vote["body"])
            + bytes.fromhex(vote["signer"]) + bytes.fromhex(vote["signature"])
            for vote in certificate["votes"]
        )
    )


def frame(committee, trusted, bundle):
    """Typed transport only; no derived digest, acceptance, roster or quorum copy."""
    m = committee_frame(committee)
    s = bundle["statement"]
    next_id = s["next_committee"]
    return (
        MAGIC + struct.pack("<QQQ", len(m), len(bundle["availability"]["votes"]),
                            len(bundle["commit"]["votes"]))
        + bytes((trusted["profile"] == PROFILE, bundle["context"]["profile"] == PROFILE,
                 next_id is not None)) + bytes(13)
        + m + packed_context(trusted) + packed_context(bundle["context"])
        + b"".join(bytes.fromhex(s[key]) for key in ("context", "model", "evaluation", "availability"))
        + struct.pack("<Q", s["retention_height"]) + bytes.fromhex(s["state_root"])
        + (bytes.fromhex(next_id) if next_id is not None else bytes(32))
        + phase_bytes(bundle["availability"]) + phase_bytes(bundle["commit"])
    )


def corpus(committee, trusted, bundle):
    yield "retained complete bundle", frame(committee, trusted, bundle)
    for field, value in (
        ("schema", "wrong"), ("epoch", 1 << 63), ("fault_bound", 1 << 63),
        ("quorum", 0), ("quorum", len(committee["members"]) + 1),
        ("genesis", "12" * 32), ("epoch", 7), ("members", []),
        ("members", committee["members"][::-1]),
        ("members", [committee["members"][0]] * len(committee["members"])),
    ):
        yield ("committee", field, value), frame({**committee, field: value}, trusted, bundle)
    for field in ("profile", "genesis", "committee", "epoch", "height", "parent", "parent_model"):
        values = {
            "profile": ["wrong"], "epoch": [1 << 63, 1], "height": [0, 1 << 63, MAX_NUMBER],
        }.get(field, ["17" * 32])
        for value in values:
            yield ("trusted context", field, value), frame(committee, {**trusted, field: value}, bundle)
            changed = copy.deepcopy(bundle)
            changed["context"][field] = value
            yield ("presented context", field, value), frame(committee, trusted, changed)
    for field in ("context", "model", "evaluation", "availability", "state_root", "next_committee", "retention_height"):
        values = [0, 1 << 63, MAX_NUMBER] if field == "retention_height" else ["38" * 32]
        for value in values:
            changed = copy.deepcopy(bundle)
            changed["statement"][field] = value
            yield ("statement", field, value), frame(committee, trusted, changed)
    for name in ("availability", "commit"):
        other = "commit" if name == "availability" else "availability"
        for field, value in (
            ("phase", other), ("view", 1 << 63), ("view", 1 if name == "availability" else 0),
            ("context", "39" * 32), ("value", "40" * 32),
        ):
            changed = copy.deepcopy(bundle)
            changed[name]["body"][field] = value
            yield ("enclosing body", name, field, value), frame(committee, trusted, changed)
            changed = copy.deepcopy(bundle)
            changed[name]["votes"][-1]["body"][field] = value
            yield ("nested body", name, field, value), frame(committee, trusted, changed)
        for selection in ([], bundle[name]["votes"][:committee["quorum"]-1],
                          bundle[name]["votes"][::-1],
                          [bundle[name]["votes"][0]] * len(bundle[name]["votes"])):
            changed = copy.deepcopy(bundle)
            changed[name]["votes"] = copy.deepcopy(selection)
            yield ("vote census", name, len(selection)), frame(committee, trusted, changed)
        for index in (0, -1):
            changed = copy.deepcopy(bundle)
            changed[name]["votes"][index] = changed_signature(changed[name]["votes"][index], 63, 128)
            yield ("signature", name, index), frame(committee, trusted, changed)
        changed = copy.deepcopy(bundle)
        changed[name]["votes"][-1]["signer"] = "42" * 32
        yield ("unauthorized signer", name), frame(committee, trusted, changed)
    # Cross-phase failures retain the actual original availability-first order.
    changed = copy.deepcopy(bundle)
    changed["availability"]["votes"][0] = changed_signature(changed["availability"]["votes"][0], 9, 1)
    changed["commit"]["body"]["view"] = 1 << 63
    yield "bad availability signature precedes invalid commit integer", frame(committee, trusted, changed)
    changed["availability"]["body"]["context"] = "91" * 32
    yield "bad availability body precedes both signatures and commit", frame(committee, trusted, changed)
    changed = copy.deepcopy(bundle)
    changed["statement"]["context"] = "92" * 32
    changed["availability"]["body"]["view"] = 1 << 63
    yield "statement identity precedes both phases", frame(committee, trusted, changed)
    yield "committee schema precedes context and signatures", frame(
        {**committee, "schema": "wrong"}, {**trusted, "height": 0}, changed,
    )


class ReleaseFinalityBundleTests(unittest.TestCase):
    def test_complete_bundle_matches_retained_verifier_in_one_native_call(self):
        pins = (ORIGINAL, REFERENCE, LOCK, WORKSPACE, FIXTURE, COMMITTEE, CONTEXT)
        frozen = tuple(map(sha, pins))
        committee, trusted, bundle = (
            json.loads(path.read_bytes()) for path in (COMMITTEE, CONTEXT, FIXTURE)
        )
        cases = list(corpus(committee, trusted, bundle))
        with tempfile.TemporaryDirectory(prefix="trnm-release-finality-bundle-") as raw:
            oracle, env, combined, dependencies = build_original(Path(raw), reference=REFERENCE)
            # Independently signed positive bundles exercise all32 members,
            # exact threshold and full-width signed integers in original V2.
            commands = [
                f"32 22 10 {MAX_NUMBER} {MAX_NUMBER} {MAX_NUMBER} 32 32 1",
                "32 22 10 0 1 1 22 22 0", "1 1 0 0 1 1 1 1 0",
                "4 3 1 999 1000 99999 3 4 1",
            ]
            signed = run([str(oracle), "--signed-bundle"], env=env, timeout=30,
                         stdin="\n".join(commands) + "\n")
            self.assertFalse(signed.stderr)
            made = [json.loads(line) for line in signed.stdout.splitlines()]
            self.assertEqual(len(made), len(commands))
            for i, value in enumerate(made):
                cases.append((("fresh original signed", commands[i]),
                              frame(value["committee"], value["context"], value["bundle"])))
            # Commit from a different valid bundle cannot cross the derived IDs.
            mixed = copy.deepcopy(bundle)
            mixed["commit"] = made[-1]["bundle"]["commit"]
            cases.append(("splice independently valid commit", frame(committee, trusted, mixed)))
            wire = "".join(data.hex() + "\n" for _, data in cases)
            reference = run([str(oracle)], env=env, timeout=45, stdin=wire)
            self.assertFalse(reference.stderr)
            expected = []
            for line in reference.stdout.splitlines():
                row = line.split()
                code = int(row[0])
                self.assertEqual(len(row), 2 if code == 0 else 1)
                result = bytes.fromhex(row[1]) if code == 0 else b""
                self.assertEqual(len(result), 120 if code == 0 else 0)
                expected.append((code, result))
            self.assertEqual(len(expected), len(cases))
            self.assertEqual({code for code, _ in expected}, {0, 16, 17, 18, 19, 20, 21, 22})
            self.assertEqual([code for code, _ in expected[-5:-1]], [0] * 4)
            self.assertEqual(expected[-1][0], 20)
            print(json.dumps({
                "original_source_sha256": frozen[0], "adapter_source_sha256": frozen[1],
                "cargo_lock_sha256": frozen[2], "bundle_fixture_sha256": frozen[4],
                "committee_fixture_sha256": frozen[5], "context_fixture_sha256": frozen[6],
                "combined_source_sha256": combined, "dependency_artifact_sha256": dependencies,
                "oracle_sha256": sha(oracle),
                "oracle_stdout_sha256": hashlib.sha256(reference.stdout.encode()).hexdigest(),
                "signed_original_bundle_stdout_sha256": hashlib.sha256(signed.stdout.encode()).hexdigest(),
            }, sort_keys=True), flush=True)
        self.assertEqual(frozen, tuple(map(sha, pins)))
        baseline = cases[0][1]
        out = b"O" * 137
        scratch = b"S" * SCRATCH + b"\x7f" * 19
        word = lambda at, value: baseline[:at] + struct.pack("<Q", value) + baseline[at+8:]
        m_size = struct.unpack_from("<Q", baseline, 8)[0]
        a_count = struct.unpack_from("<Q", baseline, 16)[0]
        a_at = 536 + m_size
        c_at = a_at + 80 + 176 * a_count
        malformed = [
            b"", baseline[:767], baseline[:-1], baseline+b"x", b"X"+baseline[1:],
            word(8, 71), word(8, 73), word(8, 1097), word(8, (1 << 64)-1),
            word(16, 33), word(24, 33), word(16, (1 << 64)-1),
            word(32, 2), word(32, 1 << 24), word(40, 1),
        ]
        local = [("bad local frame", data, out, scratch, 1, b"", True) for data in malformed]
        # Malformed u64 phase tags must not smuggle the internal expected-phase
        # bit (256) through certificate flag construction.
        for phase_at in (a_at, c_at):
            for value in (2, 256, 257, (1 << 64)-1):
                local.append((("phase flag smuggling", phase_at, value), word(phase_at, value),
                              out, scratch, 1, b"", False))
        for phase_at in (a_at, c_at):
            nested_at = phase_at + 80
            local.append((("nested local tag", phase_at), word(nested_at, 256),
                          out, scratch, 1, b"", False))
        # Binding v2 explicitly ignores the bytes of an absent optional digest.
        next_at = 48 + m_size + 288 + 168
        self.assertEqual(baseline[34], 0)
        ignored = baseline[:next_at] + b"\xa4"*32 + baseline[next_at+32:]
        local += [
            ("short output", baseline, out[:119], scratch, 2, b"", True),
            ("short scratch", baseline, out, scratch[:SCRATCH-1], 3, b"", True),
            ("exact capacity", baseline, out[:120], scratch[:SCRATCH], *expected[0], False),
            ("absent next bytes ignored", ignored, out, scratch, *expected[0], False),
        ]
        vectors = [(label, data, out, scratch, code, result, False)
                   for (label, data), (code, result) in zip(cases, expected, strict=True)] + local
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend,
            ) as native:
                # One invocation performs every cryptographic and semantic step;
                # host batching does not orchestrate partial stage acceptance.
                for start in range(0, len(vectors), 4):
                    batch = vectors[start:start+4]
                    observed = native.call_many(
                        [("f0", [data, ob, work]) for _, data, ob, work, _, _, _ in batch],
                        timeout=55,
                    )
                    for got, (label, data, ob, work, code, result, untouched) in zip(
                        observed, batch, strict=True,
                    ):
                        with self.subTest(backend=backend, case=label):
                            self.assertEqual(got.require_returned().value, code)
                            self.assertEqual(got.arguments[:2], [data, result + ob[len(result):]])
                            self.assertEqual(got.arguments[2][SCRATCH:], work[SCRATCH:])
                            if untouched:
                                self.assertEqual(got.arguments[2], work)
                print(json.dumps({
                    "backend": backend, "artifact_sha256": native.artifact_sha256,
                    "actual_original_comparisons": len(cases), "local_abi_controls": len(local),
                    "status_counts": dict(Counter(code for code, _ in expected)),
                    "single_native_entry": True, "native_derived_committee_context_statement": True,
                }, sort_keys=True), flush=True)
