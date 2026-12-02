"""Exact held SQLite cache-miss flat object construction, fixture-only."""
from pathlib import Path
import struct
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

SOURCE = fixed.ROOT / "hia/src/node/sqlite_canonical_object.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_canonical_object.rs")
WORKER = Path(__file__).with_name("sqlite_canonical_object_worker.py")
PREFIX = "TRNM_TEST_NODE_OBJECT_"
SELECT = "store::native_ancestry_tests::private_native_node_object_real_active_and_flat_matches_original"

ORIGINAL = b"""                let held_scalar = native_ancestry_tests::native_scalar_from_held_blob(bytes)
                    .map_err(Error::local_integrity)?;
"""
OVERLAY = b"""                let held_scalar = match native_ancestry_tests::native_object_from_held_blob(bytes)
                    .map_err(Error::local_integrity)? {
                    Some(value) => Some(value),
                    None => native_ancestry_tests::native_scalar_from_held_blob(bytes)
                        .map_err(Error::local_integrity)?,
                };
"""


def instrument(raw):
    if raw.count(ORIGINAL) != 1:
        raise ValueError("Expected exact scalar overlay before object composition")
    changed = raw.replace(ORIGINAL, OVERLAY)
    if changed.count(OVERLAY) != 1 or changed.replace(OVERLAY, ORIGINAL) != raw:
        raise ValueError("Original scalar and unchanged Serde inverse differs")
    return changed


def pack(key, width, tag, bits):
    return struct.pack("<HHBQ", key, width, tag, bits)


def verify(test, workspace, binary, clean_env):
    def readout(env):
        result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                cwd=workspace, env=env, capture_output=True, timeout=70)
        test.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", result.stdout)
        test.assertEqual(result.stderr, b"")
        prefix = b"HIA_NODE_OBJECT_CASE "
        return [line.partition(prefix)[2] for line in result.stdout.splitlines() if prefix in line]

    profiles = (b"legacy", b"authenticated")
    expected = [profile + b" " + tag for profile in profiles for tag in (
        b"active-account-exact", b"typed-fallback-cache-exact",
        *(f"serde-refused-{i}".encode() for i in range(6)))]
    clean = {k: v for k, v in clean_env.items() if not k.startswith(PREFIX)}
    test.assertEqual(readout(clean), expected)
    guard, scratch = b"\xa5"*421, b"\x7d"*421
    paths = [
        (b"{}", b"\0"),
        (b'{"balance":10,"nonce":0}', b"\2" + pack(2,7,4,10) + pack(15,5,4,0)),
        (b'{"":null,"aa":false}', b"\2" + pack(2,0,1,0) + pack(10,2,2,0)),
        ('{"é":true,"雪":-9223372036854775808}'.encode(),
         b"\2" + pack(2,2,3,0) + pack(12,3,5,1<<63)),
        (b'{"' + b'x'*4090 + b'":0}', b"\1" + pack(2,4090,4,0)),
    ]
    for count in (31,32,33):
        fragments = [f'"k{i:02d}":{i}'.encode() for i in range(count)]
        raw = b"{" + b",".join(fragments) + b"}"
        start = 2
        records = []
        for i, fragment in enumerate(fragments):
            records.append(pack(start,3,4,i))
            start += len(fragment) + 1
        paths.append((raw, bytes([count]) + b"".join(records) if count <=32 else b"\xff"))
    paths += [(raw, b"\xff") for raw in (
        b"", b"null", b'{"a":0,}', b'{"a":true,"a":false}', b'{"b":0,"a":0}', b'{"aa":0,"a":0}',
        b'{ "a":0}', b'{"a": 0}', b'{"a":"str"}', b'{"a":1.0}', b'{"a":1e0}', b'{"a":[]}',
        b'{"a":{}}', b'{"a\n":0}', b'{"\\u0061":0}', b'{"a":-0}', b'{"a":01}',
        b'{"a":18446744073709551616}', b'{"a":-9223372036854775809}', b'{"' + b'x'*4091 + b'":0}',
        b'{"a":0,"b":1,"c":[]}',
    )]
    for backend in ("direct", "selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            calls = native.call_many([("f0", (raw, guard, scratch)) for raw, _ in paths])
            for call, (raw, typed) in zip(calls, paths, strict=True):
                call.require_returned()
                inp, emitted, work = call.arguments
                test.assertEqual((call.value, inp, emitted, work[417:]),
                                 (0, raw, typed + guard[len(typed):], scratch[417:]), repr(raw[:80]))
            for out, work in ((guard[:416], scratch), (guard, scratch[:416])):
                call = native.call("f0", (b"{}", out, work))
                call.require_returned()
                test.assertEqual((call.value, tuple(call.arguments)), (2, (b"{}", out, work)))
            fields = {"PYTHON": sys.executable, "WORKER": str(WORKER), "IMAGE": str(native.library),
                      "SHA": native.artifact_sha256}
            env = {**clean, **{PREFIX+k: v for k,v in fields.items()}}
            test.assertEqual(readout(env), expected)
            test.assertEqual(readout({**env, PREFIX+"SHA": "0"*64, PREFIX+"FAILURE": "1"}),
                             [p+b" native-protocol-refused" for p in profiles])
            print(f"Original Node canonical flat object {backend}: {len(expected)} exact observations, "
                  f"{len(paths)+2} native controls, 2 wrong pins; image={native.artifact_sha256}", flush=True)
