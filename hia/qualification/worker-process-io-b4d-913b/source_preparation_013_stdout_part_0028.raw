"""Fixed profile and negative controls, no model or authority claims."""
import hashlib
import importlib.metadata
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

import llm_python_runtime_contract as original
import llm_python_runtime_torch213_profile as candidate


class Torch213ProfileTests(unittest.TestCase):
    def inventory(self, root, sources):
        site = root / 'lib' / ('python%d.%d' % sys.version_info[:2]) / 'site-packages'
        return dict(prefix=str(root), files={str(site / p): h for p, h in sources})

    def test_empty_and_partial_rosters_rejected(self):
        for count in (0, 1, 2):
            with self.subTest(count=count), self.assertRaisesRegex(ValueError, 'TORCH213_GENERATED_PROFILE_PIN'):
                candidate.generated_source_profile(self.inventory(Path('/not-read'), candidate.GENERATED_SOURCES[:count]))

    def test_old_and_new_versions_cannot_alias(self):
        old = self.inventory(Path('/not-read'), original.TORCH_GENERATED_SOURCES)
        new = self.inventory(Path('/not-read'), candidate.GENERATED_SOURCES)
        with self.assertRaisesRegex(ValueError, 'TORCH213_GENERATED_PROFILE_PIN'):
            candidate.generated_source_profile(old)
        with self.assertRaisesRegex(ValueError, 'GENERATED_PROFILE_PIN'):
            original._generated_source_profile(new)

    def test_wrong_new_hash_rejected_before_file_access(self):
        value = self.inventory(Path('/not-read'), candidate.GENERATED_SOURCES)
        value['files'][next(iter(value['files']))] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'TORCH213_GENERATED_PROFILE_PIN'):
            candidate.generated_source_profile(value)

    def test_actual_wheel_sources_and_byte_mutation(self):
        try:
            dist = importlib.metadata.distribution('torch')
        except importlib.metadata.PackageNotFoundError:
            self.skipTest('exact public Torch wheel not installed')
        if dist.version != '2.13.0+cpu':
            self.skipTest('explicit 2.13.0 wheel required')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            value = self.inventory(root, candidate.GENERATED_SOURCES)
            for (relative, expected), dest in zip(candidate.GENERATED_SOURCES, value['files']):
                path = Path(dest)
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(dist.locate_file(relative), path)
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), expected)
            admitted = candidate.generated_source_profile(value)
            self.assertEqual(len(admitted.raw), 2355)
            self.assertEqual(hashlib.sha256(admitted.raw).hexdigest(),
                             '8205b16956fb264841ecd8644784a0d157f87df79b17c16825dc1163433ce5d8')
            path = Path(next(iter(value['files'])))
            path.write_bytes(path.read_bytes() + b'\n# mutation')
            with self.assertRaisesRegex(ValueError, 'TORCH213_GENERATED_SOURCE_DRIFT'):
                candidate.generated_source_profile(value)


if __name__ == '__main__':
    unittest.main()
