"""Private HIA projection verdict at the original two nonce lookup call sites."""
from pathlib import Path
import struct
import subprocess
import sys

from hia.tests.native_support import NativeModule
from hia.tests import test_sqlite_node_lock_acquire as fixed

SOURCE = fixed.ROOT / "hia/src/node/node_next_nonce_projection.hepta"
DRIVER = Path(__file__).with_name("rust_node_next_nonce_projection.rs")
WORKER = Path(__file__).with_name("node_next_nonce_projection_worker.py")
PREFIX = "TRNM_TEST_NODE_NONCE_"
SELECT = "store::native_ancestry_tests::private_native_node_nonce_projection_preserves_original_reads"
SINGLE = b"        next_nonce_from_state(&state, sender)\n"
MANY = b"""        let values = senders
            .iter()
            .map(|sender| next_nonce_from_state(&state, *sender))
            .collect::<Result<Vec<_>>>()?;
"""


def instrument(raw):
    cfg_t = b"        #[cfg(test)]\n"
    cfg_n = b"        #[cfg(not(test))]\n"
    single = cfg_t + b"        return native_ancestry_tests::native_nonce_from_checked_state(&state, sender);\n" + cfg_n + b"        return next_nonce_from_state(&state, sender);\n"
    many = cfg_t + MANY.replace(b"next_nonce_from_state", b"native_ancestry_tests::native_nonce_from_checked_state") + cfg_n + MANY
    if raw.count(SINGLE) != 1 or raw.count(MANY) != 1:
        raise ValueError("Exact original nonce read sites changed")
    changed = raw.replace(SINGLE, single).replace(MANY, many)
    if changed.count(single) != 1 or changed.count(many) != 1 or changed.replace(single, SINGLE).replace(many, MANY) != raw:
        raise ValueError("Original nonce lookup or snapshot logic changed")
    return changed


def key(sender):
    assert len(sender) == 32
    return b"account:" + sender.hex().encode("ascii")


def frame(sender, rows):
    return sender + bytes([len(rows)]) + b"".join(raw + struct.pack("<BQ", tag, value) for raw, tag, value in rows)


def verify(test, workspace, binary, clean_env):
    def original(env):
        completed = subprocess.run([binary, "--exact", SELECT, "--nocapture", "--test-threads=1"],
                                   cwd=workspace, env=env, timeout=55, capture_output=True)
        test.assertEqual(completed.returncode, 0, (completed.stdout + completed.stderr).decode())
        test.assertIn(b"1 passed; 0 failed", completed.stdout)
        test.assertEqual(completed.stderr, b"")
        marker = b"HIA_NODE_NONCE_CASE "
        return [line.partition(marker)[2] for line in completed.stdout.splitlines() if marker in line]

    control_env = {k: v for k, v in clean_env.items() if not k.startswith(PREFIX)}
    expected = [b"legacy reads-unchanged", b"authenticated reads-unchanged", b"synthetic typed-projection"]
    test.assertEqual(original(control_env), expected)
    row_keys = [bytes([n]) * 32 for n in range(128)]
    exhaustive = [(key(sender), 1, n) for n, sender in enumerate(row_keys)]
    q = bytes(range(32))
    h = (1 << 64) - 1
    inputs = [(frame(q, []), 0, (0, 1)),
              (frame(q, [(key(q), 1, 0)]), 0, (0, 1)),
              (frame(q, [(key(q), 1, h - 1)]), 0, (0, h)),
              (frame(q, [(key(q), 1, h)]), 0, (2, 0)),
              (frame(q, [(key(q), 0, 0)]), 0, (1, 0)),
              (frame(q, [(key(q), 2, 0)]), 1, None),
              (frame(q, [(key(q).upper(), 1, 9)]), 0, (0, 1)),
              (q + b"\x81", 1, None),
              (q, 1, None),
              (frame(q, []) + b"x", 1, None)]
    inputs += [(frame(sender, exhaustive), 0, (0, i + 1)) for i, sender in enumerate(row_keys)]
    inputs += [(frame(bytes([i]) * 32, exhaustive), 0, (0, 1)) for i in [128, 255]]
    pad, scratch = b"\xa5" * 11, b"\x7d" * 74
    for backend in ("direct", "selfhost"):
        with NativeModule(SOURCE, backend=backend, byte_exports=("f0",), fixture_owner=Path(__file__)) as native:
            test.assertEqual(native.exports, frozenset({"f0"}))
            for start in range(0, len(inputs), 20):
                subset = inputs[start:start+20]
                calls = native.call_many([("f0", (inp, pad, scratch)) for inp, _, _ in subset])
                for call, (inp, status, verdict) in zip(calls, subset, strict=True):
                    call.require_returned()
                    out = pad if verdict is None else struct.pack("<BQ", *verdict) + pad[9:]
                    test.assertEqual((call.value, call.arguments[0], call.arguments[1], call.arguments[2][72:]),
                                     (status, inp, out, scratch[72:]))
            for out, work in [(b"\xa5" * 8, scratch), (pad, scratch[:71])]:
                inp = frame(q, [])
                [call] = native.call_many([("f0", (inp, out, work))])
                call.require_returned()
                test.assertEqual((call.value, tuple(call.arguments)), (2, (inp, out, work)))
            env = {"PYTHON": sys.executable, "WORKER": str(WORKER), "IMAGE": str(native.library),
                   "SHA": native.artifact_sha256}
            test.assertEqual(original({**control_env, **{PREFIX+k: v for k, v in env.items()}}), expected)
            print(f"Original checked Node nonce projection {backend}: 14 original comparisons, {len(inputs)+2} native frame controls, image={native.artifact_sha256}", flush=True)
