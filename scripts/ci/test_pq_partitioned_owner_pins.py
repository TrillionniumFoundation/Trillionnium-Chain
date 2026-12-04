"""Exact execution-owner pins; does not add to the frozen 131-control roster."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import pq_corpus_current_v2 as current
import run_pq_corpus_partitioned_controls_v3 as partitioned
import run_pq_fixture_tmpfs_v1 as fixture


class ExecutionOwnerPinTests(unittest.TestCase):
    def test_reviewed_current_owner_loads_and_stale_pin_refuses(self):
        name = "_pq_reviewed_process_pin_test"
        self.addCleanup(sys.modules.pop, name, None)
        owner = partitioned.pinned_module(
            partitioned.PROCESS_OWNER, name, blob=partitioned.PROCESS_OWNER_BLOB)
        self.assertEqual(partitioned.PROCESS_OWNER_BLOB,
                         "5450411ae53b83d17de213a06f4b2412ed2d900c")
        self.assertTrue(callable(owner.run_bounded))
        with self.assertRaisesRegex(current.CurrentCorpusError, "original source owner changed"):
            partitioned.pinned_module(
                partitioned.PROCESS_OWNER, name + "_stale",
                blob="b8579d1ea76e8c84214570f3f08d84595bfc77b6")
        self.assertNotIn(name + "_stale", sys.modules)

    def test_changed_owner_is_refused_before_import(self):
        name = "_pq_tampered_process_pin_test"
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            source = root / partitioned.PROCESS_OWNER
            source.parent.mkdir(parents=True)
            source.write_bytes(b"raise AssertionError('changed owner was executed')\n")
            with mock.patch.object(partitioned, "ROOT", root):
                with self.assertRaisesRegex(current.CurrentCorpusError, "original source owner changed"):
                    partitioned.pinned_module(
                        partitioned.PROCESS_OWNER, name, blob=partitioned.PROCESS_OWNER_BLOB)
        self.assertNotIn(name, sys.modules)

    def test_tmpfs_wrapper_accepts_reviewed_runner_and_refuses_changed_bytes(self):
        original = fixture.read_runner_source()
        self.assertEqual(original, (partitioned.ROOT / partitioned.__file__).read_bytes())
        with tempfile.TemporaryDirectory() as raw:
            source = Path(raw) / "runner.py"
            source.write_bytes(original + b"\n# changed execution owner\n")
            with mock.patch.object(fixture, "RUNNER", source):
                with self.assertRaisesRegex(ValueError, "reviewed fixed-partition execution owner differs"):
                    fixture.read_runner_source()


if __name__ == "__main__":
    unittest.main()
