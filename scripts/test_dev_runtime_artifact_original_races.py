"""Retain the original descriptor-race and unavailable-directory controls on fresh files."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import dev_runtime_artifacts as artifacts


class RuntimeArtifactOriginalRaceControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.runtime_root = self.root / "installed"
        for name, content in (("pkg/module.py", b"x = 1\n"), ("metadata/RECORD", b"synthetic package inventory\n")):
            path = self.runtime_root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)

    def test_parent_replaced_at_leaf_open_never_opens_external_file(self):
        outside = self.root / "outside"
        outside.mkdir()
        external = outside / "module.py"
        external.write_bytes(b"external contents must not be opened")
        external_stat = external.stat()
        external_identity = (external_stat.st_dev, external_stat.st_ino)
        original_open, external_opens, swapped = artifacts.os.open, [], []

        def raced_open(path, flags, *, dir_fd=None):
            if Path(path).name == "module.py" and not swapped:
                package = self.runtime_root / "pkg"
                package.rename(self.runtime_root / "retained-pkg")
                package.symlink_to(outside, target_is_directory=True)
                swapped.append(True)
            descriptor = original_open(path, flags, dir_fd=dir_fd)
            observed = os.fstat(descriptor)
            if (observed.st_dev, observed.st_ino) == external_identity:
                external_opens.append(str(path))
            return descriptor

        with patch.object(artifacts.os, "open", side_effect=raced_open):
            with self.assertRaises((ValueError, OSError)):
                artifacts.snapshot(self.runtime_root, ["metadata", "pkg"])
        self.assertEqual(swapped, [True])
        self.assertEqual(external_opens, [])

    def test_missing_safe_directory_operations_refuses_before_open(self):
        with patch.object(artifacts, "SAFE_DIRECTORY_IO", False), patch.object(artifacts.os, "open") as opened:
            with self.assertRaisesRegex(ValueError, "safe descriptor-relative"):
                artifacts.snapshot(self.runtime_root, ["metadata", "pkg"])
            opened.assert_not_called()


if __name__ == "__main__":
    unittest.main()
