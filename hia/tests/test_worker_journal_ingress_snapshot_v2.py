"""Actual original snapshot pairs and ownership of the first native diagnostic."""
from pathlib import Path
import ctypes
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest

from hia.platform.worker_journal_ingress_snapshot_v2 import build, contract, generate_capture, compose_adapter
from hia.platform.worker_journal_ingress_snapshot import original
from hia.platform.worker_journal_typed_read import fixtures, observe as paired
from hia.platform.worker_journal_ingress_decode.qualification import cases as records, observe as decoder_observe
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "hia/platform/worker_journal_ingress_snapshot_v2"
STATE = {}
MAGIC = int.from_bytes(b"WJISER2\0", "little")


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def run(directory, label, argv, *, data=b"", timeout=60):
    directory = Path(directory)
    started = time.monotonic()
    try:
        child = subprocess.run(list(map(str, argv)), input=data, capture_output=True, timeout=timeout)
        stdout, stderr, status, timed_out = child.stdout, child.stderr, child.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, status, timed_out = error.stdout or b"", error.stderr or b"", None, True
    for name, raw in (("stdin", data), ("stdout", stdout), ("stderr", stderr)):
        (directory / (label + "." + name + ".raw")).write_bytes(raw)
    receipt = {"argv": list(map(str, argv)), "exit_code": status, "timed_out": timed_out,
               "seconds": time.monotonic() - started, "timeout_seconds": timeout}
    for name in ("stdin", "stdout", "stderr"):
        receipt[name] = build.identity(directory / (label + "." + name + ".raw"))
    save(directory / (label + ".command.json"), receipt)
    contract.require(status == 0 and not timed_out and not stderr,
                     label + " refused: " + stderr.decode(errors="replace"))
    return stdout


def setUpModule():
    configured = os.environ.get("TRNM_INGRESS_SNAPSHOT_V2_EVIDENCE")
    directory = Path(configured) if configured else Path(tempfile.mkdtemp(prefix="trnm-ingress-snapshot-v2-"))
    if configured:
        directory.mkdir(parents=True, exist_ok=False)
    STATE.update(directory=directory, methods=[])
    # Both successful and failed complete raw observations remain available.
    library, proof = build.build(directory / "native")
    STATE.update(library=library, proof=proof)
    STATE["before"] = build.sources()
    save(directory / "qualification-source-before.json", STATE["before"])
    executable, original_proof = original.compile_original(directory / "original")
    STATE.update(original=executable, original_proof=original_proof)
    with NativeModule(HERE / "capture.hepta", backend="selfhost", byte_exports=("f0",)) as module:
        shutil.copy2(module.library, directory / "capture.so")
        save(directory / "capture-build.json", module.receipt)
    STATE["capture"] = directory / "capture.so"


def tearDownModule():
    if "before" not in STATE:
        return
    after = build.sources()
    save(STATE["directory"] / "qualification-source-after.json", after)
    result = {"schema": "trnm.ingress-snapshot-v2-qualification.v1",
              "status": "PASS" if len(STATE["methods"]) == 3 and after == STATE["before"] else "FAIL_OR_INCOMPLETE",
              "methods": STATE["methods"], "source_inputs": after,
              "original_snapshot_bodies_unchanged": True,
              "reader_utf8_error_bytes_retained": False, "genuine_rust_error_factory_qualified": False,
              "full_64mib_diagnostic_payload_qualified": False,
              "ordinary_worker_selected": False, "retirement_accepted": False}
    save(STATE["directory"] / "qualification.json", result)
    contract.require(after == STATE["before"], "V2 qualification source changed")


def case_roster():
    full = {**records.FULL, "task_id": (1 << 64) - 1, "created_at_unix_ms": (1 << 128) - 1,
            "assigned_at_unix_ms": (1 << 128) - 1, "reputation_delta": -(1 << 31),
            "text": "complete 中文\n\0", "model_output": ""}
    valid = records.encoded(full)
    rows = [
        ("empty", b"", False), ("missing", b"", False),
        ("blank", fixtures.WHITE.encode() + b"\n", False),
        ("complete", valid + b"\n", False),
        ("complete-crlf", valid + b"\r\n", False),
        ("mixed", b" \r\n" + valid + b"\r\n" + fixtures.INGRESS + b"\n", False),
        ("absent-string", b"null\n", True),
        ("empty-string", b'""\n', True),
        ("nul-unicode-string", b'"\\u0000hello\\u2603"\n', True),
        ("escaped-string", b'"quote\\\" slash\\\\ newline\\n"\n', True),
        ("long-string", json.dumps("a" * (1 << 20) + "☃", ensure_ascii=False).encode() + b"\n", True),
        ("missing-fields", b"{}\n", False),
        ("short-sequence", b"[]\n", False),
        ("later-first-error", b"\n" + valid + b'\r\n\n"first"\n{}\n', True),
        ("utf8-before-typed", b"{}\n\xff\n", False),
        ("incomplete-before-utf8", b"{}\n\xff", False),
        ("incomplete-after-valid", valid, False),
        ("record-capacity-before-typed", b"{}\n" * 100001, False),
    ]
    for i, token in enumerate((b"[", b"{", b'"', b"nx", b"x", b'"\\x"', b"01", b'"\x01"',
                               b"{1}", b'"\\udc00"', b"[0,]", b"0x", b'"\\ud800x"')):
        rows.append(("syntax-" + str(i), token + b"\n", False))
    for i, value in enumerate((None, True, False, 0, -1, 1.5, "", "x\0雪", [], {})):
        rows.append(("task-kind-" + str(i), records.encoded({**full, "task_id": value}) + b"\n", False))
    for i, value in enumerate((True, 0, "", "nested\0雪", [], [None], [None, None])):
        rows.append(("nested-kind-" + str(i), records.encoded({**full, "llm_provenance": value}) + b"\n", False))
    for i, value in enumerate((-2147483649, 2147483648, 0.5, "wrong", True, [], {})):
        rows.append(("reputation-kind-" + str(i), records.encoded({**full, "reputation_delta": value}) + b"\n", False))
    for mask in range(32):
        nested = {name: ("" if mask >> i & 1 else None) for i, name in enumerate(records.PROVENANCE)}
        rows.append(("provenance-mask-" + str(mask), records.encoded({**full, "llm_provenance": nested}) + b"\n", False))
    return rows


def original_results(raw, names):
    position, result = 0, []
    for name in names:
        contract.require(position + 32 <= len(raw), "Truncated original snapshot response")
        magic, kind, phase, count = struct.unpack_from("<4Q", raw, position)
        position += 32
        contract.require(magic == original.MAGIC and kind == 2 and phase in (0, 1, 2)
                         and count <= len(raw) - position, "Original snapshot response changed")
        result.append((name, phase, raw[position:position + count]))
        position += count
    contract.require(position == len(raw), "Trailing original snapshot observations")
    return result


def compare_case(directory, phase, payload, raw, native):
    error = (directory / "error.raw").read_bytes()
    outer = struct.unpack("<8Q", error[:64])
    contract.require(outer[:2] == (MAGIC, 2) and outer[2] == phase, "V2 outer identity/phase differs")
    if phase == 0:
        contract.require(native["status"] == 0 and outer[2:] == (0,) * 6 and error[64:] == bytes(256),
                         "Original success differs from v2")
        blob = (directory / "view.raw").read_bytes()
        _, actual = contract.inspect_blob(blob, 2)
        serialized = bytearray(struct.pack("<Q", len(actual)))
        for line, at, count, packet in actual:
            contract.require((line, at, count) in fixtures.physical_spans(raw), "V2 physical record differs")
            value = paired.ingress_semantic(packet)
            serialized.extend(struct.pack("<Q", len(value)))
            serialized.extend(value)
        contract.require(payload[:32] == (directory / "digest.raw").read_bytes()
                         and payload[32:] == bytes(serialized), "Complete original snapshot value/digest differs")
        return
    expected = json.loads(payload)
    contract.require(expected["ok"] is False and expected["phase"] == phase, "Original refusal frame changed")
    if phase == 1:
        contract.require(native["status"] == expected["status"] and outer[3:6] == (0, 0, 0)
                         and outer[6:] == (expected["utf8_valid_up_to"], expected["utf8_error_len"])
                         and error[64:] == bytes(256) and not native["diagnostic_published"],
                         "Original reader refusal/precedence differs")
        return
    blob = (directory / "diagnostic.raw").read_bytes()
    words, decoded_string = contract.inspect_diagnostic(blob)
    normal = decoder_observe.normalize_original(expected["observation"])
    actual = {"ok": False, "line": words[2], "column": words[3], "category": words[4],
              "code": words[5], "field": words[10], "length": words[11], "record": words[15]}
    contract.require(actual == normal and expected["error_chain"][0] == "invalid worker journal record"
                     and native["status"] == (9 << 32 | words[5]), "Original typed diagnostic differs")
    unexpected = decoder_observe.unexpected_original(expected["observation"])
    if unexpected is not None:
        kind, bits = unexpected
        contract.require(words[6] == kind and (bits is None or words[7] == bits),
                         "Original unexpected value differs")
    context = struct.unpack("<4Q", (directory / "context.raw").read_bytes())
    spans = fixtures.physical_spans(raw)
    contract.require(context[:3] in spans and context[3] == len(raw)
                     and context[:3] == outer[3:6] and outer[6:] == (0, 0), "First-error physical context differs")
    if decoded_string is not None:
        # Independent readback of the observer's original input. This never
        # enters the native owner or reconstructs its diagnostic at runtime.
        token = raw[context[1] + words[8]:context[1] + words[9]]
        expected_string = json.loads(token)
        contract.require(isinstance(expected_string, str) and decoded_string == expected_string.encode(),
                         "Same-invocation decoded token was not preserved exactly")


class IngressSnapshotV2(unittest.TestCase):
    def test_complete_original_snapshot_and_first_diagnostic(self):
        directory = STATE["directory"] / "pairs"
        directory.mkdir()
        roster = case_roster()
        supplied, raw_by_name, original_input = [], {}, bytearray()
        for name, raw, lifetime in roster:
            path = directory / (name + ".jsonl")
            if name != "missing":
                path.write_bytes(raw)
                path.chmod(0o600)
            (directory / (name + ".original.raw")).write_bytes(raw)
            raw_by_name[name] = raw
            supplied.append({"name": name, "path": str(path), "lifetime": lifetime})
            original_input.extend(paired.request(2, os.fsencode(path)))
        reference = run(directory, "original", [STATE["original"]], data=bytes(original_input))
        original_rows = original_results(reference, [name for name, _, _ in roster])
        request = {"directory": str(directory / "native"), "library": str(STATE["library"]),
                   "library_identity": build.identity(STATE["library"]), "cases": supplied}
        observed = json.loads(run(directory, "native", [sys.executable, "-B", HERE / "observe.py"],
                                  data=json.dumps(request).encode()))
        self.assertEqual([row["name"] for row in observed["cases"]], [row[0] for row in roster])
        for (name, phase, payload), native in zip(original_rows, observed["cases"], strict=True):
            # A mandatory pair must abort this method on failure. subTest
            # catches its assertion, which could otherwise let the completed
            # method below be recorded after a failed pair.
            compare_case(directory / "native" / name, phase, payload, raw_by_name[name], native)
            if not next(row[2] for row in roster if row[0] == name) and name != "missing":
                self.assertEqual((directory / (name + ".jsonl")).read_bytes(), raw_by_name[name], name)
        STATE["methods"].append({"name": self._testMethodName, "original_native_pairs": len(roster),
                                 "lifetime_histories": sum(row[2] for row in roster),
                                 "maximum_decoded_string_bytes": (1 << 20) + 3})

    def test_same_live_decoder_capture_capacities_and_unchanged_spans(self):
        directory = STATE["directory"] / "capture-cases"
        directory.mkdir()
        decoder = ctypes.CDLL(str(STATE["directory"] / "native/typed/wjt_ingress/owner.so"))
        capture = ctypes.CDLL(str(STATE["capture"]))
        for library in (decoder, capture):
            library.f0.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
            library.f0.restype = ctypes.c_uint64
        count, observations = 0, []
        for raw in (b"null", b'""', b'"hello"', b'"\\u0000x\\u2603"', b'"' + b"a" * 4097 + b'"', b"{}", b"[]"):
            source = ctypes.create_string_buffer(raw, len(raw))
            capacity = len(raw) + 2048
            record = ctypes.create_string_buffer(b"\xa7" * capacity, capacity)
            scratch = ctypes.create_string_buffer(b"\x93" * capacity, capacity)
            status = decoder.f0(source, len(raw), record, capacity, scratch, capacity)
            self.assertGreater(status, 0)
            self.assertLess(status, 100)
            before_record, before_scratch = record.raw, scratch.raw
            words = struct.unpack("<32Q", before_record[:256])
            present = status >= 43 and words[6] == 6
            payload = before_scratch[:words[7]] if present else b""
            expected = struct.pack("<4Q", int.from_bytes(b"WJIDG002", "little"), 288 + len(payload),
                                   int(present), len(payload)) + before_record[:256] + payload
            for size in sorted({0, 31, 32, 287, len(expected) - 1, len(expected), len(expected) + 17}):
                output = ctypes.create_string_buffer(b"\xa5" * (size + 17), size + 17)
                actual = capture.f0(record, capacity, output, size, scratch, capacity)
                if size < len(expected):
                    self.assertEqual(actual, 102)
                    self.assertEqual(output.raw, b"\xa5" * (size + 17))
                else:
                    self.assertEqual(actual, 0)
                    self.assertEqual(output.raw, expected + b"\xa5" * (size + 17 - len(expected)))
                self.assertEqual(record.raw, before_record)
                self.assertEqual(scratch.raw, before_scratch)
                count += 1
                observations.append({"input_hex": raw.hex(), "capacity": size, "status": actual})
            for record_size in (0, 255):
                output = ctypes.create_string_buffer(b"\xa5" * (len(expected) + 17), len(expected) + 17)
                self.assertEqual(capture.f0(record, record_size, output, len(expected), scratch, capacity), 100)
                self.assertEqual(output.raw, b"\xa5" * (len(expected) + 17))
                count += 1
        save(directory / "observations.json", observations)
        self.assertEqual((HERE / "capture.hepta").read_bytes(), generate_capture.generate())
        self.assertEqual((HERE / "adapter_linux_x64.S").read_bytes(), compose_adapter.compose())
        STATE["methods"].append({"name": self._testMethodName, "ordinary_live_buffer_calls": count,
                                 "same_decoder_output_and_scratch_preserved": True})

    def test_c11_cpp17_public_owned_consumers(self):
        directory = STATE["directory"] / "consumers"
        directory.mkdir()
        path = directory / "journal.jsonl"
        path.write_bytes(b'"hello"\n')
        path.chmod(0o600)
        observed = []
        for language, compiler in (("c11", "/usr/bin/cc"), ("c++17", "/usr/bin/c++")):
            for optimization in ("O0", "O2"):
                name = language.replace("+", "p") + "-" + optimization
                target = directory / name
                argv = [compiler, "-x", "c" if language == "c11" else "c++", "-std=" + language,
                        "-" + optimization, "-Wall", "-Wextra", "-Werror", "-I", HERE,
                        HERE / "caller.c", "-x", "none", STATE["library"],
                        "-Wl,-z,noexecstack,-z,relro,-z,now", "-o", target]
                self.assertEqual(run(directory, name + "-build", argv), b"")
                output = run(directory, name + "-run", [target, path])
                self.assertEqual(output, b"snapshot-v2 diagnostic consumer PASS\n")
                observed.append({"name": name, "binary": build.identity(target)})
        STATE["methods"].append({"name": self._testMethodName, "consumers": observed})
