"""Real Git/filesystem admission controls; fixtures do not claim native execution."""
from pathlib import Path
import importlib.util
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import unittest
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
PREFIX = "hia/platform/worker_bounded_read_exact_v1/"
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
        source = load(ROOT / PREFIX / "qualify.py", "_bounded_candidate_controls_roster")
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
        self.module = load(self.root / PREFIX / "qualify.py", "_bounded_real_fixture_" + self._testMethodName)
        self.source = self.root / PREFIX / "adapter.rs"
    def tearDown(self):
        self.temp.cleanup()
    def hidden(self):
        git(self.root, "update-index", "--assume-unchanged", "--", PREFIX + "adapter.rs")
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
        git(self.root, "rm", "--quiet", "--", PREFIX + "adapter.rs")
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
    def test_15_captured_source_executes_despite_valid_stale_bytecode(self):
        native = load(self.root / PREFIX / "native_build.py", "_bounded_native_bootstrap_fixture")
        path = self.root / "hia/tools/toolchain.py"
        original = b'MARKER = "CACHED"\n'
        current = b'MARKER = "SOURCE"\n'
        self.assertEqual(len(original), len(current))
        path.write_bytes(original)
        os.utime(path, (1700000000, 1700000000))
        cache = Path(importlib.util.cache_from_source(str(path)))
        cache.parent.mkdir(exist_ok=True)
        py_compile.compile(str(path), cfile=str(cache), doraise=True,
                           invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
        path.write_bytes(current)
        os.utime(path, (1700000000, 1700000000))
        ordinary_spec = importlib.util.spec_from_file_location("_bounded_fixture_cached_control", path)
        ordinary = importlib.util.module_from_spec(ordinary_spec)
        ordinary_spec.loader.exec_module(ordinary)
        self.assertEqual(ordinary.MARKER, "CACHED")
        source = native.read(path)
        compiled = native.load_captured_toolchain({"hia/tools/toolchain.py": source})
        self.assertEqual(compiled.MARKER, "SOURCE")
        self.assertEqual(Path(compiled.__file__), path)
        self.assertEqual(native.read(path), source)
if __name__ == "__main__":
    unittest.main(verbosity=2)
