"""Refusal controls for publishing real compiler receipts and source closures."""
import copy
import tempfile
import unittest
from pathlib import Path

from hia.platform.node_integrated_source_v1 import publish as p


class IntegratedPublicationTests(unittest.TestCase):
    def test_all_six_original_archive_validators_load_as_integrated_modules(self):
        for group, _, _, name in p.GROUPS:
            with self.subTest(group=group):
                module = p.validator_module(name)
                self.assertEqual(Path(module.__file__).name, name + ".py")

    def receipt(self, artifact):
        identity = p.identity(artifact.read_bytes())
        return {
            "schema": "trnm.hia.selfhost-build.v1", "ok": True, "kind": "object",
            "status": "native_emitted_not_executed", "output": str(artifact),
            "compiler_sha256": p.COMPILER_ID["sha256"],
            "artifact_bytes": identity["bytes"], "artifact_sha256": identity["sha256"],
            "object_sha256": identity["sha256"], "retained_field": ["unaltered", 17],
        }

    def test_projection_verifies_artifact_and_preserves_nonlocator_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            artifact = root / "step.original.o"
            artifact.write_bytes(b"actual emitted object fixture")
            original = {"step_receipt": self.receipt(artifact), "status": "EMITTED_NOT_EXECUTED"}
            saved = copy.deepcopy(original)
            projected, rows = p.public_manifest(original, root)
            self.assertEqual(original, saved)
            projected["step_receipt"]["output"] = str(artifact)
            self.assertEqual(projected, original)
            self.assertEqual(rows[0]["output"], artifact.name)
            artifact.write_bytes(b"changed actual artifact")
            with self.assertRaisesRegex(ValueError, "differs from actual artifact"):
                p.public_manifest(original, root)

    def test_unknown_absolute_fields_and_output_escape_are_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            artifact = root / "step.original.o"
            artifact.write_bytes(b"object")
            receipt = self.receipt(artifact)
            for value in ({"unknown": str(artifact)}, {"list": [str(artifact)]},
                          {"step_receipt": {**receipt, "compiler_sha256": "0" * 64}}):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    p.public_manifest(value, root)
            with self.assertRaises(ValueError):
                p.public_manifest({"step_receipt": receipt}, root / "unrelated")

    def test_regular_source_capture_refuses_symlinks_and_hardlinks(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "source").write_bytes(b"source")
            (root / "link").symlink_to(root / "source")
            with self.assertRaisesRegex(ValueError, "linked"):
                p.capture(root, ["link"])
            (root / "hardlink").hardlink_to(root / "source")
            with self.assertRaisesRegex(ValueError, "one regular file"):
                p.capture(root, ["source"])

    def test_roster_preserves_both_parent_closures_and_refuses_duplicate_json(self):
        names = p.source_names(p.ROOT)
        self.assertGreater(len(names), 4615)
        self.assertIn("trillionnium/crates/trnm-pon-node/src/store.rs", names)
        self.assertFalse(set(names).intersection(p.NATIVE + name for name in p.OUTPUT_NAMES))
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            p.exact_json(b'{"source":1,"source":2}')


if __name__ == "__main__":
    unittest.main()
