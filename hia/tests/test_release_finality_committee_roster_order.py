"""Native committee load, member order and quorum against the original verifier."""
import json
from pathlib import Path
import random
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bundle import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_committee_header_order import canonical
from hia.tests.test_release_finality_load_order import LIMIT, PROFILE, frame
from hia.tests.test_release_finality_vote_transcript import (
    FIXTURE, LOCK, ORIGINAL, ROOT, WORKSPACE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_committee_roster_order.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_committee_roster_order_reference.rs"
SCRATCH = 17088


def corpus(keys):
    b, m, c = (p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT))
    base = json.loads(m)
    small = []

    def add(name, m_bytes, code=None, bundle=b, context=c):
        small.append((name, frame(bundle, m_bytes, context), code))

    def row(members, fault=0, q=None, **fields):
        return canonical({**base, "members": members, "fault_bound": fault,
                          "quorum": max(1, len(members)) if q is None else q, **fields})

    add("original public accepted", m, 0)
    add("committee accepted before wrong context shape", m, 0, context=b"{}")
    for n in (1, 2, 3, 4, 8, 16, 22, 31, 32):
        add(f"sorted real keys, {n}", row(keys[:n]), 0)
    for i, a in enumerate((None, {}, "", [], 0)):
        add(f"members not a populated array, {i}", row(a, q=1), 17)
    add("33 valid members", row(keys), 17)
    broken = (None, False, [], {"nested": [1, 2]}, 0, "x", "0"*63, "0"*65, "A"*64)
    for i, member in enumerate(broken):
        add(f"first digest rejects, {i}", row([member, keys[1]]), 26)
        add(f"second digest rejects, {i}", row([keys[0], member]), 26)
    add("count masks earlier digest", row(["bad"] + keys[:32]), 17)
    add("32 count lets earlier digest surface", row(["bad"] + keys[:31]), 26)

    weak = "00"*32
    p = (1 << 255) - 19
    for i, key in enumerate((weak, "01"+"00"*31, (p).to_bytes(32,"little").hex(),
                             (p|(1<<255)).to_bytes(32,"little").hex(), "ff"*32)):
        add(f"compressed-key original outcome, {i}", row([key]))
    add("weak key before bad later digest", row([weak, "bad"]), 17)
    add("bad digest before weak later key", row(["bad", weak]), 26)
    add("strict order before bad later digest", row([keys[1], keys[0], "bad"]), 17)
    add("repeat before bad later digest", row([keys[0], keys[0], "bad"]), 17)
    add("digest before later order or policy", row([keys[1], "bad", keys[0]], fault=10, q=1), 26)
    add("bad digest precedes impossible policy", row([keys[0], "bad"], fault=2**63-1, q=2**63-1), 26)
    add("original load before roster", m, 24, context=b"null ")
    add("schema before roster", row(["bad"], schema="wrong"), 17)
    add("integer before roster", row(["bad"], q=0), 16)
    add("genesis digest before roster", row([], genesis="bad"), 26)
    add("shape before roster", b"{}", 25)

    # Exact inequalities, not an approximation to 2f+1.
    for n, fault, q, code in [
        (4, 1, 3, 0), (4, 1, 2, 17), (4, 1, 4, 17), (3, 1, 2, 17),
        (32, 10, 22, 0), (32, 10, 21, 17), (32, 10, 23, 17), (32, 11, 22, 17),
        (32, 0, 2**63-1, 17), (32, 2**63-1, 22, 17),
        (4, 2**63, 3, 16), (4, 1, 2**63, 16),
    ]:
        add(f"quorum boundary {n}/{fault}/{q}", row(keys[:n], fault=fault, q=q), code)
    rng = random.Random(0x52434D31)
    for i in range(32):
        add(f"fixed varied compressed key, {i}", row([rng.randbytes(32).hex()]))
    max_document = b'"' + b'x'*(LIMIT-2) + b'"'
    wide = [
        ("large bundle permits later roster error", frame(max_document, row(["bad"]), c), 26),
        ("large context load error masks roster", frame(b, row(["bad"]), b"x"*(LIMIT+1)), 23),
    ]
    return small, wide


class ReleaseFinalityCommitteeRosterOrderTests(unittest.TestCase):
    def test_ordered_roster_and_quorum_against_original_rust(self):
        inputs = SOURCE, REFERENCE, ORIGINAL, WORKSPACE, LOCK, FIXTURE, COMMITTEE, CONTEXT
        frozen = tuple(map(sha, inputs))
        with tempfile.TemporaryDirectory(prefix="trnm-finality-committee-roster-") as folder:
            oracle, env, combined, deps = build_original(Path(folder), reference=REFERENCE)
            key_run = run([str(oracle), "--keys"], env=env, timeout=20)
            self.assertFalse(key_run.stderr)
            keys = sorted(key_run.stdout.splitlines())
            self.assertEqual(len(keys), 33)
            self.assertEqual(len(set(keys)), 33)
            small, wide = corpus(keys)
            response = run([str(oracle)], env=env, timeout=60,
                           stdin="".join(raw.hex() + "\n" for _, raw, _ in small + wide))
            self.assertFalse(response.stderr)
        expected = []
        for line in response.stdout.splitlines():
            stage, public, data = line.split()
            expected.append((int(stage), int(public), bytes.fromhex(data) if data != "-" else b""))
        self.assertEqual(len(expected), len(small)+len(wide))
        self.assertEqual({stage for stage, _, _ in expected}, {0, 16, 17, 23, 24, 25, 26})
        self.assertEqual(expected[0][:2], (0, 0))
        self.assertEqual(expected[1][:2], (0, 25))
        for (label, _, expected_code), (stage, _, _) in zip(small+wide,expected,strict=True):
            if expected_code is not None:
                self.assertEqual(stage, expected_code, label)

        output, scratch = b"O"*77, b"W"*(SCRATCH+19)
        for backend in ("direct", "selfhost"):
            options = {"max_input_extent": PROFILE} if backend == "selfhost" else {}
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend, **options) as native:
                calls = []
                for start in range(0, len(small), 8):
                    calls += native.call_many([("f0", [raw, output, scratch])
                                              for _, raw, _ in small[start:start+8]], timeout=60)
                cases = small
                if backend == "selfhost":
                    calls += [native.call("f0", [raw, output, scratch], timeout=60)
                              for _, raw, _ in wide]
                    cases = small + wide
                self.assertEqual(len(calls), len(cases))
                for (label, raw, _), call, (stage, public, data) in zip(cases, calls, expected):
                    with self.subTest(backend=backend, label=label):
                        got = call.require_returned()
                        self.assertEqual(got.value, stage)
                        if stage:
                            self.assertEqual(got.value, public)
                        else:
                            self.assertEqual(len(data), 64)
                        self.assertEqual(got.arguments[:2], [raw, data+output[len(data):]])
                        self.assertEqual(got.arguments[2][SCRATCH:], scratch[SCRATCH:])
                valid = small[0][1]
                for args, code in [
                    ([valid, output[:63], scratch], 2), ([valid, output, scratch[:SCRATCH-1]], 3),
                    ([valid[:-1], output, scratch], 1), ([valid+b"x", output, scratch], 1),
                    ([valid[:16]+struct.pack("<Q",(1<<64)-1)+valid[24:], output, scratch], 1),
                ]:
                    got = native.call("f0", args).require_returned()
                    self.assertEqual((got.value, got.arguments), (code, args))
                print(json.dumps({"backend": backend, "artifact_sha256": native.artifact_sha256,
                                  "original_public_comparisons": len(calls), "abi_controls": 5,
                                  "committee_validity_is_not_certificate_acceptance": True,
                                  "original_source": frozen[2], "oracle_adapter": frozen[1],
                                  "combined_source": combined, "dependencies": deps},
                                 sort_keys=True), flush=True)
        self.assertEqual(frozen, tuple(map(sha, inputs)))


if __name__ == "__main__":
    unittest.main()
