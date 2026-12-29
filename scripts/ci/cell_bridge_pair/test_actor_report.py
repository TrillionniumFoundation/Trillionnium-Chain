"""Check fresh Nextest report collection in both supported output locations."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import actor_ci as runner


class TestReport(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.destination = self.home / "observed.xml"
        self.paths = runner.report_paths(self.home / "workspace", self.home / "external")
        self.work_target = self.home / "workspace/target"

    def write(self, key):
        p = self.paths[key]
        p.parent.mkdir(parents=True)
        p.write_bytes(b"<example/>")

    def test_workspace(self):
        self.write("workspace")
        self.assertEqual(runner.fresh_junit(self.paths, self.destination), ("workspace", b"<example/>"))
        self.assertFalse(self.work_target.exists())

    def test_cargo(self):
        self.write("cargo")
        self.assertEqual(runner.fresh_junit(self.paths, self.destination), ("cargo", b"<example/>"))
        self.assertFalse(self.paths["cargo"].exists())

    def test_unrelated_files_remain_visible(self):
        self.write("workspace")
        extra = self.work_target / "extra"
        extra.write_bytes(b"other")
        runner.fresh_junit(self.paths, self.destination)
        self.assertEqual(extra.read_bytes(), b"other")

    def test_no_silent_choice(self):
        with self.assertRaises(runner.Stop):
            runner.fresh_junit(self.paths, self.destination)
        self.write("workspace")
        self.write("cargo")
        with self.assertRaises(runner.Stop):
            runner.fresh_junit(self.paths, self.destination)
        self.assertTrue(all(p.is_file() for p in self.paths.values()))


if __name__ == "__main__":
    unittest.main()
