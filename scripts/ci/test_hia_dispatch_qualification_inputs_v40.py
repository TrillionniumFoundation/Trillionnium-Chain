#!/usr/bin/env python3
"""Refuse omitted, foreign or changed actual V40 observation inputs.

These are source-admission controls; they make no native execution claim.
"""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from hia.platform.generation_streaming_dispatch_v40 import qualify


class ActualObservationInputs(unittest.TestCase):
    def test_loaded_observer_and_transitive_readback_sources_and_data_are_captured(self):
        captured = qualify.observation_inputs()
        required = (
            "hia/platform/generation_streaming_prepare_v32/qualify_prepare.py",
            "hia/platform/generation_streaming_prepare_v32/fold_fixtures.py",
            "hia/platform/generation_streaming_prepare_v32/error_abi.py",
            "hia/platform/generation_streaming_prepare_v32/qualify_fold.py",
            "hia/platform/generation_streaming_prepare_v32/qualify_state.py",
            "hia/platform/generation_streaming_local_mutation_v33/qualify_local.py",
            "hia/platform/generation_witness_constructor_v17/link_readback.py",
            "hia/platform/generation_sqlite_owner_v2/link_readback.py",
            "hia/platform/task_kernel/readback_provider.py",
            *qualify.OBSERVATION_DATA,
        )
        for relative in required:
            with self.subTest(relative=relative):
                path = ROOT / relative
                self.assertEqual(captured[path], qualify.identity(path))
        self.assertEqual(qualify.verify_inputs(captured), captured)

    def test_an_omitted_transitive_reader_cannot_claim_a_source_interval(self):
        captured = qualify.observation_inputs()
        del captured[ROOT / "hia/platform/task_kernel/readback_provider.py"]
        with self.assertRaisesRegex(ValueError, "was not captured"):
            qualify.verify_inputs(captured)

    def test_a_loaded_observer_cannot_be_rebound_to_a_foreign_file(self):
        module = sys.modules["hia.platform.generation_streaming_prepare_v32.qualify_prepare"]
        with tempfile.TemporaryDirectory() as directory:
            foreign = Path(directory) / "qualify_prepare.py"
            foreign.write_bytes(Path(module.__file__).read_bytes())
            with patch.object(module, "__file__", str(foreign)), self.assertRaisesRegex(ValueError, "another producer"):
                qualify.imported_sources()

    def test_an_extra_namespace_root_is_rejected_even_if_its_current_file_is_local(self):
        module = sys.modules["hia.platform.generation_streaming_prepare_v32"]
        with tempfile.TemporaryDirectory() as directory:
            paths = [*module.__path__, directory]
            with patch.object(module, "__path__", paths), self.assertRaisesRegex(ValueError, "foreign namespace"):
                qualify.imported_sources()

    def test_changed_semantic_data_cannot_keep_a_previous_capture(self):
        captured = qualify.observation_inputs()
        path = ROOT / qualify.OBSERVATION_DATA[0]
        captured[path] = {**captured[path], "sha256": "0" * 64}
        with self.assertRaisesRegex(ValueError, "input changed"):
            qualify.verify_inputs(captured)


if __name__ == "__main__":
    unittest.main()
