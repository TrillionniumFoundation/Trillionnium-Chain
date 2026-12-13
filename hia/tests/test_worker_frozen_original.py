"""Real-Git source-boundary controls; no native/runtime qualification is claimed."""
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.tests import worker_adapter_tx_receipt_probe as probe
from hia.tests import worker_frozen_original as frozen
from hia.tests import check_worker_task_lock_consumer as retained

ROOT = Path(__file__).resolve().parents[2]


def git(root, *arguments):
    return subprocess.run(["git", "--no-replace-objects", "-C", str(root), *arguments],
                          capture_output=True, check=True, timeout=45).stdout


class FrozenWorkerSourceBindingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="worker-frozen-binding-test-")
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name)
        self.source = self.parent / "source"
        self.source.mkdir()
        git(self.source, "init", "--quiet")
        objects = Path(git(ROOT, "rev-parse", "--git-path", "objects").decode().strip())
        if not objects.is_absolute():
            objects = ROOT / objects
        (self.source / ".git/objects/info/alternates").write_text(
            str(objects.resolve(strict=True)) + "\n")
        tree = git(ROOT, "rev-parse", "HEAD:trillionnium").decode().strip()
        git(self.source, "read-tree", "--prefix=trillionnium/", tree)
        git(self.source, "checkout-index", "--all")
        review = self.source / frozen.REVIEW
        review.parent.mkdir(parents=True)
        review.write_bytes(frozen.canonical(frozen.render_review(self.source, tree)))
        git(self.source, "add", "--", str(frozen.REVIEW))
        self.head = self.commit()
        self.output = self.parent / "output"
        self.output.mkdir()

    def commit(self):
        tree = git(self.source, "write-tree").decode().strip()
        head = git(self.source, "-c", "user.name=HIA source boundary control",
                   "-c", "user.email=hia-source-boundary@example.invalid",
                   "commit-tree", tree, "-m", "Isolated exact source-boundary fixture").decode().strip()
        git(self.source, "update-ref", "HEAD", head)
        return head

    @contextmanager
    def bound_source(self):
        # Only paths point at a disposable real repository. All actual source,
        # Git, per-file review and original restoration checks still execute.
        workspace = self.source / "trillionnium"
        with ExitStack() as stack:
            for module, name, value in (
                (probe, "ROOT", self.source), (retained, "ROOT", self.source),
                (retained, "WORKSPACE", workspace),
                (retained, "AGENT", workspace / "crates/trnm-worker-agent"),
                (retained, "BOUNDARY", workspace / "crates/trnm-worker-task-state-boundary"),
            ):
                stack.enter_context(patch.object(module, name, value))
            yield

    def prepare(self, head=None):
        with self.bound_source():
            return probe.prepare(self.output, frozen_candidate_head=head or self.head)

    def refuse(self, *, head=None, message=None):
        with self.assertRaisesRegex(ValueError, message or ".+"):
            self.prepare(head)
        self.assertEqual(list(self.output.iterdir()), [])

    def update_review(self):
        tree = git(self.source, "rev-parse", "HEAD:trillionnium").decode().strip()
        (self.source / frozen.REVIEW).write_bytes(
            frozen.canonical(frozen.render_review(self.source, tree)))
        git(self.source, "add", "--", str(frozen.REVIEW))
        self.head = self.commit()

    def test_exact_review_keeps_frozen_oracle_and_current_candidate_distinct(self):
        current = git(self.source, "rev-parse", "HEAD:trillionnium").decode().strip()
        self.assertNotEqual(current, frozen.RUST_TREE)
        main, _, tests = self.prepare()
        for name, observed in (("src/main.rs", main.encode()), ("src/tests.rs", tests)):
            path = "trillionnium/crates/trnm-worker-agent/" + name
            self.assertEqual(observed, git(self.source, "show", frozen.BASE + ":" + path))
        flush = "trillionnium/crates/trnm-worker-agent/src/flush_submission.rs"
        self.assertEqual((self.output / flush).read_bytes(),
                         git(self.source, "show", frozen.BASE + ":" + flush))
        self.assertFalse((self.output / "trillionnium/crates/trnm-worker-agent/src/native_ack_append.rs").exists())
        binding = json.loads((self.output / "frozen-worker-binding.json").read_text())
        self.assertEqual(binding["candidate"]["tested_commit"], self.head)
        self.assertEqual(binding["candidate_rust_tree"], current)
        self.assertEqual(binding["original"]["rust_tree"], frozen.RUST_TREE)
        self.assertEqual(binding["original"]["commit"], frozen.BASE)
        self.assertFalse(binding["whole_native_worker_qualified"])
        self.assertTrue(binding["reviewed_changes"])

    def test_default_prepare_still_refuses_changed_workspace(self):
        with self.bound_source(), self.assertRaisesRegex(ValueError, "retained Worker Rust tree changed"):
            probe.prepare(self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_wrong_exact_candidate_head_refuses(self):
        self.refuse(head="0" * 40)

    def test_unstaged_original_change_refuses(self):
        path = self.source / "trillionnium/Cargo.lock"
        path.write_bytes(path.read_bytes() + b"\n# unstaged mutation\n")
        self.refuse(message="clean")

    def test_staged_original_change_refuses(self):
        path = self.source / "trillionnium/Cargo.lock"
        path.write_bytes(path.read_bytes() + b"\n# staged mutation\n")
        git(self.source, "add", "--", "trillionnium/Cargo.lock")
        self.refuse(message="clean")

    def test_unreviewed_clean_native_source_change_refuses(self):
        name = "trillionnium/crates/trnm-worker-agent/src/native_ack_append.rs"
        path = self.source / name
        path.write_bytes(path.read_bytes() + b"\n// unreviewed native change\n")
        git(self.source, "add", "--", name)
        self.head = self.commit()
        self.assertFalse(git(self.source, "status", "--porcelain").strip())
        self.refuse(message="exact per-file review")

    def test_wrong_per_file_digest_refuses_even_with_correct_candidate_tree(self):
        path = self.source / frozen.REVIEW
        value = json.loads(path.read_text())
        row = next(row for row in value["changes"] if row["after"])
        row["after"]["sha256"] = "0" * 64
        path.write_bytes(frozen.canonical(value))
        git(self.source, "add", "--", str(frozen.REVIEW))
        self.head = self.commit()
        self.refuse(message="exact per-file review")

    def test_review_cannot_admit_changed_original_business_source(self):
        name = "trillionnium/crates/trnm-worker-agent/src/main.rs"
        path = self.source / name
        path.write_bytes(path.read_bytes() + b"\n// original source mutation\n")
        git(self.source, "add", "--", name)
        self.head = self.commit()
        self.update_review()
        self.refuse(message="Original Worker source or complete test changed")

    def test_review_cannot_admit_unlisted_worker_addition(self):
        name = "trillionnium/crates/trnm-worker-agent/src/unreviewed_owner.rs"
        (self.source / name).write_bytes(b"pub fn extra() {}\n")
        git(self.source, "add", "--", name)
        self.head = self.commit()
        self.update_review()
        self.refuse(message="Unreviewed ordinary Worker source addition")

    def test_assume_unchanged_index_cannot_hide_source_change(self):
        name = "trillionnium/Cargo.lock"
        git(self.source, "update-index", "--assume-unchanged", "--", name)
        path = self.source / name
        path.write_bytes(path.read_bytes() + b"\n# hidden mutation\n")
        self.refuse(message="index hides")

    def test_skip_worktree_index_cannot_hide_source_change(self):
        name = "trillionnium/Cargo.lock"
        git(self.source, "update-index", "--skip-worktree", "--", name)
        path = self.source / name
        path.write_bytes(path.read_bytes() + b"\n# hidden mutation\n")
        self.refuse(message="index hides")

    def test_explicit_frozen_mode_cannot_swap_the_old_oracle_pin(self):
        with patch.object(probe, "RUST_TREE", "0" * 40):
            self.refuse(message="immutable original Worker oracle pin")

    def test_review_cannot_replace_the_immutable_original_pin(self):
        path = self.source / frozen.REVIEW
        value = json.loads(path.read_text())
        value["frozen_rust_tree"] = "0" * 40
        path.write_bytes(frozen.canonical(value))
        git(self.source, "add", "--", str(frozen.REVIEW))
        self.head = self.commit()
        self.refuse(message="exact per-file review")


if __name__ == "__main__":
    unittest.main()
