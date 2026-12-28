"""Local immutable-object and exact profile controls; native interoperability is separate."""

import os
import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest

from checkpoint_transport import (
    ImmutableObjects, ZERO, canonical, checkpoint_bytes, decode, decode_checkpoint, identity,
)


def original_v1_transport():
    source = Path(__file__).resolve().parent / "durable_owner_evidence/run_002/checkpoint_transport.py.source"
    if hashlib.sha256(source.read_bytes()).hexdigest() != "54f79e2cf54d424b914dacc81fc08dcd02dc0235930a3fb24ee1d14701bdeb02":
        raise ValueError("original v1 transport source changed")
    return runpy.run_path(str(source))


class ObjectAndProfileTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="tul-objects-")
        self.path = Path(self.temporary.name)
        self.objects = ImmutableObjects(self.path)

    def tearDown(self):
        self.objects.close()
        self.temporary.cleanup()

    def test_objects_survive_reopen_and_repeat_without_replacement(self):
        value = {"candidate": identity("full-candidate"), "attempts": [1, 2], "authorized": False}
        key = self.objects.put(value)
        before = os.stat(self.path / (key + ".json"))
        self.assertEqual(self.objects.put(value), key)
        after = os.stat(self.path / (key + ".json"))
        self.assertEqual((before.st_dev, before.st_ino), (after.st_dev, after.st_ino))
        self.objects.close()
        self.objects = ImmutableObjects(self.path)
        self.assertEqual(self.objects.get(key), value)
        self.assertEqual(set(self.path.iterdir()), {self.path / (key + ".json"), self.path / ".materialize.lock"})

    def test_materialization_capacity_counts_orphans_and_allows_exact_reuse(self):
        self.objects.close()
        self.objects = ImmutableObjects(self.path, maximum_bytes=64)
        key = self.objects.put({"spent": 1})
        (self.path / ".pending-interrupted-write").write_bytes(bytes(60))
        with self.assertRaisesRegex(ValueError, "capacity exhausted"):
            self.objects.put({"spent": 2})
        self.assertEqual(self.objects.put({"spent": 1}), key)

    def test_missing_or_changed_object_is_not_an_empty_state(self):
        key = self.objects.put({"spent": 7})
        (self.path / (key + ".json")).write_bytes(canonical({"spent": 0}))
        with self.assertRaisesRegex(ValueError, "identity differs"):
            self.objects.get(key)
        with self.assertRaisesRegex(ValueError, "identity differs"):
            self.objects.put({"spent": 7})
        (self.path / (key + ".json")).unlink()
        with self.assertRaises(FileNotFoundError):
            self.objects.get(key)

    def test_directory_identity_and_private_object_permissions_are_checked(self):
        key = self.objects.put({"bound": True})
        (self.path / (key + ".json")).chmod(0o644)
        with self.assertRaisesRegex(ValueError, "private regular"):
            self.objects.get(key)
        (self.path / (key + ".json")).chmod(0o600)
        moved = self.path.with_name(self.path.name + "-moved")
        self.path.rename(moved)
        self.path.mkdir(mode=0o700)
        try:
            with self.assertRaisesRegex(ValueError, "identity changed"):
                self.objects.get(key)
        finally:
            self.path.rmdir()
            moved.rename(self.path)

    def test_noncanonical_duplicate_or_nonfinite_objects_refuse(self):
        for raw in (b'{"x":1,"x":2}', b'{ "x":1}', b'{"x":NaN}', b'{"x":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                decode(raw)

    def test_profile_binds_every_field_and_empty_effect_watermark(self):
        scope, policy, state, event = map(identity, ("scope", "policy", "state", "event"))
        raw = checkpoint_bytes(scope, policy, 0, ZERO, state, event)
        decoded = decode_checkpoint(raw, scope, policy)
        self.assertEqual((decoded.generation, decoded.state_root, decoded.event_root), (0, state, event))
        self.assertEqual(raw[464:472], bytes(8))
        self.assertEqual(raw[600:608], bytes(8))
        for offset in (0, 8, 16, 48, 88, 120, 160, 192, 224, 256, 288, 320,
                       352, 384, 416, 424, 456, 464, 472, 504, 536, 568, 600, 608, 640):
            changed = bytearray(raw)
            changed[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                decode_checkpoint(bytes(changed), scope, policy)
        with self.assertRaisesRegex(ValueError, "profile"):
            decode_checkpoint(raw, scope, identity("other-policy"))
        successor = checkpoint_bytes(scope, policy, 1, raw[640:], identity("state-2"), identity("event-2"))
        self.assertEqual(decode_checkpoint(successor, scope, policy).generation, 1)
        for generation, predecessor in ((0, raw[640:]), (1, ZERO), (True, ZERO)):
            with self.subTest(generation=generation), self.assertRaises(ValueError):
                checkpoint_bytes(scope, policy, generation, predecessor, state, event)

    def test_original_v1_checkpoint_is_rejected_by_the_v2_profile(self):
        legacy = original_v1_transport()
        scope, policy, state, event = map(legacy["identity"], ("scope", "policy", "state", "event"))
        raw = legacy["checkpoint_bytes"](scope, policy, 0, ZERO, state, event)
        self.assertEqual(legacy["decode_checkpoint"](raw, scope, policy).state_root, state)
        with self.assertRaisesRegex(ValueError, "checkpoint profile or integrity differs"):
            decode_checkpoint(raw, scope, policy)
        self.assertEqual(set(self.path.iterdir()), {self.path / ".materialize.lock"})


if __name__ == "__main__":
    unittest.main()
