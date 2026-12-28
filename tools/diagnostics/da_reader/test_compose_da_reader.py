"""Positive local tests for the isolated reader composer."""
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compose_da_reader as reader


class ReaderTests(unittest.TestCase):
    def test_exports(self):
        block = b'pub use bep52_peer::{A};\npub use bep52_storage::{B};\n'
        extra = b'#[cfg(target_os = "linux")]\npub use bep52_peer::VerifiedCellBep52ReleaseSealedContentV3;\n'
        tail = b'pub use cache_budget::{C};\n'
        base = b'mod local;\n' + block + tail
        donor = b'mod optional;\n' + extra + block + tail
        self.assertEqual(reader.exports(base, donor), b'mod local;\n' + extra + block + tail)

    def test_feature_not_dependency(self):
        a = b'[features]\ndefault = []\n[dependencies]\nexample = "1"\n'
        b = b'[features]\ndefault = []\nnormal-phase-observer = []\n[dependencies]\nexample = "2"\n'
        result = tomllib.loads(reader.manifest(a, b).decode())
        self.assertEqual(result["dependencies"], {"example": "1"})
        self.assertEqual(result["features"], {"default": [], "normal-phase-observer": []})

    def test_observer_modules(self):
        base = b"pub mod cell;\n"
        macro = b"macro_rules! normal_publication_measure { ($x:expr) => {$x}; }\n"
        combined = reader.reader_macros(base, macro + base)
        self.assertIn(macro + base, combined)
        self.assertIn(b'feature = "normal-phase-observer"', combined)
        guard = b'#[cfg(all(test, target_os = "linux"))]\nmod tests {\n'
        files = {"src/normal_phase_observer/" + name + ".rs":
                 ("100644", guard + b"fn example() { normal_publication_measure!(1); } }")
                 for name in ("batch_publication", "publication_subphases")}
        reader.observer_sites(files)

    def test_family_scope(self):
        paths = ["src/cell/bep52_peer/release.rs", "src/cell/bep52_storage.rs",
                 "src/cell/version_content.rs", "src/normal_phase_observer.rs",
                 "src/ready_batch_observer/tests.rs"]
        self.assertTrue(all(map(reader.family, paths)))

    def test_offline_blob_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run(["git", "init", "-q", temp], check=True)
            data = [b"first\n", b"second\x00", b""]
            expected = {}
            for item in data:
                key = reader.git(temp, "hash-object", "-w", "--stdin", data=item).decode().strip()
                expected[key] = item
            self.assertEqual(reader.read_blobs(temp, list(expected) * 2), expected)


if __name__ == "__main__":
    unittest.main()
