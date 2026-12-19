"""Opt-in source binding controls; no Cargo compilation or executable launch."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import test_release_unsigned_candidate as release


@contextmanager
def retained_source():
    with tempfile.TemporaryDirectory(prefix="trnm-release-frozen-source-") as tmp:
        directory = Path(tmp) / "original"
        inventory = release.original_source_inventory()
        release.extract_original_source(directory, inventory)
        yield directory, inventory


class ReleaseUnsignedFrozenSource(unittest.TestCase):
    def test_rejects_byte_mode_link_missing_and_extra_source(self):
        with retained_source() as (directory, inventory):
            lock = directory / "trillionnium/Cargo.lock"
            raw = lock.read_bytes()
            mode = lock.stat().st_mode & 0o777
            lock.write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "source byte/mode differs"):
                release.verify_original_source(directory, inventory)
            lock.write_bytes(raw)
            lock.chmod(mode ^ 0o100)
            with self.assertRaisesRegex(ValueError, "source byte/mode differs"):
                release.verify_original_source(directory, inventory)
            lock.chmod(mode)
            duplicate = directory.parent / "same-inode-lock"
            os.link(lock, duplicate)
            with self.assertRaisesRegex(ValueError, "linked or nonregular"):
                release.verify_original_source(directory, inventory)
            duplicate.unlink()
            lock.unlink()
            lock.symlink_to(release.ROOT / "trillionnium/Cargo.lock")
            with self.assertRaisesRegex(ValueError, "linked or nonregular"):
                release.verify_original_source(directory, inventory)
            lock.unlink()
            with self.assertRaisesRegex(ValueError, "missing source"):
                release.verify_original_source(directory, inventory)
            lock.write_bytes(raw)
            lock.chmod(mode)
            (directory / ".cargo").mkdir()
            with self.assertRaisesRegex(ValueError, "source root entries"):
                release.verify_original_source(directory, inventory)
            (directory / ".cargo").rmdir()
            release.verify_original_source(directory, inventory)

    def test_locked_build_uses_retained_lock_and_rechecks_after_execution(self):
        worktree = release.ROOT
        with tempfile.TemporaryDirectory(prefix="trnm-release-live-lock-control-") as tmp:
            live = Path(tmp)
            (live / "trillionnium").mkdir()
            candidate_lock = live / "trillionnium/Cargo.lock"
            candidate_lock.write_bytes(b"deliberately distinct candidate lock\n")
            channel = (worktree / "rust-toolchain.toml").read_bytes()
            (live / "rust-toolchain.toml").write_bytes(channel)
            toolchain = live / "selected-toolchain"
            version = release.tomllib.loads(channel.decode())["toolchain"]["channel"]
            rustc = toolchain / "bin/rustc"
            cargo = toolchain / "bin/cargo"
            requested = str(rustc)
            real_output = subprocess.check_output
            real_run = subprocess.run
            stages = []

            def command_output(argv, **kwargs):
                if str(argv[0]) == requested:
                    if argv[1:] == ["--version"]:
                        return f"rustc {version} fixture".encode()
                    if argv[1:] == ["--print", "sysroot"]:
                        path = str(toolchain)
                        return path if kwargs.get("text") else path.encode()
                return real_output(argv, **kwargs)

            def command_run(argv, **kwargs):
                if argv[0] == cargo:
                    workspace = kwargs["cwd"] / "trillionnium"
                    self.assertNotEqual(workspace, candidate_lock.parent)
                    self.assertEqual(argv[argv.index("--manifest-path") + 1], workspace / "Cargo.toml")
                    self.assertIn("--locked", argv)
                    self.assertIn("--offline", argv)
                    self.assertEqual(hashlib.sha256((workspace / "Cargo.lock").read_bytes()).hexdigest(),
                                     release.frozen.LOCK)
                    library = argv[argv.index("--target-dir") + 1] / "debug/reference.rlib"
                    crate = workspace / "crates/trnm-release-bundle"
                    stages.append("build")
                    events = [{"reason": "compiler-artifact", "features": [], "fresh": False,
                               "manifest_path": str(crate / "Cargo.toml"),
                               "target": {"name": "trnm_release_bundle", "kind": ["lib"],
                                          "src_path": str(crate / "src/lib.rs")},
                               "filenames": [str(library)]},
                              {"reason": "build-finished", "success": True}]
                    return subprocess.CompletedProcess(argv, 0, json.dumps(events[0]).encode() +
                                                       b"\n" + json.dumps(events[1]).encode(), b"")
                if argv[0] == rustc:
                    stages.append("link")
                    return subprocess.CompletedProcess(argv, 0, b"", b"")
                if Path(argv[0]).name == "original-release-v0":
                    stages.append("execute")
                    (kwargs["cwd"] / "trillionnium/Cargo.lock").write_bytes(b"post-execution drift")
                    return subprocess.CompletedProcess(argv, 0, b"", b"")
                return real_run(argv, **kwargs)

            toolchain.mkdir()
            with (patch.object(release, "ROOT", live),
                  patch.dict(os.environ, {"TRNM_HIA_RUSTC": requested}),
                  patch.object(subprocess, "check_output", side_effect=command_output),
                  patch.object(subprocess, "run", side_effect=command_run),
                  self.assertRaisesRegex(ValueError, "source byte/mode differs")):
                release.locked_original_report(release.ADAPTER, b"")
            self.assertEqual(stages, ["build", "link", "execute"])
            self.assertEqual(candidate_lock.read_bytes(), b"deliberately distinct candidate lock\n")


if __name__ == "__main__":
    unittest.main()
