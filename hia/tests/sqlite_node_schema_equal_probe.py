"""Private observation and replacement at the exact original Node SCHEMA ensure."""
from contextlib import ExitStack
from pathlib import Path
import struct
import subprocess
import sys
from hashlib import sha256

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

ROOT = fixed.ROOT
SOURCE = ROOT / "hia/src/node/sqlite_schema_equal.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_node_schema_equal.rs")
KEY = "TRNM_TEST_NODE_SCHEMA_IMAGE"
WORKER = Path(__file__).with_name("sqlite_node_schema_equal_worker.py")
SELECT = "store::native_ancestry_tests::private_native_node_schema_compare_preserves_original_open"
HOOKS = (
    (b"        let (key, text) = pair?;\n",
     b"        #[cfg(test)]\n        native_ancestry_tests::native_schema_raw_row(&key, &text);\n"),
    (b"        let expected_schema = schema(&expected_db)?;\n",
     b"        #[cfg(test)]\n        native_ancestry_tests::native_schema_phase(false);\n"),
    (b"            let current = schema(&probe)?;\n",
     b"            #[cfg(test)]\n            native_ancestry_tests::native_schema_phase(true);\n"),
)
CHECK = b'                ensure(current == expected_schema, "SCHEMA")?;\n'
ARMED_CHECK = b'''                #[cfg(test)]
                ensure(native_ancestry_tests::native_schema_compare(current == expected_schema), "SCHEMA")?;
                #[cfg(not(test))]
''' + CHECK


def instrument(raw):
    edited = raw
    for anchor, added in HOOKS:
        if edited.count(anchor) != 1:
            raise ValueError("Exact original typed SQLite row acquisition boundary changed")
        edited = edited.replace(anchor, anchor + added if b"let (key, text)" in anchor else added + anchor)
    if edited.count(CHECK) != 1:
        raise ValueError("Exact original SCHEMA comparison boundary changed")
    edited = edited.replace(CHECK, ARMED_CHECK)
    inverted = edited.replace(ARMED_CHECK, CHECK)
    for _, added in HOOKS:
        if inverted.count(added) != 1:
            raise ValueError("Ambiguous original schema fixture overlay")
        inverted = inverted.replace(added, b"")
    if inverted != raw:
        raise ValueError("Original SQLite input/normalization changed")
    return edited


def frame(left, right):
    def encode(rows):
        return b"".join(struct.pack("<BH", len(k), len(v)) + k + v for k, v in rows)
    return bytes([len(left), len(right)]) + encode(left) + encode(right)


def verify(test, workspace, binary, clean_env):
    def readout(env):
        result = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                cwd=workspace, env=env, capture_output=True, timeout=30)
        test.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", result.stdout)
        test.assertEqual(result.stderr, b"")
        return result.stdout.splitlines()

    environment = {k: v for k, v in clean_env.items() if not k.startswith("TRNM_TEST_NODE_SCHEMA_")}
    control = readout(environment)
    cases = [b"HIA_NODE_SCHEMA_CASE " + mode + b" " + verdict
             for mode in (b"legacy", b"authenticated") for verdict in (b"accepted", b"SCHEMA")]
    test.assertEqual([line[line.index(b"HIA_NODE_SCHEMA_CASE "):] for line in control
                      if b"HIA_NODE_SCHEMA_CASE " in line], cases)
    test.assertFalse(any(b"HIA_NODE_SCHEMA " in line for line in control))
    profiles = ((19, 19, 11488, 1), (19, 20, 11582, 0),
                (21, 21, 11890, 1), (21, 22, 11984, 0))
    with ExitStack() as stack:
        for backend in ("direct", "selfhost"):
            native = stack.enter_context(NativeModule(
                SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)))
            test.assertEqual(native.exports, frozenset({"f0"}))
            output = b"\xa5\xa5"
            left = [(b"table:one", b" \tCREATE   TABLE\r\n one (a INT)  ")]
            right = [(b"table:one", b"CREATE TABLE one (a INT)")]
            raw = frame(left, right)
            vectors = [(raw, output, bytes(len(raw)), 0, b"\1\xa5"),
                       (raw[:-1], output, bytes(len(raw)), 1, output),
                       (raw, output, b"", 2, output),
                       (raw, b"", bytes(len(raw)), 2, b""),
                       (b"\x21\0", output, b"\0\0", 1, output)]
            for candidate in ([(b"x" * 129, b"ok")], [(b"good", b"x" * 1025)],
                              [(b"good", b"non-ascii \xff")], [(b"bad\0key", b"ok")]):
                bad = frame(candidate, [])
                # Each controlled row is well framed but outside the ASCII/size domain.
                vectors.append((bad, output, bytes(len(bad)), 1, output))
            for pkt, out, scratch, status, expected in vectors:
                case = native.call_many([("f0", (pkt, out, scratch))])[0]
                case.require_returned()
                test.assertEqual((case.value, case.arguments[0], case.arguments[1]), (status, pkt, expected))
            raw_sha = native.artifact_sha256
            rows = readout({**environment, KEY: str(native.library),
                            "TRNM_TEST_NODE_SCHEMA_PYTHON": sys.executable,
                            "TRNM_TEST_NODE_SCHEMA_WORKER": str(WORKER),
                            "TRNM_TEST_NODE_SCHEMA_SHA": raw_sha})
            proof = [tuple(map(int, line.partition(b"HIA_NODE_SCHEMA ")[2].split()))
                     for line in rows if b"HIA_NODE_SCHEMA " in line]
            test.assertEqual(proof, list(profiles))
            test.assertTrue(all(2 <= extent <= 16384 for _, _, extent, _ in proof))
            test.assertEqual([line[line.index(b"HIA_NODE_SCHEMA_CASE "):] for line in rows
                              if b"HIA_NODE_SCHEMA_CASE " in line], cases)
            test.assertEqual(sha256(native.library.read_bytes()).hexdigest(), raw_sha)
            print(f"Original held Node SQLite SCHEMA equality {backend}: {proof}, image={raw_sha}", flush=True)
