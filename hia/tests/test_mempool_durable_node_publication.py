"""Check the actual two-archive publication and its refusal/installation boundary."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.mempool_durable_node_v1 import publish, qualify


class DurableNodePublication(unittest.TestCase):
    def test_current_complete_publication(self):
        actual = publish.verify_existing()
        self.assertEqual(len(actual["archives"]), 2)
        self.assertEqual(tuple(actual["sources"]), publish.source_names())
        for row in actual["archives"].values():
            self.assertEqual(row["undefined_imports"], [])
            self.assertEqual(row["relocations"], 0)
            self.assertGreater(row["text"]["bytes"], 1000)

    def test_loader_literal_roster_is_strict(self):
        raw = publish.read_file(publish.ROOT / publish.LOADER)
        names = publish.loader_sources(raw)
        self.assertEqual(names, tuple(sorted(set(names))))
        self.assertNotIn(publish.NATIVE + publish.MANIFEST, names)
        start = b'"' + names[0].encode() + b'",'
        for changed in (raw.replace(start, start + start, 1),
                        raw.replace(start, b'"../escape",', 1),
                        raw + raw,
                        raw.replace(b'"' + (publish.PREFIX + "publish.py").encode() + b'",', b"", 1)):
            with self.subTest(size=len(changed)), self.assertRaises(ValueError):
                publish.loader_sources(changed)

    def test_actual_archive_corruption_is_refused(self):
        for label, row in publish.PRODUCTS.items():
            raw = bytes.fromhex(publish.read_file(publish.ROOT / publish.NATIVE / row["hex"]).decode())
            publish.inspect_archive(raw, label)
            variants = (raw[:-1], raw + b"\0", bytes([raw[0] ^ 1]) + raw[1:])
            for changed in variants:
                with self.subTest(archive=label, size=len(changed)), self.assertRaises(ValueError):
                    publish.inspect_archive(changed, label)

    def test_noncanonical_paths_symlinks_and_hardlinks_refused(self):
        for name in ("../x", "/x", "x//y", "x/./y", "x/../y", "x\\y", "x y", "x\ny", "x/", ""):
            with self.subTest(path=name), self.assertRaises(ValueError):
                publish.relative(name)
        with tempfile.TemporaryDirectory(prefix="durable-source-controls-") as temporary:
            root = Path(temporary).resolve(); source = root / "input"
            source.write_bytes(b"source")
            link = root / "linked"; link.symlink_to(source)
            with self.assertRaises(ValueError):
                publish.read_file(link)
            link.unlink(); os.link(source, link)
            for path in (source, link):
                with self.assertRaises(ValueError):
                    publish.read_file(path)
            link.unlink()
            self.assertEqual(publish.read_file(source), b"source")

    def test_output_refusal_precedes_builder_and_creation(self):
        with tempfile.TemporaryDirectory(prefix="durable-output-controls-") as temporary:
            directory = Path(temporary).resolve(); root = directory / "repo"; root.mkdir()
            alias = directory / "alias"; alias.symlink_to(root, target_is_directory=True)
            for output in (root / "output", alias / "output", root / ".." / "out", root):
                with patch.object(publish, "ROOT", root), self.subTest(path=str(output)):
                    with self.assertRaisesRegex(ValueError, "fresh canonical external"):
                        publish.build(output, compiler="must-not-run")
                self.assertEqual(list(root.iterdir()), [])

    def test_changed_baseline_and_linked_destination_are_atomic(self):
        with tempfile.TemporaryDirectory(prefix="durable-install-controls-") as temporary:
            root = Path(temporary).resolve(); path = root / "publication"
            path.write_bytes(b"original")
            with self.assertRaises(ValueError):
                publish.install_files(root, {"publication": b"new"}, {"publication": b"stale"})
            self.assertEqual(path.read_bytes(), b"original")
            linked = root / "linked"; os.link(path, linked)
            with self.assertRaises(ValueError):
                publish.install_files(root, {"publication": b"new"}, {"publication": b"original"})
            self.assertEqual(path.read_bytes(), b"original")

    def test_partial_install_failure_restores_exact_previous_bytes(self):
        with tempfile.TemporaryDirectory(prefix="durable-rollback-controls-") as temporary:
            root = Path(temporary).resolve()
            (root / "a").write_bytes(b"old-a")
            baseline = {"a": b"old-a", "b": None}; files = {"a": b"new-a", "b": b"new-b"}
            original = os.replace
            def replace(source, destination):
                if Path(destination).name == "b":
                    raise OSError("injected second installation failure")
                return original(source, destination)
            with patch.object(publish.os, "replace", replace), self.assertRaises(OSError):
                publish.install_files(root, files, baseline)
            self.assertEqual(publish.previous_files(root, files), baseline)
            self.assertEqual({path.name for path in root.iterdir()}, {"a"})
            publish.install_files(root, files, baseline)
            self.assertEqual(publish.previous_files(root, files), files)
            self.assertEqual({path.stat().st_mode & 0o777 for path in root.iterdir()}, {0o644})


class RustObservationSummaries(unittest.TestCase):
    def test_failed_and_successful_targets_are_both_counted(self):
        raw = (
            b"test first::ok ... ok\n"
            b"test first::ignored ... ignored\n"
            b"test result: ok. 1 passed; 0 failed; 1 ignored; 0 measured; 2 filtered out; finished in 0.00s\n"
            b"test second::bad ... FAILED\n"
            b"test second::ok ... ok\n"
            b"test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 3 filtered out; finished in 0.00s\n"
        )
        totals, names, passed = qualify.rust_observations(raw)
        self.assertEqual(totals, {
            "passed": 2, "failed": 1, "ignored": 1, "measured": 0,
            "filtered": 5, "summary_count": 2, "named_test_count": 4,
        })
        self.assertEqual(names, ["first::ok", "first::ignored", "second::bad", "second::ok"])
        self.assertEqual(passed, ["first::ok", "second::ok"])

    def test_failed_target_is_counted_without_any_success_summary(self):
        raw = (
            b"test target::bad ... FAILED\n"
            b"test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 9 filtered out; finished in 0.00s\n"
        )
        totals, names, passed = qualify.rust_observations(raw)
        self.assertEqual(totals, {
            "passed": 0, "failed": 1, "ignored": 0, "measured": 0,
            "filtered": 9, "summary_count": 1, "named_test_count": 1,
        })
        self.assertEqual(names, ["target::bad"])
        self.assertEqual(passed, [])

    def test_missing_summary_does_not_invent_a_result(self):
        raw = (
            b"test target::interrupted ... \n"
            b"error: process did not exit successfully (signal: 11)\n"
        )
        totals, names, passed = qualify.rust_observations(raw)
        self.assertEqual(totals, {
            "passed": 0, "failed": 0, "ignored": 0, "measured": 0,
            "filtered": 0, "summary_count": 0, "named_test_count": 1,
        })
        self.assertEqual(names, ["target::interrupted"])
        self.assertEqual(passed, [])


if __name__ == "__main__":
    unittest.main()
