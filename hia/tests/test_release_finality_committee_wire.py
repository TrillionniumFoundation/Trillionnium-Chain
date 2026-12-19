"""One native raw JSON call owns committee parsing, key checks and identity."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_committee import (
    COMMITTEE, SCRATCH, corpus as typed_corpus,
)
from hia.tests.test_release_finality_vote_transcript import (
    ROOT, ORIGINAL, LOCK, WORKSPACE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_committee_wire.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_committee_wire_reference.rs"
PARSER = ROOT / "hia/src/consensus/release_finality_committee_json.hepta"
TYPED = ROOT / "hia/src/consensus/release_finality_committee.hepta"
LIMIT = 2_097_152


def canonical(value):
    # Test-input construction only. The native entry receives these raw bytes;
    # no Python object, acceptance result or precomputed identity reaches it.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def committee_from_frame(raw):
    epoch, fault, quorum = struct.unpack_from("<QQQ", raw, 48)
    return {
        "schema": ("trnm-release-committee-v2" if struct.unpack_from("<Q", raw, 8)[0]
                   else "incorrect-release-committee-v2"),
        "genesis": raw[16:48].hex(), "epoch": epoch, "fault_bound": fault,
        "quorum": quorum,
        "members": [raw[i:i+32].hex() for i in range(72, len(raw), 32)],
    }


def corpus(committee, keys):
    baseline = COMMITTEE.read_bytes()
    yield "original raw signed-fixture committee", baseline
    for label, typed in typed_corpus(committee, keys):
        yield ("typed semantic corpus as raw", label), canonical(committee_from_frame(typed))
    for root in (None, True, False, 0, 1.0, "committee", [], {}):
        yield ("wrong JSON root", root), canonical(root)
    for field in committee:
        yield ("missing field", field), canonical({k: v for k, v in committee.items() if k != field})
        for value in (None, False, -1, [], {}, 1.5):
            yield ("wrong field type", field, value), canonical({**committee, field: value})
    for field in ("unexpected", "a", "schema_version"):
        yield ("extra field", field), canonical({**committee, field: 1})
    for field in ("genesis", "schema"):
        for value in ("", "x", "é", "a\nb", "a\x00b", 'a"b', "a\\b"):
            yield ("string admission", field, value), canonical({**committee, field: value})
    for value in ("A"*64, "ab"*31, "ab"*33, "gg"*32):
        yield ("genesis encoding", value), canonical({**committee, "genesis": value})
        yield ("member encoding", value), canonical({**committee, "members": [value]})
    for value in (None, True, 1, [], {}, "é"*64):
        yield ("member type", value), canonical({**committee, "members": [value]})
    for field in ("epoch", "fault_bound", "quorum"):
        before = ('"' + field + '":' + str(committee[field])).encode()
        for number in (b"-0", b"-1", b"+0", b"00", b"01", b"1.0", b"1e0", b"1E+0",
                       b"1e-0", b"9223372036854775808", b"18446744073709551615",
                       b"18446744073709551616", b"9"*100, b"null", b"true", b'"1"'):
            yield ("numeric lexical form", field, number.decode()), baseline.replace(
                before, ('"'+field+'":').encode()+number, 1)
    yield "unsorted field order", baseline.replace(b'{"epoch":0,"fault_bound":1',
                                                   b'{"fault_bound":1,"epoch":0', 1)
    yield "duplicate identical field", baseline.replace(b'{"epoch":0', b'{"epoch":0,"epoch":0', 1)
    yield "duplicate changed field", baseline.replace(b'{"epoch":0', b'{"epoch":9,"epoch":0', 1)
    yield "escaped field name", baseline.replace(b'"epoch"', b'"\\u0065poch"', 1)
    yield "escaped schema value", baseline.replace(b'"trnm-release', b'"\\u0074rnm-release', 1)
    yield "escaped hex digest", baseline.replace(b'"genesis":"a', b'"genesis":"\\u0061', 1)
    yield "trailing array comma", baseline.replace(b'],"quorum":', b',],"quorum":', 1)
    yield "trailing object comma", baseline[:-1]+b",}"
    for prefix in (b" ", b"\n", b"\r\n", b"\t", b"\xef\xbb\xbf", b"\xff"):
        yield ("prefix", prefix.hex()), prefix+baseline
    for suffix in (b" ", b"\n", b"\t", b"\x00", b"{}", b"[]", b"true", b"\xff"):
        yield ("suffix", suffix.hex()), baseline+suffix
    for at in range(len(baseline)):
        yield ("every truncation", at), baseline[:at]
    for at in range(len(baseline)+1):
        yield ("space at every position", at), baseline[:at]+b" "+baseline[at:]


class ReleaseFinalityCommitteeWireTests(unittest.TestCase):
    def test_raw_acceptance_identity_and_refusals_match_original_on_both_emitters(self):
        paths = (SOURCE, REFERENCE, PARSER, TYPED, ORIGINAL, LOCK, WORKSPACE, COMMITTEE)
        before = tuple(map(sha, paths))
        committee = json.loads(COMMITTEE.read_bytes())
        with tempfile.TemporaryDirectory(prefix="trnm-raw-committee-reference-") as temp:
            oracle, env, combined, dependencies = build_original(Path(temp), reference=REFERENCE)
            key_run = run([str(oracle), "--keys"], env=env, timeout=20)
            self.assertFalse(key_run.stderr)
            keys = sorted(key_run.stdout.splitlines())
            self.assertEqual(len(keys), 33)
            cases = list(corpus(committee, keys))
            ref = run([str(oracle)], env=env, timeout=50,
                      stdin="".join(raw.hex()+"\n" for _, raw in cases))
            self.assertFalse(ref.stderr)
            expected = []
            original_errors = Counter()
            for line in ref.stdout.splitlines():
                status, data = line.split()
                if status == "0":
                    decoded = bytes.fromhex(data)
                    self.assertEqual(len(decoded), 88)
                    expected.append(decoded)
                else:
                    self.assertEqual(status, "reject")
                    original_errors[data] += 1
                    expected.append(None)
            self.assertEqual(len(expected), len(cases))
            self.assertTrue({"Canonical", "Shape", "Integer", "Digest", "Committee"}
                            <= set(original_errors))
            self.assertIsNotNone(expected[0])
            # The raw 2 MiB admission boundary is separate from the grammar's
            # much smaller largest valid committee and is exercised unchanged.
            broad = [COMMITTEE.read_bytes()+b" "*(LIMIT-len(COMMITTEE.read_bytes())),
                     b" "*(LIMIT+1)]
            wide_ref = run([str(oracle)], env=env, timeout=20,
                           stdin="".join(raw.hex()+"\n" for raw in broad))
            self.assertEqual(wide_ref.stdout.splitlines(), ["reject Canonical", "reject Size"])
            print(json.dumps({
                "source_sha256": before[0], "adapter_source_sha256": before[1],
                "parser_source_sha256": before[2], "typed_source_sha256": before[3],
                "original_source_sha256": before[4], "cargo_lock_sha256": before[5],
                "combined_source_sha256": combined, "dependency_artifact_sha256": dependencies,
                "oracle_binary_sha256": sha(oracle),
                "oracle_stdout_sha256": hashlib.sha256(ref.stdout.encode()).hexdigest(),
                "original_error_counts": dict(original_errors),
                "wide_oracle_stdout_sha256": hashlib.sha256(wide_ref.stdout.encode()).hexdigest(),
            }, sort_keys=True), flush=True)
        self.assertEqual(before, tuple(map(sha, paths)))
        out, scratch = b"O"*101, b"S"*SCRATCH+b"\x7f"*13
        baseline = cases[0][1]
        local = [
            (baseline, out[:87], scratch, 2, None),
            (baseline, out, scratch[:SCRATCH-1], 3, None),
            (baseline, out[:88], scratch[:SCRATCH], 0, expected[0]),
            (b"", b"", b"", 1, None),
        ]
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend
            ) as native:
                statuses = Counter()
                for start in range(0, len(cases), 16):
                    batch = cases[start:start+16]
                    observed = native.call_many([
                        ("f0", [raw, out, scratch]) for _, raw in batch
                    ], timeout=60)
                    for actual, (label, raw), wanted in zip(
                        observed, batch, expected[start:start+16], strict=True
                    ):
                        with self.subTest(backend=backend, case=label):
                            code = actual.require_returned().value
                            statuses[code] += 1
                            self.assertIn(code, (0, 1, 16, 17))
                            self.assertEqual(code == 0, wanted is not None)
                            self.assertEqual(actual.arguments[:2], [
                                raw, (wanted+out[88:]) if wanted is not None else out,
                            ])
                            self.assertEqual(actual.arguments[2][SCRATCH:], scratch[SCRATCH:])
                            if code == 1:
                                self.assertEqual(actual.arguments[2], scratch)
                local_observed = native.call_many([
                    ("f0", [raw, dst, work]) for raw, dst, work, _, _ in local
                ], timeout=30)
                for actual, (raw, dst, work, code, wanted) in zip(local_observed, local, strict=True):
                    self.assertEqual(actual.require_returned().value, code)
                    self.assertEqual(actual.arguments[:2], [raw, wanted if wanted is not None else dst])
                    if code:
                        self.assertEqual(actual.arguments[2], work)
                print(json.dumps({
                    "backend": backend, "artifact_sha256": native.artifact_sha256,
                    "actual_original_comparisons": len(cases), "local_abi_controls": len(local),
                    "native_status_counts": dict(statuses),
                }, sort_keys=True), flush=True)
        with NativeModule(SOURCE, byte_exports=("f0",), backend="selfhost",
                          max_input_extent=LIMIT+1) as native:
            for raw in broad:
                got = native.call("f0", [raw, out, scratch], timeout=30).require_returned()
                self.assertEqual(got.value, 1)
                self.assertEqual(got.arguments, [raw, out, scratch])
            print(json.dumps({"wide_input_native_controls": len(broad),
                              "artifact_sha256": native.artifact_sha256}, sort_keys=True), flush=True)
