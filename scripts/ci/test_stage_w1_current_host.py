"""Synthetic exact-source and failure-closed staging controls."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

from stage_w1_current_host import PROFILES, Profile, StageError, git_blob, stage


class HostStageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.top = Path(self.temp.name)
        self.root = self.top / "repo"
        self.root.mkdir()
        self.git("init", "--quiet")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Host stage fixture")
        directory = self.root / "unit" / "profile"
        directory.mkdir(parents=True)
        self.original = b"frozen original lock\n"
        self.current = b"reviewed current lock\n"
        (directory / "Cargo.lock").write_bytes(self.original)
        (directory / "Cargo.current.lock").write_bytes(self.current)
        code = self.root / "unit" / "data.rs"
        code.write_bytes(b"pub fn ordinary() {}\n")
        code.chmod(0o755)
        (self.root / "unselected").write_bytes(b"must not be copied")
        self.commit()
        self.profile = Profile("unit/profile", "Cargo.current.lock",
                               git_blob(self.original), git_blob(self.current),
                               sha256(self.current).hexdigest(), ("unit",))
        self.destination = self.top / "stage"

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args]).decode().strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "--quiet", "-m", "synthetic source")
        self.head = self.git("rev-parse", "HEAD")

    def run_stage(self, profile=None, verify=False, destination=None, head=None):
        return stage(self.root, head or self.head, destination or self.destination,
                     "synthetic", profile or self.profile, verify_only=verify)

    def test_exact_source_selected_lock_only_and_verify_after(self):
        # A dirty worktree copy cannot silently supply different committed
        # bytes; the source is always the exact Git tree, not the filesystem.
        (self.root / "unit/data.rs").write_bytes(b"dirty non-selected bytes")
        initial = self.git("status", "--porcelain")
        first = self.run_stage()
        self.assertEqual(first, self.run_stage(verify=True))
        self.assertEqual(first["source_commit"], self.head)
        self.assertEqual(first["source_tree"], self.git("rev-parse", "HEAD^{tree}"))
        self.assertEqual((self.destination / "unit/profile/Cargo.lock").read_bytes(), self.current)
        self.assertEqual((self.root / "unit/profile/Cargo.lock").read_bytes(), self.original)
        self.assertEqual((self.destination / "unit/data.rs").read_bytes(), b"pub fn ordinary() {}\n")
        self.assertEqual((self.destination / "unit/data.rs").stat().st_mode & 0o777, 0o755)
        self.assertFalse((self.destination / "unselected").exists())
        self.assertEqual(self.git("status", "--porcelain"), initial)
        self.assertFalse(first["production_qualification"])
        self.assertFalse(first["consensus_admission"])

    def test_selected_blob_reader_never_opens_unselected_missing_object(self):
        # A sparse/partial checkout can lack unrelated blobs; exact stage
        # must read only selected objects. The synthetic repository's
        # unselected loose blob is deliberately removed.
        oid = self.git("rev-parse", "HEAD:unselected")
        missing = self.root / ".git/objects" / oid[:2] / oid[2:]
        self.assertTrue(missing.is_file())
        missing.unlink()
        result = self.run_stage()
        self.assertEqual(len(result["files"]), 3)
        self.assertFalse((self.destination / "unselected").exists())

    def test_wrong_source_head_refused_before_create(self):
        with self.assertRaises(StageError):
            self.run_stage(head="1" * 40)
        self.assertFalse(self.destination.exists())

    def test_wrong_original_or_alternate_lock_refused(self):
        for profile in (replace(self.profile, original_blob="1" * 40),
                        replace(self.profile, alternate_blob="2" * 40)):
            with self.subTest(profile=profile), self.assertRaises(StageError):
                self.run_stage(profile=profile)
            self.assertFalse(self.destination.exists())

    def test_selected_lock_sha_must_match_even_with_matching_git_blob(self):
        with self.assertRaises(StageError):
            self.run_stage(profile=replace(self.profile, alternate_sha256="3" * 64))
        self.assertEqual((self.root / "unit/profile/Cargo.lock").read_bytes(), self.original)

    def test_existing_destination_and_source_subdirectory_refused(self):
        self.destination.mkdir()
        with self.assertRaises(FileExistsError):
            self.run_stage()
        with self.assertRaises(StageError):
            self.run_stage(destination=self.root / "stage")
        self.assertFalse((self.root / "stage").exists())

    def test_symlinked_destination_parent_refused(self):
        parent = self.top / "link"
        parent.symlink_to(self.top)
        with self.assertRaises(StageError):
            self.run_stage(destination=parent / "stage-again")

    def test_committed_symlink_refused_without_extracting(self):
        (self.root / "unit/file-link").symlink_to(self.root / "unselected")
        self.commit()
        with self.assertRaises(StageError):
            self.run_stage()
        self.assertFalse(self.destination.exists())

    def test_verify_rejects_lock_or_source_mutation(self):
        self.run_stage()
        lock = self.destination / "unit/profile/Cargo.lock"
        lock.write_bytes(self.original)
        with self.assertRaises(StageError):
            self.run_stage(verify=True)
        lock.write_bytes(self.current)
        code = self.destination / "unit/data.rs"
        code.write_bytes(b"mutated")
        with self.assertRaises(StageError):
            self.run_stage(verify=True)

    def test_verify_rejects_extra_file_and_symlink(self):
        self.run_stage()
        unexpected = self.destination / "unexpected"
        unexpected.write_text("unexpected")
        with self.assertRaises(StageError):
            self.run_stage(verify=True)
        unexpected.unlink()
        victim = self.destination / "unit/data.rs"
        victim.unlink()
        victim.symlink_to(self.root / "unit/data.rs")
        with self.assertRaises(StageError):
            self.run_stage(verify=True)

    def test_verify_rejects_hardlink_even_with_exact_bytes(self):
        self.run_stage()
        victim = self.destination / "unit/data.rs"
        victim.unlink()
        os.link(self.root / "unit/data.rs", victim)
        with self.assertRaises(StageError):
            self.run_stage(verify=True)

    def test_fixed_profiles_do_not_swap_historical_guest_or_proof_inputs(self):
        profiles = PROFILES
        self.assertEqual(set(profiles), {"native-cost", "v2-verifier", "retained-host-v2"})
        verifier = profiles["v2-verifier"]
        for profile in profiles.values():
            self.assertIn("tests/fuzz/fuzz_targets/support/work_certificate.rs", profile.paths)
        self.assertFalse(any(path.endswith("/guest.bin") or path.endswith("/w1_zkvm") for path in verifier.paths))
        self.assertEqual(verifier.original_blob, "7cdfb0225d37ec8140fb6672a57851854371030c")
        self.assertEqual(verifier.alternate_blob, "852092ffa28e0fafa3c88bde4eeb457b2af4fe3e")
        host = profiles["retained-host-v2"]
        self.assertEqual(host.alternate, "Cargo.current-retained-host.lock")
        self.assertEqual(host.original_blob, "9cb18cf7dec99a1ae25900261129784a0d2b0424")
        self.assertTrue(any(path.endswith("/guest.bin") for path in host.paths))


if __name__ == "__main__":
    unittest.main()
