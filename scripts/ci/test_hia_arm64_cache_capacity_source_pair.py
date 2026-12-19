#!/usr/bin/env python3
"""Source routing controls only; these tests never certify ARM64 execution."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import run_hia_arm64_cache_capacity_source_pair as route

DONOR_ROOT = None


class StaticSourceControls(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="trnm-cache-source-control-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        subprocess.run(["git", "init", "--quiet", str(self.root)], check=True)
        (self.root / "source.txt").write_bytes(b"ordinary committed source\n")
        route.git(self.root, "add", "source.txt")
        route.git(self.root, "-c", "user.name=Source control", "-c", "user.email=source@example.invalid",
                  "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "Unit source fixture")
        self.head = route.git(self.root, "rev-parse", "HEAD").decode().strip()

    def test_clean_real_git_source_and_exact_bytes(self):
        self.assertEqual(route.checkout(self.root, self.head),
                         route.git(self.root, "rev-parse", "HEAD^{tree}").decode().strip())
        expected = hashlib.sha256(b"ordinary committed source\n").hexdigest()
        self.assertEqual(route.source_file(self.root, "source.txt", expected), expected)

    def test_wrong_head_and_dirty_source_are_refused(self):
        with self.assertRaisesRegex(ValueError, "HEAD mismatch"):
            route.checkout(self.root, "0" * 40)
        (self.root / "source.txt").write_bytes(b"changed source\n")
        with self.assertRaisesRegex(ValueError, "dirty source"):
            route.checkout(self.root, self.head)
        with self.assertRaisesRegex(ValueError, "physical source changed"):
            route.source_file(self.root, "source.txt")

    def test_wrong_pin_and_untracked_source_are_refused(self):
        with self.assertRaisesRegex(ValueError, "original pinned source differs"):
            route.source_file(self.root, "source.txt", "0" * 64)
        (self.root / "other.txt").write_bytes(b"untracked source\n")
        with self.assertRaisesRegex(ValueError, "committed regular file"):
            route.source_file(self.root, "other.txt")

    def test_namespace_marker_absence_is_bound_to_git_and_filesystem(self):
        name = "hia/__init__.py"
        marker = self.root / name
        self.assertEqual(route.absent_source(self.root, name),
                         {"committed": False, "physical": False})
        marker.parent.mkdir()
        marker.write_bytes(b"# untracked initializer\n")
        with self.assertRaisesRegex(ValueError, "physically absent"):
            route.absent_source(self.root, name)
        marker.unlink()
        marker.symlink_to(self.root / "missing-initializer")
        with self.assertRaisesRegex(ValueError, "physically absent"):
            route.absent_source(self.root, name)
        marker.unlink()
        marker.write_bytes(b"# committed initializer\n")
        route.git(self.root, "add", name)
        route.git(self.root, "-c", "user.name=Source control", "-c",
                  "user.email=source@example.invalid", "-c", "commit.gpgsign=false",
                  "commit", "--quiet", "-m", "Tracked package initializer")
        marker.unlink()
        with self.assertRaisesRegex(ValueError, "absent from committed tree"):
            route.absent_source(self.root, name)

    def test_current_cannot_be_its_own_or_nested_donor(self):
        for donor in (self.root, self.root / "nested"):
            with self.subTest(donor=donor), self.assertRaisesRegex(ValueError, "distinct non-nested"):
                route.snapshot(self.root, donor, self.head)

    def test_command_uses_unchanged_donor_checker_and_identity(self):
        donor, upstream, out = map(Path, ("/frozen", "/hepta", "/output"))
        command = route.diagnostic_command(donor, upstream, out)
        self.assertEqual(command, [sys.executable, "-I", "-B", str(donor / route.DIAGNOSTIC),
                                   str(donor), str(upstream), str(out), route.DONOR])
        self.assertEqual(route.DONOR, "6be801e92d2748f544cbf8f2ebd50fb0cd07f6c2")
        self.assertEqual(route.original.PIN, "f33d8da316de8fdf27b504371f1a5310997ff548")

    def test_receipt_rejects_identity_or_scope_before_artifact_readback(self):
        source_pair = {"current_head": "a" * 40, "original_head": route.DONOR}
        base = {"schema": route.SCHEMA, "status": "PASS_DIAGNOSTIC_ONLY", "source_pair": source_pair,
                "run": "123", "attempt": "1", "current_rust_native_qualified": False,
                "whole_chain_gate": False}
        for changes in ({"source_pair": {}}, {"run": "124"}, {"attempt": "2"},
                        {"current_rust_native_qualified": True}, {"whole_chain_gate": True}):
            (self.root / "source-pair.json").write_text(json.dumps({**base, **changes}))
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "identity or scope"):
                route.verify_source_pair(self.root, source_pair, "123", "1")


class GenuineDonorControls(unittest.TestCase):
    def test_actual_original_passes_every_unchanged_source_pin(self):
        head = route.git(route.ROOT, "rev-parse", "HEAD").decode().strip()
        before = route.snapshot(route.ROOT, DONOR_ROOT, head)
        self.assertEqual(route.original.bound_sources(DONOR_ROOT, route.DONOR), route.DONOR_TREE)
        for name, expected in route.original.INPUTS.items():
            self.assertEqual(before["original_sha256"][name], expected)
        self.assertEqual(before["current_sha256"][route.original.SOURCE],
                         before["original_sha256"][route.original.SOURCE])
        self.assertEqual(before["original_absent_namespace_markers"],
                         {"hia/__init__.py": {"committed": False, "physical": False}})
        self.assertFalse(before["current_rust_native_qualified"])
        self.assertFalse(before["whole_chain_gate"])
        self.assertEqual(before, route.snapshot(route.ROOT, DONOR_ROOT, head))

    def test_current_rust_still_cannot_replace_the_frozen_original(self):
        head = route.git(route.ROOT, "rev-parse", "HEAD").decode().strip()
        with self.assertRaisesRegex(ValueError, "exact fixture/oracle source mismatch"):
            route.original.bound_sources(route.ROOT, head)

    def test_wrong_real_donor_head_is_refused(self):
        with self.assertRaisesRegex(ValueError, "source root or HEAD mismatch"):
            route.checkout(DONOR_ROOT, "0" * 40)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--donor", type=Path)
    mode.add_argument("--static-only", action="store_true")
    args, rest = parser.parse_known_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(StaticSourceControls)
    if args.donor is not None:
        DONOR_ROOT = args.donor.absolute()
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(GenuineDonorControls))
    runner = unittest.TextTestRunner(verbosity=2 if "-v" in rest else 1)
    result = runner.run(suite)
    raise SystemExit(not result.wasSuccessful())
