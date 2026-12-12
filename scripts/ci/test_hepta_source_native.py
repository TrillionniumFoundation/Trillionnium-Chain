"""Normal evidence/source integrity controls; no native execution."""
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('check_hepta_source_native.py')
SPEC = importlib.util.spec_from_file_location('hepta_source_native', SCRIPT)
reader = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reader)


class SourceNativeCorrespondenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='hepta-native-readback-')
        self.root = Path(self.temporary.name)
        paths = [reader.CRATE / name for name in (*reader.PINNED_FILES, 'Cargo.lock')]
        paths += [reader.EVIDENCE / name for name in (*reader.ARCHIVES, 'planned-tests-original.json')]
        for relative in paths:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(reader.ROOT / relative, target)

    def tearDown(self):
        self.temporary.cleanup()

    def test_exact_candidate_and_original_receipts(self):
        result = reader.check(self.root)
        self.assertEqual(result['original_native_tests'], 22)
        self.assertEqual(result['tests_executed_by_this_readback'], 0)
        self.assertFalse(result['qualification'])

    def test_changed_source_is_refused(self):
        path = self.root / reader.CRATE / 'src/source_owner.rs'
        path.write_bytes(path.read_bytes() + b'\n')
        with self.assertRaisesRegex(reader.Invalid, 'differs from executed source'):
            reader.check(self.root)

    def test_changed_dependency_path_is_refused(self):
        path = self.root / reader.CRATE / 'Cargo.toml'
        raw = path.read_bytes().replace(b'../../../hepta-private-ci', b'../../../other-hepta')
        path.write_bytes(raw)
        with self.assertRaisesRegex(reader.Invalid, 'differs from executed source'):
            reader.check(self.root)

    def test_missing_lock_is_refused(self):
        (self.root / reader.CRATE / 'Cargo.lock').unlink()
        with self.assertRaisesRegex(reader.Invalid, 'absent or oversized'):
            reader.check(self.root)

    def test_same_bytes_symlink_is_refused(self):
        path = self.root / reader.CRATE / 'src/lib.rs'
        replacement = path.with_suffix('.saved')
        path.rename(replacement)
        path.symlink_to(replacement.name)
        with self.assertRaisesRegex(reader.Invalid, 'source alias'):
            reader.check(self.root)

    def test_replacing_success_archive_is_refused(self):
        path = self.root / reader.EVIDENCE / 'native-result-03.tar.gz'
        path.write_bytes(path.read_bytes() + b'\x00')
        with self.assertRaisesRegex(reader.Invalid, 'changed original execution archive'):
            reader.check(self.root)

    def test_deleting_original_failure_is_refused(self):
        (self.root / reader.EVIDENCE / 'native-result-01.tar.gz').unlink()
        with self.assertRaisesRegex(reader.Invalid, 'absent or oversized'):
            reader.check(self.root)

    def test_changed_test_plan_is_refused(self):
        path = self.root / reader.EVIDENCE / 'planned-tests-original.json'
        path.write_bytes(path.read_bytes().replace(b'22', b'21'))
        with self.assertRaisesRegex(reader.Invalid, 'reviewed test plan drift'):
            reader.check(self.root)


if __name__ == '__main__':
    unittest.main()
