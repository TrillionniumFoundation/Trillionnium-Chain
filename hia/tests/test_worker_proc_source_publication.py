"""Check exact Worker source inverses and eighteen actual published carriers."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.mempool_durable_node_v1 import publish as checked
from hia.platform.worker_proc_source_v1 import publish, source_history as history
from hia.platform.worker_proc_children_source_v1 import source_history as children_history


class WorkerProcSourcePublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.historical_view = children_history.identity_view(publish.ROOT)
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
        self.assertFalse(set(value["sources"]).intersection(value["outputs"]))

    def test_parent_physical_binding_roundtrip(self):
        contract = publish.original.retained.inputs()[0]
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
        contract, sources, prior, outputs = publish.original.snapshot()
        contaminated = dict(sources)
        contaminated[outputs[0]] = publish.read(publish.ROOT / outputs[0])
        with patch.object(publish.original, "snapshot", return_value=(contract, contaminated, prior, outputs)):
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
