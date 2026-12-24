"""Import recursion and strict POSIX path admission regressions."""
import importlib.machinery
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import llm_python_runtime_contract as contract


class StrictPathAdmissionTests(unittest.TestCase):
    def test_active_finder_no_lazy_import_and_exact_pin(self):
        # PathFinder is the real filesystem finder, even if the interpreter has
        # a frozen ntpath. 3.12.3 pathlib lazily imports this very module; with
        # an active finder and emptied module cache the old resolver recursed.
        spec = importlib.machinery.PathFinder.find_spec('ntpath')
        self.assertIsNotNone(spec)
        self.assertIsInstance(spec.loader, importlib.machinery.SourceFileLoader)
        origin = contract.canonical_path(spec.origin)
        expected = contract.file_digest(origin)[0]
        absent = contract.PinnedImports({})
        pinned = contract.PinnedImports({origin: expected})
        wrong = contract.PinnedImports({origin: 'f' * 64})
        for guard, verdict in ((absent, 'absent'), (pinned, 'exact'), (wrong, 'wrong')):
            with self.subTest(verdict=verdict), \
                    mock.patch.dict(sys.modules, {'io': io}, clear=True), \
                    mock.patch.object(sys, 'meta_path', [guard, *sys.meta_path]):
                if verdict == 'absent':
                    with self.assertRaisesRegex(ValueError, 'UNDECLARED_IMPORT'):
                        guard.find_spec('ntpath')
                else:
                    actual = guard.find_spec('ntpath')
                    self.assertIs(type(actual.loader), contract.PinnedPythonSource)
                    self.assertEqual(actual.loader.path, origin)
                    if verdict == 'exact':
                        code = actual.loader.get_code('ntpath')
                        self.assertEqual(code.co_filename, origin)
                    else:
                        with self.assertRaisesRegex(ValueError, 'IMPORT_BYTE_DRIFT'):
                            actual.loader.get_code('ntpath')

    def test_strict_resolve_matches_canonical_path_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / 'source.py'
            target.write_bytes(b'x = 1\n')
            link = root / 'alias.py'
            link.symlink_to(target)
            self.assertEqual(contract.canonical_path(link), str(target.resolve(strict=True)))
            self.assertEqual(contract.file_digest(link), contract.file_digest(target))
            broken = root / 'broken'
            broken.symlink_to(root / 'missing')
            with self.assertRaises(FileNotFoundError):
                contract.canonical_path(broken)
            cycle = root / 'cycle'
            cycle.symlink_to(cycle)
            with self.assertRaises(OSError):
                contract.canonical_path(cycle)
            with self.assertRaises(NotADirectoryError):
                contract.canonical_path(str(target / 'not-a-directory'))


if __name__ == '__main__':
    unittest.main()
