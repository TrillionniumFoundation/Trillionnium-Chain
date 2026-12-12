"""Native M05 quota/fairness predicates with actual original Rust module comparison.

This is not a mempool or a Node admission owner. Every decision in the tested
HIA path executes emitted machine code; Python constructs borrowed wire cases.
The Rust adapter includes the untouched original lane_quota and lane_fairness.
"""
from __future__ import annotations

import random
import struct
import subprocess
import tempfile
from pathlib import Path
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/mempool/lane_quota.hepta"
RUST = ROOT / "hia/tests/rust_mempool_quota_reference.rs"
RUST_SNAPSHOT = ROOT / "hia/tests/rust_mempool_snapshot_reference.rs"
RUST_POP = ROOT / "hia/tests/rust_mempool_pop_reference.rs"
RUST_LIB = ROOT / "trillionnium/crates/trnm-mempool/src/lib.rs"
MAX = (1 << 64) - 1


def wire(op: int, total: int, reserve: int, normal: int,
         critical: int, streak: int, burst: int) -> bytes:
    return struct.pack("<4sBBBB6Q", b"LQV1", op, 0, 0, 0,
                       total, reserve, normal, critical, streak, burst)


def expected(op: int, total: int, requested: int, normal: int,
             critical: int, streak: int, burst: int) -> int | tuple[int, ...]:
    reserve = min(total, requested)
    normal_capacity = total - reserve
    free = max(0, reserve - critical)
    if op == 0:
        return int(normal + critical < total)
    if op == 1:
        return free
    if op == 2:
        return int(normal < normal_capacity)
    if op == 3:
        return int(free > 0 and (normal_capacity == 0 or free > 1
                                 or (critical == 0 and free == 1)))
    if op == 4:
        return int(normal_capacity > 0 and streak >= burst and normal > 0)
    if op == 5:
        return min(streak + 1, burst) if normal_capacity > 0 else 0
    if op == 6:
        return max(0, burst - 1) if normal_capacity > 0 and normal > 0 and critical > 0 else 0
    if 7 <= op <= 12:
        # Each pair is one actual original AdmitOutcome; the low bit is
        # normal_was_empty. Only accepted warmups can modify the streak.
        outcome = (op - 7) // 2
        normal_was_empty = bool((op - 7) % 2)
        if outcome == 0 and normal_was_empty and normal_capacity > 0 and normal > 0 and critical > 0:
            return burst
        return streak
    if op == 13:
        return max(0, total - normal - critical)
    if op == 14:
        return max(0, normal_capacity - normal)
    if op == 15:
        return free
    if op == 16:
        may_borrow = free > 0 and (normal_capacity == 0 or free > 1
                                  or (critical == 0 and free == 1))
        return int(normal + critical < total and (normal < normal_capacity or may_borrow))
    if op == 17:
        return int(normal + critical < total and
                   (critical < reserve or normal < normal_capacity))
    if op == 18:
        # Original pop_ready chooses the normal lane after fairness threshold
        # or when the critical queue is empty; otherwise it serves critical.
        normal_cap = normal_capacity > 0
        prefer_normal = normal_cap and streak >= burst and normal > 0
        if normal > 0 and (prefer_normal or critical == 0):
            return 1
        return 2 if critical > 0 else 0
    if op == 19:
        # Original pop_ready chooses a lane, records fairness after dequeue,
        # and zeroes streak again at the full-drain boundary.
        lane = expected(18, total, requested, normal, critical, streak, burst)
        if lane == 2:
            return (min(streak + 1, burst)
                    if normal_capacity > 0 and (normal > 0 or critical > 1) else 0)
        if lane == 1:
            return (max(0, burst - 1)
                    if normal_capacity > 0 and normal > 1 and critical > 0 else 0)
        return 0
    if op in (20, 21, 22):
        lane = expected(18, total, requested, normal, critical, streak, burst)
        if op == 20:
            return normal - int(lane == 1)
        if op == 21:
            return critical - int(lane == 2)
        return int(lane != 0)
    if op == 23:
        # One immutable input publishes the whole predicted post-pop tuple.
        return tuple(expected(field, total, requested, normal, critical,
                              streak, burst) for field in (18, 20, 21, 19, 22))
    if op == 24:
        # Five original QoS fields from one direct native invocation.
        # No authority to sample, mutate or commit the actual queues.
        return tuple(expected(field, total, requested, normal, critical,
                              streak, burst) for field in range(13, 18))
    if op == 25:
        # Complete original LaneQosSnapshot field order. The original queue
        # owner uses saturating addition for total_queued, including restored
        # count projections whose mathematical sum exceeds usize::MAX.
        return (normal, critical, min(MAX, normal + critical),
                max(0, normal_capacity - normal), free,
                max(0, total - normal - critical),
                expected(16, total, requested, normal, critical, streak, burst),
                expected(17, total, requested, normal, critical, streak, burst))
    raise AssertionError("Unknown test mode")


def finite_cases():
    rng = random.Random(0x4D30352D)
    for total, reserve, normal, critical, streak, burst in [
        (0, 0, 0, 0, 0, 0), (3, 1, 2, 0, 0, 2),
        (3, 1, 2, 1, 2, 2), (3, 3, 0, 2, 0, 6),
        (MAX, MAX, MAX, MAX, MAX, MAX),
        (MAX, 1, MAX, MAX, MAX, 0),
        (MAX, MAX - 1, 1, 0, 1, MAX),
        (1, MAX, 0, 1, 0, 0),
        (2, MAX, 0, 1, MAX, MAX),
    ]:
        for op in range(25):
            yield op, total, reserve, normal, critical, streak, burst
    values = [0, 1, 2, 3, 4, 7, 8, 15, 16, 32, 63,
              MAX // 2, MAX - 2, MAX - 1, MAX]
    for _ in range(1800):
        yield (rng.randrange(25), *(rng.choice(values) for _ in range(6)))


class NativeMempoolQuotaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = NativeModule(SOURCE, byte_exports=("f0",))

    @classmethod
    def tearDownClass(cls):
        cls.native.close()

    def check_cases(self, records, native=None):
        native = self.native if native is None else native
        for start in range(0, len(records), 96):
            batch = records[start:start + 96]
            arguments = [[wire(*row), b"\xa5" * (72 if row[0] == 25 else
                                                48 if row[0] in (23, 24) else 16),
                          b"\x5a" * 19] for row in batch]
            observed = native.call_many([("f0", row) for row in arguments], timeout=60)
            self.assertEqual(len(observed), len(batch))
            for state, sent, actual in zip(batch, arguments, observed):
                actual.require_returned()
                self.assertEqual(actual.value, 0, state)
                result = (struct.pack("<8Q", *expected(*state))
                          if state[0] == 25 else
                          struct.pack("<5Q", *expected(*state))
                          if state[0] in (23, 24)
                          else struct.pack("<Q", expected(*state)))
                self.assertEqual(actual.arguments[0], sent[0])
                self.assertEqual(actual.arguments[1],
                                 result + sent[1][len(result):], state)
                self.assertEqual(actual.arguments[2], sent[2])

    def test_native_full_u64_and_reserve_boundaries(self):
        self.check_cases(list(finite_cases()))

    def test_malformed_frames_do_not_publish_an_output(self):
        valid = wire(0, 3, 1, 1, 1, 1, 2)
        wrong_magic = b"BAD!" + valid[4:]
        wrong_reserved = valid[:6] + b"\x01" + valid[7:]
        bad_opcode = valid[:4] + b"\xff" + valid[5:]
        next_unimplemented = valid[:4] + b"\x1a" + valid[5:]
        composite = wire(23, 3, 1, 1, 1, 1, 2)
        qos_composite = wire(24, 3, 1, 1, 1, 1, 2)
        full_qos = wire(25, 3, 1, 1, 1, 1, 2)
        cases = [(valid[:-1], 16, 1), (valid + b"\x00", 16, 1),
                 (valid, 7, 2), (wrong_magic, 16, 3),
                 (wrong_reserved, 16, 3), (bad_opcode, 16, 4),
                 (next_unimplemented, 16, 4),
                 (composite, 39, 2), (qos_composite, 39, 2),
                 (full_qos, 63, 2),
                 (wrong_magic, 0, 2)]
        sent = [[data, b"\xa5" * length, b"\x5a" * 13]
                for data, length, _ in cases]
        observed = self.native.call_many([("f0", row) for row in sent])
        for (_, _, code), args, actual in zip(cases, sent, observed):
            actual.require_returned()
            self.assertEqual(actual.value, code)
            self.assertEqual(actual.arguments, args)

    def test_composite_projection_one_call_and_canaries(self):
        self.check_cases([(23, 3, 1, 2, 1, 2, 2),
                          (23, 0, MAX, 0, 0, MAX, MAX),
                          (23, MAX, MAX, MAX, MAX, MAX, MAX),
                          (23, MAX, 1, 0, 1, MAX, MAX),
                          (24, 0, MAX, 0, 0, MAX, MAX),
                          (24, MAX, 0, 0, MAX, 1, MAX),
                          (24, MAX, MAX, MAX, MAX, MAX, MAX)])

    def test_complete_qos_snapshot_saturates_total_and_preserves_spans(self):
        rows = [
            (25, 0, 0, 0, 0, 0, 0),
            (25, 3, 1, 1, 1, 0, 2),
            (25, 3, MAX, 0, 2, MAX, MAX),
            (25, MAX, 0, MAX, 0, 0, 0),
            (25, MAX, MAX, 0, MAX, 0, 0),
            (25, MAX, 1, MAX - 1, 1, MAX, 0),
            (25, MAX, 1, MAX, 1, MAX, MAX),
            (25, MAX, 1, 1, MAX, MAX, MAX),
            (25, MAX, MAX, MAX, MAX, MAX, MAX),
        ]
        with NativeModule(SOURCE, byte_exports=("f0",), backend="direct") as direct:
            for native in (self.native, direct):
                self.check_cases(rows, native)
                # Every smaller output refuses before the first write. Full
                # and overlong outputs publish exactly the original eight
                # fields; input, scratch and output tails remain unchanged.
                state = rows[6]
                cases = [[wire(*state), b"\xa5" * size, b"\x5a" * 13]
                         for size in range(73)]
                results = native.call_many([("f0", args) for args in cases])
                for size, sent, actual in zip(range(73), cases, results):
                    actual.require_returned()
                    self.assertEqual(actual.value, 2 if size < 64 else 0, size)
                    self.assertEqual(actual.arguments[0], sent[0])
                    self.assertEqual(actual.arguments[2], sent[2])
                    wanted = (sent[1] if size < 64 else
                              struct.pack("<8Q", *expected(*state)) + sent[1][64:])
                    self.assertEqual(actual.arguments[1], wanted, size)
                # The standalone full-snapshot entry preserves LQV1's
                # length/output/header/opcode error order. Its dispatch must
                # never read byte four of an undersized input.
                frame = wire(*state)
                malformed = [(frame[:size], 64, 1) for size in range(56)]
                malformed += [
                    (frame + b"\x00", 64, 1),
                    (b"BAD!" + frame[4:], 0, 2),
                    (b"BAD!" + frame[4:], 8, 3),
                    (b"BAD!" + frame[4:], 64, 3),
                    (frame[:4] + b"\x1a" + frame[5:], 64, 4),
                ]
                malformed += [(frame[:offset] + b"\x01" + frame[offset + 1:],
                               64, 3) for offset in (5, 6, 7)]
                sent = [[data, b"\xa5" * size, b"\x5a" * 13]
                        for data, size, _ in malformed]
                refused = native.call_many([("f0", args) for args in sent])
                for (_, _, code), args, actual in zip(malformed, sent, refused):
                    actual.require_returned()
                    self.assertEqual(actual.value, code)
                    self.assertEqual(actual.arguments, args)

    def test_actual_original_lane_modules(self):
        # Compile the repository's actual Rust methods rather than a Python
        # reimplementation or a copied reference formula. A missing Rust
        # compiler, source, compile or runtime failure is a test failure.
        rng = random.Random(0xC17E)
        rows = []
        for op in (*range(13), 19, 20, 21, 22):
            for total in range(7):
                for reserve in range(9):
                    for _ in range(5):
                        rows.append((op, total, reserve, rng.randrange(9),
                                     rng.randrange(9), rng.randrange(10),
                                     rng.randrange(10)))
        # The original Rust oracle must cover usize::MAX boundaries, not
        # merely the Python arithmetic model or small-capacity Rust cases.
        # Queue lengths stay physically small (the original adapter allocates
        # the corresponding Vecs); capacity/streak/burst retain full u64 width.
        capacity_edges = (
            (0, 0), (0, MAX), (1, MAX), (MAX - 1, MAX),
            (MAX, 0), (MAX, 1), (MAX, MAX - 1), (MAX, MAX),
        )
        fairness_edges = (
            (0, 0), (1, 0), (MAX - 1, MAX), (MAX, MAX - 1),
            (MAX, MAX),
        )
        for op in (*range(13), 19, 20, 21, 22):
            for total, reserve in capacity_edges:
                for streak, burst in fairness_edges:
                    for normal, critical in (
                        (0, 0), (0, 1), (1, 0), (1, 1), (32, 32),
                    ):
                        rows.append((op, total, reserve, normal, critical,
                                     streak, burst))
        # The original public pop_ready idle-poll branch clears stale fairness,
        # even in zero-capacity mode; unlike active-pop, this branch does not
        # invoke record_pop_fairness. Bind the real original module adapter to
        # that original owner behavior at explicit wide-counter boundaries.
        rows.extend([
            (19, 0, 0, 0, 0, 5, 5),
            (19, 0, MAX, 0, 0, MAX, 1),
            (19, MAX, 0, 0, 0, MAX, MAX),
            (19, MAX, MAX, 0, 0, MAX, MAX),
            (19, 8, 1, 0, 0, MAX, MAX - 1),
        ])
        with tempfile.TemporaryDirectory(prefix="trnm-hia-quota-rust-") as tmp:
            executable = Path(tmp) / "original-quota"
            built = subprocess.run(["rustc", "--edition=2021", "-O",
                                    str(RUST), "-o", str(executable)],
                                   cwd=ROOT, capture_output=True, text=True,
                                   timeout=120, check=False)
            self.assertEqual(built.returncode, 0, built.stderr)
            request = "".join(" ".join(str(n) for n in row) + "\n" for row in rows)
            reference = subprocess.run([str(executable)], input=request,
                                       capture_output=True, text=True,
                                       timeout=30, check=False)
            self.assertEqual(reference.returncode, 0, reference.stderr)
            answers = [int(row) for row in reference.stdout.splitlines()]
            self.assertEqual(len(answers), len(rows))
        for index, (row, actual) in enumerate(zip(rows, answers)):
            self.assertEqual(
                actual, expected(*row),
                ("original Rust/native comparison fixture diverged at "
                 f"index={index} opcode={row[0]} row={row}"),
            )
        self.check_cases(rows)

    def test_actual_original_qos_snapshot_after_real_admissions(self):
        # This invokes the full original trnm-mempool public API, not the
        # narrow quota/fairness shell or a copied approximation. Every native
        # decision is compared with the resulting original queue snapshot.
        rng = random.Random(0x513035)
        scenarios = []
        for total in range(9):
            for reserve in range(11):
                for variant in range(8):
                    commands = []
                    for _ in range(36 if variant else 0):
                        opcode = rng.randrange(3)
                        txid = rng.randrange(17) if opcode < 2 else 0
                        commands.append((opcode, txid))
                    scenarios.append((total, reserve, commands))
        with tempfile.TemporaryDirectory(prefix="trnm-hia-qos-rust-") as tmp:
            temporary = Path(tmp)
            library = temporary / "libtrnm_mempool.rlib"
            executable = temporary / "original-qos"
            compiled = subprocess.run([
                "rustc", "--edition=2021", "--crate-type=rlib",
                "--crate-name", "trnm_mempool", "-O", str(RUST_LIB),
                "-o", str(library),
            ], cwd=ROOT, capture_output=True, text=True,
                timeout=120, check=False)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            compiled = subprocess.run([
                "rustc", "--edition=2021", "-O", str(RUST_SNAPSHOT),
                "--extern", "trnm_mempool=" + str(library),
                "-o", str(executable),
            ], cwd=ROOT, capture_output=True, text=True,
                timeout=120, check=False)
            self.assertEqual(compiled.returncode, 0, compiled.stderr)
            request = "".join(
                " ".join(map(str, [total, reserve] +
                             [word for pair in commands for word in pair])) + "\n"
                for total, reserve, commands in scenarios
            )
            reference = subprocess.run([str(executable)], input=request,
                                       capture_output=True, text=True,
                                       timeout=60, check=False)
            self.assertEqual(reference.returncode, 0, reference.stderr)
            snapshots = [tuple(map(int, row.split()))
                         for row in reference.stdout.splitlines()]
        self.assertEqual(len(snapshots), len(scenarios))
        native_rows = []
        for (total, reserve, _), row in zip(scenarios, snapshots):
            self.assertEqual(len(row), 8, row)
            normal, critical, total_queued, normal_free, critical_free, total_free, allow_normal, allow_critical = row
            for op, actual in zip(range(13, 18),
                                  (total_free, normal_free, critical_free,
                                   allow_normal, allow_critical)):
                state = (op, total, reserve, normal, critical, 0, 0)
                self.assertEqual(expected(*state), actual, state)
                native_rows.append(state)
            # Full original public API: one snapshot produces five fields.
            fused = (24, total, reserve, normal, critical, 0, 0)
            self.assertEqual(expected(*fused),
                             (total_free, normal_free, critical_free,
                              allow_normal, allow_critical), fused)
            native_rows.append(fused)
            # Consume every public snapshot field directly from the original
            # owner, including its actual total_queued. Do not reconstruct the
            # missing fields in the independent Rust adapter.
            complete = (25, total, reserve, normal, critical, 0, 0)
            self.assertEqual(expected(*complete), row, complete)
            self.assertEqual(total_queued, normal + critical)
            native_rows.append(complete)
        self.check_cases(native_rows)
        with NativeModule(SOURCE, byte_exports=("f0",), backend="direct") as direct:
            self.check_cases(native_rows, direct)

    def test_original_pop_lane_choice_after_actual_ingress(self):
        # Run the unchanged complete original mempool implementation, observe
        # which authoritative queue is decremented by pop_ready, and compare
        # that selection with HIA-emitted native opcode 18.
        scenarios = [(total, reserve, pattern)
                     for total in range(9)
                     for reserve in range(11)
                     for pattern in range(7)]
        with tempfile.TemporaryDirectory(prefix="trnm-hia-pop-rust-") as tmp:
            temporary = Path(tmp)
            library = temporary / "libtrnm_mempool.rlib"
            executable = temporary / "original-pop"
            built = subprocess.run([
                "rustc", "--edition=2021", "--crate-type=rlib",
                "--crate-name", "trnm_mempool", "-O", str(RUST_LIB),
                "-o", str(library),
            ], cwd=ROOT, capture_output=True, text=True,
                timeout=120, check=False)
            self.assertEqual(built.returncode, 0, built.stderr)
            built = subprocess.run([
                "rustc", "--edition=2021", "-O", str(RUST_POP),
                "--extern", "trnm_mempool=" + str(library),
                "-o", str(executable),
            ], cwd=ROOT, capture_output=True, text=True,
                timeout=120, check=False)
            self.assertEqual(built.returncode, 0, built.stderr)
            request = "".join(f"{total} {reserve} {pattern}\n"
                              for total, reserve, pattern in scenarios)
            reference = subprocess.run([str(executable)], input=request,
                                       capture_output=True, text=True,
                                       timeout=60, check=False)
            self.assertEqual(reference.returncode, 0, reference.stderr)
            rows = [tuple(map(int, line.split()))
                    for line in reference.stdout.splitlines()]
        self.assertEqual(len(rows), len(scenarios))
        native_rows = []
        for (total, reserve, _), row in zip(scenarios, rows):
            self.assertEqual(len(row), 8, row)
            normal, critical, streak, burst, original_pop_lane, after_normal, after_critical, popped = row
            for op, original in (
                (18, original_pop_lane),
                (20, after_normal),
                (21, after_critical),
                (22, popped),
            ):
                state = (op, total, reserve, normal, critical, streak, burst)
                self.assertEqual(expected(*state), original, state)
                native_rows.append(state)
            # Bind a single native projection to one unchanged original
            # public dequeue outcome, rather than five separately sampled
            # caller inputs. The streak field is also independently compared
            # against the original fairness methods in the Rust module test.
            composite = (23, total, reserve, normal, critical, streak, burst)
            self.assertEqual(expected(23, total, reserve, normal, critical,
                                      streak, burst),
                             (original_pop_lane, after_normal, after_critical,
                              expected(19, total, reserve, normal, critical,
                                       streak, burst), popped), composite)
            native_rows.append(composite)
        self.check_cases(native_rows)


if __name__ == "__main__":
    unittest.main()
