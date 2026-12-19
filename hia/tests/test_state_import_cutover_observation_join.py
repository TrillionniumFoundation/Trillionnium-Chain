"""Real original composed cutover differential on untrusted observation values."""
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/state_import/cutover_observation_join.hepta"
REFERENCE = ROOT / "hia/tests/rust_state_import_cutover_observation_join_reference.rs"
ORIGINAL = ROOT / "trillionnium/crates/trnm-state-import/src/lib.rs"
WORKSPACE = ROOT / "trillionnium/Cargo.toml"
BIND = (SOURCE, REFERENCE, ORIGINAL, ORIGINAL.parents[1] / "Cargo.toml",
        WORKSPACE, WORKSPACE.with_name("Cargo.lock"))
TAG = b"NCOJ0001"
SORT_TAG = b"NCOJ0002"
SORT_WORK = 9648
PROJECTION = b"".join(bytes([i])*32 for i in (1, 2, 3))
WORK = 1448
MAX = (1 << 64) - 1


def sha(raw):
    return sha256(raw).hexdigest()


def original(cases):
    before = [sha(p.read_bytes()) for p in BIND]
    rustc, cargo = os.environ.get("RUSTC", "rustc"), os.environ.get("CARGO", "cargo")
    env = {**os.environ, "RUSTC": rustc, "CARGO_BUILD_JOBS": "2",
           "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0"}
    version = subprocess.check_output([rustc, "--version"], env=env, timeout=15)
    if not version.startswith(b"rustc 1.95.0 (59807616e "):
        raise ValueError("expected original pinned Rust compiler")
    with tempfile.TemporaryDirectory(prefix="trnm-cutover-join-original-") as tmp:
        target, exe = Path(tmp) / "target", Path(tmp) / "original-cutover-join"
        build = subprocess.run([cargo, "build", "--locked", "--offline", "--manifest-path",
                                str(WORKSPACE), "-p", "trnm-state-import", "--lib", "--target-dir",
                                str(target), "--message-format=json"], env=env, capture_output=True,
                               check=True, timeout=180)
        [item] = [v for v in map(json.loads, build.stdout.splitlines())
                  if v["reason"] == "compiler-artifact" and v["target"]["name"] == "trnm_state_import"]
        if item["features"] or Path(item["target"]["src_path"]) != ORIGINAL:
            raise ValueError("unexpected original crate source or feature identity")
        [lib] = [Path(x) for x in item["filenames"] if x.endswith(".rlib")]
        lib_hash = sha(lib.read_bytes())
        subprocess.run([rustc, "--edition=2024", "-O", str(REFERENCE), "--extern",
                        f"trnm_state_import={lib}", "-L", f"dependency={target / 'debug/deps'}",
                        "-o", str(exe)], env=env, capture_output=True, check=True, timeout=30)
        frames = [ids + struct.pack(">Q", required) + b"".join(rows) for ids, required, rows in cases]
        wire = b"".join(struct.pack("<Q", len(f)) + f for f in frames)
        result = subprocess.run([exe], input=wire, env=env, capture_output=True, check=True, timeout=25)
        if (result.stderr or len(result.stdout) != 80*len(cases)
                or before != [sha(p.read_bytes()) for p in BIND]
                or lib_hash != sha(lib.read_bytes())):
            raise ValueError("changed or incomplete original composition evidence")
        print(json.dumps({"actual_original_comparisons": len(cases), "original_source": before[2],
                          "adapter": before[1], "cargo_lock": before[-1], "library": lib_hash,
                          "oracle_executable": sha(exe.read_bytes()), "oracle_input": sha(wire),
                          "oracle_stdout": sha(result.stdout)}, sort_keys=True), flush=True)
        return [result.stdout[i:i+80] for i in range(0, len(result.stdout), 80)]


def signer(n, weight=1, tag=1, ids=PROJECTION, signature=b"\x33"*32):
    return n.to_bytes(32, "big") + ids + signature + struct.pack("<Q", tag) + struct.pack(">Q", weight)


def frame(case, pins, tag=TAG):
    ids, required, rows = case
    return (tag + struct.pack("<Q", len(rows)) + ids + pins[:8]
            + struct.pack(">Q", required) + pins[8:] + b"".join(rows))


def cases():
    def make(rows, required=1, ids=PROJECTION):
        return ids, required, rows

    zero_id = bytes(32) + PROJECTION[32:]
    bad_signature = signer(3, signature=bytes(32))
    weighted = (signer(1, 1), signer(2, 2))
    originals = [
        (make(weighted, 3), 0, 2), (make((signer(1, MAX),), MAX), 0, 1),
        (make((signer(1, MAX-1), signer(2)), MAX), 0, 2),
        (make(weighted, 4), 106, 2),
        (make(weighted, 0), 100, 0), (make((), 1), 100, 0),
        (make((signer(0, tag=2),)), 100, 0),
        (make((signer(1, tag=2),), ids=zero_id), 100, 0),
        (make((bad_signature,)), 100, 0),
        (make((signer(1), bad_signature)), 100, 1),
        (make((signer(1, tag=2), bad_signature)), 104, 1),
        (make((signer(1, 0), signer(2, tag=2))), 100, 1),
        (make((signer(1), signer(1, tag=2))), 100, 1),
        (make((signer(1, tag=2), signer(1, 3))), 104, 1),
        (make((signer(1, MAX), signer(2), bad_signature)), 108, 2),
        (make((signer(1, MAX), signer(2, 1, tag=2), bad_signature)), 104, 2),
        (make((signer(1, 1, ids=zero_id), signer(2, tag=2))), 100, 0),
        (make(tuple(signer(i) for i in range(1, 1025)), 1024), 0, 1024),
        (make(tuple(signer(i) for i in range(1, 1026)), 1024), 100, 0),
    ]
    rng = random.Random(0x4D31334F4A)
    for count in (2, 4, 7, 16, 25, 64):
        weights = [rng.randrange(1, 1<<45) for _ in range(count)]
        ids = rng.randbytes(96)
        rows = tuple(signer(i+1, weight, ids=ids) for i, weight in enumerate(weights))
        originals.extend(((make(rows, sum(weights), ids), 0, count),
                          (make(rows, sum(weights)+1, ids), 106, count)))
    return originals


class StateImportCutoverObservationJoin(unittest.TestCase):
    def test_original_complete_observations_and_same_immutable_tuple(self):
        all_cases = cases()
        standard = all_cases[0][0]
        reversed_case = (standard[0], standard[1], standard[2][::-1])
        seen = original([case for case, _, _ in all_cases] + [reversed_case])
        self.assertEqual(seen[-1], seen[0])  # Original public entry sorts first.
        checks = []
        for (case, status, reached), actual in zip(all_cases, seen[:-1], strict=True):
            self.assertEqual(struct.unpack("<II", actual[:8]), (status, reached))
            if status:
                self.assertEqual(actual[8:], bytes(72))
            checks.append((frame(case, actual[8:] if status == 0 else b"?"*72), status))
        trusted_only_as_expected_bytes = seen[0][8:]
        good = checks[0][0]
        checks.append((frame(reversed_case, trusted_only_as_expected_bytes), 100))
        # Same total, different allocation to the very same identities.
        checks.append((frame((PROJECTION, 3, (signer(1, 2), signer(2, 1))),
                             trusted_only_as_expected_bytes), 107))
        # Valid arithmetic, invalid separately supplied commitment or total.
        for offset in range(112, 120):
            checks.append((good[:offset]+bytes([good[offset]^1])+good[offset+1:], 107))
        for offset in range(128, 192):
            checks.append((good[:offset]+bytes([good[offset]^1])+good[offset+1:], 107))
        # Status bytes are structurally typed and never derived in Python.
        for tag in (0, 3, MAX):
            checks.append((frame((PROJECTION, 3, (signer(1, 1, tag), signer(2, 2))),
                                 trusted_only_as_expected_bytes), 100))
        for malformed in (b"", TAG, good[:191], good[:-1], good+b"x", b"X"+good[1:]):
            checks.append((malformed, 100))
        out, work = b"P"*45, b"W"*(WORK+25)
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(SOURCE, byte_exports=("f0",),
                                                             backend=backend) as module:
                capsules = [(raw, out, work, status) for raw, status in checks]
                capsules += [(good, b"", work[:WORK-1], 102), (good, b"", work, 0),
                             (b"", b"", b"", 100)]
                for i in range(0, len(capsules), 12):
                    chunk = capsules[i:i+12]
                    got = module.call_many([("f0", [raw, o, w]) for raw, o, w, _ in chunk], timeout=60)
                    for (raw, o, w, status), actual in zip(chunk, got, strict=True):
                        actual.require_returned()
                        self.assertEqual(actual.value, status)
                        self.assertEqual(actual.arguments[:2], [raw, o])
                        self.assertEqual(actual.arguments[2][WORK:], w[WORK:])
                print(json.dumps({"backend": backend, "artifact": module.artifact_sha256,
                                  "native_cases": len(capsules), "max_signers": 1024,
                                  "publication": False}, sort_keys=True), flush=True)

    def test_native_stable_original_order_and_equal_signer_precedence(self):
        def shaped(rows, required=1, ids=PROJECTION):
            return ids, required, tuple(rows)

        eligible = signer(1, weight=2)
        refuse = signer(1, tag=2, weight=MAX)
        three = (signer(1, 5), signer(2, 7), signer(3, 12))
        bad_low = signer(1, signature=bytes(32), tag=2)
        bad_high = signer(5, signature=bytes(32))
        data = [
            (shaped(three, 24), 0, 3),
            (shaped((three[2], three[0], three[1]), 24), 0, 3),
            (shaped((three[2], three[1], three[0]), 25), 106, 3),
            (shaped((signer(2, tag=2), bad_low)), 100, 0),
            (shaped((bad_high, signer(1, tag=2))), 104, 1),
            (shaped((signer(2), refuse, eligible)), 104, 1),
            (shaped((signer(2), eligible, refuse)), 100, 1),
            (shaped((bad_high, signer(2, MAX), signer(1))), 108, 2),
            (shaped((bad_high, signer(2, MAX, tag=2), signer(1))), 104, 2),
            (shaped(three, 0), 100, 0),
            (shaped(tuple(signer(i) for i in range(1024, 0, -1)), 1024), 0, 1024),
            (shaped(tuple(signer(i) for i in range(1, 1025)), 1024), 0, 1024),
            (shaped(tuple(signer(i) for i in range(1025, 0, -1)), 1024), 100, 0),
        ]
        rng = random.Random(0x4D3133534F5254)
        for n in (5, 7, 16, 31, 48, 101, 134):
            ids = rng.randbytes(96)
            weights = [rng.randrange(1, 1<<35) for _ in range(n)]
            rows = [signer(i+1, w, ids=ids, signature=rng.randbytes(32))
                    for i, w in enumerate(weights)]
            rng.shuffle(rows)
            data.append((shaped(rows, sum(weights), ids), 0, n))
        observed = original([case for case, _, _ in data])
        self.assertEqual(observed[0], observed[1])
        self.assertEqual(observed[10], observed[11])
        calls = []
        out, scratch = b"P"*61, b"w"*(SORT_WORK + 21)
        for (case, status, count), actual in zip(data, observed, strict=True):
            self.assertEqual(struct.unpack("<II", actual[:8]), (status, count))
            packet = frame(case, actual[8:] if status == 0 else b"z"*72, SORT_TAG)
            calls.append((packet, out, scratch, status))
        shuffled, _, _, _ = calls[1]
        calls.extend(((shuffled, out, scratch[:SORT_WORK-1], 102),
                      (shuffled, b"", scratch, 0),
                      (shuffled[:-1], out, scratch, 100),
                      (SORT_TAG+bytes(183), out, scratch, 100)))
        for backend in ("direct", "selfhost"):
            with self.subTest(backend=backend), NativeModule(SOURCE, byte_exports=("f0",),
                                                             backend=backend) as native:
                for i in range(0, len(calls), 3):
                    batch = calls[i:i+3]
                    seen = native.call_many([("f0", [raw, o, w]) for raw, o, w, _ in batch], timeout=60)
                    for (raw, o, w, status), actual in zip(batch, seen, strict=True):
                        actual.require_returned()
                        self.assertEqual(actual.value, status)
                        self.assertEqual(actual.arguments[:2], [raw, o])
                        self.assertEqual(actual.arguments[2][SORT_WORK:], w[SORT_WORK:])
                        if status == 102:
                            self.assertEqual(actual.arguments[2], w)
                print(json.dumps({"backend": backend, "artifact": native.artifact_sha256,
                                  "stable_order_cases": len(calls), "reverse_roster": 1024,
                                  "shape_and_observations_only": True},
                                 sort_keys=True), flush=True)
