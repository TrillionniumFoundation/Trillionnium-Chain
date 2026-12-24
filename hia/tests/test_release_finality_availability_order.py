"""Native availability signature refusal must not wait for commit projection."""
from contextlib import ExitStack
import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.platform.release_finality_availability_shadow.build import ENTRY, LinkedAvailability
from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_node_public import build_public_probe
from hia.tests.test_release_finality_raw_pipeline import canonical
from hia.tests.test_release_finality_raw_prepare import PREPARE, frame
from hia.tests.test_release_finality_vote_transcript import FIXTURE

BAD_SIGNATURE, UNKNOWN, CANONICAL, PREFIX = 19, 3, 2, 0


def break_sig(bundle, phase):
    value = copy.deepcopy(bundle)
    sig = bytearray.fromhex(value[phase]["votes"][0]["signature"])
    sig[-1] ^= 128
    value[phase]["votes"][0]["signature"] = sig.hex()
    return value


class ReleaseFinalityAvailabilityOrderTests(unittest.TestCase):
    def test_linked_original_signature_precedes_semantically_malformed_commit(self):
        b, m, c = [p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT)]
        v = json.loads(b)
        bad_availability = break_sig(v,"availability")
        good_av_bad_commit = {**v,"commit":{**v["commit"],"votes":None}}
        both = {**bad_availability,"commit":good_av_bad_commit["commit"]}
        early_wrong = {**bad_availability,"commit":{**v["commit"],"body":{}}}
        impossible_split = {**bad_availability,"commit":None}
        earlier_shape = copy.deepcopy(both)
        del earlier_shape["availability"]["votes"][0]["signer"]
        cases = [
            (b, "Verified", PREFIX),
            (canonical(bad_availability), "Signature", BAD_SIGNATURE),
            (canonical(good_av_bad_commit), "Vote", PREFIX),
            (canonical(both), "Signature", BAD_SIGNATURE),
            (canonical(early_wrong), "Signature", BAD_SIGNATURE),
            (canonical(impossible_split), "Signature", UNKNOWN),
            (canonical(earlier_shape), "Shape", UNKNOWN),
            (canonical(break_sig(v,"commit")), "Signature", PREFIX),
            (canonical(both)+b"\n", "Canonical", CANONICAL),
        ]
        with tempfile.TemporaryDirectory(prefix="trnm-availability-order-oracle-") as tmp:
            root = Path(tmp)
            probe, env, original = build_public_probe(root)
            path = root/"bundle.json"
            for raw, error, _ in cases:
                path.write_bytes(raw)
                got = subprocess.run([str(probe),str(path),str(COMMITTEE),str(CONTEXT)],
                                     env=env, timeout=30, capture_output=True, check=False)
                self.assertIn(got.returncode, (0,21))
                observed = "Verified" if got.returncode == 0 else got.stderr.decode().strip()
                self.assertEqual(observed, error)

        queries = [(frame(raw,m,c), expected) for raw,_,expected in cases]
        for backend in ("direct","selfhost"):
            with self.subTest(backend=backend), ExitStack() as stack:
                owner = stack.enter_context(LinkedAvailability(backend))
                existing = stack.enter_context(NativeModule(PREPARE, backend=backend, byte_exports=("f0",)))
                o, w = b"O"*13000, b"W"*140800
                for index in (3,4):
                    packed, _ = queries[index]
                    prior = existing.call("f0", [packed,o,w]).require_returned()
                    self.assertNotEqual(prior.value, 0)
                    self.assertEqual(prior.arguments[1], o)
                guard = b"O"*13
                complete = owner.call_many(
                    [(ENTRY, [q,guard]) for q,_ in queries]+[(ENTRY,[queries[0][0][:-1],guard])])
                expected = queries + [(queries[0][0][:-1],4)]
                for (q,status), call in zip(expected,complete,strict=True):
                    call.require_returned()
                    self.assertEqual(call.arguments, [q,guard])
                    self.assertEqual(call.value,status)
                print(json.dumps({"backend":backend, "artifact_sha256":owner.artifact_sha256,
                                  "original_node":original, "actual_original_cases":len(cases),
                                  "native_units":owner.receipt["units"],
                                  "external":owner.receipt["dynamic"]["unresolved_imports"]},
                                 sort_keys=True), flush=True)
