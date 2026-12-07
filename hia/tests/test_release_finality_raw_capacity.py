"""Original full-width signed bundles exercise both native partitions together."""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import COMMITTEE, CONTEXT
from hia.tests.test_release_finality_certificate import PHASES, REFERENCE, body_bytes
from hia.tests.test_release_finality_node_public import build_public_probe
from hia.tests.test_release_finality_public_result import SOURCE as RESULT
from hia.tests.test_release_finality_raw_capsule import CAPSULE, packet
from hia.tests.test_release_finality_raw_pipeline import canonical
from hia.tests.test_release_finality_raw_prepare import frame
from hia.tests.test_release_finality_vote_transcript import FIXTURE, build_original

MAX = (1 << 63) - 1


def canonical_id(obj):
    return hashlib.sha256(b"TRNM-RELEASE-FINALITY-V2\0" + canonical(obj)).hexdigest()


def roster(signer, env, body):
    challenge = (bytes([PHASES[body["phase"]]]) + body_bytes(body)).hex() + "\n"
    result = subprocess.run([str(signer), "--signed-test-roster"], input=challenge,
                            env=env, text=True, capture_output=True, check=True, timeout=30)
    if result.stderr:
        raise ValueError(result.stderr)
    records = sorted(tuple(line.split()) for line in result.stdout.splitlines())
    if len(records) != 32 or len({key for key, _ in records}) != 32:
        raise ValueError("Expected the maximum distinct original signing roster")
    return records


def vectors(signer, env):
    committee, context, bundle = (json.loads(x.read_bytes()) for x in (COMMITTEE, CONTEXT, FIXTURE))
    zero = "00"*32
    keys = roster(signer, env, {"phase": "commit", "view": 1, "context": zero, "value": zero})
    committee.update(epoch=MAX, members=[key for key, _ in keys], fault_bound=10, quorum=22)
    context.update(epoch=MAX, height=MAX-1, committee=canonical_id(committee))
    statement = {**bundle["statement"], "context": canonical_id(context), "retention_height": MAX,
                 "next_committee": "9b"*32}
    b = {"context": context, "statement": statement}
    for phase, view in [("availability", 0), ("commit", MAX)]:
        body = {"phase": phase, "view": view, "context": canonical_id(context), "value": canonical_id(statement)}
        signed = roster(signer, env, body)
        if [key for key, _ in signed] != committee["members"]:
            raise ValueError("Original signing roster varied between phases")
        b[phase] = {"body": body, "votes": [{"body": body, "signer": key, "signature": sig}
                                           for key, sig in signed]}
    threshold = deepcopy(b)
    threshold["availability"]["votes"] = b["availability"]["votes"][:22]
    threshold["commit"]["votes"] = b["commit"]["votes"][10:]
    short = deepcopy(threshold)
    short["commit"]["votes"].pop()
    duplicate = deepcopy(b)
    duplicate["commit"]["votes"][-1] = duplicate["commit"]["votes"][-2]
    corrupt = deepcopy(b)
    s = bytearray.fromhex(corrupt["commit"]["votes"][-1]["signature"])
    s[-1] ^= 128
    corrupt["commit"]["votes"][-1]["signature"] = s.hex()
    return [(canonical(raw), canonical(committee), canonical(context)) for raw in (
        b, threshold, short, duplicate, corrupt
    )]


class ReleaseFinalityRawCapacity(unittest.TestCase):
    def test_full_roster_and_two_signed_phases_against_original_public_api(self):
        with tempfile.TemporaryDirectory(prefix="trnm-fin-raw-capacity-") as d:
            directory = Path(d)
            probe, public_env, public_lib = build_public_probe(directory)
            sign_dir = directory / "signer"
            sign_dir.mkdir()
            signer, sign_env, _, _ = build_original(sign_dir, reference=REFERENCE)
            raw_vectors = vectors(signer, sign_env)
            max_raw = raw_vectors[0]
            self.assertEqual(tuple(map(len, max_raw)), (28278, 2328, 409))
            self.assertEqual(len(frame(*max_raw)), 31047)
            results = []
            for i, t in enumerate(raw_vectors):
                files = []
                for j, raw in enumerate(t):
                    name = directory / f"{i}-{j}.json"
                    name.write_bytes(raw)
                    files.append(str(name))
                out = subprocess.run([str(probe), *files], env=public_env, capture_output=True, timeout=30)
                results.append(out)
            self.assertEqual([r.returncode for r in results], [0, 0, 21, 21, 21], [r.stderr for r in results])
            self.assertEqual([r.stderr for r in results], [b"", b"", b"Vote\n", b"Vote\n", b"Signature\n"])
            self.assertEqual([struct.unpack_from("<QQQ", r.stdout, 32) for r in results[:2]],
                             [(MAX, 32, 32), (MAX, 22, 22)])
            self.assertEqual([len(r.stdout) for r in results], [402, 402, 0, 0, 0])
        for backend in ("selfhost", "direct"):
            with self.subTest(backend=backend), ExitStack() as stack:
                capsule, result = [stack.enter_context(NativeModule(src, byte_exports=("f0",), backend=backend))
                                   for src in (CAPSULE, RESULT)]
                work, capsule_area, public_area = b"W"*140800, b"C"*16384, b"P"*410
                for raw, original in zip(raw_vectors, results, strict=True):
                    fr = frame(*raw)
                    prep = capsule.call("f0", [fr, capsule_area, work]).require_returned()
                    self.assertEqual(prep.arguments[0], fr)
                    if prep.value:
                        self.assertNotEqual(original.returncode, 0)
                        self.assertEqual(prep.arguments[1], capsule_area)
                        continue
                    framed, used = packet(prep)
                    self.assertEqual(prep.arguments[1][used:], capsule_area[used:])
                    final = result.call("f0", [framed, public_area, work]).require_returned()
                    self.assertEqual(final.value == 0, original.returncode == 0)
                    self.assertEqual(final.arguments[1], original.stdout + public_area[len(original.stdout):])
                print(json.dumps({"backend": backend, "original_artifact": public_lib,
                                  "full_votes_per_phase": 32, "paired_cases": len(raw_vectors),
                                  "maximum_commit_view": MAX}, sort_keys=True), flush=True)
