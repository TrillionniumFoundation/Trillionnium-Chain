"""Real Git/filesystem admission controls; fixtures do not claim native execution."""
from pathlib import Path
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
PREFIX = "hia/platform/worker_bounded_read_consumer_v1/"
EXACT = "hia/platform/worker_bounded_read_exact_v1/"
def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    exec(compile(Path(path).read_bytes(), str(path), "exec"), module.__dict__)
    return module
def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    p = subprocess.run(["git", "--no-replace-objects", "-C", str(root), *args],
                       env=env, capture_output=True, timeout=60)
    if p.returncode:
        raise AssertionError((args, p.returncode, p.stderr))
    return p.stdout
class SourceAdmission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory(prefix="bounded-read-source-controls-")
        cls.base = Path(cls.workspace.name) / "base"
        cls.base.mkdir()
        source = load(ROOT / PREFIX / "publish.py", "_bounded_candidate_controls_roster")
        cls.roster = source.SOURCES
        for name in cls.roster:
            destination = cls.base / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read(ROOT / name)[0])
            destination.chmod(source.SOURCE_MODES[name])
        git(cls.base, "init", "--quiet", "--initial-branch=fixture")
        git(cls.base, "config", "user.name", "Qualification Fixture")
        git(cls.base, "config", "user.email", "fixture@invalid.example")
        git(cls.base, "add", ".")
        git(cls.base, "commit", "--quiet", "-m", "Real source admission fixture")
        cls.head = git(cls.base, "rev-parse", "HEAD").decode().strip()
    @classmethod
    def tearDownClass(cls):
        cls.workspace.cleanup()
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="bounded-read-source-case-")
        self.root = Path(self.temp.name) / "source"
        shutil.copytree(self.base, self.root)
        self.module = load(self.root / PREFIX / "publish.py", "_bounded_real_fixture_" + self._testMethodName)
        self.source = self.root / EXACT / "adapter.rs"
    def tearDown(self):
        self.temp.cleanup()
    def hidden(self):
        git(self.root, "update-index", "--assume-unchanged", "--", EXACT + "adapter.rs")
    def refused(self, root=None, head=None):
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.module.capture(root or self.root, head or self.head)
    def test_01_exact_real_commit_accepts_complete_sources(self):
        report = self.module.capture(self.root, self.head)
        self.assertEqual(set(report["sources"]), set(self.roster))
        self.assertEqual(report["head"], self.head)
    def test_02_wrong_head_refuses(self):
        self.refused(head="0" * 40)
    def test_03_different_actual_root_refuses(self):
        other = Path(self.temp.name) / "other"
        other.mkdir()
        self.refused(root=other)
    def test_04_root_alias_refuses(self):
        alias = Path(self.temp.name) / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.refused(root=alias)
    def test_05_untracked_source_refuses(self):
        (self.root / "unreviewed-source.rs").write_text("fn changed() {}\n")
        self.refused()
    def test_06_git_hidden_byte_change_refuses(self):
        self.hidden()
        self.source.write_bytes(self.source.read_bytes() + b"\n")
        self.assertEqual(git(self.root, "status", "--porcelain"), b"")
        self.refused()
    def test_07_git_hidden_missing_source_refuses(self):
        self.hidden()
        self.source.unlink()
        self.refused()
    def test_08_git_hidden_symlink_refuses(self):
        self.hidden()
        target = Path(self.temp.name) / "actual-bytes"
        self.source.rename(target)
        self.source.symlink_to(target)
        self.refused()
    def test_09_git_hidden_hardlink_refuses(self):
        self.hidden()
        os.link(self.source, Path(self.temp.name) / "other-link")
        self.refused()
    def test_10_executable_source_mode_refuses(self):
        self.hidden()
        self.source.chmod(0o755)
        self.refused()
    def test_11_private_source_mode_refuses(self):
        self.hidden()
        self.source.chmod(0o600)
        self.refused()
    def test_12_missing_real_git_source_refuses(self):
        git(self.root, "rm", "--quiet", "--", EXACT + "adapter.rs")
        git(self.root, "commit", "--quiet", "-m", "Actual fixture commit missing one required input")
        head = git(self.root, "rev-parse", "HEAD").decode().strip()
        self.refused(head=head)
    def test_13_git_flag_interval_change_refuses(self):
        before = self.module.capture(self.root, self.head)
        self.hidden()
        with self.assertRaises(ValueError):
            self.module.unchanged(self.root, self.head, before)
    def test_14_same_bytes_replaced_inode_refuses(self):
        before = self.module.capture(self.root, self.head)
        replacement = Path(self.temp.name) / "replacement"
        replacement.write_bytes(self.source.read_bytes())
        replacement.chmod(0o644)
        os.replace(replacement, self.source)
        self.assertEqual(git(self.root, "status", "--porcelain"), b"")
        with self.assertRaises(ValueError):
            self.module.unchanged(self.root, self.head, before)
    def archive(self):
        real_hex = ROOT / self.module.HEX
        if real_hex.exists():
            raw = bytes.fromhex(self.module.read(real_hex)[0].decode("ascii"))
        else:
            path = Path(os.environ["TRNM_BOUNDED_READ_CONTROL_ARCHIVE"])
            raw = self.module.read(path)[0]
        self.module.inspect_archive(raw)
        return raw
    def commit_current(self):
        git(self.root, "add", ".")
        git(self.root, "commit", "--quiet", "-m", "Actual bounded publication control")
        self.head = git(self.root, "rev-parse", "HEAD").decode().strip()
    def seal_outputs(self):
        archive = self.archive()
        source = self.module.capture(self.root, self.head)["sources"]
        source = {name: {key: source[name][key] for key in ("bytes", "sha256")}
                  for name in self.module.SOURCES}
        files = {self.module.MANIFEST: self.module.manifest_bytes(source, archive),
                 self.module.HEX: archive.hex().encode("ascii")}
        for name, raw in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            path.chmod(0o644)
        self.commit_current()
        return files
    def publication_refused(self):
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.module.verify_existing(self.root, self.head)
    def test_15_complete_committed_publication_accepts(self):
        files = self.seal_outputs()
        observed = self.module.verify_existing(self.root, self.head)
        self.assertEqual(set(observed["outputs"]), set(files))
        self.assertEqual(observed["archive"], self.module.ARCHIVE)
    def test_16_stale_manifest_refuses_even_after_real_source_commit(self):
        self.seal_outputs()
        self.source.write_bytes(self.source.read_bytes() + b"\n")
        self.commit_current()
        self.assertEqual(git(self.root, "status", "--porcelain"), b"")
        self.publication_refused()
    def test_17_manifest_encoding_roster_and_compiler_are_exact(self):
        original = self.seal_outputs()[self.module.MANIFEST]
        path = self.root / self.module.MANIFEST
        rows = original.splitlines(keepends=True)
        variants = (original[:-1], original + b"\n", original.replace(b"\n", b"\r\n"),
                    b"unknown\n" + b"".join(rows[1:]),
                    b"".join(rows[:3] + rows[3:][::-1]),
                    original.replace(self.module.COMPILER["sha256"].encode(), b"0" * 64, 1))
        for raw in variants:
            with self.subTest(value=raw[:30]):
                path.write_bytes(raw)
                self.commit_current()
                self.publication_refused()
    def test_18_archive_replacement_cannot_be_blessed_by_manifest(self):
        files = self.seal_outputs()
        archive = bytearray(self.archive())
        archive[-1] ^= 1
        (self.root / self.module.HEX).write_bytes(archive.hex().encode("ascii"))
        altered = files[self.module.MANIFEST].replace(self.module.ARCHIVE["sha256"].encode(),
                      self.module.identity(archive)["sha256"].encode(), 1)
        (self.root / self.module.MANIFEST).write_bytes(altered)
        self.commit_current()
        self.publication_refused()
    def test_19_noncanonical_hex_is_refused(self):
        original = self.seal_outputs()[self.module.HEX]
        path = self.root / self.module.HEX
        for raw in (original.upper(), original + b"\n", original[:-1], b" " + original[1:]):
            with self.subTest(value=raw[:24]):
                path.write_bytes(raw)
                self.commit_current()
                self.publication_refused()
    def test_20_loader_roster_requires_exact_literal_order(self):
        raw = self.module.read(self.root / self.module.LOADER)[0]
        self.assertEqual(self.module.loader_roster(raw), self.module.SOURCES)
        first, second = (('"' + name + '",').encode() for name in self.module.SOURCES[:2])
        variants = (raw.replace(first, b"", 1), raw.replace(first, first + b"\n" + first, 1),
                    raw.replace(first, b'concat!("AGENTS", ".md"),', 1),
                    raw.replace(first, b'"../AGENTS.md",', 1),
                    raw.replace(first, b"@FIRST@", 1).replace(second, first, 1).replace(b"@FIRST@", second, 1),
                    raw + b'\nconst SOURCES: &[&str] = &["duplicate"];\n')
        for changed in variants:
            with self.subTest(value=changed[-70:]), self.assertRaises(ValueError):
                self.module.loader_roster(changed)
    def test_21_output_hardlink_and_private_mode_are_refused(self):
        self.seal_outputs()
        path = self.root / self.module.HEX
        alias = Path(self.temp.name) / "publication-link"
        os.link(path, alias)
        self.publication_refused()
        alias.unlink()
        path.chmod(0o600)
        self.publication_refused()
    def test_22_publication_inode_interval_is_bound(self):
        self.seal_outputs()
        before = self.module.capture(self.root, self.head, True)
        path = self.root / self.module.MANIFEST
        replacement = Path(self.temp.name) / "manifest-replacement"
        replacement.write_bytes(path.read_bytes())
        replacement.chmod(0o644)
        os.replace(replacement, path)
        self.assertEqual(git(self.root, "status", "--porcelain"), b"")
        with self.assertRaises(ValueError):
            self.module.unchanged(self.root, self.head, before, True)

    def test_23_same_inode_byte_restoration_changes_artifact_identity(self):
        qualifier = load(self.root / PREFIX / "qualify.py",
                         "_bounded_artifact_interval_" + self._testMethodName)
        before = qualifier.artifact_identity(self.source)
        original = self.source.read_bytes()
        info = self.source.stat()
        self.source.write_bytes(original + b"\n")
        self.source.write_bytes(original)
        os.utime(self.source, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000_000),
                 follow_symlinks=False)
        after = qualifier.artifact_identity(self.source)
        self.assertNotEqual(before, after)
        self.assertEqual({k: v for k, v in before.items() if k != "physical"},
                         {k: v for k, v in after.items() if k != "physical"})
        self.assertEqual(len(before["physical"]), 9)
        self.assertEqual(len(after["physical"]), 9)
        self.assertNotEqual(before["physical"], after["physical"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
