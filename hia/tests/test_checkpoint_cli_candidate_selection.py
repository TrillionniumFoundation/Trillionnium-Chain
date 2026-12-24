"""Development-only selector controls (no fixture is an authority)."""
from pathlib import Path
import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch

from hia.tools import run_checkpoint_cli_candidate as selector


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class CheckpointCliCandidateSelection(unittest.TestCase):
    def test_exact_executable_capture_rejects_different_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture"
            raw = b"candidate executable identity fixture only"
            path.write_bytes(raw)
            self.assertEqual(selector.read_exact_artifact(path, identity(raw)), raw)
            with self.assertRaisesRegex(ValueError, "executable bytes differ"):
                selector.read_exact_artifact(path, identity(b"X" + raw[1:]))

    def test_wrong_receipt_or_source_set_never_calls_qualification_or_exec(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = "a" * 64
            raw = json.dumps({"source_set_sha256": source}).encode()
            (root / "qualification.json").write_bytes(raw)
            with patch.object(selector.qualify, "validate") as validate:
                with self.assertRaisesRegex(ValueError, "Selected qualification receipt differs"):
                    selector.admit(root, "b" * 64, source)
                with self.assertRaisesRegex(ValueError, "Selected qualification source set differs"):
                    selector.admit(root, selector.digest(raw), "c" * 64)
                validate.assert_not_called()

    def test_owner_command_and_missing_development_opt_in_refused_before_admission(self):
        args = ["--qualification", "/unused", "--qualification-sha256", "a" * 64,
                "--source-set-sha256", "b" * 64]
        with patch.object(selector, "admit") as admit:
            for command in (args + ["journal-checkpoint", "socket", "export"],
                            ["--development-candidate", *args, "register-new", "socket", "log"]):
                with self.assertRaises(SystemExit) as raised:
                    selector.main(command)
                self.assertEqual(raised.exception.code, 2)
            admit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
