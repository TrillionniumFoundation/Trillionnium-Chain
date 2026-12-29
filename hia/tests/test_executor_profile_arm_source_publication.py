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


class ProfileArmDirectComponentControls(unittest.TestCase):
    def test_exact_nine_archive_and_three_linker_domain(self):
        actual = p.native_components.native_roster(p.ARM)
        self.assertEqual(len(actual), 12)
        self.assertEqual(actual, {name for name in p.OUTPUTS if name.endswith((".hex", ".ld"))})
        self.assertEqual(len({name for name in actual if name.endswith(".hex")}), 9)
        self.assertEqual(len({name for name in actual if name.endswith(".ld")}), 3)

    def test_actual_component_mode_protocol_is_type_sensitive(self):
        n = p.native_components
        row = {**n.identity(b"actual input"), "mode": 0o644}
        self.assertEqual(n.source_row(row), row)
        self.assertEqual(n.source_row({"identity": n.identity(b"actual input"), "mode": 0o644}, nested=True), row)
        for value in (True, False, "0644", 420.0, -1, 0o1000):
            changed = dict(row, mode=value)
            with self.subTest(mode=value), self.assertRaises(ValueError):
                n.source_row(changed)
        for changed in (dict(row, unrecorded=True), {"bytes": row["bytes"], "sha256": row["sha256"]},
                        dict(row, bytes=True), dict(row, sha256="f" * 63)):
            with self.subTest(row=changed), self.assertRaises(ValueError):
                n.source_row(changed)

    def test_actual_task_digest_only_protocol_binds_view_modes_and_exact_original_roster(self):
        import tempfile
        from pathlib import Path
        n = p.native_components
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for name in ("one.rs", "two.rs"):
                n.put(root / name, ("actual task input " + name).encode(), 0o644)
            captured = n.physical(root, ("one.rs", "two.rs"))
            original = {name: {key: row[key] for key in ("bytes", "sha256")} for name, row in captured.items()}
            expected = {name: n.portable(row) for name, row in captured.items()}
            self.assertEqual(n.task_source_map(root, original, captured, original), expected)
            for bad in ({"one.rs": original["one.rs"]},
                        dict(original, extra=original["one.rs"]),
                        {name: dict(row, mode=0o644) for name, row in original.items()},
                        {name: dict(row, bytes=True) for name, row in original.items()}):
                with self.subTest(rows=bad), self.assertRaises(ValueError):
                    n.task_source_map(root, bad, captured, original)
            (root / "one.rs").chmod(0o600)
            with self.assertRaises(ValueError):
                n.task_source_map(root, original, captured, original)

    def prior_fixture(self, run):
        import tempfile
        from pathlib import Path
        n = p.native_components
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source_names = ("fixture/actual-component.rs", "fixture/prior-only.rs")
            for name in source_names:
                n.put(root / name, ("actual source " + name).encode(), 0o644)
            rows = {name: n.portable(n.pin(root / name)) for name in source_names}
            for carrier in p.ARM.ORDER:
                prefix, manifest, archive, binding, *scripts = p.ARM.PROFILES[carrier]
                sources = ({name: {"identity": {key: row[key] for key in ("bytes", "sha256")},
                                   "mode": row["mode"]} for name, row in rows.items()}
                           if carrier in ("flush", "snapshot") else copy.deepcopy(rows))
                value = {"target": "aarch64-unknown-linux-gnu", "profile": "aarch64-direct", "sources": sources}
                n.put(root / (prefix + manifest), n.encoded(value), 0o644)
                for leaf in (archive, binding, *scripts):
                    n.put(root / (prefix + leaf), (prefix + leaf).encode(), 0o644)
            captured = n.physical(root, (*source_names, *p.OUTPUTS))
            verification = {
                "carrier_count": 9, "file_count": 30,
                "sources": {name: {key: captured[name][key] for key in ("bytes", "sha256")} for name in source_names},
                "source_modes": {name: captured[name]["mode"] for name in source_names},
                "outputs": {name: {key: captured[name][key] for key in ("bytes", "sha256")} for name in p.OUTPUTS},
                "output_modes": {name: captured[name]["mode"] for name in p.OUTPUTS},
            }
            run(root, rows, captured, verification)

    def test_prior_union_survives_a_narrower_actual_component_roster(self):
        n = p.native_components
        def run(root, rows, captured, verification):
            prior = n.complete_prior(root, p.ARM, verification, captured)
            narrow = {"fixture/actual-component.rs": rows["fixture/actual-component.rs"]}
            actual = n.source_map(root, narrow, captured)
            self.assertEqual(set(actual), {"fixture/actual-component.rs"})
            for carrier in p.ARM.ORDER:
                self.assertEqual(set(prior[carrier]["sources"]), set(rows))
                self.assertEqual(set(prior[carrier]["sources"]) - set(actual), {"fixture/prior-only.rs"})
            n.unchanged(root, captured)
        self.prior_fixture(run)

    def test_missing_or_changed_complete_prior_input_is_rejected(self):
        n = p.native_components
        def run(root, rows, captured, verification):
            changed = dict(captured); del changed["fixture/prior-only.rs"]
            with self.assertRaises(ValueError):
                n.complete_prior(root, p.ARM, verification, changed)
            changed = copy.deepcopy(captured); changed["fixture/prior-only.rs"]["sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                n.complete_prior(root, p.ARM, verification, changed)
            changed = copy.deepcopy(verification); changed["source_modes"]["fixture/prior-only.rs"] = True
            with self.assertRaises(ValueError):
                n.complete_prior(root, p.ARM, changed, captured)
        self.prior_fixture(run)

    def test_complete_component_input_bytes_and_modes_are_checked(self):
        import os
        import tempfile
        from pathlib import Path
        n = p.native_components
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve(); path = root / "source.rs"
            n.put(path, b"actual native source", 0o644)
            captured = n.physical(root, ("source.rs",))
            rows = {"source.rs": n.portable(captured["source.rs"])}
            self.assertEqual(n.source_map(root, rows, captured), rows)
            os.chmod(path, 0o600)
            with self.assertRaises(ValueError):
                n.source_map(root, rows, captured)
            os.chmod(path, 0o644)
            path.write_bytes(b"changed native source")
            with self.assertRaises(ValueError):
                n.source_map(root, rows, captured)

    def test_native_evidence_aliases_and_references_are_rejected(self):
        import os
        import tempfile
        from pathlib import Path
        n = p.native_components
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve(); path = root / "native.bin"
            n.put(path, b"whole native artifact", 0o644)
            recorded = n.reference(path)
            self.assertEqual(n.fixed(recorded), b"whole native artifact")
            changed = dict(recorded, sha256="0" * 64)
            with self.assertRaises(ValueError):
                n.fixed(changed)
            os.link(path, root / "hardlink.bin")
            with self.assertRaises(ValueError):
                n.read(path)
            (root / "hardlink.bin").unlink()
            (root / "symlink.bin").symlink_to(path)
            with self.assertRaises(ValueError):
                n.read(root / "symlink.bin")



if __name__ == "__main__":
    unittest.main()
