"""Fail-closed negative controls for the frozen native Ack replay runner."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("hia_ack_external_byte_native_replay.py")
SPEC = importlib.util.spec_from_file_location("ack_replay", SCRIPT)
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)
ROOT = SCRIPT.resolve().parents[2]


class NativeAckReplayControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observation = (ROOT / RUNNER.EVIDENCE / "observation.json").read_bytes()
        cls.archive = (ROOT / RUNNER.EVIDENCE / "artifacts.tar.xz").read_bytes()
        cls.doc, cls.files = RUNNER.admitted_archive(cls.observation, cls.archive)

    def test_exact_archive_and_original_expectation(self):
        expected = RUNNER.expected_from_original(self.files)
        self.assertEqual(RUNNER.digest(expected), RUNNER.EXPECTED_SHA)
        self.assertEqual(len(expected), 158968)
        self.assertEqual(len(self.files), 34)

    def test_mutated_observation_and_archive_refuse(self):
        for obs, arc in ((self.observation + b"\n", self.archive),
                         (self.observation, self.archive[:-1] + bytes([self.archive[-1] ^ 1])),
                         (self.observation, self.archive[:-1])):
            with self.subTest(observation_len=len(obs), archive_len=len(arc)):
                with self.assertRaises(ValueError):
                    RUNNER.admitted_archive(obs, arc)

    def test_original_oracle_and_guard_tampering_refuse(self):
        for name in ("oracle-stdout.raw", "oracle-input.bin", "expected.bin"):
            with self.subTest(name=name):
                files = dict(self.files)
                raw = files[name]
                files[name] = raw[:-1] + bytes([raw[-1] ^ 1])
                with self.assertRaises(ValueError):
                    RUNNER.expected_from_original(files)
        files = dict(self.files)
        bad = json.loads(files["guards.json"])
        bad[0]["abi"] = 4
        files["guards.json"] = json.dumps(bad).encode()
        with self.assertRaises(ValueError):
            RUNNER.expected_from_original(files)

    def test_elf_machine_and_writable_fixture_refuse(self):
        data = self.files["aarch64.elf"]
        good = RUNNER.elf_identity(data, 183, self.doc["read_only_input_elf_mapping"]["aarch64"])
        self.assertEqual(good["read_only_load_segment"]["flags"], 4)
        with self.assertRaises(ValueError):
            RUNNER.elf_identity(data, 62)
        changed = bytearray(data)
        header = struct.unpack_from("<Q", changed, 32)[0]
        index = good["read_only_load_segment"]["segment_index"]
        struct.pack_into("<I", changed, header + index * 56 + 4, 6)
        with self.assertRaises(ValueError):
            RUNNER.elf_identity(bytes(changed), 183)
        # direct_run must refuse before creating an executable or launching it.
        with tempfile.TemporaryDirectory() as output:
            with self.assertRaises(ValueError):
                RUNNER.direct_run(bytes(changed), self.files["expected.bin"], "bad", Path(output), 183)
            self.assertEqual(list(Path(output).iterdir()), [])

    def test_hosted_mapping_cannot_be_fabricated_by_report(self):
        altered = deepcopy(self.doc["read_only_input_elf_mapping"]["x86_64"])
        altered["rows_symbol_address"] += 1
        with self.assertRaises(ValueError):
            RUNNER.elf_identity(self.files["x86_64.elf"], 62, altered)


if __name__ == "__main__":
    unittest.main()
