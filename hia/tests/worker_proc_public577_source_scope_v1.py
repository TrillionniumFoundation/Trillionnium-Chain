"""Check exact Worker source inverses and eighteen actual published carriers."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.mempool_durable_node_v1 import publish as checked
from hia.platform.worker_proc_public577_source_v1 import publish
from hia.platform.worker_proc_source_v1 import source_history as history
from hia.platform.worker_proc_children_source_v1 import source_history as children_history


class WorkerProcSourcePublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public_view = publish.history.children_view(publish.ROOT)
        cls.children_root = cls.public_view.__enter__()
        cls.addClassCleanup(cls.public_view.__exit__, None, None, None)
        cls.historical_view = children_history.identity_view(cls.children_root)
        cls.history_root = cls.historical_view.__enter__()
        cls.addClassCleanup(cls.historical_view.__exit__, None, None, None)

    def test_exact_current_and_actual_parent_roundtrip(self):
        value = history.contract(self.history_root)
        self.assertEqual(tuple(value["files"]), history.PATHS)
        self.assertEqual([len(row["hunks"]) for row in value["files"].values()], [1, 2, 5])
        for name, row in value["files"].items():
            with self.subTest(path=name):
                current = checked.read_file(self.history_root / name)
                prior = history.blob(self.history_root, name)
                self.assertEqual(history.inverse(name, current, value), prior)
                self.assertEqual(history.project(prior, row, reverse=False), current)

    def test_unrelated_current_bytes_are_not_projected(self):
        value = history.contract(self.history_root)
        for name, row in value["files"].items():
            raw = checked.read_file(self.history_root / name)
            for changed in (raw + b"\n", b" " + raw, raw[:-1]):
                with self.subTest(path=name, size=len(changed)):
                    with self.assertRaisesRegex(ValueError, "complete current source identity"):
                        history.project(changed, row, reverse=True)

    def test_literal_offsets_and_hunk_roster_fail_closed(self):
        for name, row in history.contract(self.history_root)["files"].items():
            raw = checked.read_file(self.history_root / name)
            variants = [copy.deepcopy(row) for _ in range(6)]
            variants[0]["hunks"][0]["prior_end"] += 1
            variants[1]["hunks"][0]["current"] += " "
            variants[2]["current"]["bytes"] = True
            variants[3]["unreviewed"] = 1
            variants[4]["hunks"] = []
            variants[5]["hunks"].append(copy.deepcopy(row["hunks"][0]))
            for index, changed in enumerate(variants):
                with self.subTest(path=name, mutation=index):
                    with self.assertRaises(ValueError):
                        history.project(raw, changed, reverse=True)

    def test_unknown_inverse_and_duplicate_json_key_refused(self):
        with self.assertRaisesRegex(ValueError, "unreviewed inverse path"):
            history.inverse(history.PREFIX + "src/main.rs", b"unreviewed", history.contract(self.history_root))
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            history.exact_json(b'{"key": 1, "key": 2}')

    def test_changed_contract_or_original_entrypoint_is_refused(self):
        read = checked.read_file
        for name in (history.CONTRACT, history.ORIGINALS[0]):
            def changed(path, *, selected=name):
                raw = read(path)
                return raw + b"\n" if Path(path) == self.history_root / selected else raw
            with self.subTest(path=name), patch.object(checked, "read_file", side_effect=changed):
                with self.assertRaises(ValueError):
                    history.contract(self.history_root)

    def test_complete_current_eighteen_carrier_publication(self):
        value = publish.verify_existing()
        self.assertEqual(value["native_archive_count"], 18)
        self.assertEqual(len(value["outputs"]), 56)
        self.assertIs(value["ordinary_worker_execution_claimed"], False)
        self.assertTrue(set(publish.EXTRA) <= set(value["sources"]))
        self.assertTrue(set(publish.proc.SOURCES) <= set(value["sources"]))
        self.assertTrue(set(publish.children.SOURCES) <= set(value["sources"]))
        self.assertTrue(set(publish.registry_epoch.SOURCES) <= set(value["sources"]))
        self.assertIs(value["current_registry_native_qualification"], False)
        registry_binding = value["registry_observed_outcome_source_binding"]
        self.assertIs(registry_binding["source_only"], True)
        self.assertIs(registry_binding["native_qualified"], False)
        self.assertEqual(set(registry_binding["current_sources"]), set(publish.registry_epoch.SOURCES))
        self.assertEqual(registry_binding["current_sources"]["hia/components.json"],
                         value["sources"]["hia/components.json"])
        self.assertEqual(registry_binding["execution_view_sources"]["hia/components.json"],
                         value["registry_execution_view_binding"]["current_inputs"]["hia/components.json"])
        self.assertFalse(set(value["sources"]).intersection(value["outputs"]))

    def test_parent_physical_binding_roundtrip(self):
        contract = publish.snapshot()[0]
        names = publish.output_names(contract)
        for label, _, stem in publish.PHYSICAL:
            with self.subTest(carrier=label):
                raw = publish.parent_output(publish.WORKER + stem + "_manifest.json", names)
                template = publish.parent_output(publish.WORKER + stem + "_binding.rs", names)
                manifest = history.exact_json(raw)
                self.assertEqual(publish.physical_binding(template, manifest, raw, manifest, raw), template)
                with self.assertRaisesRegex(ValueError, "physical binding source table differs"):
                    publish.physical_binding(template + b"// extra\n", manifest, raw, manifest, raw)

    def test_changed_native_archive_does_not_gain_admission(self):
        read = publish.read
        bad = publish.ROOT / publish.WORKER / "worker_pipe_drain_archive.hex"
        def changed(path):
            raw, pin = read(path)
            if Path(path) == bad:
                raw = (b"1" if raw[:1] != b"1" else b"2") + raw[1:]
                pin = {**pin, **publish.identity(raw)}
            return raw, pin
        with patch.object(publish, "read", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "published native bytes differ"):
                publish.verify_existing()

    def test_native_outputs_cannot_become_source_inputs(self):
        contract, sources, prior, baseline = publish.registry_view.capture_source_seed()
        contaminated = dict(sources)
        output = next(iter(baseline))
        contaminated[output] = publish.read(publish.ROOT / output)
        with patch.object(publish.registry_view, "capture_source_seed",
                          return_value=(contract, contaminated, prior, baseline)):
            with self.assertRaisesRegex(ValueError, "publication cannot bind itself"):
                publish.snapshot()

    def test_invalid_output_is_refused_before_any_producer(self):
        with tempfile.TemporaryDirectory(prefix="worker-proc-output-control-") as folder:
            root = Path(folder).resolve()
            alias = root / "alias"
            alias.symlink_to(root, target_is_directory=True)
            for output in (root, root / "output", alias / "linked"):
                with self.subTest(path=str(output)), patch.object(publish, "ROOT", root), \
                        patch.object(publish.subprocess, "run") as execute:
                    with self.assertRaisesRegex(ValueError, "fresh canonical external"):
                        publish.build(output, "must-not-execute", "must-not-read")
                    execute.assert_not_called()
                self.assertEqual({path.name for path in root.iterdir()}, {"alias"})


if __name__ == "__main__":
    unittest.main()
