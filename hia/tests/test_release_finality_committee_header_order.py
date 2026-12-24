"""Single-call native load→committee-header order against retained public Rust."""
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bundle import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_load_order import LIMIT, PROFILE, frame
from hia.tests.test_release_finality_vote_transcript import (
    FIXTURE, LOCK, ORIGINAL, ROOT, WORKSPACE, build_original, run, sha,
)

SOURCE = ROOT / "hia/src/consensus/release_finality_committee_header_order.hepta"
REFERENCE = ROOT / "hia/tests/rust_release_finality_committee_header_order_reference.rs"
SCRATCH = 16568


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def corpus():
    b, m, c = (p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT))
    baseline = json.loads(m)

    def mutation(**fields):
        return canonical({**baseline, **fields})

    small = [frame(b, m, c), frame(b, m, b"[]")]
    for raw in (b"{}", b"[]", b"null", b"1.0", b'"other"'):
        small.append(frame(b, raw, c))
    for key in baseline:
        missing = {k: v for k, v in baseline.items() if k != key}
        small.extend((frame(b, canonical(missing), c),
                      frame(b, canonical({**missing, key + "_": baseline[key]}), c)))
    for field, values in (
        ("schema", ("trnm-release-committee-v2x", "trnm-release-committeex-v2", "", [], 1, None)),
        ("genesis", (None, [], 0, "A" * 64, "0" * 63, "0" * 65, "2" * 64)),
        ("epoch", (-1, True, None, 1.0, 0, 2**63-1, 2**63, 2**64-1)),
        ("fault_bound", (-1, True, None, 1.0, 0, 2**63-1, 2**63, 2**64-1)),
        ("quorum", (-1, True, None, 1.0, 0, 1, 2**63-1, 2**63, 2**64-1)),
        ("members", (None, [], {}, ["not-a-digest"])),
    ):
        small.extend(frame(b, mutation(**{field: value}), c) for value in values)
    for fields in (
        {"schema": "wrong", "genesis": False, "epoch": -1, "fault_bound": None, "quorum": 0},
        {"genesis": False, "epoch": -1, "fault_bound": None, "quorum": 0},
        {"epoch": -1, "fault_bound": None, "quorum": 0, "members": {}},
        {"fault_bound": None, "quorum": 0, "members": {}},
        {"quorum": 0, "members": {}},
    ):
        bad = mutation(**fields)
        small.extend((frame(b, bad, c), frame(b, bad, b"null "), frame(b"{", bad, b"")))
    # A shape-matching, noncanonical spelling is refused by the earlier load.
    small.extend((frame(b, m.replace(b"committee-v2", br"committee-\u00762"), c),
                  frame(b, m, b""), frame(b"{}", m, b"{")))
    huge = b'"' + b'x'*(LIMIT-2) + b'"'
    oversized = b'x'*(LIMIT+1)
    wrong = mutation(schema="wrong")
    wide = [frame(huge,m,c), frame(huge,huge,c), frame(b,wrong,oversized),
            frame(b"{",oversized,c), frame(oversized,wrong,c),
            frame(huge,wrong,b"{")]
    return small, wide


class ReleaseFinalityCommitteeHeaderOrderTests(unittest.TestCase):
    def test_canonical_load_and_original_committee_header_precedence(self):
        inputs = SOURCE, REFERENCE, ORIGINAL, LOCK, WORKSPACE, FIXTURE, COMMITTEE, CONTEXT
        frozen = tuple(map(sha, inputs))
        small, wide = corpus()
        with tempfile.TemporaryDirectory(prefix="trnm-finality-committee-header-") as folder:
            oracle, env, combined, dependencies = build_original(Path(folder), reference=REFERENCE)
            response = run([str(oracle)], env=env, timeout=60,
                           stdin="".join(raw.hex() + "\n" for raw in small + wide))
            self.assertFalse(response.stderr)
        expected = []
        for line in response.stdout.splitlines():
            stage, public, data = line.split()
            expected.append((int(stage), int(public), bytes.fromhex(data) if data != "-" else b""))
        self.assertEqual(len(expected), len(small)+len(wide))
        self.assertEqual({stage for stage, _, _ in expected}, {0, 16, 17, 23, 24, 25, 26})
        self.assertTrue(any(stage == 0 and public != 0 for stage, public, _ in expected))
        output, scratch = b"O"*67, b"W"*(SCRATCH+19)
        for backend in ("direct", "selfhost"):
            options = {"max_input_extent": PROFILE} if backend == "selfhost" else {}
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend, **options) as native:
                calls = []
                for start in range(0,len(small),16):
                    calls += native.call_many([("f0",[raw, output, scratch]) for raw in small[start:start+16]],
                                              timeout=60)
                cases = small
                if backend == "selfhost":
                    calls += [native.call("f0",[raw,output,scratch],timeout=60) for raw in wide]
                    cases = small + wide
                self.assertEqual(len(calls),len(cases))
                for i,(raw, call, (stage, public, data)) in enumerate(zip(cases,calls,expected)):
                    with self.subTest(backend=backend,index=i):
                        got = call.require_returned()
                        self.assertEqual(got.value,stage)
                        if stage:
                            self.assertEqual(got.value,public)
                        else:
                            self.assertEqual(len(data),56)
                        self.assertEqual(got.arguments[:2],[raw,data + output[len(data):]])
                        self.assertEqual(got.arguments[2][SCRATCH:],scratch[SCRATCH:])
                valid = small[0]
                for args,code in [
                    ([valid,output[:55],scratch],2), ([valid,output,scratch[:SCRATCH-1]],3),
                    ([valid[:-1],output,scratch],1), ([valid+b"x",output,scratch],1),
                    ([valid[:8]+struct.pack("<Q",(1<<64)-1)+valid[16:],output,scratch],1),
                ]:
                    got = native.call("f0",args).require_returned()
                    self.assertEqual((got.value,got.arguments),(code,args))
                print(json.dumps({"backend":backend,"artifact_sha256":native.artifact_sha256,
                                  "original_public_comparisons":len(calls),"abi_controls":5,
                                  "helper_success_is_not_committee_acceptance":True,
                                  "original_source":frozen[2],"oracle_adapter":frozen[1],
                                  "combined_source":combined,"dependencies":dependencies},
                                 sort_keys=True),flush=True)
        self.assertEqual(frozen,tuple(map(sha,inputs)))


if __name__ == "__main__":
    unittest.main()
