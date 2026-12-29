"""Actual ARM source coverage and readback controls; no native qualification."""
from __future__ import annotations
import copy
from pathlib import Path
import unittest
from hia.platform.worker_proc_children_merged_profile_source_v1 import source_history as h
from hia.platform.worker_proc_children_merged_profile_source_v1 import publish, arm

ROOT = Path(__file__).resolve().parents[2]


class MergedArmSourceControls(unittest.TestCase):
    source_objects = ROOT

    def arm_source_fixture(self):
        """Actual C1 Git bodies and current files, for data-boundary controls only."""
        from hia.platform.worker_proc_children_source_v1 import source_history as child_history
        root = self.source_objects
        additions = child_history.arm_additions(root, arm.ARM.SOURCE_ROSTERS)
        original_additions = h.blob(root, h.INCOMING_PARENT, child_history.ARM_ADDITIONS)
        self.assertEqual((root / child_history.ARM_ADDITIONS).read_bytes(), original_additions)
        baseline_files, entries = {}, {}
        for name in arm.OUTPUTS:
            raw = h.blob(root, h.BASELINE_COMMIT, name)
            baseline_files[name] = (raw, {**h.identity(raw), "mode": 0o644})
            entries[name] = {"git_blob": h.profile.object_id("blob", raw), "git_mode": "100644"}
        prior = set()
        for prefix, manifest, *unused in arm.ARM.PROFILES.values():
            prior.update(publish.canonical_json(baseline_files[prefix + manifest][0])["sources"])
        seeds = (set(publish.children.source_names(root))
                 | {publish.children.NATIVE + name for name in publish.children.OUTPUTS}
                 | set(h.registry.CALLERS) | set(h.source_names(root))
                 | set(publish.EPOCH_SOURCES) | set(arm.OWN))
        extra = set(publish.closed_names(root, seeds, arm.OUTPUTS))
        names = set(publish.closed_names(root, (prior - set(arm.OUTPUTS)) | extra, arm.OUTPUTS))
        captured = publish.capture(root, names)
        baseline = {"captured": baseline_files, "entries": entries}
        return root, additions, baseline, captured, extra

    def test_current_arm_closure_keeps_all_incoming_additions(self):
        from hia.platform.worker_proc_children_source_v1 import source_history as child_history
        root, additions, baseline, captured, extra = self.arm_source_fixture()
        self.assertEqual(set(additions), set(arm.ARM.ORDER))
        for carrier, names in additions.items():
            with self.subTest(carrier=carrier):
                self.assertTrue(set(names) <= extra)
                self.assertTrue(set(names) <= set(captured))
        changed = copy.deepcopy(arm.ARM.SOURCE_ROSTERS)
        changed["process"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "unchanged independent ARM"):
            child_history.arm_additions(root, changed)
        self.assertIs(publish.SCOPE["current_native_emission_claimed"], False)
        self.assertIs(publish.SCOPE["ordinary_worker_execution_claimed"], False)
        publish.unchanged(root, captured)

    def test_current_arm_readback_refuses_removed_and_undeclared_inputs(self):
        from unittest.mock import patch
        root, additions, baseline, captured, extra = self.arm_source_fixture()
        expected = arm.render_files(baseline, captured, extra)
        source_view = ({}, baseline, captured, extra)
        observed = {name: (body, {**h.identity(body), "mode": 0o644})
                    for name, body in expected.items()}
        actual_head = h.git(root, "rev-parse", "HEAD").decode().strip()
        for carrier in arm.ARM.ORDER:
            prefix, leaf, *unused = arm.ARM.PROFILES[carrier]
            name = prefix + leaf
            original = publish.canonical_json(baseline["captured"][name][0])
            before = publish.canonical_json(expected[name])
            old_input = next(path for path in sorted(original["sources"]) if path not in arm.OUTPUTS)
            added_input = additions[carrier][0]
            mutations = {}
            for label, removed in (("old-input", old_input), ("addition", added_input)):
                changed = copy.deepcopy(before)
                del changed["sources"][removed]
                mutations[label] = changed
            changed = copy.deepcopy(before)
            changed["sources"]["hia/undeclared-arm-input.hepta"] = {
                "bytes": 1, "sha256": "0" * 64, "mode": 0o644}
            mutations["undeclared-input"] = changed
            for label, changed in mutations.items():
                body = h.encoded(changed)
                changed_outputs = dict(observed)
                changed_outputs[name] = (body, {**h.identity(body), "mode": 0o644})
                # Admission/captured data are supplied as unit inputs. The real
                # renderer and exact output guard execute unchanged; this is
                # neither committed-publication nor native qualification.
                with self.subTest(carrier=carrier, mutation=label), \
                        patch.object(arm, "snapshot", return_value=source_view), \
                        patch.object(arm.core, "capture", return_value=changed_outputs), \
                        patch.object(arm.core, "committed_files") as commit_check, \
                        self.assertRaisesRegex(ValueError, "current ARM envelope"):
                    arm.verify_existing(root, actual_head, root, root, root)
                commit_check.assert_not_called()
        publish.unchanged(root, captured)


if __name__ == "__main__":
    unittest.main()
