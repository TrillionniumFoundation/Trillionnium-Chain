"""Real Ed25519 callbacks and private native state versus original Relay histories."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_relay_auth_preflight import request as envelope_frame

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/types/relay_auth_history.hepta"
CAPACITY_SOURCE = ROOT / "hia/platform/relay_auth_capacity/fixture.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-types/src/relay.rs"
ADAPTER = Path(__file__).with_name("rust_relay_auth_history_reference.rs")
U64 = struct.Struct("<Q")
MAX_FRAME = 16 << 20
MAX_PAYLOAD = 2 << 20
SEED = bytes.fromhex("71" * 32)
CHAIN = "relay-native-test"


def frame(public_key, *, mode=1, chain=CHAIN, expected_chain=None, task="task-1", session="session-1",
          sender=None, recipient="receiver", nonce="nonce-1", message="INPUT_CHUNK", version="p2p-v0.2",
          seq=1, timestamp=1000, payload=b"payload", payload_hash=None, signature=""):
    fields = (version, chain, task, session, message, public_key if sender is None else sender,
              recipient, nonce, hashlib.sha256(payload).hexdigest() if payload_hash is None else payload_hash)
    return envelope_frame(mode, fields, expected_chain=chain if expected_chain is None else expected_chain,
                          seq=seq, timestamp=timestamp, payload=payload, signature=signature)


def history(public_key, rows, *, mode=1, skew=100, chain=CHAIN):
    chain = chain.encode() if isinstance(chain, str) else chain
    return (b"RLVH0001" + U64.pack(mode) + skew.to_bytes(16, "little") + bytes.fromhex(public_key)
            + U64.pack(len(chain)) + U64.pack(len(rows)) + U64.pack(0) + chain
            + b"".join(U64.pack(len(raw)) + now.to_bytes(16, "little") + after.to_bytes(16, "little") + raw
                       for raw, now, after in rows))


def build_reference(directory):
    configured = os.environ.get("TRNM_HIA_RUST_TYPES_RLIB")
    if not configured:
        raise RuntimeError("TRNM_HIA_RUST_TYPES_RLIB must identify the actual original library")
    target = Path(configured).resolve(strict=True).parent.parent
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.run(["rustc", "--version"], capture_output=True, check=True, text=True, timeout=10).stdout
    if version.split()[:2] != ["rustc", pin]:
        raise RuntimeError("Original relay history requires the pinned Rust compiler")
    before = ORIGINAL.read_bytes()
    metadata = subprocess.run(["cargo", "metadata", "--locked", "--offline", "--format-version=1",
                               "--filter-platform", "x86_64-unknown-linux-gnu", "--manifest-path",
                               str(ROOT / "trillionnium/Cargo.toml")], capture_output=True,
                              text=True, check=True, cwd=ROOT, timeout=30)
    graph = json.loads(metadata.stdout)
    wanted = {}
    for crate in ("trnm-types", "trnm-crypto-primitives"):
        manifest = ROOT / "trillionnium/crates" / crate / "Cargo.toml"
        identity, = [row["id"] for row in graph["packages"] if Path(row["manifest_path"]) == manifest]
        wanted[crate.replace("-", "_")] = identity
        node, = [row for row in graph["resolve"]["nodes"] if row["id"] == identity]
        names = {"serde", "sha2"} if crate == "trnm-types" else {"hex"}
        wanted.update({row["name"]: row["pkg"] for row in node["deps"] if row["name"] in names})
    build = subprocess.run(["cargo", "build", "--locked", "--lib", "-p", "trnm-types", "-p", "trnm-crypto-primitives",
                            "--manifest-path", str(ROOT / "trillionnium/Cargo.toml"), "--target-dir", str(target),
                            "--message-format=json"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    if build.returncode:
        raise RuntimeError("Actual original Rust libraries failed:\n" + build.stderr)
    artifacts = {}
    for line in build.stdout.splitlines():
        row = json.loads(line)
        if row.get("reason") != "compiler-artifact":
            continue
        name = row["target"]["name"]
        if name in wanted and row["package_id"] == wanted[name]:
            artifacts.setdefault(name, set()).update(path for path in row["filenames"] if path.endswith(".rlib"))
    if artifacts.keys() != wanted.keys() or any(len(paths) != 1 for paths in artifacts.values()):
        raise RuntimeError("Original dependency artifact identities are missing or ambiguous")
    libraries = {name: Path(next(iter(paths))).resolve(strict=True) for name, paths in artifacts.items()}
    binary = directory / "relay-history-original"
    command = ["rustc", "--edition=2021", "-Dwarnings", "-Cstrip=symbols", str(ADAPTER),
               "-L", "dependency=" + str(libraries["serde"].parent), "-o", str(binary)]
    for name, path in sorted(libraries.items()):
        command += ["--extern", name + "=" + str(path)]
    result = subprocess.run(command, env=dict(os.environ, TRNM_RELAY_SOURCE=str(ORIGINAL)),
                            capture_output=True, text=True, timeout=45)
    if result.returncode:
        raise RuntimeError("Complete original relay/crypto history oracle failed:\n" + result.stderr)
    if ORIGINAL.read_bytes() != before:
        raise RuntimeError("Original relay source changed during reference construction")
    return binary


class RelayAuthHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=ROOT,
                       check=True, capture_output=True, timeout=20)
        cls.work = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-relay-history-")))
        cls.reference = build_reference(cls.work)
        cls.modules = {mode: cls.enterClassContext(NativeModule(SOURCE, backend=mode, byte_exports=("f0",),
                       **({"max_input_extent": MAX_FRAME + 1} if mode == "selfhost" else {})))
                       for mode in ("direct", "selfhost")}
        cls.capacity_modules = {mode: cls.enterClassContext(NativeModule(CAPACITY_SOURCE, backend=mode, byte_exports=("f0",),
                                **({"max_input_extent": MAX_FRAME + 25} if mode == "selfhost" else {})))
                                for mode in ("direct", "selfhost")}
        if len({module.artifact_sha256 for module in cls.modules.values()}) != 2:
            raise AssertionError("expected independent direct and selfhost images")
        cls.native_cases = cls.native_processes = cls.original_requests = cls.original_processes = 0
        cls.history_envelopes = 0
        cls.native_capacity_records = cls.original_capacity_records = 0
        cls.public_key = cls.oracle([(2, SEED)])[0].decode()

    @classmethod
    def tearDownClass(cls):
        print(json.dumps({"relay_history": {"native_cases": cls.native_cases,
                         "native_worker_processes": cls.native_processes,
                         "original_requests": cls.original_requests, "original_processes": cls.original_processes,
                         "history_envelopes": cls.history_envelopes,
                         "native_capacity_records_constructed": cls.native_capacity_records,
                         "original_capacity_records_constructed": cls.original_capacity_records,
                         "original_source_sha256": hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(),
                         "native_artifacts": {mode: module.artifact_sha256 for mode, module in cls.modules.items()},
                         "capacity_fixture_artifacts": {mode: module.artifact_sha256 for mode, module in cls.capacity_modules.items()}}},
                         sort_keys=True), flush=True)

    @classmethod
    def oracle(cls, rows):
        cls.original_requests += len(rows)
        cls.original_processes += 1
        raw = b"".join(bytes([op]) + U64.pack(len(data)) + data for op, data in rows)
        result = subprocess.run([cls.reference], input=raw, capture_output=True, check=True, timeout=60)
        if result.stderr:
            raise AssertionError(result.stderr)
        out, at = [], 0
        for _ in rows:
            size, = U64.unpack_from(result.stdout, at)
            at += 8
            out.append(result.stdout[at:at + size])
            at += size
        if at != len(result.stdout):
            raise AssertionError("Original request count or framing mismatch")
        return out

    def signed(self, rows, seed=SEED):
        return self.oracle([(0, seed + row) for row in rows])

    def compare(self, histories, *, modes=("direct", "selfhost"), capacity=False):
        wanted = self.oracle([(3 if capacity else 1, value) for value in histories])
        if capacity:
            type(self).original_capacity_records += sum(U64.unpack_from(value, 16)[0] for value in histories)
        type(self).history_envelopes += sum(U64.unpack_from(value, 96 if capacity else 72)[0] for value in histories)
        modules = self.capacity_modules if capacity else self.modules
        for mode in modes:
            for raw, expected in zip(histories, wanted, strict=True):
                args = [raw, b"\xa5" * (len(expected) + 13), b"private state is never supplied here"]
                type(self).native_cases += 1
                type(self).native_processes += 1
                call = modules[mode].call("f0", args, timeout=60).require_returned()
                self.assertEqual(call.value, 0)
                if capacity:
                    type(self).native_capacity_records += U64.unpack_from(raw, 16)[0]
                self.assertEqual(call.arguments[0], raw)
                self.assertEqual(call.arguments[1], expected + args[1][len(expected):])
                self.assertEqual(call.arguments[2], args[2])
        return [list(struct.iter_unpack("<8Q", value[32:])) for value in wanted]

    def refuse(self, rows, *, modes=("direct", "selfhost"), capacity=False):
        modules = self.capacity_modules if capacity else self.modules
        for mode in modes:
            for start in range(0, len(rows), 24):
                batch = rows[start:start + 24]
                cases = [("f0", [raw, b"\xa5" * size, b"caller-owned scratch is inert"])
                         for raw, size, _ in batch]
                type(self).native_cases += len(cases)
                type(self).native_processes += 1
                calls = modules[mode].call_many(cases, timeout=60)
                for call, (_, before), (_, _, code) in zip(calls, cases, batch, strict=True):
                    call.require_returned()
                    self.assertEqual((call.value, call.arguments), (code, before))

    def test_real_signature_and_private_sequence_nonce_commits(self):
        key = self.public_key
        first, second = self.signed([frame(key), frame(key, seq=2, nonce="nonce-2")])
        [rows] = self.compare([history(key, [(first, 1000, 1000), (second, 1000, 1000), (first, 1000, 1000)])])
        self.assertEqual([row[0] for row in rows], [0, 0, 31])
        self.assertEqual([row[1:3] for row in rows], [(1, 1), (1, 1), (0, 0)])
        self.assertEqual([row[3:7] for row in rows], [(1, 1, 1, 1), (1, 2, 2, 1), (1, 2, 2, 1)])

    def test_failures_skip_real_callback_and_never_advance_private_state(self):
        key = self.public_key
        first, second, gap, nonce_replay, bad_hash = self.signed([
            frame(key), frame(key, seq=2, nonce="nonce-2"), frame(key, seq=3, nonce="nonce-1"),
            frame(key, seq=2, nonce="nonce-1"), frame(key, seq=2, nonce="nonce-2", payload_hash="0" * 64)])
        bad_signature = second.replace(second[-128 - len(CHAIN):-len(CHAIN)], b"0" * 128)
        # Successful first, all refusal stages, then the exact legitimate next
        # envelope. Its success proves failed attempts did not consume state.
        samples = [(first, 1000, 1000), (first, 1000, 1000), (gap, 1000, 1000),
                   (nonce_replay, 1000, 1000), (bad_hash, 1000, 1000),
                   (bad_signature, 1000, 900), (second, 1101, 1101),
                   (second, 1000, 900), (second, 1000, 1101), (second, 1000, 1100)]
        [rows] = self.compare([history(key, samples)])
        self.assertEqual([row[0] for row in rows], [0, 31, 32, 33, 5, 35, 30, 36, 30, 0])
        self.assertEqual([row[1:3] for row in rows], [(1, 1), (0, 0), (0, 0), (0, 0), (0, 0),
                                                   (1, 0), (0, 0), (1, 1), (1, 1), (1, 1)])
        self.assertTrue(all(row[3:6] == (1, 1, 1) for row in rows[1:-1]))
        self.assertEqual(rows[-1][3:7], (1, 2, 2, 1))

    def test_full_u128_freshness_boundaries_and_backward_time_priority(self):
        key = self.public_key
        maximum = 2**128 - 1
        cases = [(0, 0, 0, 0, 0), (0, maximum, maximum, maximum, 0),
                 (maximum, 0, 0, maximum, 0), (maximum, maximum, maximum, 0, 0),
                 (maximum, maximum, 0, 0, 36), (maximum, maximum - 1, maximum, 1, 0),
                 (2**64, 2**64 - 1, 2**64 + 1, 1, 0),
                 (2**64 + 1, 2**64 - 1, 2**64 - 1, 1, 30),
                 (0, 0, 1, 0, 30), (1000, 1000, 900, 200, 36)]
        signed = self.signed([frame(key, timestamp=stamp) for stamp, *_ in cases])
        outputs = self.compare([history(key, [(raw, now, after)], skew=skew)
                                for raw, (_, now, after, skew, _) in zip(signed, cases, strict=True)])
        self.assertEqual([rows[0][0] for rows in outputs], [row[-1] for row in cases])
        self.assertEqual([outputs[index][0][1:3] for index in (4, 7, 8, 9)],
                         [(1, 1), (0, 0), (1, 1), (1, 1)])

    def test_complete_key_scopes_unicode_and_nonce_identity(self):
        key = self.public_key
        values = [frame(key, task="é", nonce="same"), frame(key, task="e\u0301", nonce="same"),
                  frame(key, task="é", session="other", nonce="same"),
                  frame(key, task="é", seq=2, nonce="same", recipient="different"),
                  frame(key, task="é", seq=2, nonce="next", message="CLOSE"),
                  frame(key, task="a\0b", nonce="same"), frame(key, task="a", nonce="same"),
                  frame(key, task="é", seq=3, nonce="next"),
                  frame(key, task="é", seq=3, nonce="next\0", message="ACK")]
        signed = self.signed(values)
        [rows] = self.compare([history(key, [(raw, 1000, 1000) for raw in signed])])
        self.assertEqual([row[0] for row in rows], [0, 0, 0, 33, 0, 0, 0, 33, 0])
        self.assertEqual(rows[-1][3:7], (5, 7, 3, 1))

    def test_classical_callback_rejects_wrong_key_encoding_and_signature_bits(self):
        key = self.public_key
        [good] = self.signed([frame(key)])
        signature_at = len(good) - len(CHAIN) - 128
        changes = []
        for index in (0, 1, 31, 63, 64, 95, 126, 127):
            current = good[signature_at + index]
            replacement = ord("1") if current != ord("1") else ord("2")
            changes.append(good[:signature_at + index] + bytes([replacement]) + good[signature_at + index + 1:])
        changes += [good[:signature_at] + good[signature_at:signature_at + 128].upper() + good[signature_at + 128:]]
        changes += self.signed([frame(key, sender=key.upper()), frame(key, sender="someone-else")])
        other_seed = bytes.fromhex("72" * 32)
        changes += self.signed([frame(key)], seed=other_seed)
        outputs = self.compare([history(key, [(bad, 1000, 900), (good, 1000, 1000)]) for bad in changes])
        for rows in outputs:
            self.assertEqual([row[0] for row in rows], [35, 0])
            self.assertEqual(rows[0][1:7], (1, 0, 0, 0, 0, 0))
        for invalid_key in ("00" * 32, "01" + "00" * 31, "ff" * 32):
            [candidate] = self.signed([frame(key, sender=invalid_key)])
            [rows] = self.compare([history(invalid_key, [(candidate, 1000, 1000)])])
            self.assertEqual(rows[0][:3], (35, 1, 0))

    def test_classical_callback_hex_width_and_field_boundary(self):
        key = self.public_key
        [good] = self.signed([frame(key)])
        signatures = [pattern * size for size in (0, 1, 2, 126, 127, 128, 129, 255, 256, 257)
                      for pattern in ("0", "A", "g")]
        signatures += ["\0" * 128, " " * 128, "é" * 64, "0" * 63 + ":" + "0" * 64,
                       "0" * 127 + "/", "0" * 127 + "`"]
        outputs = self.compare([history(key, [(frame(key, signature=sig), 1000, 900),
                                              (good, 1000, 1000)]) for sig in signatures])
        for sig, rows in zip(signatures, outputs, strict=True):
            oversized = len(sig.encode()) > 256
            self.assertEqual([row[0] for row in rows], [29 if oversized else 35, 0])
            self.assertEqual(rows[0][1:7], (0 if oversized else 1, 0, 0, 0, 0, 0))

    def test_classical_callback_weak_noncanonical_points_and_scalars(self):
        key = self.public_key
        [good] = self.signed([frame(key)])
        signature_at = len(good) - len(CHAIN) - 128
        signature = good[signature_at:signature_at + 128].decode()
        field_prime = 2**255 - 19
        order = 2**252 + 27742317777372353535851937790883648493
        # Canonical weak points, both negative-zero encodings, and encodings
        # at/above p all reach the real callback after field admission.
        points = [value.to_bytes(32, "little").hex() for value in
                  (0, 1, field_prime - 1, 2**255 + 1, 2**255 + field_prime - 1,
                   field_prime, field_prime + 1, 2**256 - 1)]
        bad_signatures = [point + signature[64:] for point in points]
        bad_signatures += [signature[:64] + scalar.to_bytes(32, "little").hex()
                           for scalar in (0, order - 1, order, order + 1, 2**256 - 1)]
        outputs = self.compare([history(key, [(frame(key, signature=sig), 1000, 900),
                                              (good, 1000, 1000)]) for sig in bad_signatures])
        for rows in outputs:
            self.assertEqual([row[0] for row in rows], [35, 0])
            self.assertEqual(rows[0][1:7], (1, 0, 0, 0, 0, 0))
        outputs = self.compare([history(point, [(frame(key, sender=point, signature=signature), 1000, 900)])
                                for point in points])
        self.assertTrue(all(rows[0][:7] == (35, 1, 0, 0, 0, 0, 0) for rows in outputs))

    def test_all_constructors_shape_priority_and_fresh_process_reset(self):
        key = self.public_key
        values = self.signed([frame(key, mode=mode) for mode in range(4)])
        outputs = self.compare([history(key, [(raw, 1000, 1000)], mode=mode)
                                for mode, raw in enumerate(values)])
        self.assertEqual([row[0][0] for row in outputs], [11, 0, 11, 11])
        bad = self.signed([frame(key, version="p2p-v0.1"), frame(key, message="bad"),
                           frame(key, task=" "), frame(key, seq=0), frame(key, payload_hash="A" * 64),
                           frame(key, chain="other", expected_chain=CHAIN)])
        outputs = self.compare([history(key, [(raw, 10_000, 0)]) for raw in bad])
        self.assertEqual([row[0][0] for row in outputs], [1, 2, 14, 13, 5, 4])
        raw = history(key, [(values[1], 1000, 1000)])
        self.assertEqual(self.compare([raw, raw])[0], self.compare([raw])[0])
        for module in self.modules.values():
            self.assertNotIn("rvc_fill", module.functions)
        # Borrowed scratch bytes cannot seed a map, count, or accepted verdict.
        wanted = self.oracle([(1, raw)])[0]
        for module in self.modules.values():
            args = [raw, b"\xa5" * len(wanted), U64.pack(100_000) * 4]
            type(self).native_cases += 1
            type(self).native_processes += 1
            call = module.call("f0", args).require_returned()
            self.assertEqual((call.value, call.arguments), (0, [raw, wanted, args[2]]))

    def test_seeded_mixed_histories_match_original_owned_maps(self):
        key = self.public_key
        rng = random.Random(0x524C5648)
        histories = []
        for _ in range(4):
            values, clocks = [], []
            for index in range(32):
                values.append(frame(key, task=rng.choice(("a", "b", "é")), session=rng.choice(("x", "y")),
                                    nonce=rng.choice(("first", "second", "third", "fourth")),
                                    seq=rng.randrange(1, 5), timestamp=rng.choice((900, 1000, 1100, 1101)),
                                    payload=bytes([index]), payload_hash="0" * 64 if rng.randrange(7) == 0 else None))
                clocks.append((1000, rng.choice((1000, 1001, 900, 1200))))
            signed = self.signed(values)
            histories.append(history(key, [(raw, now, after) for raw, (now, after) in zip(signed, clocks, strict=True)]))
        self.compare(histories)

    def test_real_100000_full_key_capacity_fixture_is_separate_from_history_entry(self):
        key = self.public_key
        first, second = self.signed([frame(key), frame(key, seq=2, nonce="nonce-2")])
        ordinary = history(key, [(first, 1000, 1000), (second, 1000, 1000)])
        cases = [b"RLCF0001" + U64.pack(kind) + U64.pack(count) + ordinary
                 for kind in (1, 2) for count in (99_999, 100_000)]
        outputs = self.compare(cases, capacity=True)
        # The full-map refusal leaves this key absent, so the next sequence 2
        # is refused as a gap before capacity is considered again.
        self.assertEqual([[row[0] for row in rows] for rows in outputs], [[0, 34], [34, 32], [0, 34], [34, 32]])
        self.assertEqual([rows[-1][3:5] for rows in outputs], [(100_000, 1), (100_000, 0), (1, 100_000), (0, 100_000)])
        self.assertTrue(all(rows[-1][1:3] == (0, 0) for rows in outputs))
        # A real full map refuses before hashing a 2 MiB forged payload or
        # invoking either callback. Both map families get independent controls.
        forged = frame(key, payload=b"\x82" * MAX_PAYLOAD, payload_hash="0" * 64, signature="0" * 128)
        large = history(key, [(forged, 1000, 900)])
        outputs = self.compare([b"RLCF0001" + U64.pack(kind) + U64.pack(100_000) + large for kind in (1, 2)],
                               capacity=True, modes=("selfhost",))
        self.assertEqual([row[0][:3] for row in outputs], [(34, 0, 0)] * 2)

    def test_full_capacity_maps_retain_actual_first_middle_and_last_keys(self):
        key = self.public_key
        indices = (0, 1, 9, 10, 9999, 50000, 99999)
        cases, expected = [], []
        for chain in (CHAIN, "容量-\x00链"):
            for kind in (1, 2):
                rows, statuses = [], []
                for index in indices:
                    changes = dict(chain=chain, session="capacity-session", sender="capacity-sender")
                    if kind == 1:
                        changes.update(task=f"capacity-task-{index}", nonce=f"probe-{index}")
                        status, last, present = 31, 1, 0
                    else:
                        changes.update(task="capacity-task", nonce=f"capacity-nonce-{index}")
                        status, last, present = 33, 0, 1
                    rows.append((frame(key, **changes), 1000, 1000))
                    statuses.append((status, last, present))
                changes = dict(chain=chain, session="capacity-session", sender="capacity-sender")
                if kind == 1:
                    changes.update(task="capacity-task-100000", nonce="absent")
                else:
                    changes.update(task="capacity-task", nonce="capacity-nonce-100000")
                rows.append((frame(key, **changes), 1000, 1000))
                statuses.append((34, 0, 0))
                cases.append(b"RLCF0001" + U64.pack(kind) + U64.pack(100000)
                             + history(key, rows, chain=chain))
                expected.append(statuses)
        for actual, wanted in zip(self.compare(cases, capacity=True), expected, strict=True):
            self.assertEqual([(row[0], row[5], row[6]) for row in actual], wanted)
            self.assertTrue(all(row[1:3] == (0, 0) for row in actual))

    def test_large_payload_integrity_and_private_profile_capacities(self):
        key = self.public_key
        full, oversized = self.signed([frame(key, payload=b"\xff" * MAX_PAYLOAD),
                                      frame(key, payload=b"\xff" * (MAX_PAYLOAD + 1))])
        outputs = self.compare([history(key, [(full, 1000, 1000)]), history(key, [(oversized, 1000, 1000)])],
                               modes=("selfhost",))
        self.assertEqual([row[0][:3] for row in outputs], [(0, 1, 1), (28, 0, 0)])
        empty = history(key, [])
        self.assertEqual(self.compare([empty]), [[],])
        rows = [(empty[:size], 32, 100) for size in range(88)]
        rows += [(b"RLVH0002" + empty[8:], 32, 101),
                 (empty[:72] + U64.pack(4097) + empty[80:], 32, 105),
                 (empty[:64] + U64.pack(4097) + empty[72:], 32, 105),
                 (empty + b"x", 32, 100), (empty, 31, 102)]
        [signed] = self.signed([frame(key)])
        wire = history(key, [(signed, 1000, 1000)])
        rows += [(wire[:size], 96, 100) for size in (88, 100, 104, 110, 128, len(wire) - 1)]
        record = 88 + len(CHAIN)
        rows += [(wire[:record] + U64.pack(2**64 - 1) + wire[record + 8:], 96, 100), (wire, 95, 102)]
        self.refuse(rows)


if __name__ == "__main__":
    unittest.main()
