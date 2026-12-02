"""Exact original non-PQ typed SQLite metadata comparison at its existing ensure sites."""
from pathlib import Path
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

SOURCE = fixed.ROOT / "hia/src/node/sqlite_metadata_equal.hepta"
DRIVER = Path(__file__).with_name("rust_sqlite_node_metadata_equal.rs")
WORKER = Path(__file__).with_name("sqlite_node_schema_equal_worker.py")
PREFIX = "TRNM_TEST_NODE_METADATA_"
SELECT = "store::native_ancestry_tests::private_native_node_metadata_preserves_original_lookup_order"
SITE = (
    (b'''                    ensure(
                        required.as_deref() == required_owner_marker,
                        "OWNER_TASK_POLICY_REQUIRED",
                    )?;
''', b'''                    ensure(
                        native_ancestry_tests::native_metadata_equal("operator_task_policy", required.as_deref(), required_owner_marker),
                        "OWNER_TASK_POLICY_REQUIRED",
                    )?;
''', b"                    "),
    (b'''                    ensure(recorded_pq == pq_network, "PQ_NETWORK_POLICY_REQUIRED")?;
''', b'''                    ensure(native_ancestry_tests::native_metadata_equal("pq_network_owner_v2", recorded_pq.as_deref(), pq_network.as_deref()), "PQ_NETWORK_POLICY_REQUIRED")?;
''', b"                    "),
    (b'''                        ensure(
                            recorded.as_deref() == Some(value.as_slice()),
                            "STORAGE_CONTEXT",
                        )?;
''', b'''                        ensure(
                            native_ancestry_tests::native_metadata_equal(key, recorded.as_deref(), Some(value.as_slice())),
                            "STORAGE_CONTEXT",
                        )?;
''', b"                        "),
)
WITNESS = b'''                    "PQ_WITNESS_BINDING_REQUIRED",
                )?;
                for (key, value) in [
'''
WITNESS_PROBE = b'''                    "PQ_WITNESS_BINDING_REQUIRED",
                )?;
                #[cfg(test)]
                native_ancestry_tests::native_metadata_witness_completed();
                for (key, value) in [
'''


def instrument(raw):
    edited = raw
    substitutions = [(old, indent + b"#[cfg(test)]\n" + armed + indent + b"#[cfg(not(test))]\n" + old)
                     for old, armed, indent in SITE] + [(WITNESS, WITNESS_PROBE)]
    for old, new in substitutions:
        if edited.count(old) != 1:
            raise ValueError("Original Node non-PQ metadata boundary changed")
        edited = edited.replace(old, new)
    inverted = edited
    for old, new in reversed(substitutions):
        if inverted.count(new) != 1:
            raise ValueError("Ambiguous Node metadata fixture overlay")
        inverted = inverted.replace(new, old)
    if inverted != raw:
        raise ValueError("Original typed queries or error ordering changed")
    return edited


def frame(a, b):
    a_raw, b_raw = a or b"", b or b""
    return bytes([int(a is not None), int(b is not None), len(a_raw), len(b_raw)]) + a_raw + b_raw


def verify(test, workspace, binary, clean_env):
    def run(env):
        completed = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                   cwd=workspace, env=env, timeout=90, capture_output=True)
        test.assertEqual(completed.returncode, 0, (completed.stdout + completed.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", completed.stdout)
        test.assertEqual(completed.stderr, b"")
        def records(tag):
            return [line.partition(tag)[2].decode("ascii") for line in completed.stdout.splitlines() if tag in line]
        return records(b"HIA_NODE_METADATA_CASE "), records(b"HIA_NODE_METADATA_TRACE ")

    environment = {k: v for k, v in clean_env.items() if not k.startswith(PREFIX)}
    roster = (("accepted", 6, "accepted"), ("owner-empty", 1, "OWNER_TASK_POLICY_REQUIRED"),
              ("network-empty", 2, "PQ_NETWORK_POLICY_REQUIRED"), ("schema-wrong", 4, "STORAGE_CONTEXT"),
              ("parameters-wrong", 5, "STORAGE_CONTEXT"), ("genesis-empty", 6, "STORAGE_CONTEXT"),
              ("owner-and-genesis", 1, "OWNER_TASK_POLICY_REQUIRED"))
    slots = ("operator_task_policy", "pq_network_owner_v2", "witness", "schema", "parameters", "genesis")
    cases = [f"{profile} {name} {error}" for profile in ("legacy", "authenticated") for name, n, error in roster]
    traces = [f"{name} {','.join(slots[:n])}" for _ in (0, 1) for name, n, _ in roster]
    test.assertEqual(run(environment), (cases, []))
    a = bytes(range(32))
    b = bytes(byte ^ 1 for byte in a)
    samples = [None, b"", b"\0", b"M", a, b]
    valid = [(frame(x, y), 0, bytes([x == y, 0xA5])) for x in samples for y in samples]
    invalid = [b"", b"\0\0\0", b"\x02\0\0\0", b"\0\0\1\0x", b"\1\1\x21\0" + b"x"*33,
               b"\1\1\0\0x", b"\1\1\1\0"]
    bad = [(packet, 1, b"\xa5\xa5") for packet in invalid]
    for backend in ("direct", "selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            out, scratch = b"\xa5\xa5", b"\xf3" * 5
            rows = valid + bad
            controls = native.call_many([("f0", (packet, out, scratch)) for packet, _, _ in rows])
            for control, (packet, status, expected) in zip(controls, rows, strict=True):
                control.require_returned()
                test.assertEqual((control.value, tuple(control.arguments)), (status, (packet, expected, scratch)))
            short = native.call_many([("f0", (frame(None, None), b"", b""))])[0]
            short.require_returned()
            test.assertEqual((short.value, tuple(short.arguments)), (2, (frame(None, None), b"", b"")))
            values = {"PYTHON": sys.executable, "WORKER": str(WORKER), "IMAGE": str(native.library), "SHA": native.artifact_sha256}
            test.assertEqual(run({**environment, **{PREFIX+k: v for k, v in values.items()}}), (cases, traces))
            print(f"Original Node typed metadata {backend}: {len(cases)} native-open controls, {len(rows)+1} frame controls, image={native.artifact_sha256}", flush=True)
