"""Regression coverage for the M14 qualification's actual Git index context."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from hia.platform.confirmation_query_v1.qualify import git_context, identity


class ConfirmationQueryGitContextTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="m14-git-context-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.env = {
            "HOME": str(Path.home()),
            "PATH": os.defpath,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_AUTHOR_NAME": "HIA regression fixture",
            "GIT_AUTHOR_EMAIL": "hia-regression@example.invalid",
            "GIT_COMMITTER_NAME": "HIA regression fixture",
            "GIT_COMMITTER_EMAIL": "hia-regression@example.invalid",
            "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
            "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
        }
        self.primary = self.root / "ordinary checkout"
        self.primary.mkdir()
        self.git(self.primary, "init", "-q", "-b", "main")
        (self.primary / "source.txt").write_bytes(b"initial\n")
        self.git(self.primary, "add", "source.txt")
        self.git(self.primary, "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
        self.linked = self.root / "linked checkout"
        self.git(self.primary, "worktree", "add", "--detach", str(self.linked), "HEAD")

    def git(self, root, *arguments, env=None):
        return subprocess.run(
            ["git", "--no-replace-objects", "-C", str(root), *arguments],
            env=self.env if env is None else env,
            capture_output=True, check=True, timeout=30,
        ).stdout

    def index(self, root, env=None):
        raw = self.git(root, "rev-parse", "--path-format=absolute",
                       "--git-path", "index", env=env)
        return Path(os.fsdecode(raw.removesuffix(b"\n")))

    def test_ordinary_checkout_keeps_existing_context_digests(self):
        observed = git_context(self.env, self.primary)
        self.assertEqual(observed["index"], identity((self.primary / ".git/index").read_bytes()))
        commands = {
            "head": ["rev-parse", "HEAD"],
            "stage": ["ls-files", "--stage", "-z"],
            "flags": ["ls-files", "-v", "-z"],
            "refs": ["show-ref"],
        }
        for name, command in commands.items():
            self.assertEqual(observed[name], identity(self.git(self.primary, *command)))

    def test_linked_worktree_resolves_its_own_index(self):
        self.assertTrue((self.linked / ".git").is_file())
        with self.assertRaises(NotADirectoryError):
            (self.linked / ".git/index").read_bytes()
        observed = git_context(self.env, self.linked)
        self.assertEqual(observed["index"], identity(self.index(self.linked).read_bytes()))
        self.assertNotEqual(self.index(self.linked), self.index(self.primary))

    def test_staged_worktree_change_is_not_hidden_by_common_index(self):
        primary = git_context(self.env, self.primary)
        before = git_context(self.env, self.linked)
        (self.linked / "source.txt").write_bytes(b"linked update\n")
        self.git(self.linked, "add", "source.txt")
        after = git_context(self.env, self.linked)
        self.assertNotEqual(after["index"], before["index"])
        self.assertNotEqual(after["stage"], before["stage"])
        self.assertEqual(after["head"], before["head"])
        self.assertEqual(after["refs"], before["refs"])
        self.assertEqual(git_context(self.env, self.primary), primary)

    def test_alternate_index_follows_the_exact_git_environment(self):
        original = git_context(self.env, self.linked)
        alternate = self.root / "alternate index"
        alternate.write_bytes(self.index(self.linked).read_bytes())
        env = {**self.env, "GIT_INDEX_FILE": str(alternate)}
        self.git(self.linked, "update-index", "--assume-unchanged", "source.txt", env=env)
        selected = git_context(env, self.linked)
        self.assertEqual(selected["index"], identity(alternate.read_bytes()))
        self.assertNotEqual(selected["index"], original["index"])
        self.assertNotEqual(selected["flags"], original["flags"])
        self.assertEqual(git_context(self.env, self.linked), original)

    def test_missing_selected_index_does_not_produce_a_receipt(self):
        env = {**self.env, "GIT_INDEX_FILE": str(self.root / "missing index")}
        with self.assertRaises(FileNotFoundError):
            git_context(env, self.linked)
        self.assertFalse((self.root / "missing index").exists())

    def test_context_observation_preserves_both_index_files(self):
        paths = [self.index(self.primary), self.index(self.linked)]
        before = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in paths}
        git_context(self.env, self.primary)
        git_context(self.env, self.linked)
        after = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in paths}
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
