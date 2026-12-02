"""Private canonical scalar on the original SQLite cache miss; old serde fallback intact."""
from pathlib import Path
import random
import struct
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

SOURCE = fixed.ROOT / "hia/src/node/sqlite_canonical_scalar.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_canonical_scalar.rs")
WORKER = Path(__file__).with_name("sqlite_canonical_scalar_worker.py")
PREFIX = "TRNM_TEST_NODE_SCALAR_"
SELECT = "store::native_ancestry_tests::private_native_node_scalar_hit_miss_matches_original_serde"
ORIGINAL = b"""            let value = if let Some(value) = decoded {
                value
            } else {
                let value: Value = serde_json::from_slice(bytes)
                    .map_err(|error| Error::from(error).local_integrity())?;
                canonical_bytes.clear();
                serde_json::to_writer(&mut canonical_bytes, &value)
                    .map_err(|error| Error::from(error).local_integrity())?;
                ensure(canonical_bytes == bytes, "STATE_BYTES").map_err(Error::local_integrity)?;
                value
            };
"""
START = b"""            let value = if let Some(value) = decoded {
                value
            } else {
                #[cfg(test)]
                let held_scalar = native_ancestry_tests::native_scalar_from_held_blob(bytes)
                    .map_err(Error::local_integrity)?;
                #[cfg(not(test))]
                let held_scalar: Option<Value> = None;
                if let Some(value) = held_scalar {
                    canonical_bytes.clear();
                    canonical_bytes.extend_from_slice(bytes);
                    value
                } else {
"""
OLD_SERDE = ORIGINAL.split(b"            } else {\n", 1)[1].removesuffix(b"            };\n")
OVERLAY = START + b"".join(b"    " + line for line in OLD_SERDE.splitlines(keepends=True)) + b"""                }
            };
"""


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Exact original cache-miss Serde and canonical equality site changed")
    changed = raw.replace(ORIGINAL, OVERLAY)
    if changed.count(OVERLAY) != 1 or changed.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Original held-row cache/dimensions/Serde restoration differs")
    return changed


def verify(test, workspace, binary, clean_env):
    def readout(env):
        result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                cwd=workspace, env=env, capture_output=True, timeout=70)
        test.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", result.stdout)
        test.assertEqual(result.stderr, b"")
        key = b"HIA_NODE_SCALAR_CASE "
        return [line.partition(key)[2] for line in result.stdout.splitlines() if key in line]

    clean = {k: v for k, v in clean_env.items() if not k.startswith(PREFIX)}
    profiles = (b"legacy", b"authenticated")
    expected = [profile + b" " + tag for profile in profiles for tag in (
        b"original-typed-and-fallback", *(f"original-refusal-{i}".encode() for i in range(1, 6)))]
    test.assertEqual(readout(clean), expected)
    mask = (1 << 64) - 1
    rng = random.Random(0x514032)
    integers = [0, 1, 9, 10, 99, (1 << 63) - 2, (1 << 63) - 1, 1 << 63, (1 << 63) + 1,
                mask - 1, mask, -(1 << 63), -(1 << 63) + 1, -1, -9, -10, -99]
    integers += [rng.randrange(-(1 << 63), 1 << 64) for _ in range(100)]
    vectors = [(str(n).encode("ascii"), 0, (5 if n < 0 else 4, n & mask)) for n in integers]
    vectors += [(raw, 0, (tag, 0)) for raw, tag in [(b"null", 1), (b"false", 2), (b"true", 3)]]
    vectors += [(raw, 0, (0, 0)) for raw in (b"", b" ", b" 1 ", b"01", b"-0", b"-00", b"+1",
                 b"NaN", b"nullX", b"trUe", b"fals", b"FALSE", b"-", b"42\x00", b"\xff", b"1e0",
                 b"2.0", b"[]", b"{}", b'"str"', b"18446744073709551616", b"-9223372036854775809",
                 b"9"*21, b"x"*4096)]
    vectors.append((b"x"*4097, 1, None))
    for backend in ("direct", "selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            pad, scratch = b"\xa5" * 11, b"\x7d" * 3
            for start in range(0,len(vectors),24):
                subset = vectors[start:start+24]
                calls = native.call_many([("f0", (raw, pad, scratch)) for raw, _, _ in subset])
                for call, (raw, status, want) in zip(calls, subset, strict=True):
                    call.require_returned()
                    out = pad if want is None else struct.pack("<BQ", *want) + pad[9:]
                    test.assertEqual((call.value, tuple(call.arguments)), (status, (raw, out, scratch)))
            short = pad[:8]
            [call] = native.call_many([("f0", (b"42", short, scratch))])
            call.require_returned()
            test.assertEqual((call.value, tuple(call.arguments)), (2, (b"42", short, scratch)))
            fields = {"PYTHON": sys.executable, "WORKER": str(WORKER), "IMAGE": str(native.library),
                      "SHA": native.artifact_sha256}
            env = {**clean, **{PREFIX + k: v for k,v in fields.items()}}
            test.assertEqual(readout(env), expected)
            test.assertEqual(readout({**env, PREFIX + "SHA": "0" * 64, PREFIX + "FAILURE": "1"}),
                             [p + b" native-protocol-refused" for p in profiles])
            print(f"Original Node canonical scalar {backend}: {len(expected)} exact scans, "
                  f"2 native-protocol refusals, {len(vectors)+1} frame controls, image={native.artifact_sha256}",
                  flush=True)
