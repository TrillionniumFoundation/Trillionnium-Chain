"""Run the retained Node and B60 in one actual linked Rust executable."""
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from hia.platform.release_finality_raw_shadow.build import ADAPTER, SOURCE, build_shadow_object, read_linked
from hia.tests.test_release_finality_load_order import LIMIT
from hia.tests.test_release_finality_node_public import build_public_probe
from hia.tests.test_release_finality_public_raw_order import REFERENCE
from hia.tests.test_release_finality_bundle import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_committee_header_order import canonical
from hia.tests.test_release_finality_vote_transcript import FIXTURE, LOCK, ORIGINAL, build_original, run, sha

# This is a receiver-side test-policy selection, never read from bundle fields or
# emitted native/Rust output. 0x08 is the predeclared synthetic transition ID.
TRUSTED_TRANSITION = b"\1" + (8).to_bytes(32, "big")
MISMATCH = b"\1" + (9).to_bytes(32, "big")
NO_TRANSITION = b"\0"


class ReleaseFinalityRawShadowTests(unittest.TestCase):
    def test_actual_locked_node_and_both_native_backends_with_receiver_pin(self):
        files = (ADAPTER, SOURCE, REFERENCE, ORIGINAL, LOCK, FIXTURE, COMMITTEE, CONTEXT)
        before = tuple(map(sha, files))
        b, m, c = (p.read_bytes() for p in (FIXTURE, COMMITTEE, CONTEXT))
        value = json.loads(b)
        broken = json.loads(b)
        broken["commit"]["votes"][-1]["signature"] = None
        malformed = canonical({**value, "availability": None, "commit": None})
        b_wrong_stmt = canonical({**value, "statement": {**value["statement"], "context": "00"*32}})

        with tempfile.TemporaryDirectory(prefix="trnm-original-raw-finality-shadow-") as tmp:
            root = Path(tmp)
            original_dir = root/"original"
            original_dir.mkdir()
            generator, gen_env, _, _ = build_original(original_dir, reference=REFERENCE)
            generated = run([str(generator),"--generated-upper"], env=gen_env, timeout=60)
            self.assertFalse(generated.stderr)
            signed = tuple(bytes.fromhex(x) for x in generated.stdout.splitlines())
            self.assertEqual(len(signed), 3)

            # expected Node error word and independent receiver policy code.
            triples = (
                ("retained", (b,m,c), NO_TRANSITION, 0, 0),
                ("retained wrong pin", (b,m,c), TRUSTED_TRANSITION, 0, 1),
                ("signed transition", signed, TRUSTED_TRANSITION, 0, 0),
                ("same signed transition conflicting pin", signed, MISMATCH, 0, 1),
                ("same signed transition without pin", signed, NO_TRANSITION, 0, 1),
                ("retained late signature", (canonical(broken),m,c), NO_TRANSITION, 22, 2),
                ("noncanonical earlier than signatures", (b+b"\n",m,c), NO_TRANSITION, 24, 2),
                ("wrong trusted context", (b,m,canonical({**json.loads(c),"height":2})), NO_TRANSITION, 18, 2),
                ("early committee error", (malformed,canonical({**json.loads(m),"quorum":2}),c), NO_TRANSITION,17,2),
                ("statement before certificates", (b_wrong_stmt,m,c), TRUSTED_TRANSITION, 19, 2),
                ("size before later evidence", (b"x"*(LIMIT+1),m,c), TRUSTED_TRANSITION, 23, 2),
            )
            observed = {}
            for backend in ("direct","selfhost"):
                directory = root/backend
                directory.mkdir()
                native, receipt = build_shadow_object(directory, backend)
                exe, env, node = build_public_probe(directory, adapter_source=ADAPTER.read_text(),
                                                    native_object=native)
                linked = read_linked(exe, native)
                self.assertTrue(linked["exact_native_instructions"])
                self.assertTrue(linked["exact_call_targets"])
                captured = (sha(exe), sha(native))
                bundle, committee, context, pin = (directory/name for name in ("bundle","committee","context","pin"))
                for label, (bx,mx,cx), px, expected, policy in triples:
                    for path,data in zip((bundle,committee,context,pin),(bx,mx,cx,px),strict=True):
                        path.write_bytes(data)
                    with self.subTest(backend=backend, label=label):
                        response = subprocess.run([str(exe), str(bundle), str(committee), str(context), str(pin)],
                                                  env=env, capture_output=True, check=False, timeout=60)
                        self.assertFalse(response.stderr)
                        original_status,native_status,matched_pin,parity = struct.unpack("<IQBB",response.stdout[:14])
                        facts = response.stdout[14:]
                        if backend == "direct" and label.startswith("size"):
                            # Same bytes reach Rust and the capped ABI. Never coerce
                            # the actual Direct high-word refusal to a Node verdict.
                            self.assertEqual((response.returncode,original_status,native_status,matched_pin,parity,facts),
                                             (1,23,1<<32,2,0,b""))
                            continue
                        self.assertEqual((response.returncode,original_status,native_status,matched_pin,parity),
                                         (0,expected,expected,policy,1))
                        self.assertEqual(len(facts),402 if expected==policy==0 else 0)
                        if label=="signed transition":
                            self.assertEqual(facts[201:202]+facts[370:402],TRUSTED_TRANSITION)
                        if backend == "direct":
                            observed[label]=facts
                        elif label in observed:
                            self.assertEqual(facts,observed[label])
                pin.write_bytes(b"\x01")
                invalid = subprocess.run([str(exe), str(bundle), str(committee), str(context), str(pin)],
                                         env=env, capture_output=True, check=False, timeout=60)
                self.assertNotEqual(invalid.returncode,0)
                self.assertEqual(invalid.stdout,b"")
                self.assertIn(b"invalid test receiver pin",invalid.stderr)
                self.assertEqual(captured,(sha(exe),sha(native)))
                print(json.dumps({"backend":backend,"node_rlib_sha256":node,
                                  "native_object_sha256":receipt["artifact_sha256"],
                                  "linked_executable_sha256":captured[0],"readback":linked,
                                  "exact_parity_cases":len(triples)-(backend=="direct"),
                                  "abi_refusal_cases":int(backend=="direct"),
                                  "malformed_pin_refusals":1,"production_authority":False},
                                 sort_keys=True),flush=True)
        self.assertEqual(before,tuple(map(sha,files)))


if __name__ == "__main__":
    unittest.main()
