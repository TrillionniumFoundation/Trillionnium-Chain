#!/usr/bin/env python3
"""Recovered R1 source/lifecycle controls; no Rust, HIA or socket execution."""
from __future__ import annotations

import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("recovered_chb1_source_pair", HERE / "run_cell_chb1_source_pair.py")
WRAPPER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(WRAPPER)
GENUINE = None


class SourceFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="chb1-source-control-", dir=HERE)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "checkout"
        self.root.mkdir()
        self.run_git("init", "-q")
        (self.root / "source.txt").write_text("frozen source\n")
        self.run_git("add", "source.txt")
        self.run_git("-c", "user.name=source-control-fixture", "-c", "user.email=fixture@example.invalid",
                     "commit", "-qm", "fixture only")
        self.head = self.run_git("rev-parse", "HEAD").decode().strip()

    def run_git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True,
                              capture_output=True, timeout=15).stdout

    def test_exact_source_root_and_bytes(self):
        root, tree = WRAPPER.checkout(str(self.root), self.head)
        self.assertEqual(root, self.root)
        self.assertEqual(len(tree), 40)
        row = WRAPPER.source_file(root, "source.txt")
        self.assertEqual(row["bytes"], len(b"frozen source\n"))
        self.assertEqual(len(row["sha256"]), 64)

    def test_wrong_complete_head_is_refused(self):
        with self.assertRaisesRegex(ValueError, "Wrong source HEAD"):
            WRAPPER.checkout(str(self.root), "0" * 40)

    def test_dirty_tracked_source_is_refused(self):
        (self.root / "source.txt").write_text("changed\n")
        with self.assertRaisesRegex(ValueError, "not clean"):
            WRAPPER.checkout(str(self.root), self.head)
        with self.assertRaisesRegex(ValueError, "Physical source"):
            WRAPPER.source_file(self.root, "source.txt")

    def test_wrong_frozen_pin_and_untracked_member_are_refused(self):
        with self.assertRaisesRegex(ValueError, "Frozen source pin"):
            WRAPPER.source_file(self.root, "source.txt", "0" * 64)
        (self.root / "untracked.txt").write_text("not committed\n")
        with self.assertRaisesRegex(ValueError, "committed regular blob"):
            WRAPPER.source_file(self.root, "untracked.txt")

    def test_subdirectory_and_symlink_roots_are_refused(self):
        subdir = self.root / "subdir"
        subdir.mkdir()
        with self.assertRaisesRegex(ValueError, "top level"):
            WRAPPER.checkout(str(subdir), self.head)
        linked = Path(self.tmp.name) / "linked"
        linked.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Linked"):
            WRAPPER.checkout(str(linked), self.head)

    def test_scoped_state_restored_after_normal_failure_and_import_failure(self):
        donor = Path(self.tmp.name) / "donor"
        donor.mkdir()
        for mode in ("success", "entry_failure", "import_failure"):
            for encoded in (None, ""):
                with self.subTest(mode=mode, encoded=encoded):
                    original_env = os.environ.copy()
                    original_path, original_path_bytes = sys.path, sys.path[:]
                    original_argv, original_argv_bytes = sys.argv, sys.argv[:]
                    try:
                        os.environ["GIT_NO_REPLACE_OBJECTS"] = "before-value"
                        if encoded is None:
                            os.environ.pop("CARGO_ENCODED_RUSTFLAGS", None)
                        else:
                            os.environ["CARGO_ENCODED_RUSTFLAGS"] = encoded
                        def run(args, *, cwd=self.root, env=None, timeout=30):
                            raise AssertionError("Lifecycle fixture must not run a process")
                        entry = SimpleNamespace(ROOT=self.root, RUST_TREE=WRAPPER.RUST_TREE, run=run,
                                                __file__=str(self.root / WRAPPER.DRIVER))
                        defaults = run.__kwdefaults__.copy()
                        def main():
                            self.assertEqual(entry.ROOT, donor)
                            self.assertEqual(run.__kwdefaults__, defaults)
                            self.assertEqual(sys.path[0], str(self.root))
                            self.assertEqual(sys.argv[1:], ["--hosted-receiver"])
                            self.assertEqual(os.environ["GIT_NO_REPLACE_OBJECTS"], "1")
                            os.environ["CARGO_ENCODED_RUSTFLAGS"] = "temporary flags"
                            os.environ.pop("CARGO_ENCODED_RUSTFLAGS")
                            if mode == "entry_failure":
                                raise RuntimeError("entry fixture failure")
                        entry.main = main
                        if mode == "import_failure":
                            patch = mock.patch.object(WRAPPER, "_load_driver", side_effect=ImportError("import fixture failure"))
                        else:
                            patch = mock.patch.object(WRAPPER, "_load_driver", return_value=entry)
                        with patch:
                            if mode == "success":
                                WRAPPER.invoke_driver(self.root, donor, True)
                            else:
                                with self.assertRaises((RuntimeError, ImportError)):
                                    WRAPPER.invoke_driver(self.root, donor, True)
                        self.assertEqual(entry.ROOT, self.root)
                        self.assertEqual(entry.RUST_TREE, WRAPPER.RUST_TREE)
                        self.assertEqual(run.__kwdefaults__, defaults)
                        self.assertIs(sys.path, original_path)
                        self.assertEqual(sys.path, original_path_bytes)
                        self.assertIs(sys.argv, original_argv)
                        self.assertEqual(sys.argv, original_argv_bytes)
                        self.assertEqual(os.environ["GIT_NO_REPLACE_OBJECTS"], "before-value")
                        if encoded is None:
                            self.assertNotIn("CARGO_ENCODED_RUSTFLAGS", os.environ)
                        else:
                            self.assertIn("CARGO_ENCODED_RUSTFLAGS", os.environ)
                            self.assertEqual(os.environ["CARGO_ENCODED_RUSTFLAGS"], "")
                    finally:
                        os.environ.clear()
                        os.environ.update(original_env)


class GenuineSourceControls(unittest.TestCase):
    def setUp(self):
        if GENUINE is None:
            self.skipTest("genuine current/donor checkouts not supplied")
        self.current, self.donor, self.head = GENUINE

    def test_actual_source_pair_binds_without_widening_native_scope(self):
        row = WRAPPER.bind_sources(self.current, self.donor, self.head)
        self.assertEqual(row["current"]["head"], self.head)
        self.assertEqual(row["donor"]["head"], WRAPPER.DONOR_HEAD)
        self.assertEqual(row["donor"]["rust_tree"], WRAPPER.RUST_TREE)

    def test_actual_current_does_not_satisfy_frozen_rust_tree(self):
        self.assertNotEqual(WRAPPER.git(Path(self.current), "rev-parse", "HEAD:trillionnium").decode().strip(),
                            WRAPPER.RUST_TREE)

    def test_actual_donor_rejects_wrong_head(self):
        with self.assertRaisesRegex(ValueError, "Wrong source HEAD"):
            WRAPPER.checkout(self.donor, "0" * 40)

    def test_actual_current_rejects_wrong_head(self):
        with self.assertRaisesRegex(ValueError, "Wrong source HEAD"):
            WRAPPER.checkout(self.current, "0" * 40)

    def test_actual_donor_binding_keeps_original_pin(self):
        root, tree = WRAPPER.checkout(self.donor, WRAPPER.DONOR_HEAD)
        self.assertEqual(tree, WRAPPER.DONOR_TREE)
        row = WRAPPER.source_file(root, WRAPPER.BINDING, WRAPPER.BINDING_SHA256)
        self.assertEqual(row["sha256"], WRAPPER.BINDING_SHA256)


def main():
    global GENUINE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--current")
    parser.add_argument("--donor")
    parser.add_argument("--expected-current-head")
    parser.add_argument("--static-only", action="store_true")
    args = parser.parse_args()
    supplied = (args.current, args.donor, args.expected_current_head)
    if any(supplied) and (not all(supplied) or args.static_only):
        parser.error("Supply all genuine-source arguments without --static-only")
    if all(supplied):
        GENUINE = supplied
    elif not args.static_only:
        parser.error("Use --static-only or supply genuine current/donor sources")
    suite = unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(SourceFixture))
    if GENUINE is not None:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(GenuineSourceControls))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
