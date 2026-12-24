"""Original chain fixture through the complete native typed committee/pair test."""
from contextlib import ExitStack
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_release_finality_bindings import (
    COMMITTEE, CONTEXT, SCRATCH as BINDINGS_SCRATCH, SOURCE as BINDINGS, frame as binding_frame,
)
from hia.tests.test_release_finality_certificate import (
    SOURCE as CERTIFICATE, SCRATCH as CERTIFICATE_SCRATCH, frame as certificate_frame,
)
from hia.tests.test_release_finality_committee_identity import SOURCE as IDENTITY, frame as identity_frame
from hia.tests.test_release_finality_committee_keys import SOURCE as KEYS, SCRATCH as KEY_SCRATCH
from hia.tests.test_release_finality_native_orchestration import ORIGINAL_ORCHESTRATION_ADAPTER
from hia.tests.test_release_finality_vote_transcript import FIXTURE, LOCK, ORIGINAL, build_original, run, sha


class ReleaseFinalityCommitteePipelineTests(unittest.TestCase):
    def test_original_typed_bundle_and_native_derived_committee_pin(self):
        frozen = COMMITTEE, CONTEXT, FIXTURE, LOCK, ORIGINAL
        pinned = tuple(map(sha, frozen))
        committee, context, bundle = (json.loads(p.read_bytes()) for p in frozen[:3])
        with tempfile.TemporaryDirectory(prefix="trillionnium-committee-typed-") as temp:
            root = Path(temp)
            helper = root / "original.rs"
            helper.write_bytes(ORIGINAL_ORCHESTRATION_ADAPTER)
            oracle, env, _, _ = build_original(root, reference=helper)
            actual = run([str(oracle), str(COMMITTEE), str(CONTEXT), str(FIXTURE)],
                         env=env, timeout=30)
        self.assertFalse(actual.stderr)
        status, statement_id, view, availability_count, commit_count = actual.stdout.strip().split()
        self.assertEqual(status, "ok")
        roster = committee["members"]
        raw_keys = b"".join(bytes.fromhex(key) for key in roster)
        typed_committee = identity_frame(
            committee["epoch"], committee["fault_bound"], committee["quorum"], committee["genesis"], roster)
        self.assertEqual(typed_committee[64:], raw_keys)
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), ExitStack() as entered:
                keys, identity, binding, certificate = [
                    entered.enter_context(NativeModule(source, byte_exports=("f0",), backend=backend))
                    for source in (KEYS, IDENTITY, BINDINGS, CERTIFICATE)
                ]
                admitted = keys.call("f0", [raw_keys, b"unused", bytes(KEY_SCRATCH)]).require_returned()
                self.assertEqual((admitted.value, admitted.arguments[:2]), (0, [raw_keys, b"unused"]))
                # Use only the exact roster bytes passed through the key gate.
                same_roster = typed_committee[:64] + admitted.arguments[0]
                canonical = identity.call("f0", [same_roster, bytes(32), bytes(4096)]).require_returned()
                self.assertEqual(canonical.value, 0)
                native_committee = canonical.arguments[1]
                self.assertEqual(native_committee, bytes.fromhex(context["committee"]))
                for corrupted in (False, True):
                    pin = native_committee if not corrupted else bytes([native_committee[0]^1])+native_committee[1:]
                    bound = binding_frame(committee, context, bundle["context"], bundle["statement"], committee_id=pin)
                    checked = binding.call("f0", [bound, b"o"*64, bytes(BINDINGS_SCRATCH)]).require_returned()
                    if corrupted:
                        self.assertNotEqual(checked.value, 0)
                        self.assertEqual(checked.arguments[1], b"o"*64)
                        continue
                    self.assertEqual(checked.value, 0)
                    native_context, native_statement = checked.arguments[1][:32].hex(), checked.arguments[1][32:].hex()
                    self.assertEqual(native_statement, statement_id)
                    for phase, original in (("availability", (0, int(availability_count))),
                                            ("commit", (int(view), int(commit_count)))):
                        part = bundle[phase]
                        request = certificate_frame(part["body"], part["votes"], roster, committee["quorum"],
                                                    expected_phase=phase, context=native_context, value=native_statement)
                        done = certificate.call("f0", [request, bytes(16), bytes(CERTIFICATE_SCRATCH)]).require_returned()
                        self.assertEqual((done.value, done.arguments[1]), (0, struct.pack("<QQ", *original)))
        self.assertEqual(tuple(map(sha, frozen)), pinned)
