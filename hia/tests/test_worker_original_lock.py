"""Authentic historical lock controls; no selected graph is an original."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_original_lock as original
from hia.tests.original_locked_graph import project_original_lock

ROOT = Path(__file__).resolve().parents[2]


class WorkerOriginalLockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = original.read_original_worker_lock(ROOT)
        cls.main = original._git_blob(ROOT, "crates/trnm-worker-agent/src/main.rs")

    def test_exact_original_lock_and_same_tree_main(self):
        self.assertEqual(sha256(self.lock).hexdigest(), original.LOCK_SHA256)
        self.assertEqual(len(self.lock), 42397)
        self.assertEqual(sha256(self.main).hexdigest(), original.MAIN_SHA256)

    def test_active_graph_is_recorded_separately(self):
        binding = original.original_worker_lock_binding(ROOT)
        self.assertEqual(binding['active_lock'], original.identity((ROOT / 'trillionnium/Cargo.lock').read_bytes()))
        self.assertEqual(binding['frozen_lock'], original.identity(self.lock))
        self.assertFalse(binding['active_graph_substituted'])
        self.assertTrue(binding['missing_original_is_failure'])

    def test_changed_lock_and_mixed_main_are_refused(self):
        for lock, main in ((self.lock + b'\n', self.main), (self.lock, self.main + b'\n')):
            with self.assertRaisesRegex(ValueError, 'source differs'):
                original.validate_original_worker_pair(lock, main)

    def test_missing_git_object_never_uses_active_lock(self):
        failed = subprocess.CompletedProcess(['git'], 128, b'', b'missing object')
        with patch.object(original.subprocess, 'run', return_value=failed) as invoked:
            with self.assertRaisesRegex(ValueError, 'unavailable'):
                original.read_original_worker_lock(ROOT)
            self.assertEqual(invoked.call_count, 1)

    def test_git_source_override_is_refused(self):
        with patch.dict(os.environ, {'GIT_WORK_TREE': '/unbound-original'}):
            with self.assertRaisesRegex(ValueError, 'Unbound original Git input'):
                original.read_original_worker_lock(ROOT)

    def test_aliased_repository_is_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'linked'
            path.symlink_to(ROOT, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'missing or aliased'):
                original.read_original_worker_lock(path)

    def test_existing_projection_guard_is_unchanged(self):
        projected = project_original_lock(self.lock, original.LOCK_SHA256,
            'trnm-original-lock-source-control', ('anyhow 1.0.103', 'serde_json 1.0.149'))
        self.assertIn(b'name = "trnm-original-lock-source-control"', projected)
        with self.assertRaisesRegex(ValueError, 'Original Cargo.lock hash differs'):
            project_original_lock(self.lock + b'\n', original.LOCK_SHA256,
                'trnm-original-lock-source-control', ('anyhow 1.0.103',))


if __name__ == '__main__':
    unittest.main()
