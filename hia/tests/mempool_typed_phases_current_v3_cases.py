"""Real phase machines and ordinary Cargo calls against retained original Rust."""
from __future__ import annotations

from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_mempool_typed_metadata_v1 import Metadata, frame, original_cases

ROOT = Path(__file__).resolve().parents[2]
CRATE = ROOT / "trillionnium/crates/trnm-mempool"
SOURCE = ROOT / "hia/src/mempool/typed_phases_v2.hepta"
OBSERVER = Path(__file__).with_name("rust_mempool_typed_phases_v2_reference.rs")
FEATURE = "hia-mempool-typed-metadata-native"
PROFILE = "TRNM_MEMPOOL_TYPED_METADATA_PROFILE"
U64 = (1 << 64) - 1


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def phase(op, payload=b""):
    return b"TMPH0002" + words(op) + payload


def phase_cases():
    digest, signer = b"\x11" * 32, b"\x22" * 32
    rows = [(phase(1, digest + digest), 0),
            (phase(1, bytes(64)), 6),
            (phase(1, bytes(32) + digest), 5),
            (phase(2, (digest + signer) * 2), 0)]
    for index in range(64):
        changed = bytearray(digest + signer)
        changed[index] ^= 1
        rows.append((phase(2, digest + signer + changed), 4))
    for index in range(32):
        changed = bytearray(digest)
        changed[index] ^= 1
        rows.append((phase(1, changed + digest), 5))
    values = [0, 1, 255, 256, 257, (1 << 63) - 1, 1 << 63, U64]
    for length in values:
        rows.append((phase(4, words(length)), 11 if length == 0 else 0))
        for maximum in values:
            rows.append((phase(3, words(length, maximum)),
                         9 if length == 0 else 10 if length > maximum else 0))
            rows.append((phase(6, words(length, maximum)), 0 if length == maximum else 4))
            for gas, bound in [(0, 0), (0, U64), (1, 0), (1, maximum), (U64, U64)]:
                rows.append((phase(5, words(length, maximum, gas, bound)),
                             12 if gas == 0 or bound == 0 else
                             13 if length > maximum or length > bound else 0))
    for size in [0, 1, 2, 31, 32, 255, 256]:
        body = bytes(x % 256 for x in range(size))
        rows.append((phase(7, words(size) + body * 2), 0))
        for index in range(size):
            changed = bytearray(body)
            changed[index] ^= 0xff
            rows.append((phase(7, words(size) + body + changed), 4))
    fields = ((1 << 128) - 1).to_bytes(16, "little") + words(U64, U64)
    rows.append((phase(8, fields * 2), 0))
    for bit in range(256):
        changed = bytearray(fields)
        changed[bit // 8] ^= 1 << (bit % 8)
        rows.append((phase(8, fields + changed), 4))
    valid = [raw for raw, code in rows if code == 0]
    for raw in valid[::max(1, len(valid) // 15)]:
        rows.extend((raw[:index], 1) for index in range(len(raw)))
        rows.append((raw + b"\0", 1))
        for index in range(8):
            changed = bytearray(raw)
            changed[index] ^= 1
            rows.append((bytes(changed), 1))
    rows.extend([(phase(0), 1), (phase(9), 1), (phase(U64), 1),
                 (phase(7, words(257) + bytes(514)), 1),
                 (phase(7, words(U64)), 1)])
    return rows


def run(argv, *, env=None, stdin=None, timeout=180, success=True):
    result = subprocess.run([str(x) for x in argv], cwd=ROOT, env=env,
                            input=stdin, capture_output=True, text=True, timeout=timeout)
    if success and result.returncode:
        raise AssertionError(result.stdout + result.stderr)
    if not success and result.returncode == 0:
        raise AssertionError("Negative native source/profile gate unexpectedly succeeded")
    return result


def source_map():
    import importlib.util
    spec = importlib.util.spec_from_file_location("m05_phase_publish",
        CRATE / "native/current_source_v3_publish.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.verify_sources()


class CurrentTypedPhasesNativeV3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = source_map()
        cls.invocations = {}
        cls.artifacts = {}

    @classmethod
    def tearDownClass(cls):
        if cls.before != source_map():
            raise AssertionError("Typed phase source changed during qualification")
        print(json.dumps({"schema": "trnm.hia.mempool-typed-phases-test.v3",
                          "native_invocations": cls.invocations,
                          "artifacts": cls.artifacts}, sort_keys=True))

    def test_direct_and_selfhost_phases(self):
        cases = phase_cases()
        for backend in ["direct", "selfhost"]:
            with NativeModule(SOURCE, byte_exports=("f0",), backend=backend) as native:
                type(self).artifacts[backend] = native.artifact_sha256
                for start in range(0, len(cases), 64):
                    batch = cases[start:start + 64]
                    sent = [("f0", [raw, b"\xa5" * 19, b"\x3c" * 13]) for raw, _ in batch]
                    observed = native.call_many(sent)
                    for (raw, expected), answer in zip(batch, observed):
                        answer.require_returned()
                        self.assertEqual(answer.value, expected, (backend, raw.hex()))
                        self.assertEqual(answer.arguments, [raw, b"\xa5" * 19, b"\x3c" * 13])
                type(self).invocations[backend] = len(cases)

    def test_ordinary_cargo_public_api_and_lazy_callbacks(self):
        cases = original_cases()
        for size in [255, 256, 257, 511, 512, 513, 4096, 4097, (1 << 20) + 17]:
            body = bytes(index % 251 for index in range(size))
            queued = replace(Metadata(), body=body, maximum=U64, gas=U64, nonce=U64)
            cases.append(frame(queued, configured=U64, queued=queued))
            cases.append(frame(queued, configured=U64))
            changed = bytearray(body)
            changed[-1] ^= 1
            cases.append(frame(replace(queued, body=bytes(changed)), configured=U64, queued=queued))
            cases.append(frame(replace(queued, nonce=U64 - 1), configured=U64, queued=queued))
        request = "".join(raw.hex() + "\n" for raw in cases)
        env = dict(os.environ)
        env.pop(PROFILE, None)
        env.pop("TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE", None)
        with tempfile.TemporaryDirectory(prefix="trnm-m05-phases-cargo-") as temp:
            directory = Path(temp)
            outputs = {}
            for selected in [False, True]:
                label = "selected" if selected else "default"
                target = directory / label
                options = ["--features", FEATURE] if selected else []
                build_env = dict(env, **{PROFILE: "selfhost", "TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE": "typed-v3"}) if selected else env
                run(["cargo", "build", "--manifest-path", ROOT / "trillionnium/Cargo.toml",
                     "--locked", "--offline", "-p", "trnm-mempool", "--target-dir", target,
                     *options], env=build_env)
                executable = directory / (label + "-observer")
                run(["rustc", "--edition=2021", OBSERVER, "--extern",
                     "trnm_mempool=" + str(target / "debug/libtrnm_mempool.rlib"),
                     "-o", executable], env=env)
                symbols = run(["nm", "-g", executable], env=env).stdout
                self.assertEqual("trnm_mempool_typed_phase_hia_v2" in symbols, selected)
                observed = run([executable], env=env, stdin=request, timeout=120)
                self.assertEqual(observed.stderr, "")
                outputs[label] = observed.stdout.splitlines()
                self.assertEqual(len(outputs[label]), len(cases))
                type(self).artifacts[label + "_observer"] = hashlib.sha256(executable.read_bytes()).hexdigest()
            self.assertEqual(outputs["default"], outputs["selected"])
            type(self).invocations["ordinary_public_api_rows"] = len(cases)
            traces = {bytes.fromhex(row.rsplit(" ", 1)[1]) for row in outputs["selected"]}
            for trace in [b"DC", b"DCD", b"DCDS", b"DCDSB", b"DCDSBN", b"DCDSBNR", b"DCDSBNRF"]:
                self.assertIn(trace, traces)

    def test_source_and_profile_refusals(self):
        env = dict(os.environ)
        env.pop(PROFILE, None)
        env.pop("TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE", None)
        with tempfile.TemporaryDirectory(prefix="trnm-m05-phases-negative-") as temp:
            command = ["cargo", "check", "--manifest-path", ROOT / "trillionnium/Cargo.toml",
                       "--locked", "--offline", "-p", "trnm-mempool", "--target-dir", temp]
            missing = run([*command, "--features", FEATURE], env=env, success=False)
            self.assertIn("requires TRNM_MEMPOOL_TYPED_METADATA_PROFILE=selfhost", missing.stderr)
            wrong = run([*command, "--features", FEATURE], env=dict(env, **{PROFILE: "direct"}), success=False)
            self.assertIn("without fallback", wrong.stderr)
            unselected = run(command, env=dict(env, **{PROFILE: "selfhost"}), success=False)
            self.assertIn("requires hia-mempool-typed-metadata-native", unselected.stderr)
            native_env = dict(env, **{PROFILE: "selfhost", "TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE": "typed-v3"})
            mutations = [
                (SOURCE, lambda raw: raw + b"\n", "unadmitted current M05 source delta"),
                (CRATE / "native/current_source_v3.manifest", lambda raw: raw + b"extra\n", "manifest roster differs"),
                (CRATE / "native/typed_metadata_v2_selfhost.hex", lambda raw: (b"0" if raw[:1] != b"0" else b"1") + raw[1:], "archive changed"),
            ]
            for path, mutate, message in mutations:
                original = path.read_bytes()
                try:
                    path.write_bytes(mutate(original))
                    refused = run([*command, "--features", FEATURE], env=native_env, success=False)
                    self.assertIn(message, refused.stderr)
                finally:
                    path.write_bytes(original)
            link = SOURCE.with_suffix(".negative-hardlink")
            try:
                os.link(SOURCE, link)
                refused = run([*command, "--features", FEATURE], env=native_env, success=False)
                self.assertIn("multiply linked", refused.stderr)
            finally:
                link.unlink(missing_ok=True)
            run([*command, "--features", FEATURE], env=native_env)


if __name__ == "__main__":
    unittest.main()
