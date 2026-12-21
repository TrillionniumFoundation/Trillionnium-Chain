#!/usr/bin/env python3
"""Behavioral controls for the pinned, real-parser compatibility diagnostic."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cell_host_parser_probe", ROOT / "probe_cell_host_parser.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
CHAIN = ROOT / "source/chain_llm_cell_host_handoff.py"
HEPTA = ROOT / "source/hepta_native_cli.rs"
RUSTC = Path(os.environ["PARSER_PROBE_RUSTC"])


class CurrentSourcePairTests(unittest.TestCase):
    def test_original_native_parser_rejects_actual_producer_arguments(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "observation.json"
            result, status = probe.probe(CHAIN, HEPTA, RUSTC, probe.HEPTA_COMMITS[0], output)
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "INCOMPATIBLE_STANDARD_WORKER_ARGUMENTS")
            self.assertEqual(result["producer_argv"][1:3], ["--host-format", "cell-v2"])
            observation = result["actual_parser_observation"]
            self.assertEqual(observation["returncode"], 2)
            self.assertEqual(observation["stderr"].strip(), "unknown argument: --host-format")
            self.assertEqual(result["positive_controls"][0]["stdout"].strip(), "Help")
            self.assertTrue(result["positive_controls"][1]["stdout"].startswith("Run("))
            self.assertEqual(json.loads(output.read_text()), result)
            self.assertFalse(result["full_daemon_executed"])
            self.assertFalse(result["binary_compatibility_verified"])
            self.assertFalse(result["hepta_final_use_accepted"])

    def test_source_drift_refuses_before_compiler_start(self):
        for name, original in (("chain", CHAIN), ("hepta", HEPTA)):
            with self.subTest(source=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                changed = root / "changed-source"
                changed.write_bytes(original.read_bytes() + b"\n")
                chain = changed if name == "chain" else CHAIN
                hepta = changed if name == "hepta" else HEPTA
                with self.assertRaisesRegex(ValueError, "source identity mismatch"):
                    probe.probe(chain, hepta, root / "nonexistent-compiler",
                                probe.HEPTA_COMMITS[0], root / "must-not-exist.json")
                self.assertFalse((root / "must-not-exist.json").exists())
                self.assertEqual(sorted(path.name for path in root.iterdir()), ["changed-source"])

    def test_existing_diagnostic_is_preserved_without_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "observation.json"
            original = b'{"preserve":"original observation"}\n'
            output.write_bytes(original)
            with self.assertRaisesRegex(ValueError, "refusing to replace"):
                probe.probe(root / "no-source", root / "no-parser", root / "no-compiler",
                            probe.HEPTA_COMMITS[0], output)
            self.assertEqual(output.read_bytes(), original)
            self.assertEqual(list(root.iterdir()), [output])


if __name__ == "__main__":
    unittest.main(verbosity=2)
