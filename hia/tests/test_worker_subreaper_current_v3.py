"""Current-source Subreaper selection and producer integrity controls."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

from hia.platform.worker_subreaper_consumer_v1 import provenance
from hia.platform.worker_subreaper_current_v3 import oracle, pidfd, publish
from hia.platform.worker_subreaper_current_v3 import source_contract as source


class CurrentSubreaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = source.ROOT
        cls.contract = source.load_contract()
        cls.prior = {
            name: source.committed_blob(cls.root, source.BASE, name)[0]
            for name in source.CHANGED
        }

    def test_actual_current_source_relation_and_unmodified_donor(self):
        report = source.verify()
        self.assertEqual(report["status"], "PASS_CURRENT_FINITE_SOURCE_RELATION")
        self.assertEqual(report["source_count"], 81)
        self.assertTrue(report["original_runtime_bodies_unchanged"])
        self.assertFalse(report["historical_guard_executed_as_current"])
        self.assertFalse(report["ordinary_runtime_qualified"])
        self.assertEqual(len(self.contract["imported"]), 21)

    def test_current_default_oracle_preserves_all_nine_declarations(self):
        driver, proof = oracle.fixture_source()
        self.assertEqual(tuple(proof["declarations"]), oracle.NAMES)
        self.assertEqual(proof["base_commit"], source.BASE)
        self.assertTrue(proof["default_declarations_identical_to_historical"])
        self.assertNotIn(b"include_original_", driver)
        current = (self.root / oracle.RELATIVE).read_bytes()
        for pattern in (
            rb"(?ms)^        pub\(super\) fn install\([^\n]*\n.*?^        \}\n",
            rb"(?ms)^    pub\(super\) fn run\(\n.*?^    \}\n",
        ):
            matches = re.findall(pattern, proof["source_body"])
            self.assertEqual(len(matches), 1)
            self.assertEqual(current.count(matches[0]), 1)
        self.assertEqual(current.count(b"            super::super::native_subreaper::install()\n"), 1)

    def test_ordinary_selection_is_the_exact_finite_current_delta(self):
        for name, prior in self.prior.items():
            with self.subTest(name=name):
                expected = source.reconstruct(prior, self.contract["transitions"][name])
                self.assertEqual(expected, (self.root / name).read_bytes())
                with self.assertRaisesRegex(ValueError, "preimage differs"):
                    source.reconstruct(prior + b"\n", self.contract["transitions"][name])

    def test_ambiguous_selection_edits_are_refused(self):
        prior = b"selection\nselection\n"
        rule = {"prior_sha256": hashlib.sha256(prior).hexdigest(),
                "patches": [["selection\n", "different\n"]],
                "current_sha256": hashlib.sha256(b"different\ndifferent\n").hexdigest()}
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            source.reconstruct(prior, rule)

    def test_changed_default_declaration_is_not_a_valid_comparison(self):
        prior = self.prior[oracle.RELATIVE]
        expected = oracle.declarations(prior)
        body = expected["install"]
        self.assertEqual(prior.count(body), 1)
        self.assertEqual(body.count(b"set_child_subreaper(Some(getpid()))"), 1)
        changed = prior.replace(body, body.replace(b"set_child_subreaper(Some(getpid()))",
                                                 b"set_child_subreaper(None)"))
        self.assertNotEqual(expected, oracle.declarations(changed))
        with self.assertRaisesRegex(ValueError, "preimage differs"):
            source.reconstruct(changed, self.contract["transitions"][oracle.RELATIVE])

    def test_complete_transition_mutation_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="subreaper-transition-control-") as directory:
            root = Path(directory).resolve()
            target = root / source.CONTRACT
            target.parent.mkdir(parents=True)
            raw = (self.root / source.CONTRACT).read_bytes()
            target.write_bytes(raw)
            target.chmod(0o644)
            self.assertEqual(source.load_contract(root), self.contract)
            for changed in (raw + b"\n", raw[:-1], raw.replace(source.BASE.encode(), b"0" * 40)):
                target.write_bytes(changed)
                with self.assertRaisesRegex(ValueError, "complete current source transition differs"):
                    source.load_contract(root)

    def test_transition_symlink_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="subreaper-link-control-") as directory:
            root = Path(directory).resolve()
            target = root / source.CONTRACT
            target.parent.mkdir(parents=True)
            target.symlink_to(self.root / source.CONTRACT)
            with self.assertRaisesRegex(ValueError, "Linked"):
                source.load_contract(root)

    def test_noncanonical_paths_and_duplicate_fields_are_refused(self):
        for name in ("", ".", "../source.rs", "/source.rs", "a//b", "a/./b", "a\\b", "a\nb"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                source.relative(name)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            json.loads('{"schema":1,"schema":2}', object_pairs_hook=source.unique_pairs)

    def test_real_git_objects_ignore_inherited_redirects(self):
        expected = source.committed_blob(self.root, source.BASE, oracle.RELATIVE)
        with mock.patch.dict(os.environ, {
            "GIT_DIR": "/unowned/absent", "GIT_WORK_TREE": "/unowned/absent",
            "GIT_INDEX_FILE": "/unowned/absent", "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.bare", "GIT_CONFIG_VALUE_0": "true",
        }):
            self.assertEqual(source.committed_blob(self.root, source.BASE, oracle.RELATIVE), expected)
            _, proof = oracle.fixture_source()
            self.assertEqual(proof["base_commit"], source.BASE)

    def test_actual_retained_archive_and_fixed_callback_admission(self):
        value = pidfd.verify()
        self.assertEqual(value["status"], "PASS_BASELINE_ARCHIVE_CURRENT_CALLBACK_ADMISSION")
        self.assertEqual(value["archive"]["bytes"], 9090)
        self.assertFalse(value["historical_carrier_guard_executed_as_current"])
        self.assertFalse(value["ordinary_pidfd_carrier_qualified"])

    def test_pidfd_archive_and_callback_mutations_are_refused(self):
        encoded = (self.root / pidfd.OUTPUTS[1]).read_bytes()
        for changed in (encoded[:-1], encoded + b"\n", encoded.upper(), b"00" + encoded[2:]):
            with self.assertRaises(ValueError):
                pidfd.archive(changed)
        adapter = (self.root / pidfd.CALLBACK).read_bytes()
        body = pidfd.callback(adapter)
        for changed in (adapter + body, adapter.replace(body, b"")):
            with self.assertRaisesRegex(ValueError, "one fixed"):
                pidfd.callback(changed)

    def test_current_producer_roster_covers_own_source_and_tests(self):
        self.assertEqual(source.SOURCES, tuple(sorted(set(source.SOURCES))))
        self.assertTrue(set(source.OWN) <= set(source.SOURCES))
        self.assertTrue(set(self.contract["imported"]) <= set(source.SOURCES))
        self.assertFalse(set(source.SOURCES) & set(publish.OUTPUTS))
        captured = source.capture()
        self.assertEqual(tuple(captured), source.SOURCES)
        loader = publish.loader_sources(captured)
        self.assertEqual(len(loader), 80)
        self.assertEqual(tuple(loader), source.historical.SOURCES)
        changed = dict(captured)
        changed.pop(source.historical.SOURCES[0])
        with self.assertRaisesRegex(ValueError, "loader inputs absent"):
            publish.loader_sources(changed)

    def test_runtime_scenario_omissions_duplicates_and_failure_are_refused(self):
        from hia.platform.worker_subreaper_current_v3 import qualify
        groups = [[{"name": name, "status": "PASS"} for name in names]
                  for names in (qualify.verification.SCENARIOS, qualify.SCENARIOS, qualify.PIDFD_SCENARIOS)]
        self.assertEqual(list(map(len, groups)), [9, 18, 20])
        self.assertTrue(qualify.complete_cases(*groups))
        for index in range(3):
            for action in ("omit", "duplicate", "reorder", "fail"):
                with self.subTest(group=index, action=action):
                    changed = deepcopy(groups)
                    if action == "omit":
                        changed[index].pop()
                    elif action == "duplicate":
                        changed[index][-1] = deepcopy(changed[index][0])
                    elif action == "reorder":
                        changed[index].reverse()
                    else:
                        changed[index][0]["status"] = "FAIL"
                    self.assertFalse(qualify.complete_cases(*changed))

    def test_public_reader_refuses_nonliteral_committed_heads(self):
        for head in (None, True, "HEAD", "../HEAD", "0" * 39, "A" * 40):
            with self.subTest(head=head), self.assertRaises(ValueError):
                publish.verify_existing(self.root, head)

    def test_physical_source_interval_change_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="subreaper-physical-control-") as directory:
            root = Path(directory).resolve()
            path = root / "source.rs"
            path.write_bytes(b"original operation\n")
            before = {path.name: provenance.pin(path)}
            path.write_bytes(b"changed operation\n")
            with self.assertRaisesRegex(ValueError, "interval changed"):
                source.unchanged(root, before)


if __name__ == "__main__":
    unittest.main()
