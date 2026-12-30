"""Exact package working directories for the ordinary durable Cargo runner."""
import ast
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from hia.platform.mempool_durable_node_v1 import qualify, test_runner


class DurablePackageCwdTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="trnm-durable-cwd-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "source"
        self.packages = ("trnm-mempool", "trnm-pon-node", "trnm-sqlite-io-boundary")
        for package in self.packages:
            (self.root / "trillionnium/crates" / package).mkdir(parents=True)
        patch = mock.patch.object(test_runner, "ROOT", self.root)
        patch.start()
        self.addCleanup(patch.stop)

    def refused(self, path):
        with self.assertRaisesRegex(ValueError, "durable test Host: original package test cwd required"):
            test_runner.check_package_cwd(path)

    def test_original_directories_and_sqlite_package_are_admitted(self):
        paths = [self.root, self.root / "trillionnium"]
        paths.extend(self.root / "trillionnium/crates" / p for p in self.packages)
        for path in paths:
            with self.subTest(path=path):
                test_runner.check_package_cwd(path)

    def test_missing_sqlite_package_is_refused(self):
        path = self.root / "trillionnium/crates/trnm-sqlite-io-boundary"
        path.rmdir()
        self.refused(path)

    def test_adjacent_and_nested_directories_are_refused(self):
        paths = [self.root / "trillionnium/crates/trnm-sqlite-io-boundary-adjacent",
                 self.root / "trillionnium/crates/trnm-sqlite-io-boundary/nested"]
        for path in paths:
            path.mkdir()
            with self.subTest(path=path):
                self.refused(path)

    def test_unknown_package_is_refused(self):
        path = self.root / "trillionnium/crates/trnm-unknown"
        path.mkdir()
        self.refused(path)

    def test_matching_package_name_in_foreign_root_is_refused(self):
        path = self.root.parent / "foreign/trillionnium/crates/trnm-sqlite-io-boundary"
        path.mkdir(parents=True)
        self.refused(path)

    def test_package_path_that_is_a_file_is_refused(self):
        path = self.root / "trillionnium/crates/trnm-sqlite-io-boundary"
        path.rmdir()
        path.write_text("not a directory")
        self.refused(path)

    def test_symlink_in_place_of_package_is_refused(self):
        path = self.root / "trillionnium/crates/trnm-sqlite-io-boundary"
        path.rmdir()
        other = self.root.parent / "foreign-package"
        other.mkdir()
        path.symlink_to(other, target_is_directory=True)
        self.refused(path)

    def test_all_original_qualifier_packages_are_admitted(self):
        tree = ast.parse(Path(qualify.__file__).read_text())
        packages = set()
        for node in ast.walk(tree):
            if not isinstance(node, (ast.List, ast.Tuple)):
                continue
            for index, value in enumerate(node.elts[:-1]):
                if isinstance(value, ast.Constant) and value.value == "-p":
                    package = node.elts[index + 1]
                    self.assertIsInstance(package, ast.Constant)
                    self.assertIsInstance(package.value, str)
                    packages.add(package.value)
        self.assertEqual(packages, set(self.packages))
        for package in packages:
            test_runner.check_package_cwd(self.root / "trillionnium/crates" / package)


if __name__ == "__main__":
    unittest.main()
