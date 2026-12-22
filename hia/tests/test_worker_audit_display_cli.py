"""Pure fixture and evidence-rejection tests; no synthetic case qualifies a Worker."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_decisions import audit_display_cli as cli


class AuditDisplayCli(unittest.TestCase):
    def test_schema_aliases_filter_ascii_before_ascii_case_folding(self):
        cases = [(None, None), ("", None), (" \t\u3000", None),
                 ("LLM.v1", "llm.v1"), ("llm1", "llm.v1"),
                 ("LLM2", "llm.v2"), (" L L_M/V.2 ", "llm.v2"),
                 ("l/🧾l_m\0v.2", "llm.v2"), ("LKLM2", "llm.v2"),
                 ("ＬＬＭ２", None), ("llm²", None), ("LLM.v10", None),
                 ("LLM.v3", None), ("llm2X", None)]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                self.assertEqual(cli.canonical_schema(raw), expected)
        with self.assertRaisesRegex(ValueError, "optional text"):
            cli.canonical_schema(2)

    def test_label_trim_uses_exact_original_25_scalars_and_rejects_python_extras(self):
        self.assertEqual(len(set(cli.RUST_WHITESPACE)), 25)
        for code in cli.RUST_WHITESPACE:
            char = chr(code)
            for maximum in (64, 128):
                self.assertEqual(cli.canonical_label(char + "Keep Case !" + char, maximum), "Keep Case !")
                self.assertIsNone(cli.canonical_label(char, maximum))
                self.assertEqual(cli.canonical_label("A" + char + "B", maximum), "A B" if code == 32 else None)
        for code in (0x1c, 0x1d, 0x1e, 0x1f):
            value = chr(code) + "P" + chr(code)
            self.assertEqual(value.strip(), "P")
            self.assertIsNone(cli.canonical_label(value, 64))
        for code in (0, 0x7f, 0xfeff, 0x180e, 0x200b, 0x2060):
            self.assertIsNone(cli.canonical_label(chr(code) + "P" + chr(code), 64))

    def test_label_presence_printable_ascii_case_and_trimmed_byte_limits(self):
        for maximum in (64, 128):
            self.assertIsNone(cli.canonical_label(None, maximum))
            self.assertIsNone(cli.canonical_label("", maximum))
            self.assertEqual(cli.canonical_label(" A a !\"\\|[]  B ", maximum), "A a !\"\\|[]  B")
            for length in (maximum - 1, maximum, maximum + 1):
                self.assertEqual(cli.canonical_label("\u3000" + "P" * length + "\u0085", maximum),
                                 "P" * length if length <= maximum else None)
        printable = "A" + "".join(map(chr, range(32, 127))) + "Z"
        self.assertEqual(cli.canonical_label(printable, 128), printable)
        self.assertIsNone(cli.canonical_label("é", 64))
        self.assertIsNone(cli.canonical_label("A\0B", 64))
        self.assertIsNone(cli.canonical_label("A\tB", 64))
        with self.assertRaisesRegex(ValueError, "field bound"):
            cli.canonical_label("P", 63)

    def test_optional_projection_preserves_exact_selection_and_duplicate_order(self):
        rows = [cli.record(0, "rejected"), cli.record(0, "REJECTED"),
                cli.record(0, "rejected"), cli.record(0, "failed_adapter")]
        rows[0]["llm_provenance"] = None
        rows[2]["provenance_schema_version"] = "l/🧾l_m\0v.2"
        rows[2]["llm_provenance"]["provider"] = "  Keep Case  "
        rows[3]["provenance_schema_version"] = ""
        rows[3]["llm_provenance"]["provider"] = ""
        result = cli.expectations(rows)
        self.assertEqual([row["status"] for row in result], ["rejected", "rejected", "failed_adapter"])
        self.assertEqual([row["provider"] for row in result], [None, "Keep Case", None])
        self.assertEqual([row["provenance_schema_version"] for row in result], ["llm.v2", "llm.v2", None])
        self.assertEqual(result[0]["request_id"], result[1]["request_id"])

    def test_small_scenario_journals_roundtrip_without_unicode_line_splitting(self):
        for scenario in cli.SCENARIOS[:3]:
            rows = cli.success_rows(scenario)
            raw = cli.transport.encode(rows)
            self.assertEqual([json.loads(line) for line in raw.split(b"\n")[:-1]], rows)
            summary = cli.fixture_summary(scenario, rows, raw)
            self.assertEqual(summary["input_records"], len(rows))
            self.assertGreater(summary["input_records"], summary["selected_records"])
            self.assertLess(len(raw), 1 << 20)
        rows = cli.success_rows("ascii-duplicates")
        selected = [row for row in rows if row["status"] in cli.INCLUDED]
        self.assertGreater(len(selected), len({cli.transport.encode([row]) for row in selected}))
        with self.assertRaisesRegex(ValueError, "Unknown"):
            cli.success_rows("reduced-wide-input")

    def test_sized_value_and_near_journal_arithmetic_cover_all_utf8_remainders(self):
        for field in cli.FIELDS:
            for extent in (512, 513, 514, 515, 516, 517, 518):
                value = cli.sized_value(field, extent)
                self.assertEqual(len(value.encode()), extent)
                expected = "llm.v2" if field == "schema" else field[0].upper() * cli.LIMITS[field]
                observed = cli.canonical_schema(value) if field == "schema" else cli.canonical_label(value, cli.LIMITS[field])
                self.assertEqual(observed, expected)
        for total in (4096, 4097, 4098):
            self.assertEqual(len(cli.transport.encode(cli.near_limit_rows(total))), total)
        with self.assertRaisesRegex(ValueError, "too small"):
            cli.sized_value("model", 128)
        with self.assertRaisesRegex(ValueError, "Unknown"):
            cli.sized_value("all-fields-at-once", 1024)

    def test_each_real_wide_fixture_has_one_field_over_17mib_and_stays_under_64mib(self):
        self.assertEqual(cli.WIDE_FIELD_BYTES, (17 << 20) + 4097)
        for field in cli.FIELDS:
            scenario = "wide-" + field
            rows = cli.success_rows(scenario)
            raw = cli.transport.encode(rows)
            summary = cli.fixture_summary(scenario, rows, raw)
            self.assertEqual(summary["maximum_raw_field_bytes"][field], cli.WIDE_FIELD_BYTES)
            self.assertLess(len(raw), 64 << 20)
            self.assertEqual(summary["selected_records"], 2)
            self.assertEqual([key for key, size in summary["maximum_raw_field_bytes"].items()
                              if size > 17 << 20], [field])
            canonical = summary["expected_projection"][0]
            self.assertEqual(canonical["provenance_schema_version"], "llm.v2")
            if field != "schema":
                self.assertEqual(canonical[field], field[0].upper() * cli.LIMITS[field])

    def test_near_limit_is_an_exact_valid_selected_unicode_journal_not_four_large_fields(self):
        self.assertEqual(cli.NEAR_LIMIT_BYTES, 67_104_768)
        rows = cli.success_rows("near-journal-limit")
        raw = cli.transport.encode(rows)
        summary = cli.fixture_summary("near-journal-limit", rows, raw)
        self.assertEqual(len(raw), 64 * 1024 * 1024 - 4096)
        self.assertEqual(len(rows), 3)
        self.assertEqual(summary["expected_projection"][0]["provider"], "P" * 64)
        self.assertGreater(summary["maximum_raw_field_bytes"]["provider"], 63 << 20)
        self.assertTrue(all(summary["maximum_raw_field_bytes"][field] < 1 << 20
                            for field in ("schema", "model", "adapter")))
        self.assertEqual([json.loads(line) for line in raw.split(b"\n")[:-1]], rows)

    @staticmethod
    def synthetic_exports(expected):
        # These are validator fixtures only, with an intentionally synthetic
        # fingerprint. No fake executable or fabricated row qualifies a Worker.
        rows = []
        for wanted in expected:
            row = {key: None for key in cli.EXPORT_FIELDS}
            row.update(wanted)
            row.update(provider_request_id="request|鏈", provenance_fingerprint="synthetic-fixture",
                       reputation_label="warning", reputation_delta=-1, reputation_tier=1,
                       reputation_weight_bps=2500, reputation_score_bps=-1000,
                       reputation_rank_ordinal=3, reputation_gap_bps_from_best=10000)
            if row["provenance_schema_version"] == "llm.v2":
                row.update(agent_protocol="a2a", compliance_profile="cn-pii-restricted")
            rows.append(row)
        return rows

    @staticmethod
    def synthetic_index(expected):
        value = {key: {} for key in cli.INDEX_FIELDS}
        value.update(version=1, total_records=len(expected))
        for target, key in (("by_task_id", "task_id"), ("by_status", "status"),
                            ("by_provider", "provider"), ("by_model", "model")):
            value[target] = cli.projected_index(expected, key)
        return value

    def test_projection_validator_rejects_four_wrong_values_and_selected_order(self):
        source = [cli.record(0, "rejected"), cli.record(0, "rejected")]
        source[1]["llm_provenance"]["provider"] = "Different"
        expected = cli.expectations(source)
        rows = self.synthetic_exports(expected)
        self.assertEqual(cli.validate_projection(cli.transport.encode(rows), expected), rows)
        for field in ("provenance_schema_version", "provider", "model", "adapter"):
            changed = copy.deepcopy(rows)
            changed[0][field] = "wrong"
            with self.assertRaisesRegex(ValueError, "independent projection or selected order"):
                cli.validate_projection(cli.transport.encode(changed), expected)
        with self.assertRaisesRegex(ValueError, "independent projection or selected order"):
            cli.validate_projection(cli.transport.encode(rows[::-1]), expected)

    def test_projection_validator_requires_all_18_fields_and_complete_jsonl(self):
        expected = cli.expectations([cli.record(0)])
        rows = self.synthetic_exports(expected)
        raw = cli.transport.encode(rows)
        self.assertEqual(len(rows[0]), 18)
        for key in cli.EXPORT_FIELDS:
            changed = copy.deepcopy(rows)
            del changed[0][key]
            with self.assertRaisesRegex(ValueError, "complete 18 fields"):
                cli.validate_projection(cli.transport.encode(changed), expected)
        with self.assertRaisesRegex(ValueError, "completion"):
            cli.validate_projection(raw[:-1], expected)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            cli.json_value(b'{"provider":"P","provider":"Q"}')
        with self.assertRaisesRegex(ValueError, "Non-finite"):
            cli.json_value(b'{"number":NaN}')
        with self.assertRaisesRegex(ValueError, "complete UTF-8 JSON"):
            cli.json_value('{"provider":"P"}'.encode("utf-16"))

    def test_projection_validator_keeps_v1_protocol_and_compliance_absent(self):
        source = cli.record(0)
        source["provenance_schema_version"] = "LLM1"
        expected = cli.expectations([source])
        rows = self.synthetic_exports(expected)
        cli.validate_projection(cli.transport.encode(rows), expected)
        for key in ("agent_protocol", "compliance_profile"):
            changed = copy.deepcopy(rows)
            changed[0][key] = "not-v1"
            with self.assertRaisesRegex(ValueError, "v2 gating"):
                cli.validate_projection(cli.transport.encode(changed), expected)

    def test_index_validator_uses_canonical_keys_and_duplicate_ordinals(self):
        source = [cli.record(0), cli.record(1), cli.record(0)]
        source[1]["llm_provenance"]["provider"] = "Other"
        expected = cli.expectations(source)
        value = self.synthetic_index(expected)
        self.assertEqual(value["by_provider"], {"Provider A": [0, 2], "Other": [1]})
        cli.validate_index(json.dumps(value).encode(), expected)
        for target in ("by_provider", "by_model", "by_task_id", "by_status"):
            changed = copy.deepcopy(value)
            changed[target] = {"unrelated": [0, 1, 2]}
            with self.assertRaisesRegex(ValueError, "independent canonical inputs"):
                cli.validate_index(json.dumps(changed).encode(), expected)
        changed = copy.deepcopy(value)
        changed["by_provider"]["Provider A"] = [2, 0]
        with self.assertRaisesRegex(ValueError, "independent canonical inputs"):
            cli.validate_index(json.dumps(changed).encode(), expected)
        changed["by_provider"]["Provider A"] = [False, 2]
        with self.assertRaisesRegex(ValueError, "ordinal representation"):
            cli.validate_index(json.dumps(changed).encode(), expected)

    def test_complete_markdown_keeps_pipe_control_and_none_empty_distinctions(self):
        row = {key: None for key in cli.EXPORT_FIELDS}
        row.update(request_id="A|B\r\n\0鏈", task_id=(1 << 64) - 1, status="rejected",
                   provider_request_id="", provider="P|Q", model="M\\N", reputation_delta=-(1 << 31))
        raw = cli.markdown_bytes([row])
        self.assertEqual(len(raw.split(b"\n")[:-1]), 3)
        self.assertTrue(raw.startswith(("| " + " | ".join(cli.EXPORT_FIELDS) + " |\n").encode()))
        self.assertIn(b'A\\|B  \x00', raw)
        self.assertIn(b'| rejected |  | - | - | P\\|Q | M\\N |', raw)
        self.assertIn(b'| -2147483648 |', raw)
        self.assertEqual(cli.markdown_bytes([]).count(b'\n'), 2)

    def prepare_synthetic_observation(self, root, *, extension="jsonl"):
        worker = root / "synthetic-worker-never-executed"
        cli.transport.write_new(worker, b"not an executable; pure validator evidence only")
        source = [cli.record(0, "rejected"), cli.record(1, "failed_adapter")]
        expected = cli.expectations(source)
        fixture = cli.transport.prepare_fixture(root / "fixture", cli.transport.encode(source))
        invocation, parent, evidence = root / "invocation", root / "invocation/destination-parent", root / "invocation/evidence"
        invocation.mkdir()
        parent.mkdir()
        evidence.mkdir()
        destination = parent / ("export." + extension)
        exports = self.synthetic_exports(expected)
        cli.transport.write_new(destination, cli.transport.encode(exports) if extension == "jsonl" else cli.markdown_bytes(exports))
        index = Path(str(destination) + ".index.json")
        cli.transport.write_new(index, json.dumps(self.synthetic_index(expected)).encode())
        captured = cli.transport.snapshot_outputs(parent, evidence, "after")
        stdout = (f"[agent] exported audit records={len(expected)} file={destination} "
                  f"index_file={index} format={'Jsonl' if extension == 'jsonl' else 'Markdown'}\n").encode()
        cli.transport.write_new(evidence / "stdout.raw", stdout)
        cli.transport.write_new(evidence / "stderr.raw", b"")
        receipt = {"argv": [str(worker), "export-audit", "--ingress-file", fixture["journal"],
                             "--output-file", str(destination)], "cwd": str(invocation),
                   "directory": str(evidence), "launched": True, "timed_out": False,
                   "returncode": 0, "stdout": cli.transport.identity(stdout), "stderr": cli.transport.identity(b"")}
        input_state = {"content": fixture["identity"], "metadata": cli.transport.metadata(fixture["journal"])}
        worker_id = cli.transport.file_identity(worker)
        observation = {"process": receipt, "extension": extension, "destination_state": "absent-parent",
                       "destination": str(destination), "before": {"exists": False}, "after": captured,
                       "input_before": input_state, "input_after": copy.deepcopy(input_state),
                       "worker_before": worker_id, "worker_after": worker_id}
        self.save_synthetic_observation(observation)
        return observation, expected, fixture, worker

    @staticmethod
    def save_synthetic_observation(observation):
        evidence = Path(observation["process"]["directory"])
        cli.transport.save(evidence / "process.json", observation["process"])
        cli.transport.save(evidence / "observation.json", observation)

    def test_observation_rejects_nonzero_unlaunched_and_timed_out_processes(self):
        for field, value in (("returncode", 1), ("returncode", -9), ("launched", False), ("timed_out", True)):
            with tempfile.TemporaryDirectory() as temporary:
                observation, expected, fixture, worker = self.prepare_synthetic_observation(Path(temporary))
                cli.validate_observation(observation, expected, fixture, worker)
                observation["process"][field] = value
                self.save_synthetic_observation(observation)
                with self.assertRaisesRegex(ValueError, "process result"):
                    cli.validate_observation(observation, expected, fixture, worker)

    def test_observation_rejects_unrelated_command_and_changed_disk_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            observation, expected, fixture, worker = self.prepare_synthetic_observation(Path(temporary))
            changed = copy.deepcopy(observation)
            changed["process"]["argv"][1] = "unrelated-command"
            self.save_synthetic_observation(changed)
            with self.assertRaisesRegex(ValueError, "command binding"):
                cli.validate_observation(changed, expected, fixture, worker)
            with self.assertRaisesRegex(ValueError, "record changed"):
                cli.validate_observation(observation, expected, fixture, worker)

    def test_observation_rejects_raw_stream_changes_without_relabelling_rc(self):
        for stream in ("stdout", "stderr"):
            with tempfile.TemporaryDirectory() as temporary:
                observation, expected, fixture, worker = self.prepare_synthetic_observation(Path(temporary))
                evidence = Path(observation["process"]["directory"])
                (evidence / (stream + ".raw")).write_bytes(b"unrelated output\0\xff")
                with self.assertRaisesRegex(ValueError, "exact target"):
                    cli.validate_observation(observation, expected, fixture, worker)
                self.assertEqual(observation["process"]["returncode"], 0)

    def test_observation_rejects_input_metadata_and_executable_byte_changes(self):
        for kind in ("input", "worker"):
            with tempfile.TemporaryDirectory() as temporary:
                observation, expected, fixture, worker = self.prepare_synthetic_observation(Path(temporary))
                if kind == "input":
                    info = Path(fixture["journal"]).stat()
                    os.utime(fixture["journal"], ns=(info.st_atime_ns, info.st_mtime_ns + 1000000))
                    diagnostic = "input content or metadata"
                else:
                    worker.write_bytes(b"another synthetic identity")
                    diagnostic = "executable identity"
                with self.assertRaisesRegex(ValueError, diagnostic):
                    cli.validate_observation(observation, expected, fixture, worker)

    def test_observation_rejects_unrecorded_side_effects_and_output_metadata_changes(self):
        for kind in ("extra", "metadata"):
            with tempfile.TemporaryDirectory() as temporary:
                observation, expected, fixture, worker = self.prepare_synthetic_observation(Path(temporary))
                output = Path(observation["destination"])
                if kind == "extra":
                    (output.parent / "unexpected").write_bytes(b"unrecorded")
                    diagnostic = "unrecorded output side effect"
                else:
                    info = output.stat()
                    os.utime(output, ns=(info.st_atime_ns, info.st_mtime_ns + 1000000))
                    diagnostic = "output metadata changed"
                with self.assertRaisesRegex(ValueError, diagnostic):
                    cli.validate_observation(observation, expected, fixture, worker)

    def test_comparison_retains_complete_bytes_and_both_formats(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, observations = Path(temporary), {}
            for mode in cli.MODES:
                observations[mode] = {}
                for extension in cli.FORMATS:
                    private = root / (mode + "-" + extension)
                    private.mkdir()
                    observation, expected, fixture, worker = self.prepare_synthetic_observation(private, extension=extension)
                    cli.validate_observation(observation, expected, fixture, worker)
                    observations[mode][extension] = observation
            self.assertTrue(cli.transport.compare_success(observations)["complete_output_and_index_bytes_equal"])
            target = Path(observations["selfhost"]["md"]["destination"])
            target.write_bytes(target.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "complete audit output or index bytes"):
                cli.transport.compare_success(observations)

    def test_fixed_roster_rejects_missing_scenario_profile_format_and_call(self):
        self.assertEqual(cli.MODES, ("default", "selfhost"))
        self.assertEqual(cli.FORMATS, ("jsonl", "md"))
        self.assertEqual(len(cli.SCENARIOS), 8)
        self.assertEqual(cli.INVOCATIONS, 32)
        report = {"schema": cli.SCHEMA, "success_invocations": 32,
                  "successes": {name: {"observations": {mode: {fmt: {} for fmt in cli.FORMATS}
                                                       for mode in cli.MODES}}
                                for name in cli.SCENARIOS}}
        cli.validate_roster(report)
        for kind in ("schema", "scenario", "profile", "format", "count"):
            changed = copy.deepcopy(report)
            if kind == "schema":
                changed["schema"] = "unrelated-schema"
            elif kind == "scenario":
                del changed["successes"]["wide-adapter"]
            elif kind == "profile":
                del changed["successes"]["wide-model"]["observations"]["selfhost"]
            elif kind == "format":
                del changed["successes"]["wide-provider"]["observations"]["default"]["md"]
            else:
                changed["success_invocations"] = 31
            with self.assertRaisesRegex(ValueError, "roster differs"):
                cli.validate_roster(changed)


if __name__ == "__main__":
    unittest.main()
