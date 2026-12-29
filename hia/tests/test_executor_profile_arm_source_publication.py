"""Complete ARM envelope template controls; no ARM native execution is claimed."""
from __future__ import annotations
import copy
import unittest
from hia.platform.executor_profile_arm_source_v1 import publish as p
from hia.tests.test_executor_profile_source_publication import committed_outputs, file_row


class ProfileArmCommittedTemplateControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        captured, entries = committed_outputs(p.OUTPUTS)
        cls.baseline = {"captured": captured, "entries": entries,
                        "verification": {"outputs": {name: p.identity(captured[name][0]) for name in p.OUTPUTS}}}
        names = {p.SELF}
        for carrier in p.ARM.ORDER:
            prefix, leaf, *unused = p.ARM.PROFILES[carrier]
            names.update(p.core.canonical_json(captured[prefix + leaf][0])["sources"])
        names.difference_update(p.OUTPUTS)
        cls.current = {name: (b"finite ARM source fixture", file_row(b"finite ARM source fixture"))
                       for name in sorted(names)}
        cls.files = p.render_files(cls.baseline, cls.current, {p.SELF})

    def test_all_nine_current_envelopes_bind_current_integer_modes(self):
        self.assertEqual(len(self.files), 30)
        self.assertEqual(set(self.files), set(p.OUTPUTS))
        for carrier in p.ARM.ORDER:
            prefix, manifest, archive, binding, *scripts = p.ARM.PROFILES[carrier]
            value = p.core.canonical_json(self.files[prefix + manifest])
            self.assertEqual(value["carrier"], carrier)
            self.assertEqual(value["group"], "arm")
            self.assertEqual(value["baseline_manifest"]["content"],
                             p.core.canonical_json(self.baseline["captured"][prefix + manifest][0]))
            self.assertIs(value["scope"]["profile_aarch64_implementation_qualified"], False)
            self.assertTrue(all(type(row["mode"]) is int for row in value["sources"].values()))
            self.assertIn(p.identity(self.files[prefix + manifest])["sha256"].encode(),
                          self.files[prefix + binding])
            for leaf in (archive, *scripts):
                self.assertEqual(self.files[prefix + leaf], self.baseline["captured"][prefix + leaf][0])

    def test_current_source_drift_changes_every_dependent_envelope(self):
        current = copy.deepcopy(self.current)
        current[p.SELF] = (b"changed actual publisher", file_row(b"changed actual publisher"))
        changed = p.render_files(self.baseline, current, {p.SELF})
        for carrier in p.ARM.ORDER:
            prefix, manifest, archive, binding, *scripts = p.ARM.PROFILES[carrier]
            self.assertNotEqual(changed[prefix + manifest], self.files[prefix + manifest])
            self.assertNotEqual(changed[prefix + binding], self.files[prefix + binding])
            self.assertEqual(changed[prefix + archive], self.files[prefix + archive])

    def test_missing_current_source_is_rejected(self):
        current = dict(self.current); current.pop(p.SELF)
        with self.assertRaises((ValueError, KeyError)):
            p.render_files(self.baseline, current, {p.SELF})

    def test_ack_to_log_receipt_uses_new_actual_envelope(self):
        ack_prefix, ack_manifest, *unused = p.ARM.PROFILES["ack"]
        log_prefix, log_manifest, *unused = p.ARM.PROFILES["log"]
        value = p.core.canonical_json(self.files[log_prefix + log_manifest])
        ack = ack_prefix + ack_manifest
        self.assertEqual(value["generated_dependencies"][ack],
                         {**p.identity(self.files[ack]), "mode": 0o644})
        self.assertNotEqual(self.files[ack], self.baseline["captured"][ack][0])


if __name__ == "__main__":
    unittest.main()
