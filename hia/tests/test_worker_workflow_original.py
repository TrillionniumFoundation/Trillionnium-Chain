"""Keep selected template dispatch separate from exact original declarations."""
from hashlib import sha256
import unittest

from hia.tests.worker_workflow_original import (
    CFG, DISPATCH_END, DISPATCH_START, FUNCTIONS, MARKER, ORIGINAL_SHA256, ROOT, WORKFLOW,
    original_workflow_bytes, read_original_workflow,
)


class WorkerWorkflowOriginal(unittest.TestCase):
    def test_exact_original_file_and_three_declarations_survive_selection(self):
        original = read_original_workflow()
        self.assertEqual(sha256(original).hexdigest(), ORIGINAL_SHA256)
        self.assertEqual(original_workflow_bytes(original), original)
        for marker, expected in FUNCTIONS.items():
            start = original.index(marker)
            end = original.index(b"\n}", start) + 2
            self.assertEqual(sha256(original[start:end]).hexdigest(), expected)

    def test_changed_original_template_body_is_refused(self):
        raw = (ROOT / WORKFLOW).read_bytes()
        self.assertIn(b"trnm-node tx commit-result", raw)
        changed = raw.replace(b"trnm-node tx commit-result", b"trnm-node tx altered-result", 1)
        with self.assertRaises(ValueError):
            original_workflow_bytes(changed)

    def test_rustfmt_signature_wrap_keeps_the_exact_original(self):
        raw = (ROOT / WORKFLOW).read_bytes()
        old = b"pub(crate) fn commit_template_original(task_id: u64, worker: &str, commit_hash: &str, nonce: u64) -> String {"
        new = b"pub(crate) fn commit_template_original(\n    task_id: u64,\n    worker: &str,\n    commit_hash: &str,\n    nonce: u64,\n) -> String {"
        wrapped = raw.replace(old, new, 1) if old in raw else raw
        self.assertIn(new, wrapped)
        self.assertEqual(original_workflow_bytes(wrapped), read_original_workflow())

    def test_changed_unrelated_original_bytes_are_refused(self):
        original = read_original_workflow()
        changed = original.replace(b"pub(crate) task_id: u64,", b"pub(crate) task_id: u32,", 1)
        self.assertNotEqual(changed, original)
        with self.assertRaises(ValueError):
            original_workflow_bytes(changed)

    def test_ambiguous_or_incomplete_selected_boundary_is_refused(self):
        raw = (ROOT / WORKFLOW).read_bytes()
        self.assertEqual(raw.count(MARKER), 1)
        for changed in (raw + MARKER, raw.replace(CFG, b"", 1), raw.split(MARKER)[0]):
            with self.subTest(size=len(changed)), self.assertRaises(ValueError):
                original_workflow_bytes(changed)

    def test_dispatch_changes_or_misplacement_cannot_be_removed_as_original(self):
        raw = (ROOT / WORKFLOW).read_bytes()
        for changed in (
            raw.replace(DISPATCH_START, b"", 1),
            raw + DISPATCH_END,
            raw.replace(b"selected native Worker commit-template contract failed",
                        b"selected native Worker changed-template contract failed", 1),
            raw.replace(DISPATCH_END + b"#[cfg(test)]", DISPATCH_END + b"\n#[cfg(test)]", 1),
        ):
            self.assertNotEqual(changed, raw)
            with self.subTest(size=len(changed)), self.assertRaises(ValueError):
                original_workflow_bytes(changed)

    def test_selected_test_tail_is_exactly_bound(self):
        raw = (ROOT / WORKFLOW).read_bytes()
        retained, selected = raw.split(MARKER)
        altered = selected.replace(b"fn ", b"fn changed_", 1)
        self.assertNotEqual(altered, selected)
        for changed in (raw + b"\n", retained + MARKER + selected[:-1], retained + MARKER + altered):
            with self.subTest(size=len(changed)), self.assertRaisesRegex(ValueError, "Selected workflow tests differ"):
                original_workflow_bytes(changed)


if __name__ == "__main__":
    unittest.main()
