"""Exact current source successor across all ordinary M05 native combinations."""
from __future__ import annotations

from dataclasses import replace
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest

from hia.tests.test_mempool_typed_metadata_v1 import Metadata, frame, original_cases
from hia.tests.test_mempool_typed_phases_v2 import run, U64

ROOT = Path(__file__).resolve().parents[2]
CRATE = ROOT / "trillionnium/crates/trnm-mempool"
NATIVE = CRATE / "native"
CURRENT = "TRNM_MEMPOOL_CURRENT_SOURCE_PROFILE"
GROUPS = [
    ("qos", "hia-mempool-qos-native", "TRNM_MEMPOOL_QOS_PROFILE"),
    ("durable", "hia-mempool-durable-native", "TRNM_MEMPOOL_DURABLE_PROFILE"),
    ("typed", "hia-mempool-typed-metadata-native", "TRNM_MEMPOOL_TYPED_METADATA_PROFILE"),
]


def publisher():
    spec = importlib.util.spec_from_file_location("current_m05_publisher", NATIVE / "current_source_v3_publish.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def environment(selected):
    env = dict(os.environ, CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_TEST_DEBUG="0",
               CARGO_INCREMENTAL="0", CARGO_BUILD_JOBS="4")
    for key in [CURRENT, *(row[2] for row in GROUPS)]:
        env.pop(key, None)
    if selected:
        env[CURRENT] = "typed-v3"
    for _, _, profile in selected:
        env[profile] = "selfhost"
    return env


def cases():
    rows = original_cases()
    for size in [255, 256, 257, 511, 512, 513, 4096, 4097, (1 << 20) + 17]:
        body = bytes(index % 251 for index in range(size))
        queued = replace(Metadata(), body=body, maximum=U64, gas=U64, nonce=U64)
        rows.extend([frame(queued, configured=U64, queued=queued), frame(queued, configured=U64)])
        changed = bytearray(body)
        changed[-1] ^= 1
        rows.extend([frame(replace(queued, body=bytes(changed)), configured=U64, queued=queued),
                     frame(replace(queued, nonce=U64 - 1), configured=U64, queued=queued)])
    return rows


def ordinary_durable_consumers(directory, target, selected, env):
    blocks = []
    for name, filename, original_module, ordinary in [
        ("batch_original", "hia/platform/mempool_durable_batch_v1/consumer_tests.rs", "consumer", "durable_batch"),
        ("gc_original", "hia/platform/mempool_terminal_gc_v1/rust_consumer.rs", "bridge", "terminal_gc"),
    ]:
        raw = (ROOT / filename).read_text()
        prefix = f'#[path = "{original_module}.rs"]\nmod {original_module};\n'
        if not raw.startswith(prefix):
            raise AssertionError("Retained original consumer import differs")
        # Only redirect the original module import to the ordinary crate.
        blocks.append(f'mod {name} {{\nuse trnm_mempool::{ordinary} as {original_module};\n' + raw[len(prefix):] + "\n}\n")
    blocks.append(r'''
use trnm_mempool::{AdmissionReject, CanonicalSignerId, CanonicalTxDigest,
    ResourceLimits, SignedEnvelopeView, TypedAdmissionGate};
struct Envelope;
impl SignedEnvelopeView for Envelope {
    fn canonical_digest(&self) -> CanonicalTxDigest { CanonicalTxDigest::from_bytes([17; 32]).unwrap() }
    fn canonical_signer_id(&self) -> Result<CanonicalSignerId, AdmissionReject> { CanonicalSignerId::from_bytes([34; 32]) }
    fn canonical_body(&self) -> &[u8] { b"body" }
    fn nonce(&self) -> u64 { 1 }
    fn fee_limit(&self) -> u128 { u128::MAX }
    fn resource_limits(&self) -> ResourceLimits { ResourceLimits { max_gas: 1, max_bytes: 64 } }
    fn validate_canonical(&self) -> Result<(), AdmissionReject> { Ok(()) }
}
#[test]
fn typed_metadata_and_qos_execute_in_the_same_durable_consumer_binary() {
    let gate = TypedAdmissionGate::new(4, 1, 64);
    let metadata = gate.canonical_metadata_v0(&Envelope).unwrap();
    assert_eq!(metadata.body(), b"body");
    assert_eq!(metadata.fee_limit(), u128::MAX);
    assert_eq!(gate.qos_snapshot().total_queued, 0);
}
''')
    source = directory / "ordinary-durable-consumers.rs"
    executable = directory / "ordinary-durable-consumers"
    source.write_text("\n".join(blocks))
    run(["rustc", "--edition=2021", "--test", source, "--extern",
         "trnm_mempool=" + str(target / "debug/libtrnm_mempool.rlib"), "-o", executable], env=env)
    result = run([executable], env=env)
    if "7 passed; 0 failed" not in result.stdout:
        raise AssertionError(result.stdout + result.stderr)
    symbols = run(["nm", "-g", "--defined-only", executable], env=env).stdout
    for symbol, needed in [
        ("trnm_mempool_durable_batch_hia_v1", True),
        ("trnm_mempool_terminal_gc_hia_v1", True),
        ("trnm_mempool_qos_step_hia_v1", any(row[0] == "qos" for row in selected)),
        ("trnm_mempool_typed_phase_hia_v2", any(row[0] == "typed" for row in selected)),
    ]:
        if (symbol in symbols) != needed:
            raise AssertionError("Ordinary combined consumer native symbol differs: " + symbol)
    print("M05_CURRENT_ORIGINAL_DURABLE_CONSUMERS", "+".join(row[0] for row in selected), result.stdout, flush=True)
    digest = hashlib.sha256(executable.read_bytes()).hexdigest()
    executable.unlink()
    source.unlink()
    return {"tests": 7, "executable_sha256": digest}


class CurrentMempoolSourceV3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = publisher().verify_sources()
        cls.observations = {}

    @classmethod
    def tearDownClass(cls):
        if publisher().verify_sources() != cls.before:
            raise AssertionError("Current M05 qualification source interval changed")
        print(json.dumps({"schema": "trnm.mempool-current-source-execution.v3",
                          "observations": cls.observations,
                          "sources": len(cls.before), "production_activation": False}, sort_keys=True))

    def test_complete_original_cargo_feature_matrix(self):
        request_rows = cases()
        request = "".join(row.hex() + "\n" for row in request_rows)
        observer = ROOT / "hia/tests/rust_mempool_typed_phases_v2_reference.rs"
        baseline = None
        with tempfile.TemporaryDirectory(prefix="trnm-m05-current-matrix-") as temporary:
            directory = Path(temporary)
            for count in range(4):
                for selected in itertools.combinations(GROUPS, count):
                    label = "+".join(row[0] for row in selected) or "default"
                    target = directory / label
                    options = ["--features", ",".join(row[1] for row in selected)] if selected else []
                    env = environment(selected)
                    common = ["--manifest-path", ROOT / "trillionnium/Cargo.toml", "--locked", "--offline",
                              "-p", "trnm-mempool", "--target-dir", target, *options]
                    run(["cargo", "build", *common], env=env)
                    tests = run(["cargo", "test", *common, "--all-targets"], env=env, timeout=300)
                    print("M05_CURRENT_TEST_BEGIN", label, flush=True)
                    print(tests.stdout, end="", flush=True)
                    print(tests.stderr, end="", flush=True)
                    print("M05_CURRENT_TEST_END", label, flush=True)
                    clippy = run(["cargo", "clippy", *common, "--all-targets", "--", "-D", "warnings"], env=env, timeout=300)
                    print("M05_CURRENT_CLIPPY", label, clippy.stdout + clippy.stderr, flush=True)
                    executable = directory / (label + "-observer")
                    run(["rustc", "--edition=2021", observer, "--extern",
                         "trnm_mempool=" + str(target / "debug/libtrnm_mempool.rlib"), "-o", executable], env=env)
                    result = run([executable], env=env, stdin=request, timeout=120)
                    self.assertEqual(result.stderr, "")
                    actual = result.stdout.splitlines()
                    self.assertEqual(len(actual), len(request_rows))
                    if baseline is None:
                        baseline = actual
                    self.assertEqual(actual, baseline, label)
                    symbols = run(["nm", "-g", executable], env=env).stdout
                    self.assertEqual("trnm_mempool_typed_phase_hia_v2" in symbols, any(row[0] == "typed" for row in selected))
                    self.assertEqual("trnm_mempool_qos_step_hia_v1" in symbols, any(row[0] == "qos" for row in selected))
                    import re
                    counts = re.findall(r"test result: ok\. (\d+) passed; (\d+) failed;", tests.stdout)
                    self.assertTrue(counts, label)
                    self.assertTrue(all(failed == "0" for _, failed in counts), label)
                    type(self).observations[label] = {
                        "public_api_rows": len(actual), "cargo_tests": sum(int(passed) for passed, _ in counts),
                        "clippy": "PASS_ALL_TARGETS_D_WARNINGS",
                        "observer_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
                        "test_stdout_sha256": hashlib.sha256(tests.stdout.encode()).hexdigest(),
                    }
                    if any(row[0] == "durable" for row in selected):
                        type(self).observations[label]["ordinary_durable_consumers"] = ordinary_durable_consumers(directory, target, selected, env)
                    shutil.rmtree(target)
                    executable.unlink()
        run(["cargo", "fmt", "--manifest-path", ROOT / "trillionnium/Cargo.toml", "-p", "trnm-mempool", "--", "--check"], env=environment([]))

    def test_historical_guards_and_current_negative_gates(self):
        with tempfile.TemporaryDirectory(prefix="trnm-m05-current-negative-") as temporary:
            common = ["cargo", "check", "--manifest-path", ROOT / "trillionnium/Cargo.toml", "--locked", "--offline",
                      "-p", "trnm-mempool", "--target-dir", temporary]
            for row in GROUPS:
                old_env = environment([row])
                old_env.pop(CURRENT)
                result = run([*common, "--features", row[1]], env=old_env, success=False)
                self.assertIn("source binding changed", result.stderr)
            bad = environment([GROUPS[2]])
            bad[CURRENT] = "future-v99"
            result = run([*common, "--features", GROUPS[2][1]], env=bad, success=False)
            self.assertIn("unknown current M05 source profile", result.stderr)
            result = run(common, env=dict(environment([]), **{CURRENT: "typed-v3"}), success=False)
            self.assertIn("requires a native feature", result.stderr)
            selected = [*common, "--features", ",".join(row[1] for row in GROUPS)]
            env = environment(GROUPS)
            mutations = [
                (ROOT / "hia/src/mempool/typed_phases_v2.hepta", lambda raw: raw + b"\n", "unadmitted current M05 source delta"),
                (CRATE / "src/lib.rs", lambda raw: raw + b"\n", "current M05 delta successor"),
                (NATIVE / "typed_metadata_v2_selfhost.manifest", lambda raw: raw + b"extra\n", "retained M05 legacy manifest changed"),
                (NATIVE / "current_source_v3_delta.manifest", lambda raw: raw + raw.splitlines(keepends=True)[1], "duplicate delta"),
                (NATIVE / "current_source_v3.manifest", lambda raw: raw + b"extra\n", "manifest roster differs"),
                (NATIVE / "mempool_qos_selfhost.hex", lambda raw: (b"0" if raw[:1] != b"0" else b"1") + raw[1:], "qualified archive changed"),
            ]
            for path, mutate, expected in mutations:
                original = path.read_bytes()
                try:
                    path.write_bytes(mutate(original))
                    result = run(selected, env=env, success=False)
                    self.assertIn(expected, result.stderr)
                finally:
                    path.write_bytes(original)
            source = ROOT / "hia/src/mempool/typed_phases_v2.hepta"
            link = source.with_suffix(".current-negative-hardlink")
            try:
                os.link(source, link)
                result = run(selected, env=env, success=False)
                self.assertIn("multiply linked", result.stderr)
            finally:
                link.unlink(missing_ok=True)
            run(selected, env=env)


if __name__ == "__main__":
    unittest.main()
