#!/usr/bin/env python3
"""Retained parser/socket controls and the current V42 filesystem scope.

Original a40 bytes remain historical parser observations, not current execution.
The workflow-specific control belongs to this separately versioned route.
"""
from __future__ import annotations

import inspect
from pathlib import Path
import unittest

import run_generation_current_consumers_v42 as runner
import test_hia_generation_current_observation_v40 as retained

InterleavedLibtestObservation = retained.InterleavedLibtestObservation


class ShortTemporaryDirectory(retained.ShortTemporaryDirectory):
    def test_workflow_uses_a_short_evidence_root_and_keeps_actual_tmp_inside_it(self):
        workflow = (runner.ROOT / ".github/workflows/generation-current-consumers-v42.yml").read_text()
        self.assertIn('evidence="/tmp/gc42-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT-$GROUP_SHORT"', workflow)
        self.assertIn('--output "$EVIDENCE/current"', workflow)
        self.assertIn('EVIDENCE=/tmp/gc42-%s-%s-%s', workflow)
        self.assertIs(runner.complete_execution, retained.runner.complete_execution)
        self.assertIs(runner.temporary_preflight, retained.runner.temporary_preflight)
        self.assertIn('context = output / context_directory(name)', inspect.getsource(runner.qualify))

    def test_every_full_context_has_a_unique_short_filesystem_directory(self):
        directories = [runner.context_directory(name) for name, _, _ in runner.CONTEXTS]
        self.assertEqual(len(set(directories)), 31)
        self.assertEqual(directories[0], "default")
        for (name, _, _), directory in zip(runner.CONTEXTS, directories):
            path = Path("/tmp/gc42-12345678901234567890-12345678901234567890-a/current") / directory / "tmp"
            with self.subTest(context=name):
                self.assertLessEqual(len(str(path).encode()) + 33, 107)
        for bad in (None, True, "selfhost-payment-reobserve", "../outside", "current-default/../other"):
            with self.subTest(name=bad), self.assertRaises(ValueError):
                runner.context_directory(bad)


if __name__ == "__main__":
    unittest.main()
