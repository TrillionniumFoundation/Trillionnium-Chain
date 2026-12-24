"""Complete static-owner packaging, ordinary consumers, and retained readback."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from hia.platform.worker_private_automatic_submission_v2 import qualify_static_owner as gate


class WorkerPrivateAutomaticOwnerStaticV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_WORKER_AUTOMATIC_OWNER_STATIC_V2_EVIDENCE")
        cls.output = (Path(selected).resolve() if selected else
                      Path(tempfile.mkdtemp(prefix="trnm-automatic-owner-static-v2-")) / "qualification")
        if cls.output.exists():
            raise FileExistsError("Static owner evidence output already exists: " + str(cls.output))
        caller = Path(__file__).resolve()
        cls.source_before = gate.identity(caller)
        try:
            cls.proof = gate.qualify(cls.output)
        finally:
            cls.source_after = gate.identity(caller)
            if cls.output.is_dir():
                gate.save(cls.output / "unittest-source.json",
                          {"source": caller.relative_to(gate.ROOT).as_posix(),
                           "before": cls.source_before, "after": cls.source_after,
                           "source_unchanged": cls.source_before == cls.source_after})
        if cls.source_before != cls.source_after:
            raise ValueError("Static owner unittest source changed during qualification")

    def test_complete_static_owner_and_ordinary_consumers(self):
        self.assertEqual(self.proof["status"], "PASS")
        expected = {profile + "-" + kind
                    for profile in ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2")
                    for kind in ("reuse", "lifetime")}
        self.assertEqual(set(self.proof["pairs"]), expected)
        self.assertEqual(len(self.proof["inspections"]), 8)
        self.assertEqual(self.proof["genuine_hia_functions_per_static_image"], 11)
        self.assertTrue(self.proof["exactly_one_private_context_and_cache"])
        self.assertTrue(self.proof["owned_lifetime_and_release"])
        for name in ("ptrace_invoked", "denied_inode_gate_closed", "production_dispatch_changed",
                     "production_activation", "whole_worker_native"):
            self.assertFalse(self.proof[name], name)

    def test_retained_readback_without_native_execution(self):
        message = "Static owner readback must not launch any process"
        with mock.patch.object(gate.subprocess, "run", side_effect=AssertionError(message)), \
                mock.patch.object(gate.subprocess, "Popen", side_effect=AssertionError(message)):
            result = gate.verify(self.output)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["qualified_consumer_pairs"], 8)
        self.assertEqual(result["static_images"], 8)
        self.assertEqual(result["rejection_controls"], 3)
        self.assertFalse(result["native_code_executed_by_readback"])
        self.assertTrue(result["source_and_artifact_bindings_rechecked"])


if __name__ == "__main__":
    unittest.main()
