"""Node envelope template controls; ordinary Node execution remains a separate gate."""
from __future__ import annotations
import copy
import unittest
from hia.platform.node_integrated_source_v5 import publish as p
from hia.tests.test_executor_profile_source_publication import committed_outputs, file_row


class NodeProfileCommittedTemplateControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        captured, entries = committed_outputs(p.OUTPUTS)
        cls.baseline = {"captured": captured, "entries": entries,
                        "verification": {"outputs": {name: p.identity(captured[name][0]) for name in p.OUTPUTS}}}
        cls.current = {p.SELF: (b"actual Node publisher fixture", file_row(b"actual Node publisher fixture")),
                       "fixture/caller.rs": (b"actual current caller", file_row(b"actual current caller"))}
        cls.files = p.render_files(cls.baseline, cls.current)

    def test_six_full_original_receipts_and_eighteen_current_outputs(self):
        self.assertEqual(len(self.files), 18)
        self.assertEqual(set(self.files), set(p.OUTPUTS))
        for group, unused_module, stem, unused_validator in p.GROUPS:
            prefix = p.retained.prior.NATIVE + stem
            manifest, archive, binding = (prefix + suffix for suffix in
                                          ("_selfhost.manifest.json", "_selfhost.hex", "_binding.rs"))
            value = p.core.canonical_json(self.files[manifest])
            self.assertEqual(value["carrier"], group)
            self.assertEqual(value["baseline_manifest"]["content"],
                             p.core.canonical_json(self.baseline["captured"][manifest][0]))
            self.assertIs(value["scope"]["ordinary_node_execution_claimed"], False)
            self.assertIs(value["scope"]["whole_chain_native"], False)
            self.assertEqual(self.files[archive], self.baseline["captured"][archive][0])
            self.assertIn(p.identity(self.files[manifest])["sha256"].encode(), self.files[binding])
            for name, (raw, unused_row) in self.current.items():
                self.assertIn(name.encode(), self.files[binding])
                self.assertIn(p.identity(raw)["sha256"].encode(), self.files[binding])

    def test_current_sources_change_bindings_without_changing_machine_bytes(self):
        current = copy.deepcopy(self.current)
        current["fixture/caller.rs"] = (b"new caller", file_row(b"new caller"))
        changed = p.render_files(self.baseline, current)
        for name in self.files:
            if name.endswith(".hex"): self.assertEqual(changed[name], self.files[name])
            else: self.assertNotEqual(changed[name], self.files[name])

    def test_binding_rejects_unknown_group_or_bad_hex(self):
        with self.assertRaises(ValueError):
            p.rust_binding("unknown", b"manifest", b"213c617263683e0a\n", {})
        with self.assertRaises(ValueError):
            p.rust_binding(p.GROUPS[0][0], b"manifest", b"not hex", {})

    def test_incomplete_output_roster_and_nested_type_coercion_rejected(self):
        baseline = copy.deepcopy(self.baseline)
        baseline["verification"]["outputs"].pop(next(iter(p.OUTPUTS)))
        with self.assertRaises(ValueError): p.render_files(baseline, self.current)
        self.assertFalse(p.same_sources({"receipt": {"count": True}}, {"receipt": {"count": 1}}))


if __name__ == "__main__":
    unittest.main()
