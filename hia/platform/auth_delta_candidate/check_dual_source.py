"""Check the explicit comparator with a disposable benign candidate commit."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from . import verify_dual_source as dual
from .build import ROOT


class VerifyDualSource(unittest.TestCase):
    def test_exact_roots_and_refusals(self):
        with tempfile.TemporaryDirectory(prefix="trnm-dual-source-", dir="/tmp") as temp:
            work = Path(temp)
            repo = work / "repo"
            subprocess.run(["git", "clone", "--quiet", "--shared", "--no-checkout", ROOT, repo], check=True)
            def git(*args, data=None):
                return subprocess.check_output(["git", "--no-replace-objects", "-C", repo, *args],
                                               input=data, timeout=20)
            lock = "trillionnium/Cargo.lock"
            cargo = "trillionnium/crates/trnm-pon-node/Cargo.toml"
            git("read-tree", dual.ORACLE)
            data = git("show", dual.ORACLE + ":" + cargo) + b"\n# isolated comparison fixture\n"
            blob = git("hash-object", "-w", "--stdin", data=data).decode().strip()
            git("update-index", "--cacheinfo", "100644," + blob + "," + cargo)
            tree = git("write-tree").decode().strip()
            commit = git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                         "commit-tree", tree, "-p", dual.ORACLE, "-m", "disposable fixture").decode().strip()
            old, new = work / "old", work / "new"
            def extract(path, oid):
                path.mkdir()
                tar = git("archive", oid, *dual.ROOTS)
                subprocess.run(["tar", "xf", "-", "-C", path], input=tar, check=True, timeout=20)
            extract(old, dual.ORACLE)
            extract(new, commit)
            with patch.object(dual, "git", git):
                self.assertEqual(dual.verify(old, new, commit, tree)["candidate"]["commit"], commit)
                for args in ((new, old, commit, tree), (new, new, commit, tree),
                             (old, new, "HEAD", tree), (old, new, commit, commit)):
                    with self.assertRaises(ValueError):
                        dual.verify(*args)
                file = new / lock
                raw = file.read_bytes()
                file.write_bytes(raw + b"\n")
                with self.assertRaises(ValueError):
                    dual.verify(old, new, commit, tree)
                file.write_bytes(raw)
                target = new / cargo
                target.unlink()
                with self.assertRaises(ValueError):
                    dual.verify(old, new, commit, tree)
                target.symlink_to(old / cargo)
                with self.assertRaises(ValueError):
                    dual.verify(old, new, commit, tree)


if __name__ == "__main__":
    unittest.main()
