"""Functional boundaries of the current exact-commit Markdown checker."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from hia.tools import check_commit_links as checker

CANONICAL_SOURCE = Path(checker.__file__).resolve().parents[2] / checker.CHECKER


class CurrentCommitLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Fixture repositories contain the actual reviewed canonical source,
        # not an invented parser with a test-only production approval override.
        cls.canonical = CANONICAL_SOURCE.read_bytes()
        if checker.sha256(cls.canonical) != checker.CANONICAL_CHECKER_SHA256:
            raise AssertionError("The test input is not the reviewed current canonical source")
        cls.verifier = Path(checker.__file__).read_bytes()

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="trnm-commit-links-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.environ = {key: value for key, value in os.environ.items()
                        if key not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                                       "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"}}
        self.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                            GIT_TERMINAL_PROMPT="0")
        self.git("init", "--quiet")
        self.git("config", "user.name", "Current link checker fixture")
        self.git("config", "user.email", "commit-links@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.write(checker.CHECKER, self.canonical)
        self.write(checker.VERIFIER, self.verifier)
        self.write("docs/target.md", "# Target\n")
        self.write("assets/real.bin", b"\0real committed fixture bytes\xff")
        self.results = 0

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), *args], env=self.environ,
                              check=True, capture_output=True, timeout=15).stdout

    def write(self, name, value):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value.encode() if isinstance(value, str) else value)

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "--quiet", "-m", "immutable link fixture")
        return self.git("rev-parse", "HEAD").decode().strip()

    def check(self, commit=None):
        commit = self.commit() if commit is None else commit
        self.results += 1
        output = self.root / f"result-{self.results}"
        output.mkdir()
        return checker.check(self.repo, commit, output), output

    def test_exact_tree_needs_no_worktree_markdown_or_binary_targets(self):
        self.write("README.md", "[doc](docs/target.md) [directory](docs) [binary](assets/real.bin)\n")
        commit = self.commit()
        shutil.rmtree(self.repo / "docs")
        shutil.rmtree(self.repo / "assets")
        (self.repo / "README.md").unlink()
        result, _ = self.check(commit)
        self.assertEqual((result["result"], result["local_links"], result["markdown_files"]), ("PASS", 3, 2))
        self.assertEqual(result["canonical_checker_sha256"], checker.CANONICAL_CHECKER_SHA256)
        self.assertEqual(result["verifier_sha256"], checker.sha256(self.verifier))
        self.assertTrue(result["executed_verifier_matches_commit"])
        self.assertFalse(result["canonical_check_repository_executed"])
        self.assertFalse(result["full_repository_gate_pass_claimed"])

    def test_staged_and_untracked_documents_do_not_replace_commit_inputs(self):
        self.write("README.md", "[original](docs/target.md)\n")
        commit = self.commit()
        self.write("README.md", "[new staged error](does-not-exist.md)\n")
        self.git("add", "README.md")
        self.write("untracked.md", "[also outside the selected tree](missing)\n")
        result, _ = self.check(commit)
        self.assertEqual((result["result"], result["markdown_files"], result["local_links"]), ("PASS", 2, 1))
        self.assertFalse(result["reads_working_tree_documents"])
        self.assertFalse(result["checks_git_index"])

    def test_only_full_lowercase_commit_object_id_is_accepted(self):
        commit = self.commit()
        for value in ("HEAD", commit[:12], commit.upper(), "-" + commit, commit + "^{tree}"):
            with self.subTest(value=value), self.assertRaises(checker.Invalid):
                self.check(value)
        tree = self.git("rev-parse", commit + "^{tree}").decode().strip()
        with self.assertRaises(checker.Invalid):
            self.check(tree)

    def test_case_exact_target_required(self):
        self.write("README.md", "[wrong](Docs/target.md)\n")
        result, _ = self.check()
        self.assertEqual((result["result"], result["link_errors"]), ("FAIL", 1))

    def test_absolute_and_root_escaping_paths_fail(self):
        self.write("README.md", "[escape](../outside.md) [absolute](/docs/target.md)\n")
        result, _ = self.check()
        self.assertEqual((result["result"], result["link_errors"]), ("FAIL", 2))

    def test_percent_encoded_paths_and_parent_components(self):
        self.write("docs/space name.md", "[parent](../README.md)\n")
        self.write("README.md", "[space](docs/space%20name.md) [parent](docs/%2e%2e/assets/real.bin)\n")
        result, _ = self.check()
        self.assertEqual((result["result"], result["local_links"]), ("PASS", 3))

    def test_current_fence_inline_and_documented_scope_semantics(self):
        self.write("README.md", "[remote](https://example.invalid/not-fetched) [anchor](#unchecked)\n"
                   "[reference][label]\n[label]: missing-reference.md\n"
                   "```text\n[inside fence](missing.md)\n```\n"
                   "[local](docs/target.md#also-unchecked)\n")
        result, _ = self.check()
        self.assertEqual((result["result"], result["local_links"]), ("PASS", 1))
        self.assertFalse(result["checks_fragment_anchors"])
        self.assertFalse(result["checks_reference_style_links"])
        self.assertFalse(result["checks_external_urls"])

    def test_missing_local_target_fails(self):
        self.write("README.md", "[missing](assets/missing.bin)\n")
        result, _ = self.check()
        self.assertEqual((result["result"], result["link_errors"]), ("FAIL", 1))

    def test_committed_relative_file_and_directory_symlinks(self):
        (self.repo / "docs/alias.md").symlink_to("target.md")
        (self.repo / "alias-dir").symlink_to("docs", target_is_directory=True)
        self.write("README.md", "[alias](docs/alias.md) [directory](alias-dir/target.md)\n")
        result, _ = self.check()
        self.assertEqual((result["result"], result["local_links"], result["markdown_files"]), ("PASS", 2, 3))

    def test_committed_escaping_symlink_fails_without_host_path_access(self):
        (self.repo / "outside").symlink_to("../outside")
        self.write("README.md", "[escape](outside/target.md)\n")
        result, _ = self.check()
        self.assertEqual(result["result"], "FAIL")

    def test_committed_absolute_symlink_fails(self):
        (self.repo / "absolute").symlink_to("/not-read-by-this-test")
        self.write("README.md", "[absolute](absolute)\n")
        result, _ = self.check()
        self.assertEqual(result["result"], "FAIL")

    def test_committed_symlink_cycle_fails(self):
        (self.repo / "a").symlink_to("b")
        (self.repo / "b").symlink_to("a")
        self.write("README.md", "[loop](a)\n")
        result, _ = self.check()
        self.assertEqual(result["result"], "FAIL")

    def test_non_utf8_markdown_is_not_skipped(self):
        self.write("README.md", b"\xff\xfe")
        with self.assertRaises(UnicodeError):
            self.check()

    def test_changed_canonical_source_is_refused_even_with_original_regex(self):
        self.write(checker.CHECKER, self.canonical + b"\n# independently changed canonical source\n")
        self.assertIn(checker.FENCE, self.canonical.decode())
        self.assertIn(checker.INLINE, self.canonical.decode())
        with self.assertRaisesRegex(checker.Invalid, "reviewed current version"):
            self.check()

    def test_executed_verifier_must_match_committed_bytes(self):
        self.write(checker.VERIFIER, self.verifier + b"\n# different committed verifier\n")
        with self.assertRaisesRegex(checker.Invalid, "does not match the supplied commit"):
            self.check()

    def test_missing_committed_verifier_is_not_approved(self):
        (self.repo / checker.VERIFIER).unlink()
        with self.assertRaisesRegex(checker.Invalid, "executed verifier source is missing"):
            self.check()

    def test_missing_real_blob_requires_explicit_prefetch(self):
        self.write("README.md", "[doc](docs/target.md)\n")
        commit = self.commit()
        oid = self.git("rev-parse", commit + ":docs/target.md").decode().strip()
        (self.repo / ".git/objects" / oid[:2] / oid[2:]).unlink()
        before = self.git("for-each-ref", "--format=%(refname) %(objectname)")
        with self.assertRaisesRegex(checker.Invalid, "required real blobs are missing"):
            self.check(commit)
        self.assertEqual(before, self.git("for-each-ref", "--format=%(refname) %(objectname)"))

    def test_markdown_input_archive_is_repeatable(self):
        self.write("README.md", "[doc](docs/target.md)\n")
        commit = self.commit()
        first, one = self.check(commit)
        second, two = self.check(commit)
        self.assertEqual(first["markdown_archive_sha256"], second["markdown_archive_sha256"])
        self.assertEqual((one / "markdown-inputs.tar.gz").read_bytes(),
                         (two / "markdown-inputs.tar.gz").read_bytes())

    def test_cli_records_real_pass_and_exact_commit_refusal(self):
        self.write("README.md", "[doc](docs/target.md)\n")
        commit = self.commit()
        for value, wanted in ((commit, 0), ("HEAD", 2)):
            output = self.root / ("cli-pass" if wanted == 0 else "cli-fail")
            process = subprocess.run([sys.executable, "-B", checker.__file__, "--repo", str(self.repo),
                                      "--commit", value, "--output", str(output)], env=self.environ,
                                     capture_output=True, timeout=30)
            self.assertEqual(process.returncode, wanted, process.stderr)
            result = json.loads((output / "result.json").read_bytes())
            self.assertEqual(result["result"], "PASS" if wanted == 0 else "FAIL")
            self.assertEqual(result["schema"], checker.SCHEMA)
            self.assertFalse(result["canonical_check_repository_executed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
