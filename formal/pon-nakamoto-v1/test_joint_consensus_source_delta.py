"""The diagnostic cannot replace the V1 qualification or repair reviewed pins."""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import joint_consensus_source_delta as delta
import joint_consensus_qualification as contract


class SourceDeltaTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.manifest = self.root / contract.MANIFEST
        paths = {contract.MANIFEST, *contract.SOURCE_PATHS}
        paths.update(path for path, _ in contract.OBLIGATIONS.values())
        for name in paths:
            out = self.root / name
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes((contract.ROOT / name).read_bytes())

    def run_cli(self):
        log = io.StringIO()
        with redirect_stdout(log):
            status = delta.main(["--root", str(self.root)])
        result = json.loads(log.getvalue())
        self.assertEqual(result["qualification"], "HOLD_NO_GO")
        self.assertIs(result["production_activation"], False)
        return status, result

    def test_match_does_not_grant_qualification(self):
        status, result = self.run_cli()
        self.assertEqual(status, 0)
        self.assertEqual(result["changes"], [])
        self.assertEqual(result["checked"], len(contract.SOURCE_PATHS))
        self.assertIsNone(result["original_check_error"])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(contract.main(["--root", str(self.root), "--require-qualified"]), 3)

    def test_lists_all_changed_in_owner_order_and_preserves_original_refusal(self):
        selected = [contract.SOURCE_PATHS[i] for i in (0, 5, 7, -1)]
        expected = []
        for path in selected:
            source = self.root / path
            before = source.read_bytes()
            after = before + b"\n"
            source.write_bytes(after)
            expected.append({"path": path, "expected_sha256": hashlib.sha256(before).hexdigest(),
                             "observed_sha256": hashlib.sha256(after).hexdigest()})
        snapshot = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        status, result = self.run_cli()
        self.assertEqual(status, 2)
        self.assertEqual(result["changes"], expected)
        self.assertEqual(result["original_check_error"], "SOURCE_DIGEST_MISMATCH:" + selected[0])
        self.assertEqual(snapshot, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        with self.assertRaisesRegex(contract.QualificationError, "SOURCE_DIGEST_MISMATCH"):
            contract.inspect(self.root)

    def test_changed_map_is_refused(self):
        obj = json.loads(self.manifest.read_bytes())
        obj["source_sha256"][contract.SOURCE_PATHS[0]] = "0" * 64
        self.manifest.write_text(json.dumps(obj))
        status, result = self.run_cli()
        self.assertEqual(status, 2)
        self.assertEqual(result["error"], "REVIEWED_SOURCE_MAP")
        self.assertNotIn("changes", result)

    def test_claim_failure_is_not_a_source_match(self):
        obj = json.loads(self.manifest.read_bytes())
        obj["production_activation"] = True
        self.manifest.write_text(json.dumps(obj))
        status, result = self.run_cli()
        self.assertEqual(status, 2)
        self.assertEqual(result["error"], "UNSUPPORTED_PROMOTION:production_activation")
        self.assertNotIn("changes", result)

    def test_missing_later_input_does_not_emit_partial_list(self):
        (self.root / contract.SOURCE_PATHS[0]).write_bytes(b"changed")
        (self.root / contract.SOURCE_PATHS[-1]).unlink()
        status, result = self.run_cli()
        self.assertEqual(status, 2)
        self.assertIn("missing source", result["error"])
        self.assertNotIn("changes", result)

    def test_changes_between_passes_require_retry(self):
        (self.root / contract.SOURCE_PATHS[0]).write_bytes(b"changed")
        observe = delta._observe

        def changing(root):
            first = observe(root)
            (root / contract.SOURCE_PATHS[-1]).write_bytes(b"updated later")
            return first

        with patch.object(delta, "_observe", side_effect=changing):
            status, result = self.run_cli()
        self.assertEqual(status, 2)
        self.assertEqual(result["error"], "SOURCE_CHANGED_DURING_DIAGNOSIS")
        self.assertNotIn("changes", result)


if __name__ == "__main__":
    unittest.main()
