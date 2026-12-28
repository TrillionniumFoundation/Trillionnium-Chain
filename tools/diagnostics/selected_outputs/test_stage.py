"""Offline source transformation checks. No project copy is required."""
from pathlib import Path
import json
import tempfile
import unittest

import stage


class Projection(unittest.TestCase):
    def test_multiline(self):
        before = b"uno\ndos\ntres\ncuatro"
        after = b"dos\nthree\nextra\ncuatro"
        edits = [[0, 1, ""], [2, 3, "three\n"], [3, 3, "extra\n"]]
        self.assertEqual(stage.change(before, (stage.digest(before), stage.digest(after), edits)), after)

    def test_sorted_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, body in (("z", b"\x01"), ("a", b"test")):
                (folder / name).write_bytes(body)
                (folder / name).chmod(0o644)
            files = stage.inventory(folder)
            self.assertEqual(stage.identity(files), stage.identity(dict(reversed(files.items()))))

    def test_recipe_counts(self):
        def load(name):
            return json.loads((stage.HERE / name).read_bytes())
        reader = load("reader.json")
        profile = load("integration.json")
        self.assertEqual((len(reader), len(profile)), (34, 5))
        self.assertEqual(sum(a != b for a, b, _ in reader.values()), 7)
        self.assertTrue(all(a != b for a, b, _ in profile.values()))


if __name__ == "__main__":
    unittest.main()
