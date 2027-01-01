"""Explicit source-only controls; each mutation is confined to a fresh owned fixture."""
from __future__ import annotations

import copy
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.registry_observed_outcome_epoch_v1 import source_epoch as original


class RegistrySourceEpochControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = original.ROOT
        cls.before = original._capture(cls.source, original.SOURCES)
        cls.git_observations = []
        cls.head = original._git(cls.source, cls.git_observations,
                                 "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
        cls.refs = original._git(cls.source, cls.git_observations, "show-ref", "--head")
        objects = original._git(cls.source, cls.git_observations,
                                "rev-parse", "--path-format=absolute", "--git-path", "objects").decode().strip()
        cls.objects = Path(objects).resolve(strict=True)
        shallow = Path(original._git(cls.source, cls.git_observations,
                        "rev-parse", "--path-format=absolute", "--git-path", "shallow").decode().strip())
        cls.shallow = original._read(shallow) if shallow.exists() else None
        cls.shallow_path = shallow

    @classmethod
    def tearDownClass(cls):
        original._same_capture(cls.source, cls.before)
        original.need(original._git(cls.source, cls.git_observations,
                      "rev-parse", "--verify", "HEAD^{commit}").decode().strip() == cls.head
                      and original._git(cls.source, cls.git_observations, "show-ref", "--head") == cls.refs,
                      "control source Git changed")
        if cls.shallow is not None:
            original.need(original._read(cls.shallow_path) == cls.shallow,
                          "source shallow metadata changed")

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="registry-epoch-control-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        original.need(not self.root.is_relative_to(self.source)
                      and not self.source.is_relative_to(self.root), "independent test fixture required")
        for name, (raw, record) in self.before.items():
            self.put(name, raw, record["pin"]["mode"])
        log = []
        original._git(self.root, log, "init", "--quiet")
        self.put(".git/objects/info/alternates", (str(self.objects) + "\n").encode(), 0o600)
        if self.shallow is not None:
            self.put(".git/shallow", self.shallow[0], 0o600)
        original._git(self.root, log, "update-ref", "HEAD", self.head)
        spec = importlib.util.spec_from_file_location("owned_registry_source_epoch", self.root / original.SELF)
        self.epoch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.epoch)

    def put(self, name, raw, mode=0o644):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        path.chmod(mode)

    def captured(self):
        rows = self.epoch._capture(self.root, self.epoch.SOURCES)
        return {name: (row[0], dict(row[1]["pin"])) for name, row in rows.items()}

    def execute(self, captured=None):
        return self.epoch.execution_view_inputs(self.root, self.captured() if captured is None else captured, self.head)

    def test_actual_git_complete_forward_inverse_and_eight_source_maps(self):
        captured = self.captured()
        before = copy.deepcopy(captured)
        view, proof = self.execute(captured)
        self.assertEqual(captured, before)
        self.assertEqual(proof["source_count"], 8)
        self.assertEqual(set(view), set(captured))
        self.assertEqual({name for name in captured if captured[name] != view[name]}, {self.epoch.REGISTRY})
        bound = self.epoch.contract(self.root, self.head)
        self.assertEqual(self.epoch.forward(view[self.epoch.REGISTRY][0], bound),
                         captured[self.epoch.REGISTRY][0])
        self.assertEqual(self.epoch.inverse(captured[self.epoch.REGISTRY][0], bound),
                         view[self.epoch.REGISTRY][0])
        self.assertEqual(len(proof["include_domains"]["current"]), 773)
        self.assertEqual(len(proof["include_domains"]["execution_view"]), 772)
        self.assertFalse(proof["native_qualified"])
        self.assertFalse(proof["execution_view_materialized"])

    def test_explicit_additional_source_is_preserved_in_both_complete_maps(self):
        self.put("fixture-only-unrelated.json", b'{"fixture_only":true}\n')
        captured = self.captured()
        raw, record = self.epoch._read(self.root / "fixture-only-unrelated.json")
        captured["fixture-only-unrelated.json"] = (raw, record["pin"])
        view, proof = self.execute(captured)
        self.assertEqual(proof["source_count"], 9)
        self.assertEqual(view["fixture-only-unrelated.json"], captured["fixture-only-unrelated.json"])
        self.assertEqual(set(proof["current_sources"]), set(captured))
        self.assertEqual(set(proof["execution_view_sources"]), set(captured))

    def test_publication_projection_excludes_runtime_observations(self):
        _, proof = self.execute()
        changed_observation = copy.deepcopy(proof)
        changed_observation["head"] = "0" * 40
        changed_observation["tree"] = "f" * 40
        changed_observation["physical_current_interval"] = {"observation_only": "not a new execution"}
        changed_observation["git_observations"] = []
        self.assertEqual(self.epoch.publication_binding(proof),
                         self.epoch.publication_binding(changed_observation))
        stable = self.epoch.publication_binding(proof)
        self.assertNotIn("head", stable)
        self.assertNotIn("tree", stable)
        self.assertNotIn("physical_current_interval", stable)
        self.assertEqual(stable["epoch_anchor"]["commit"], "f773e779db6a8ba879f12968863244def060a333")

    def test_missing_epoch_source_is_refused(self):
        captured = self.captured()
        del captured[self.epoch.CONTROLS]
        with self.assertRaisesRegex(ValueError, "complete explicit"):
            self.execute(captured)

    def test_stale_raw_with_recomputed_pin_is_refused(self):
        captured = self.captured()
        name = self.epoch.DOC
        raw = captured[name][0] + b"\n"
        captured[name] = (raw, {**self.epoch.identity(raw), "mode": 0o644})
        with self.assertRaisesRegex(ValueError, "differ from actual"):
            self.execute(captured)

    def test_foreign_captured_mode_is_refused(self):
        captured = self.captured()
        captured[self.epoch.DOC][1]["mode"] = 0o755
        with self.assertRaisesRegex(ValueError, "differ from actual"):
            self.execute(captured)

    def test_path_escape_is_refused_before_reading(self):
        captured = self.captured()
        captured["../outside"] = (b"", {**self.epoch.identity(b""), "mode": 0o644})
        with self.assertRaisesRegex(ValueError, "canonical source name"):
            self.execute(captured)

    def test_wrong_actual_head_is_refused(self):
        with self.assertRaisesRegex(ValueError, "actual source HEAD/root"):
            self.epoch.execution_view_inputs(self.root, self.captured(),
                                             "577cb34d07a5c4a74e44796ec018f27ef3d93d3d")

    def test_other_complete_registry_bytes_are_refused(self):
        path = self.root / self.epoch.REGISTRY
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "actual complete Git/source"):
            self.execute()

    def test_retained_registry_is_not_accepted_as_actual_current(self):
        bound = self.epoch.contract(self.root, self.head)
        path = self.root / self.epoch.REGISTRY
        path.write_bytes(self.epoch.inverse(path.read_bytes(), bound))
        with self.assertRaisesRegex(ValueError, "actual complete Git/source"):
            self.execute()

    def test_modified_epoch_document_is_refused(self):
        path = self.root / self.epoch.DATA
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "fixed registry epoch bytes"):
            self.execute()

    def test_modified_original_relation_is_refused(self):
        path = self.root / self.epoch.ORIGIN
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "original registry relation"):
            self.execute()

    def test_modified_legacy_reader_is_refused(self):
        path = self.root / self.epoch.LEGACY_READER
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "frozen legacy registry source"):
            self.execute()

    def test_modified_legacy_rosters_are_refused(self):
        path = self.root / self.epoch.LEGACY_DATA
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "frozen legacy registry source"):
            self.execute()

    def test_symlink_input_is_refused(self):
        path = self.root / self.epoch.DOC
        path.unlink()
        path.symlink_to(self.source / self.epoch.DOC)
        with self.assertRaisesRegex(ValueError, "canonical regular source"):
            self.execute()

    def test_hardlinked_input_is_refused(self):
        os.link(self.root / self.epoch.DOC, self.root / "fixture-only-hardlink")
        with self.assertRaisesRegex(ValueError, "single-link regular"):
            self.execute()

    def test_same_content_owner_replacement_during_git_is_refused(self):
        original_git = self.epoch._git
        fired = []
        def injected(root, observations, *arguments):
            result = original_git(root, observations, *arguments)
            if arguments == ("show-ref", "--head") and not fired:
                path = self.root / self.epoch.DOC
                raw = path.read_bytes()
                self.put("fixture-only-replacement", raw)
                os.replace(self.root / "fixture-only-replacement", path)
                fired.append(True)
            return result
        self.epoch._git = injected
        with self.assertRaisesRegex(ValueError, "complete source interval"):
            self.execute()
        self.assertEqual(fired, [True])

    def test_corrupt_forward_and_inverse_inputs_are_refused(self):
        binding = self.epoch.contract(self.root, self.head)
        current = (self.root / self.epoch.REGISTRY).read_bytes()
        prior = self.epoch.inverse(current, binding)
        with self.assertRaisesRegex(ValueError, "transition input differs"):
            self.epoch.forward(prior + b"\n", binding)
        with self.assertRaisesRegex(ValueError, "transition input differs"):
            self.epoch.inverse(current + b"\n", binding)

    def test_tampered_relation_argument_is_refused(self):
        binding = self.epoch.contract(self.root, self.head)
        changed = copy.deepcopy(binding)
        changed["document"]["registry"]["path"] = "another-file"
        with self.assertRaisesRegex(ValueError, "fixed registry epoch bytes"):
            self.epoch.inverse((self.root / self.epoch.REGISTRY).read_bytes(), changed)

    def test_same_omission_from_both_include_domains_is_refused(self):
        _, proof = self.execute()
        removed = proof["include_domains"]["execution_view"][0]
        proof["include_domains"]["execution_view"].remove(removed)
        proof["include_domains"]["current"].remove(removed)
        with self.assertRaisesRegex(ValueError, "complete actual registry include roster"):
            self.epoch.publication_binding(proof)

    def test_second_view_source_change_is_refused(self):
        _, proof = self.execute()
        proof["execution_view_sources"][self.epoch.DOC]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "only the fixed registry inverse"):
            self.epoch.publication_binding(proof)

    def test_native_qualification_flag_is_refused(self):
        _, proof = self.execute()
        proof["native_qualified"] = True
        with self.assertRaisesRegex(ValueError, "may not claim"):
            self.epoch.publication_binding(proof)


if __name__ == "__main__":
    unittest.main()
