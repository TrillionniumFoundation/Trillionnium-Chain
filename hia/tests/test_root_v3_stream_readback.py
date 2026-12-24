"""Reader unit fixtures only; no native/Rust execution or crypto qualification.

The two synthetic frames exercise evidence parsing and comparison, including
deliberately rebound false declarations. They are not accepted roster inputs,
runtime receipts, or substitute RootState qualification observations.
"""

import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

from hia.platform.root_v3.verify import compare_streams


FIXTURE_SCOPE = "reader-unit-fixture-only-no-runtime-execution"
SEMANTIC_FIELDS = ["op", "sequence", "status", "result", "data_hex", "live_objects"]


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def frame(raw):
    return struct.pack("<Q", len(raw)) + raw


def request(op):
    data = b"READER UNIT FIXTURE; NOT A ROSTER" if op == 1 else b""
    return frame(b"SVP00001" + struct.pack("<7Q", op, 0, 0, 0, 0, len(data), 0) + data)


def answer(op, sequence, live_blocks, payload=b""):
    live_objects = 1 if op == 1 else 0
    result = 1 if op == 1 else 0
    return frame(b"SVPR0001" + struct.pack(
        "<7Q", op, sequence, 0, result, len(payload), live_objects, live_blocks) + payload)


def semantic_answer(op, sequence):
    return {"op": op, "sequence": sequence, "status": 0,
            "result": 1 if op == 1 else 0, "data_hex": "",
            "live_objects": 1 if op == 1 else 0}


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n", encoding="utf-8")


class RootV3StreamReadback(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="trnm-root-v3-reader-unit-fixture-")
        self.addCleanup(temporary.cleanup)
        self.area = Path(temporary.name)
        self.fixture_number = 0

    def fixture(self, *, native_blocks=1, original_blocks=0, native_terminal_blocks=0):
        """Create synthetic reader inputs, explicitly labelled as unit fixtures."""
        self.fixture_number += 1
        root = self.area / str(self.fixture_number)
        root.mkdir()
        images = {role: identity((FIXTURE_SCOPE + ":" + role).encode())
                  for role in ("native", "original")}
        inputs = request(1) + request(26)
        outputs = {
            "native": answer(1, 1, native_blocks) + answer(26, 2, native_terminal_blocks),
            "original": answer(1, 1, original_blocks) + answer(26, 2, 0),
        }
        sessions = {}
        for role in ("native", "original"):
            child = root / role
            child.mkdir()
            streams = {"stdin.raw": inputs, "stdout.raw": outputs[role], "stderr.raw": b""}
            for name, raw in streams.items():
                (child / name).write_bytes(raw)
            sessions[role] = {
                "fixture_scope": FIXTURE_SCOPE, "executable": images[role],
                "exit_code": 0, "clean_close": True, "cleanup": None,
                "failure": None, "stderr_bytes": 0, "unconsumed_stdout_hex": "",
                "commands": 2, "stdin_actual_write_bytes": len(inputs),
                "stdin_attempted_bytes": len(inputs),
                "files": {name: identity(raw) for name, raw in streams.items()},
            }
        cases = [
            {"name": "reader-unit-fixture-" + str(sequence), "op": op,
             "fixture_scope": FIXTURE_SCOPE, "equal": True,
             "native": semantic_answer(op, sequence),
             "original": semantic_answer(op, sequence),
             "native_live_blocks": native_blocks if op == 1 else native_terminal_blocks}
            for sequence, op in enumerate((1, 26), 1)
        ]
        comparison = {"fixture_scope": FIXTURE_SCOPE, "cases": 2, "all_equal": True,
                      "sessions": sessions, "cleanup_errors": []}
        fixture = {"root": root, "images": images, "cases": cases, "comparison": comparison}
        self.write_declarations(fixture)
        return fixture

    def write_declarations(self, fixture):
        root = fixture["root"]
        write_json(root / "cases.json", fixture["cases"])
        write_json(root / "comparison.json", fixture["comparison"])
        for role, receipt in fixture["comparison"]["sessions"].items():
            write_json(root / role / "receipt.json", receipt)

    def read(self, fixture):
        return compare_streams(fixture["root"], fixture["comparison"],
                               fixture["images"]["native"], fixture["images"]["original"])

    def test_allocator_difference_preserves_semantics_without_claiming_equal_raw_streams(self):
        fixture = self.fixture()
        result = self.read(fixture)
        self.assertEqual(result["cases"], 2)
        self.assertTrue(result["semantic_fields_equal"])
        self.assertEqual(result["compared_fields"], SEMANTIC_FIELDS)
        self.assertEqual(result["excluded_comparison_fields"], ["live_blocks"])
        self.assertFalse(result["raw_output_streams_equal"])
        self.assertEqual(result["native_terminal_live_blocks"], 0)
        self.assertNotIn("actual_complete_streams_equal", result)
        for role in ("native", "original"):
            raw = (fixture["root"] / role / "stdout.raw").read_bytes()
            self.assertEqual(result["output_streams"][role], identity(raw))
        self.assertNotEqual(result["output_streams"]["native"], result["output_streams"]["original"])

    def test_raw_equality_is_computed_from_the_complete_streams(self):
        # An equal observation is a reader control, not a Rust allocator claim.
        fixture = self.fixture(original_blocks=1)
        result = self.read(fixture)
        self.assertTrue(result["semantic_fields_equal"])
        self.assertTrue(result["raw_output_streams_equal"])
        self.assertEqual(result["output_streams"]["native"], result["output_streams"]["original"])

    def test_nonzero_terminal_native_blocks_refuse_despite_consistent_declarations(self):
        fixture = self.fixture(native_terminal_blocks=1)
        with self.assertRaisesRegex(ValueError, "Native terminal allocator blocks were not released"):
            self.read(fixture)

    def test_forged_case_allocator_observation_refuses(self):
        fixture = self.fixture()
        fixture["cases"][0]["native_live_blocks"] = 7
        self.write_declarations(fixture)
        with self.assertRaisesRegex(ValueError, "Published allocator count differs from actual bytes"):
            self.read(fixture)

    def test_each_missing_stream_identity_refuses_even_when_the_file_remains(self):
        for role in ("native", "original"):
            for name in ("stdin.raw", "stdout.raw", "stderr.raw"):
                with self.subTest(role=role, missing=name):
                    fixture = self.fixture()
                    del fixture["comparison"]["sessions"][role]["files"][name]
                    self.write_declarations(fixture)
                    self.assertTrue((fixture["root"] / role / name).is_file())
                    with self.assertRaisesRegex(ValueError, "Incomplete child stream identity roster"):
                        self.read(fixture)

    def test_extra_stream_identity_refuses_even_when_its_hash_matches(self):
        for role in ("native", "original"):
            with self.subTest(role=role):
                fixture = self.fixture()
                raw = b"reader-unit-fixture-extra-stream"
                (fixture["root"] / role / "extra.raw").write_bytes(raw)
                fixture["comparison"]["sessions"][role]["files"]["extra.raw"] = identity(raw)
                self.write_declarations(fixture)
                with self.assertRaisesRegex(ValueError, "Incomplete child stream identity roster"):
                    self.read(fixture)

    def test_payload_difference_refuses_after_hash_receipt_and_case_are_rebound(self):
        for role, live_blocks in (("native", 1), ("original", 0)):
            with self.subTest(role=role):
                fixture = self.fixture()
                self.assertTrue(self.read(fixture)["semantic_fields_equal"])
                payload = b"reader-unit-fixture-rebound-payload"
                raw = answer(1, 1, live_blocks, payload) + answer(26, 2, 0)
                (fixture["root"] / role / "stdout.raw").write_bytes(raw)
                fixture["comparison"]["sessions"][role]["files"]["stdout.raw"] = identity(raw)
                fixture["cases"][0][role]["data_hex"] = payload.hex()
                # The attacker also retains the false all_equal declaration;
                # only independent comparison of actual bytes can reject it.
                self.write_declarations(fixture)
                with self.assertRaisesRegex(ValueError, "Actual original/native response streams differ"):
                    self.read(fixture)


if __name__ == "__main__":
    unittest.main()
