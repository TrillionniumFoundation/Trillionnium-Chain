"""Complete bounded RootState value encoding/checkpoint; never authority restore.

The original has no public state decoder. Its byte-identical module supplies
actual Reader/nested codecs and actual private encode/checkpoint methods to a
test-only projection fixture. No verification or transition method is changed.
"""
from hashlib import sha256, sha512
import json
import os
from pathlib import Path
import struct
import tempfile
import tomllib
import unittest

from hia.tests.native_support import MAX_EXTENT, NativeModule
from hia.tests.test_root_recovery_checkpoint import ROOT, BASE, PINS
from hia.tests.test_settlement_schema_read import execute

SOURCE = ROOT / "hia/src/release_bundle/root_state_codec_v3.hepta"
REFERENCE = ROOT / "hia/tests/rust_root_state_codec_reference.rs"
ORIGINAL = "crates/trnm-release-bundle/src/root_recovery_v3.rs"
WORK_BYTES = 135488
MAX_STATE_BYTES = 2189443
WINDOW_BYTES = 1000000


def original_state_observations(directory):
    before = {name: (BASE / name).read_bytes() for name in PINS}
    for name, content in before.items():
        if sha256(content).hexdigest() != PINS[name]:
            raise ValueError("Original RootState source differs: " + name)
    requested = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    channel = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = execute([requested, "--version"]).stdout
    sysroot = Path(execute([requested, "--print", "sysroot"]).stdout.decode().strip()).resolve(strict=True)
    rustc, cargo = sysroot / "bin/rustc", sysroot / "bin/cargo"
    if version.decode().split()[1] != channel or execute([rustc, "--version"]).stdout != version:
        raise ValueError("Pinned original Rust toolchain required")
    target = directory / "target"
    env = {**os.environ, "RUSTC": str(rustc), "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0"}
    raw = execute([cargo, "build", "--locked", "--offline", "--manifest-path", BASE / "Cargo.toml",
                   "--target-dir", target, "-p", "trnm-release-bundle", "--features", "pq-root-v3",
                   "--message-format=json"], env=env, timeout=180).stdout
    events = [json.loads(line) for line in raw.splitlines()]
    extern = []
    for name in ("trnm_release_bundle", "trnm_crypto_primitives", "sha2"):
        [row] = [event for event in events if event.get("reason") == "compiler-artifact"
                 and event["target"]["name"] == name and "lib" in event["target"]["kind"]
                 and (name != "sha2" or event["package_id"].endswith("#sha2@0.10.9"))]
        if name != "sha2" and Path(row["manifest_path"]) != BASE / "crates" / name.replace("_", "-") / "Cargo.toml":
            raise ValueError("Wrong original RootState crate")
        [rlib] = [value for value in row["filenames"] if value.endswith(".rlib")]
        extern.extend(["--extern", f"{name}={rlib}"])
    module = directory / "original_state.rs"
    module.write_bytes(before[ORIGINAL] + b"\n" + REFERENCE.read_bytes())
    if module.read_bytes()[:len(before[ORIGINAL])] != before[ORIGINAL]:
        raise ValueError("Original RootState implementation prefix changed")
    driver = directory / "driver.rs"
    common = ROOT / "hia/tests/rust_root_recovery_checkpoint_reference.rs"
    driver.write_text('#![allow(dead_code)]\n'
                      f'#[path={json.dumps(str(common))}] mod common;\n'
                      '#[path="original_state.rs"] mod original;\n'
                      'fn main() { original::root_state_codec_observations(); }\n')
    executable = directory / "original-root-state"
    execute([rustc, "--edition=2021", driver, "-L", f"dependency={target / 'debug/deps'}",
             *extern, "-o", executable], env=env, timeout=40)
    data = execute([executable], env=env, timeout=40).stdout
    for name, content in before.items():
        if (BASE / name).read_bytes() != content:
            raise ValueError("Original RootState source changed: " + name)
    return data


def observations(raw):
    rows, at = [], 0
    while at < len(raw):
        if len(raw) - at < 14:
            raise ValueError("Truncated original RootState observation")
        status, size, out_size, name_size = struct.unpack_from("<IIIH", raw, at)
        end = at + 14 + name_size + size + out_size
        if end > len(raw):
            raise ValueError("Truncated original RootState body")
        name = raw[at+14:at+14+name_size].decode("ascii")
        start = at+14+name_size
        payload, output = raw[start:start+size], raw[start+size:end]
        if (status != 0 and output) or (status == 0 and len(output) != 72 + int.from_bytes(payload[9:17], "big")):
            raise ValueError("Original RootState output extent differs")
        rows.append((name, payload, status, output))
        at = end
    return rows


def checkpoint(canonical):
    domain = b"TRNM/RootRecovery/Checkpoint/v3\0"
    return sha512(struct.pack(">Q", len(domain)) + domain + struct.pack(">Q", len(canonical)) + canonical).digest()


class RootStateCodecTests(unittest.TestCase):
    def test_original_complete_encoding_checkpoint_and_bounded_windows(self):
        with tempfile.TemporaryDirectory(prefix="m15-root-state-original-") as temporary:
            rows = observations(original_state_observations(Path(temporary)))
        self.assertEqual(len(rows), 82)
        self.assertEqual(len({name for name, *_ in rows}), len(rows))
        self.assertEqual(sum(status == 0 for _, _, status, _ in rows), 28)
        cases = {name: (payload, status, output) for name, payload, status, output in rows}
        for name in ("bootstrap-full", "populated-full", "full-u64-values", "opaque-untrusted-metadata"):
            payload, status, output = cases[name]
            self.assertEqual(status, 0)
            self.assertEqual(output[:64], checkpoint(output[72:]))
            self.assertEqual(int.from_bytes(output[64:72], "big"), len(payload)-17)
            self.assertEqual(output[72:], payload[17:])
        canonical = cases["populated-full"][2]
        for name in ("nonces", "revoked", "intents", "all"):
            self.assertEqual(cases[name+"-unsorted-decode"][1], 1)
            self.assertEqual(cases[name+"-sorted-encode"][2], canonical)
        for index in range(13):
            payload, status, output = cases[f"window-{index:02}"]
            start, count = struct.unpack_from(">QQ", payload, 1)
            self.assertEqual((status, output[:72]), (0, canonical[:72]))
            self.assertEqual(output[72:], canonical[72+start:72+start+count])
        maximal = b"".join(cases[f"maximum-window-{i}"][2][72:] for i in range(3))
        self.assertEqual(len(maximal), MAX_STATE_BYTES)
        self.assertEqual(maximal, cases["maximum-window-0"][0][17:])
        maximal_digest = checkpoint(maximal)
        for name in ("maximum-window-0", "maximum-window-1", "maximum-window-2",
                     "maximum-window-3", "maximum-window-4", "maximum-sorted-window"):
            self.assertEqual(cases[name][2][:64], maximal_digest)
        self.assertEqual(cases["maximum-window-3"][2], cases["maximum-sorted-window"][2])
        self.assertEqual(cases["maximum-window-4"][2][72:], b"")
        before, changed = cases["maximum-window-0"][2], cases["maximum-outside-window"][2]
        self.assertEqual(before[72:], changed[72:])
        self.assertNotEqual(before[:64], changed[:64])
        counts = {}
        for backend in ("direct", "selfhost"):
            # Direct's shared test transport has a fixed 1 MiB read-only cap.
            # The actual complete 2,189,443-byte state uses Selfhost's existing,
            # explicitly bounded wide-input profile; no mutable span is widened.
            selected = rows if backend == "selfhost" else [row for row in rows if len(row[1]) <= MAX_EXTENT]
            maximum_input = 3 << 20 if backend == "selfhost" else MAX_EXTENT
            with self.subTest(backend=backend), NativeModule(
                SOURCE, byte_exports=("f0",), backend=backend, max_input_extent=maximum_input
            ) as native:
                work = b"W" * (WORK_BYTES + 16)
                for name, payload, status, expected in selected:
                    with self.subTest(backend=backend, case=name):
                        requested = int.from_bytes(payload[9:17], "big")
                        required = 72 + requested if requested <= WINDOW_BYTES and requested <= len(payload)-17 else 72
                        output = b"O" * (max(required, len(expected)) + 16)
                        arguments = [payload, output, work]
                        result = native.call("f0", arguments, timeout=60).require_returned()
                        self.assertEqual(result.value, status)
                        self.assertEqual(result.arguments[0], payload)
                        self.assertEqual(result.arguments[1], expected + output[len(expected):])
                        self.assertEqual(result.arguments[2][WORK_BYTES:], work[WORK_BYTES:])
                        if status == 100:
                            self.assertEqual(result.arguments, arguments)
                controls = 0
                for name in ("bootstrap-full", "all-sorted-encode"):
                    payload, _, expected = cases[name]
                    for out_length, work_length in ((len(expected)-1, WORK_BYTES),
                                                   (len(expected), WORK_BYTES-1),
                                                   (0, WORK_BYTES), (len(expected), 0)):
                        arguments = [payload, b"O"*out_length, b"W"*work_length]
                        result = native.call("f0", arguments).require_returned()
                        self.assertEqual((result.value, result.arguments), (102, arguments))
                        controls += 1
                for payload in (b"", bytes(16)):
                    arguments = [payload, b"O"*72, work]
                    result = native.call("f0", arguments).require_returned()
                    self.assertEqual((result.value, result.arguments), (100, arguments))
                    controls += 1
                if backend == "selfhost":
                    oversized = b"\0" + struct.pack(">QQ", 0, 0) + bytes(MAX_STATE_BYTES+1)
                    wide_window = b"\0" + struct.pack(">QQ", 0, WINDOW_BYTES+1) + maximal
                    for payload in (oversized, wide_window):
                        arguments = [payload, b"O"*72, work]
                        result = native.call("f0", arguments).require_returned()
                        self.assertEqual((result.value, result.arguments), (100, arguments))
                        controls += 1
                counts[backend] = {"original_observations": len(selected), "private_controls": controls,
                                   "wide_original_observations": sum(len(row[1]) > MAX_EXTENT for row in selected),
                                   "artifact_sha256": native.artifact_sha256}
        print(json.dumps({"original_observations": len(rows), "original_successes": 28,
                          "maximum_complete_state_bytes": MAX_STATE_BYTES,
                          "native": counts, "scope": "untrusted canonical value projection; no authorization owner"},
                         sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
