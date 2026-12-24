"""Pure evidence/fixture tests; synthetic children never certify a Worker build."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from hia.platform.worker_decisions import audit_selection_cli as cli


class AuditSelectionCli(unittest.TestCase):
    def test_raw_status_domain_and_duplicate_order_survive_json_encoding(self):
        rows = cli.success_rows("status-domain")
        decoded = [json.loads(line) for line in cli.encode(rows).splitlines()]
        self.assertEqual(decoded, rows)
        self.assertEqual([row["status"] for row in rows], list(cli.STATUS_DOMAIN))
        chosen = cli.attendance(rows)
        self.assertEqual([row[2] for row in chosen], [*cli.INCLUDED, "rejected",
                         "failed_adapter", "rejected", "reveal_submitted", "failed_submission"])
        self.assertGreater(sum(row[0] == "repeated|鏈\r\n\0🧾" for row in chosen), 1)
        for excluded in ("Rejected", " rejected", "rejected ", "rejected\0", "\0rejected",
                         "rejected\u00a0", "未完成", "🧾", "reveal_submitted\r\n", ""):
            self.assertIn(excluded, cli.STATUS_DOMAIN)
            self.assertNotIn(excluded, [row[2] for row in chosen])
        self.assertEqual(cli.attendance(cli.success_rows("all-excluded")), [])
        self.assertEqual(cli.success_rows("empty"), [])
        self.assertEqual(cli.encode([]), b"")

    def test_exact_size_unicode_status_builder_covers_all_byte_remainders(self):
        for size in (4096, 4097, 4098, cli.OVERSIZED_BYTES):
            rows = cli.sized_status_rows(size)
            raw = cli.encode(rows)
            self.assertEqual(len(raw), size)
            self.assertEqual(len(rows), 3)
            self.assertEqual(len(cli.attendance(rows)), 2)
            self.assertNotIn(rows[1]["status"], cli.INCLUDED)
            self.assertIn("界", rows[1]["status"])
            self.assertEqual([json.loads(line) for line in raw.splitlines()], rows)
            if size == cli.OVERSIZED_BYTES:
                self.assertGreater(len(rows[1]["status"].encode("utf-8")), 1 << 20)
        with self.assertRaisesRegex(ValueError, "too small"):
            cli.sized_status_rows(1)

    def test_production_near_capacity_and_roster_are_fixed_without_a_shrinking_cli_option(self):
        self.assertEqual(cli.MAX_LOG_BYTES, 64 * 1024 * 1024)
        self.assertEqual(cli.NEAR_LIMIT_BYTES, 67_104_768)
        self.assertLess(cli.NEAR_LIMIT_BYTES, cli.MAX_LOG_BYTES)
        self.assertGreater(cli.NEAR_LIMIT_BYTES, 63 * 1024 * 1024)
        with patch.object(cli, "sized_status_rows", return_value=[]) as builder:
            cli.success_rows("near-journal-limit")
            builder.assert_called_once_with(cli.MAX_LOG_BYTES - 4096)
        self.assertEqual(cli.SUCCESS_INVOCATIONS, 20)
        self.assertEqual(cli.REFUSAL_INVOCATIONS, 32)
        self.assertEqual(cli.MODES, ("default", "selfhost"))
        with self.assertRaisesRegex(ValueError, "Unknown"):
            cli.success_rows("small-instead-of-near-capacity")

    def test_bad_suffix_fixtures_preserve_complete_oversized_prefix_and_exact_diagnostic(self):
        prefix = cli.encode(cli.sized_status_rows(cli.OVERSIZED_BYTES))
        expected = {
            "late-incomplete": (b"{}", b"Error: incomplete worker journal record\n"),
            "late-malformed-json": (b"{}\n", b"Error: invalid worker journal record\n\n"
                                     b"Caused by:\n    missing field `request_id` at line 1 column 2\n"),
            "late-invalid-utf8": (b"\xff\n", (f"Error: invalid utf-8 sequence of 1 bytes from index "
                                             f"{len(prefix)}\n").encode()),
        }
        for scenario, (suffix, diagnostic) in expected.items():
            source, actual, coverage = cli.refusal_fixture(scenario)
            self.assertEqual(source, prefix + suffix)
            self.assertEqual(actual, diagnostic)
            self.assertEqual(coverage["valid_prefix_selected_records"], 2)
            self.assertEqual(coverage["valid_prefix_records"], 3)
            self.assertEqual(coverage["valid_prefix_bytes"], cli.OVERSIZED_BYTES)
        # A small pure fixture checks +1 arithmetic; production has no such option.
        with patch.object(cli, "MAX_LOG_BYTES", 4096):
            source, diagnostic, coverage = cli.refusal_fixture("byte-capacity-plus-one")
        self.assertEqual(len(source), 4097)
        self.assertEqual(len([json.loads(line) for line in source.splitlines()]), 3)
        self.assertEqual(diagnostic, b"Error: worker journal byte capacity\n")
        self.assertEqual(coverage["journal_bytes"], 4097)

    def test_real_recorder_preserves_nonzero_rc_and_binary_stream_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            source = "import os; os.write(1,b'out\\x00\\xff'); os.write(2,b'err\\r\\n'); raise SystemExit(7)"
            result = cli.run_process([sys.executable, "-I", "-S", "-c", source], directory, directory)
            self.assertEqual(result["returncode"], 7)
            self.assertEqual((directory / "stdout.raw").read_bytes(), b"out\x00\xff")
            self.assertEqual((directory / "stderr.raw").read_bytes(), b"err\r\n")
            self.assertEqual(json.loads((directory / "process.json").read_bytes()), result)
            cli.validate_process(result, returncode=7, stdout=b"out\x00\xff", stderr=b"err\r\n")
            with self.assertRaisesRegex(ValueError, "process result"):
                cli.validate_process(result, returncode=1, stdout=b"out\x00\xff", stderr=b"err\r\n")

    def test_launch_failure_and_timeout_cannot_be_target_refusals(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            missing, timeout = root / "missing", root / "timeout"
            missing.mkdir()
            timeout.mkdir()
            failed = cli.run_process([root / "no-such-executable"], root, missing)
            self.assertFalse(failed["launched"])
            self.assertIsNone(failed["returncode"])
            self.assertIn("launch_error", failed)
            delayed = cli.run_process([sys.executable, "-I", "-S", "-c",
                "import os,time; os.write(2,b'Error: worker journal byte capacity\\n'); time.sleep(5)"],
                root, timeout, timeout=0.05)
            self.assertTrue(delayed["timed_out"])
            self.assertEqual(delayed["returncode"], -9)
            for receipt in (failed, delayed):
                with self.assertRaisesRegex(ValueError, "process result"):
                    cli.validate_process(receipt, returncode=1, stdout=b"",
                                         stderr=b"Error: worker journal byte capacity\n")

    def test_timeout_exit_race_preserves_wait_returncode_and_terminal_stream_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            process = Mock(pid=123456, returncode=1)
            process.wait.side_effect = [cli.subprocess.TimeoutExpired(["synthetic-child"], 0.01), 1]
            stdout = b"before deadline\0\xff"
            stderr = b"Error: incomplete worker journal record\n"

            def launched(*args, **kwargs):
                kwargs["stdout"].write(stdout)
                kwargs["stderr"].write(stderr)
                return process

            with patch.object(cli.subprocess, "Popen", side_effect=launched), \
                    patch.object(cli.os, "killpg", side_effect=ProcessLookupError("already exited")):
                receipt = cli.run_process(["synthetic-child"], directory, directory, timeout=0.01)
            self.assertEqual(process.wait.call_count, 2)
            process.wait.assert_called_with()
            self.assertTrue(receipt["timed_out"])
            self.assertEqual(receipt["returncode"], 1)
            self.assertEqual((directory / "stdout.raw").read_bytes(), stdout)
            self.assertEqual((directory / "stderr.raw").read_bytes(), stderr)
            self.assertEqual(json.loads((directory / "process.json").read_bytes()), receipt)
            with self.assertRaisesRegex(ValueError, "process result"):
                cli.validate_process(receipt, returncode=1, stdout=stdout, stderr=stderr)

    def test_refusal_requires_complete_target_diagnostic_and_untouched_streams(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            diagnostic = b"Error: incomplete worker journal record\n"
            source = "import os; os.write(2," + repr(diagnostic) + "); raise SystemExit(1)"
            receipt = cli.run_process([sys.executable, "-I", "-S", "-c", source], directory, directory)
            cli.validate_process(receipt, returncode=1, stdout=b"", stderr=diagnostic)
            for wrong in (diagnostic[:-1], b"unrelated: " + diagnostic,
                          b"Error: worker journal byte capacity\n"):
                with self.assertRaisesRegex(ValueError, "exact target stderr"):
                    cli.validate_process(receipt, returncode=1, stdout=b"", stderr=wrong)
            (directory / "stderr.raw").write_bytes(b"unrelated\n" + diagnostic)
            with self.assertRaisesRegex(ValueError, "exact target stderr"):
                cli.validate_process(receipt, returncode=1, stdout=b"", stderr=diagnostic)

    def test_snapshot_preserves_all_bytes_and_detects_creation_overwrite_and_inode_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, evidence = root / "outputs", root / "evidence"
            evidence.mkdir()
            absent = cli.snapshot_outputs(parent, evidence, "absent")
            self.assertEqual(absent, {"exists": False})
            parent.mkdir()
            output, index = parent / "export.md", parent / "export.md.index.json"
            output.write_bytes(b"sentinel\x00\xff\r\n")
            index.write_bytes(b"index\0")
            before = cli.snapshot_outputs(parent, evidence, "before")
            unchanged = cli.snapshot_outputs(parent, evidence, "unchanged")
            self.assertEqual(before, unchanged)
            self.assertNotEqual(absent, before)
            self.assertEqual((evidence / "before" / output.name).read_bytes(), output.read_bytes())
            self.assertEqual((evidence / "before" / index.name).read_bytes(), index.read_bytes())
            output.write_bytes(b"new bytes")
            changed = cli.snapshot_outputs(parent, evidence, "changed")
            self.assertNotEqual(changed, before)
            temporary = parent / "replacement"
            temporary.write_bytes(b"new bytes")
            temporary.replace(output)
            replaced = cli.snapshot_outputs(parent, evidence, "replaced")
            self.assertEqual(changed["entries"][output.name]["content"],
                             replaced["entries"][output.name]["content"])
            self.assertNotEqual(changed["entries"][output.name]["metadata"]["ino"],
                                replaced["entries"][output.name]["metadata"]["ino"])
            self.assertNotEqual(changed, replaced)

    def test_snapshot_does_not_follow_output_created_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, evidence = root / "outputs", root / "evidence"
            parent.mkdir()
            evidence.mkdir()
            target = root / "unrelated"
            target.write_bytes(b"must not be followed")
            (parent / "export.md").symlink_to(target)
            result = cli.snapshot_outputs(parent, evidence, "after")
            self.assertEqual(result["entries"]["export.md"]["symlink_target"], str(target))
            self.assertNotIn("content", result["entries"]["export.md"])
            self.assertFalse((evidence / "after" / "export.md").exists())

    def test_refusal_rejects_any_output_metadata_or_directory_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            diagnostic = b"Error: incomplete worker journal record\n"
            source = "import os; os.write(2," + repr(diagnostic) + "); raise SystemExit(1)"
            receipt = cli.run_process([sys.executable, "-I", "-S", "-c", source], root, root)
            observation = {"process": receipt, "before": {"exists": False},
                           "after": {"exists": False}, "destination_state": "absent-parent"}
            verified = cli.validate_refusal(observation, diagnostic)
            self.assertEqual(verified["actual_returncode"], 1)
            changed = copy.deepcopy(observation)
            changed["after"] = {"exists": True, "entries": {}}
            with self.assertRaisesRegex(ValueError, "created or changed"):
                cli.validate_refusal(changed, diagnostic)
            before = {"exists": True, "entries": {"export.md": {
                "metadata": {"ino": 10, "ctime_ns": 12}, "content": cli.identity(b"same")}}}
            observation.update(before=before, after=copy.deepcopy(before),
                               destination_state="existing-files")
            cli.validate_refusal(observation, diagnostic)
            for field in ("ino", "ctime_ns"):
                changed = copy.deepcopy(observation)
                changed["after"]["entries"]["export.md"]["metadata"][field] += 1
                with self.assertRaisesRegex(ValueError, "created or changed"):
                    cli.validate_refusal(changed, diagnostic)

    def test_comparison_requires_all_complete_output_and_index_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            observations = {}
            for mode in cli.MODES:
                private = root / mode
                private.mkdir()
                observations[mode] = {}
                for extension in cli.FORMATS:
                    path = private / ("export." + extension)
                    path.write_bytes(b"complete output\0\r\n")
                    Path(str(path) + ".index.json").write_bytes(b'{"total_records":0}')
                    observations[mode][extension] = {"destination": str(path)}
            result = cli.compare_success(observations)
            self.assertTrue(result["complete_output_and_index_bytes_equal"])
            with self.assertRaisesRegex(ValueError, "profile roster"):
                cli.compare_success({"default": observations["default"]})
            for extension in cli.FORMATS:
                for suffix in ("", ".index.json"):
                    path = Path(observations["selfhost"][extension]["destination"] + suffix)
                    original = path.read_bytes()
                    path.write_bytes(original + b"\n")
                    with self.assertRaisesRegex(ValueError, "complete audit output or index"):
                        cli.compare_success(observations)
                    path.write_bytes(original)
            for mode in cli.MODES:
                Path(observations[mode]["md"]["destination"] + ".index.json").write_bytes(b"same wrong index")
            with self.assertRaisesRegex(ValueError, "JSONL/Markdown selection indices"):
                cli.compare_success(observations)


    def test_cargo_executable_hardlinks_do_not_relax_source_or_evidence_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target, alias = root / "worker", root / "worker-deps"
            target.write_bytes(b"synthetic executable identity")
            os.link(target, alias)
            for path in (target, alias):
                with self.assertRaisesRegex(ValueError, "aliased"):
                    cli.file_identity(path)
                self.assertEqual(cli.file_identity(path, allow_hardlinks=True),
                                 cli.identity(b"synthetic executable identity"))
            linked = root / "symlink"
            linked.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "aliased"):
                cli.file_identity(linked, allow_hardlinks=True)

    def test_success_attendance_validator_rejects_reordered_or_extra_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            parent, evidence = root / "outputs", root / "evidence"
            parent.mkdir()
            evidence.mkdir()
            output = parent / "export.jsonl"
            index = Path(str(output) + ".index.json")
            expected = cli.attendance(cli.success_rows("status-domain"))
            exports = [dict(zip(("request_id", "task_id", "status"), row)) for row in expected]
            output.write_bytes(cli.encode(exports))
            index.write_bytes(json.dumps({"total_records": len(exports)}).encode())
            stdout = (f"[agent] exported audit records={len(expected)} file={output} "
                      f"index_file={index} format=Jsonl\n").encode()
            child = "import os; os.write(1," + repr(stdout) + ")"
            receipt = cli.run_process([sys.executable, "-I", "-S", "-c", child], root, evidence)
            observation = {"destination": str(output), "extension": "jsonl", "process": receipt,
                           "before": {"exists": False},
                           "after": cli.snapshot_outputs(parent, evidence, "valid")}
            cli.validate_success(observation, expected)
            output.write_bytes(cli.encode(exports[::-1]))
            observation["after"] = cli.snapshot_outputs(parent, evidence, "reordered")
            with self.assertRaisesRegex(ValueError, "attendance or order"):
                cli.validate_success(observation, expected)
            output.write_bytes(cli.encode(exports))
            (parent / "unexpected").write_bytes(b"unaccounted side effect")
            observation["after"] = cli.snapshot_outputs(parent, evidence, "extra")
            with self.assertRaisesRegex(ValueError, "unexpected output artifacts"):
                cli.validate_success(observation, expected)


if __name__ == "__main__":
    unittest.main()
