"""Full BA verifier, canonical bytes and hashes against the unchanged Cargo library."""
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/verification/integer_linear_verify.hepta"
REFERENCE = Path(__file__).with_name("rust_integer_linear_verify_reference.rs")
FAMILY = bytes.fromhex("89b918183308ee94cc4e45575ac12f74d5de704d385289dbe2752daa13a47cef")
WORK = 30200
FIXED = 3288
MARK = b"\xa5"


def canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode()


def hash_domain(domain, value):
    return hashlib.sha256(b"TRNM-PON1\0" + struct.pack("<H", len(domain)) + domain
                          + struct.pack("<I", len(value)) + value).digest()


def context(parent, slot):
    raw = canonical({"columns": 257, "delta_bound": 32767, "factor_bound": 32767,
                     "family": FAMILY.hex(), "numeric": "exact-BA-no-rounding-fixed-router-add-to-delta-v1",
                     "parent_artifact": parent.hex(), "rank_max": 8, "rows": 3, "scale": 1024,
                     "schema": "pon-exact-integer-linear-insertion-v1", "slot": slot})
    return hash_domain(b"integer-linear-insertion-contract-v1", raw)


def adapter(a, b, parent=bytes(32), slot=0, identity=None):
    identity = context(parent, slot) if identity is None else identity
    return canonical({"A": a, "B": b, "contract": identity.hex(),
                      "schema": "pon-integer-linear-adapter-v1"})


def frame(raw, *, parent=bytes(32), slot=0, budget=6168, family=FAMILY):
    return b"ILV1\0\0\0\0" + family + parent + bytes([slot]) + bytes(7) + struct.pack("<Q", budget) + raw


def independent(a, b, parent, slot, raw):
    rank = len(a)
    delta = [[sum(b[i][k] * a[k][j] for k in range(rank)) for j in range(257)] for i in range(3)]
    identity = context(parent, slot)
    normal = canonical({"contract": identity.hex(), "delta": delta,
                        "schema": "pon-normalized-linear-update-v1"})
    return (b"ILV1OUT\0" + struct.pack("<3Q", rank, rank * 260, rank * 771)
            + FAMILY + parent + struct.pack("<Q", slot) + identity
            + hash_domain(b"integer-linear-adapter-v1", raw)
            + hash_domain(b"normalized-linear-update-v1", normal)
            + struct.pack("<771i", *(value for row in delta for value in row))
            + struct.pack("<I", len(normal)) + normal)


def build_original(work):
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.run(["rustc", "--version"], check=True, capture_output=True,
                             text=True, timeout=10).stdout.split()
    if version[:2] != ["rustc", pin]:
        raise ValueError("integer linear verification requires the repository's pinned Rust")
    target = work / "cargo-target"
    subprocess.run(["cargo", "build", "--locked", "--manifest-path", str(ROOT / "trillionnium/Cargo.toml"),
                    "--package", "trnm-verification-profiles", "--target-dir", str(target)],
                   check=True, timeout=180)
    artifact = target / "debug/libtrnm_verification_profiles.rlib"
    if not artifact.is_file():
        raise ValueError("complete original verification library was not built")
    binary = work / "original-verifier"
    subprocess.run(["rustc", "--edition=2024", "-Dwarnings", "-Cstrip=symbols", str(REFERENCE),
                    "--extern", f"trnm_verification_profiles={artifact}", "-L",
                    f"dependency={target / 'debug/deps'}", "-o", str(binary)], check=True, timeout=30)
    return binary


class IntegerLinearVerify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-ilv-")))
        cls.original = build_original(cls.work)
        cls.modules = {backend: cls.enterClassContext(NativeModule(
            SOURCE, backend=backend, byte_exports=("f0",))) for backend in ("direct", "selfhost")}

    def original_rows(self, wires):
        request = b"".join(struct.pack("<I", len(wire)) + wire for wire in wires)
        result = subprocess.run([self.original], input=request, capture_output=True, check=True, timeout=30)
        self.assertEqual(result.stderr, b"")
        remaining = result.stdout
        rows = []
        for _ in wires:
            self.assertGreaterEqual(len(remaining), 8)
            code, size = struct.unpack_from("<II", remaining)
            self.assertGreaterEqual(len(remaining), 8 + size)
            rows.append((code, remaining[8:8 + size]))
            remaining = remaining[8 + size:]
        self.assertEqual(remaining, b"")
        return rows

    def compare(self, wires, *, capacity=9000):
        expected = self.original_rows(wires)
        for backend, module in self.modules.items():
            for start in range(0, len(wires), 12):
                group = wires[start:start + 12]
                calls = [("f0", [wire, MARK * capacity, b"\x6d" * WORK + b"guard-scratch-tail"])
                         for wire in group]
                results = module.call_many(calls, timeout=30)
                for wire, result, (code, data) in zip(group, results, expected[start:start + 12], strict=True):
                    result.require_returned()
                    local_code = 102 if code == 0 and len(data) > capacity else code
                    self.assertEqual(result.value, local_code, (backend, wire[:160], code))
                    self.assertEqual(result.arguments[0], wire)
                    self.assertEqual(result.arguments[2][WORK:], b"guard-scratch-tail")
                    if local_code:
                        self.assertEqual(result.arguments[1], MARK * capacity)
                    else:
                        self.assertEqual(result.arguments[1], data + MARK * (capacity - len(data)))
        return expected

    def test_all_ranks_slots_complete_original_and_independent_hashes(self):
        rng = random.Random(0x494C5631)
        wires, answers = [], []
        for rank in range(1, 9):
            for slot in range(3):
                a = [[rng.randrange(-35, 36) for _ in range(257)] for _ in range(rank)]
                b = [[rng.randrange(-12, 13) for _ in range(rank)] for _ in range(3)]
                parent = rng.randbytes(32)
                raw = adapter(a, b, parent, slot)
                wires.append(frame(raw, parent=parent, slot=slot, budget=771 * rank))
                answers.append((0, independent(a, b, parent, slot, raw)))
        self.assertEqual(self.compare(wires), answers)

    def test_full_coordinate_cancellation_and_factorization_identity(self):
        rng = random.Random(0x4241)
        a = [[rng.randrange(-127, 128) for _ in range(257)]]
        b = [[2], [-2], [0]]
        base = adapter(a, b)
        split_a = [a[0][:], a[0][:]]
        split_b = [[1, 1], [-1, -1], [0, 0]]
        split = adapter(split_a, split_b)
        high_a = [[32767] * 257 for _ in range(8)]
        high_b = [[32767] * 4 + [-32767] * 4 for _ in range(3)]
        high = adapter(high_a, high_b)
        rows = self.compare([frame(base), frame(split), frame(high)])
        self.assertTrue(all(code == 0 for code, _ in rows))
        self.assertNotEqual(rows[0][1][136:168], rows[1][1][136:168])
        self.assertEqual(rows[0][1][168:], rows[1][1][168:])
        self.assertEqual(rows[2][1], independent(high_a, high_b, bytes(32), 0, high))
        self.assertEqual(rows[2][1][200:3284], bytes(3084))

    def test_canonical_parser_error_priority_and_raw_truncation(self):
        a, b = [[1] * 257, [-1] * 257], [[1, 1], [0, 0], [-1, -1]]
        good = adapter(a, b)
        variants = []
        for token in (b"-0", b"00", b"+1", b"1.0", b"1e0", b"true", b"null", b" 1",
                      b"32768", b"-32768", b"9223372036854775808", b"-9223372036854775808",
                      b"0009223372036854775808"):
            variants.append(good.replace(b"[[1,", b"[[" + token + b",", 1))
        variants += [good + b" ", good + b"\0", good.replace(b'"A":', b'"A" :', 1),
                     good.replace(b'"B":', b'"B" :', 1), good.replace(b'"schema":', b'"schema" :', 1),
                     good.replace(b'"contract":"', b'"contract":"G', 1),
                     adapter(a, b, identity=bytes([7]) * 32),
                     adapter(a, b).replace(b"adapter-v1", b"adapter-v2"),
                     adapter([], []) + b" " * 700,
                     adapter([[0] * 257 for _ in range(9)], [[0] * 9 for _ in range(3)]),
                     adapter(a, []), adapter(a, b[:2]), adapter(a, b + [[0, 0]]),
                     adapter([a[0][:-1], a[1]], b), adapter([a[0] + [1], a[1]], b),
                     adapter(a, [[1], [0], [-1]]), adapter(a, [[1, 1, 1]] * 3),
                     adapter([[32767] * 257], [[2], [1], [0]])]
        variants += [good[:cut] for cut in (0, 1, 659, 660, 700, len(good)-100, len(good)-64,
                                          len(good)-42, len(good)-3, len(good)-2, len(good)-1)]
        variants += [b" " * 32769]
        result = self.compare([frame(raw) for raw in variants])
        self.assertTrue(all(code != 0 for code, _ in result))
        self.assertGreaterEqual({code for code, _ in result}, {1, 2, 3, 6, 7, 8, 9, 10})

    def test_budget_context_length_and_compound_error_order(self):
        a, b = [[0] * 257 for _ in range(8)], [[0] * 8 for _ in range(3)]
        raw = adapter(a, b)
        wires = [frame(raw, budget=n) for n in (0, 770, 771, 6167, 6168, 6169, (1 << 64)-1)]
        wires += [frame(b"", budget=0), frame(raw, family=bytes(32), slot=255, budget=0),
                  frame(raw, slot=3, budget=0), frame(raw, parent=bytes([1])*32),
                  frame(raw.replace(b'"A":', b'"A" :', 1), budget=770)]
        results = self.compare(wires)
        self.assertEqual([code for code, _ in results], [12, 12, 12, 12, 0, 12, 12, 1, 4, 5, 3, 12])

    def test_output_atomicity_capacity_and_input_scratch_guards(self):
        raw = adapter([[0] * 257], [[1], [0], [-1]])
        wire = frame(raw)
        answer = self.original_rows([wire])[0]
        self.assertEqual(answer[0], 0)
        extent = len(answer[1])
        for capacity in (0, 1, FIXED-1, extent-1, extent, extent+31):
            self.compare([wire], capacity=capacity)
        self.compare([frame(raw, budget=0), frame(raw, family=bytes(32))], capacity=0)
        damaged = [wire[:n] for n in (0, 4, 72, 87)]
        for at in (0, 4, 7, 73, 79):
            value = bytearray(wire)
            value[at] ^= 1
            damaged.append(bytes(value))
        self.assertTrue(all(code == 100 for code, _ in self.compare(damaged)))
        for module in self.modules.values():
            for length in (0, 1208, WORK-1):
                result = module.call("f0", [wire, MARK * 9000, MARK * length]).require_returned()
                self.assertEqual(result.value, 102)
                self.assertEqual(result.arguments, [wire, MARK * 9000, MARK * length])

    def test_numeric_boundaries_and_last_coordinate_are_not_shortcuts(self):
        cases = []
        for value in (-32767, -1, 0, 1, 32767):
            a = [[value] * 257]
            b = [[1], [-1], [0]]
            cases.append(frame(adapter(a, b)))
        a = [[0] * 256 + [32767]]
        cases.append(frame(adapter(a, [[1], [0], [-1]])))
        cases.append(frame(adapter(a, [[0], [0], [2]])))
        cases.append(frame(adapter([[0]*257 for _ in range(7)] + [[1]*257], [[0]*7+[32767]]*3)))
        rows = self.compare(cases)
        self.assertEqual([code for code, _ in rows], [0, 0, 0, 0, 0, 0, 9, 0])


if __name__ == "__main__":
    unittest.main()
