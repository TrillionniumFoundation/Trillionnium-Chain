"""Source-only controls for the current-file and frozen-dependency boundaries."""
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from hia.tests import history_import_page_original as comparator


class HistoryImportPageOriginalSource(unittest.TestCase):
    def setUp(self):
        self.original = {
            name: (comparator.ROOT / (comparator.PREFIX + name)).read_bytes()
            for name in comparator.SOURCES
        }

    def fixture(self, changed):
        temporary = tempfile.TemporaryDirectory(prefix="trnm-history-source-control-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        for name, raw in changed.items():
            path = root / (comparator.PREFIX + name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        return root

    def test_actual_current_files_preserve_frozen_dependency_bytes(self):
        extracted = comparator.exact_source()
        self.assertEqual(sha256(extracted).hexdigest(), comparator.EXTRACTED_SHA256)
        self.assertIn(b"fn validate_page(", extracted)

    def test_unrelated_byte_change_still_requires_complete_file_review(self):
        changed = dict(self.original)
        changed["ingress.rs"] += b"\n// Unreviewed unrelated source change.\n"
        with mock.patch.object(comparator, "ROOT", self.fixture(changed)), \
                mock.patch.object(comparator, "run") as run:
            with self.assertRaisesRegex(ValueError, "Frozen history validator source changed"):
                comparator.exact_source()
        run.assert_called_once_with([
            "git", "diff", "--quiet", "HEAD", "--",
            *(comparator.PREFIX + name for name in comparator.SOURCES),
        ])

    def test_full_file_rebinding_cannot_change_the_compared_dependency(self):
        changed = dict(self.original)
        # A semantically equivalent whitespace edit still changes the exact
        # original comparator bytes and requires separate explicit review.
        changed["ingress.rs"] = changed["ingress.rs"].replace(
            b"const MAX_FRAME: usize = ", b"const MAX_FRAME: usize =  ", 1)
        rebound = {name: sha256(raw).hexdigest() for name, raw in changed.items()}
        with mock.patch.object(comparator, "ROOT", self.fixture(changed)), \
                mock.patch.object(comparator, "SOURCES", rebound), \
                mock.patch.object(comparator, "run"):
            with self.assertRaisesRegex(ValueError, "dependency bytes changed"):
                comparator.exact_source()

    def test_missing_or_duplicated_dependency_is_refused_even_after_file_review(self):
        for replacement in (b"const RENAMED_FRAME: usize = ",
                            b"const MAX_FRAME: usize = 1;\nconst MAX_FRAME: usize = "):
            changed = dict(self.original)
            changed["ingress.rs"] = changed["ingress.rs"].replace(
                b"const MAX_FRAME: usize = ", replacement, 1)
            rebound = {name: sha256(raw).hexdigest() for name, raw in changed.items()}
            with self.subTest(replacement=replacement), \
                    mock.patch.object(comparator, "ROOT", self.fixture(changed)), \
                    mock.patch.object(comparator, "SOURCES", rebound), \
                    mock.patch.object(comparator, "run"):
                with self.assertRaisesRegex(ValueError, "Missing unique original validation dependency"):
                    comparator.exact_source()

    def test_dirty_source_refusal_is_not_swallowed(self):
        error = subprocess.CalledProcessError(1, ["git", "diff"])
        with mock.patch.object(comparator, "run", side_effect=error):
            with self.assertRaises(subprocess.CalledProcessError):
                comparator.exact_source()


if __name__ == "__main__":
    unittest.main()
