"""Reject altered or incomplete source custody before original/native execution."""
import shutil
import tempfile
import unittest
from pathlib import Path
from .source import ROOT, OWNED, REQUIRED, capture, owned_paths


class Integrity(unittest.TestCase):
    def test_exact_authored_source_and_original_helpers(self):
        sources, authoring = capture()
        self.assertIn('hia/src/crypto/sha256_stream.hepta', sources)
        self.assertIn('tr_sha_compress', authoring['selected_helpers'])
        self.assertEqual(sources[OWNED+'freeze.hepta']['sha256'], authoring['source_sha256'])

    def test_owned_missing_extra_symlink_and_bytecode_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); target = root/OWNED
            shutil.copytree(ROOT/OWNED, target)
            self.assertEqual(set(owned_paths(root)), {OWNED+n for n in REQUIRED})
            extra = target/'extra.py'; extra.write_text('x=1\n')
            with self.assertRaises(ValueError): owned_paths(root)
            extra.unlink()
            path = target/'freeze.hepta'; path.unlink()
            with self.assertRaises(ValueError): owned_paths(root)
            path.symlink_to(ROOT/OWNED/'freeze.hepta')
            with self.assertRaises(ValueError): owned_paths(root)
            path.unlink(); shutil.copyfile(ROOT/OWNED/'freeze.hepta', path)
            (target/'__pycache__').mkdir()
            with self.assertRaises(ValueError): owned_paths(root)


if __name__ == '__main__': unittest.main()
