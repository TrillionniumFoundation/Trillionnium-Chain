"""Test-only HIA bools on the same original bounded State row."""
from pathlib import Path
import struct
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

SOURCE = fixed.ROOT / "hia/src/node/sqlite_state_row_checks.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_state_row_checks.rs")
WORKER = Path(__file__).with_name("sqlite_node_schema_equal_worker.py")
PREFIX = "TRNM_TEST_NODE_ROW_"
SELECT = "store::native_ancestry_tests::private_native_node_row_checks_keep_original_sqlite_scan"

DIMS = b'''                ensure(
                    state.len()
                        < if growth_profile_v2::enabled(&self.settings.app) {
                            growth_profile_v2::MAX_TOTAL_KEYS
                        } else {
                            65_536
                        }
                        && (0..=160).contains(&key_len)
                        && (0..=4096).contains(&value_len),
                    "STATE_BYTES",
                )?;
'''
DIMS_OVERLAY = b'''                #[cfg(test)]
                ensure(
                    native_ancestry_tests::native_row_dimensions(
                        state.len(),
                        if growth_profile_v2::enabled(&self.settings.app) {
                            growth_profile_v2::MAX_TOTAL_KEYS
                        } else {
                            65_536
                        },
                        key_len, value_len,
                    ),
                    "STATE_BYTES",
                )?;
                #[cfg(not(test))]
''' + DIMS
REUSE = b'''            let decoded = previous_key_len
                .filter(|_| canonical_bytes.as_slice() == bytes)
                .and_then(|len| std::str::from_utf8(&previous_key[..len]).ok())
                .and_then(|prior| state.get(prior))
                .cloned();
'''
REUSE_OVERLAY = b'''            #[cfg(test)]
            let reuse = native_ancestry_tests::native_row_reuse(
                previous_key_len.map(|_| canonical_bytes.as_slice()), bytes,
            );
            #[cfg(test)]
''' + REUSE.replace(b"canonical_bytes.as_slice() == bytes", b"reuse") + b'''            #[cfg(not(test))]
''' + REUSE


def instrument(raw):
    if raw.count(DIMS) != 1 or raw.count(REUSE) != 1:
        raise ValueError("Original held row gate or previous canonical BLOB comparison changed")
    edited = raw.replace(DIMS, DIMS_OVERLAY).replace(REUSE, REUSE_OVERLAY)
    if edited.count(DIMS_OVERLAY) != 1 or edited.count(REUSE_OVERLAY) != 1:
        raise ValueError("Could not isolate private held-row overlay")
    if edited.replace(DIMS_OVERLAY, DIMS).replace(REUSE_OVERLAY, REUSE) != raw:
        raise ValueError("Original held row query, typed lifts or decode ordering changed")
    return edited


def dim(count, cap, key, value):
    return struct.pack("<BQQqq", 0, count, cap, key, value)


def reuse(before, after):
    raw = before or b""
    return struct.pack("<BBHH", 1, before is not None, len(raw), len(after)) + raw + after


def verify(test, workspace, binary, clean_env):
    def run(env):
        observation = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                     cwd=workspace, env=env, timeout=60, capture_output=True)
        test.assertEqual(observation.returncode, 0, (observation.stdout + observation.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", observation.stdout)
        test.assertEqual(observation.stderr, b"")
        start = b"HIA_NODE_ROW_CASE "
        return [line.partition(start)[2] for line in observation.stdout.splitlines() if start in line]

    base = {k: v for k, v in clean_env.items() if not k.startswith(PREFIX)}
    expected = [mode + b" " + label for mode in (b"legacy", b"authenticated") for label in
                (b"active-original", b"adjacent-canonical", b"dimensions-refused-1", b"dimensions-refused-2")]
    test.assertEqual(run(base), expected)
    max64 = (1 << 64) - 1
    shapes = [(0, 65536, 0, 0), (65535, 65536, 160, 4096), (65536, 65536, 160, 4096),
              (max64 - 1, max64, 11, 11), (max64, max64, 11, 11), (0, 0, 0, 0),
              (0, 65536, -1, 0), (0, 65536, 0, -1), (0, 65536, -(1 << 63), 0),
              (0, 65536, 161, 0), (0, 65536, 160, 4097), (0, 65536, (1 << 63) - 1, 0)]
    valid = [(dim(c, m, k, v), c < m and 0 <= k <= 160 and 0 <= v <= 4096) for c, m, k, v in shapes]
    for p, q in [(None, b""), (None, b"true"), (b"", b""), (b"true", b"true"),
                 (b"true", b"True"), (b"false", b"true"), (b"a" * 4096, b"a" * 4096),
                 (b"a" * 4096, b"a" * 4095 + b"X"), (b"\0\xff", b"\0\xff")]:
        valid.append((reuse(p, q), p is not None and p == q))
    bad = [b"", b"\x02", b"\0" * 32, b"\0" * 34, b"\x01\0", b"\x01\x02\0\0\0\0",
           b"\x01\0\x01\0\0\0x", reuse(b"x" * 4097, b""), reuse(b"true", b"true")[:-1]]
    for backend in ("direct", "selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            pad, scratch = b"\xa5\xa5", b"\xef" * 7
            controls = [(raw, 0, bytes([value, pad[1]])) for raw, value in valid] + [(raw, 1, pad) for raw in bad]
            for start in range(0, len(controls), 10):
                group = controls[start:start+10]
                calls = native.call_many([("f0", (raw, pad, scratch)) for raw, _, _ in group])
                for result, (raw, status, output) in zip(calls, group, strict=True):
                    result.require_returned()
                    test.assertEqual((result.value, tuple(result.arguments)), (status, (raw, output, scratch)))
            raw = reuse(b"x", b"x")
            [short] = native.call_many([("f0", (raw, b"", scratch))])
            short.require_returned()
            test.assertEqual((short.value, tuple(short.arguments)), (2, (raw, b"", scratch)))
            env = {"PYTHON": sys.executable, "WORKER": str(WORKER), "IMAGE": str(native.library), "SHA": native.artifact_sha256}
            test.assertEqual(run({**base, **{PREFIX+k: v for k, v in env.items()}}), expected)
            print(f"Original Node SQLite row checks {backend}: {len(expected)} original scan cases, {len(controls)+1} frame controls, image={native.artifact_sha256}", flush=True)
