"""Native complete ILM3 update against the actual original M06 build_witness."""
import hashlib
import itertools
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
from hia.tests.test_integer_model_codec import canonical, changed, values
from hia.tests.test_verification_profile_registry import ROOT

SOURCE = ROOT / "hia/src/state/integer_evolution_derive.hepta"
REFERENCE = Path(__file__).with_name("rust_integer_evolution_derive_reference.rs")
MODEL_BYTES, COEFFICIENTS = 7758, 3855
MARK, SCRATCH = b"\xa5", b"\x49" * 47


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def original_sources():
    paths = [ROOT / "rust-toolchain.toml", ROOT / "trillionnium/Cargo.lock",
             ROOT / "trillionnium/Cargo.toml", REFERENCE]
    for package in ("trnm-mvcc-fee", "trnm-protocol", "trnm-crypto-primitives",
                    "trnm-verification-profiles"):
        directory = ROOT / "trillionnium/crates" / package
        paths += [directory / "Cargo.toml", *sorted((directory / "src").rglob("*.rs"))]
    paths += sorted((ROOT / "config/pon").rglob("*.json"))
    return {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in paths}


def build_reference(work):
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.run(["rustc", "-vV"], capture_output=True, check=True,
                             text=True, timeout=10).stdout
    if version.split()[:2] != ["rustc", pin]:
        raise ValueError("complete original M06 reference requires pinned Rust")
    before = original_sources()
    # Build the complete original dependency graph with its unchanged lock;
    # Cargo's actual artifact records choose libraries, never glob guesses.
    command = ["cargo", "build", "--offline", "--locked", "--lib", "-p", "trnm-mvcc-fee",
               "--manifest-path", str(ROOT / "trillionnium/Cargo.toml"), "--message-format=json"]
    run = subprocess.run(command, capture_output=True, check=True, timeout=180, cwd=ROOT)
    wanted = {"trnm_mvcc_fee", "trnm_protocol", "serde_json", "hex"}
    artifacts = {}
    for row in map(json.loads, run.stdout.splitlines()):
        if row.get("reason") != "compiler-artifact" or row["target"]["name"] not in wanted:
            continue
        matches = [Path(path) for path in row["filenames"] if path.endswith(".rlib")]
        if matches:
            [artifact] = matches
            artifacts[row["target"]["name"]] = artifact
    if set(artifacts) != wanted or original_sources() != before:
        raise ValueError("original source graph changed or Cargo omitted an actual library")
    directories = {path.parent for path in artifacts.values()}
    search = [part for path in sorted(directories) for part in ("-L", f"dependency={path}")]
    flags = [part for name, path in sorted(artifacts.items()) for part in ("--extern", f"{name}={path}")]
    binary = work / "original-evolution"
    subprocess.run(["rustc", "--edition=2024", "-Dwarnings", *search, *flags,
                    str(REFERENCE), "-o", str(binary)], check=True, timeout=45)
    if original_sources() != before:
        raise ValueError("original source changed while linking reference")
    proof = dict(rustc=version, sources=before, cargo_stdout_sha256=sha(run.stdout),
                 cargo_stderr_sha256=sha(run.stderr), executable_sha256=sha(binary.read_bytes()),
                 libraries={name: sha(path.read_bytes()) for name, path in artifacts.items()},
                 complete_original_m06_build=True, source_overlay=False)
    return binary, proof


def witness(family, operations, *, mask=7, round_number=1):
    header = b"ILF3\x03\0" + bytes([mask, len(operations)]) + b"\0\x04"
    header += family + b"\x2a" * 32 + b"\x35" * 160 + struct.pack("<Q", round_number)
    assert len(header) == 242
    return header + b"".join(bytes([target, rank]) + values(coefficients)
                             for target, rank, coefficients in operations)


def operation(target, rank=1, *, a=1, b=1, row=0, column=0):
    factors = [0] * (260 * rank)
    factors[row * rank] = b
    factors[3 * rank + column] = a
    return target, rank, factors


def packet(family, operations, *, coefficients=None, parent_mask=7, mask=7, round_number=1):
    coefficients = [0] * COEFFICIENTS if coefficients is None else coefficients
    return (witness(family, operations, mask=mask, round_number=round_number) +
            canonical(3, family, values(coefficients), parent_mask))


def model_id(raw):
    tag = b"integer-linear-model-artifact-v3"
    return hashlib.sha256(b"TRNM-PON1\0" + struct.pack("<H", len(tag)) + tag +
                          struct.pack("<I", len(raw)) + raw).digest()


class IntegerEvolutionDerive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-evolution-")))
        cls.reference, cls.proof = build_reference(work)
        cls.family = subprocess.run([cls.reference, "--family"], capture_output=True,
                                    check=True, timeout=30).stdout
        if len(cls.family) != 32:
            raise ValueError("original installed model family is not a digest")
        cls.modules = {backend: cls.enterClassContext(NativeModule(
            SOURCE, backend=backend, byte_exports=("f0",))) for backend in ("direct", "selfhost")}
        if len({module.artifact_sha256 for module in cls.modules.values()}) != 2:
            raise ValueError("need independently emitted HIA machine artifacts")
        cls.proof["native"] = {k: v.artifact_sha256 for k, v in cls.modules.items()}
        cls.proof["cases"] = 0

    @classmethod
    def tearDownClass(cls):
        proof = json.dumps(cls.proof, sort_keys=True)
        print(json.dumps(dict(cases=cls.proof["cases"], native=cls.proof["native"],
                              source_count=len(cls.proof["sources"]),
                              proof_sha256=sha(proof.encode()),
                              complete_original_m06_build=True, source_overlay=False),
                         sort_keys=True), flush=True)
        if destination := os.environ.get("HIA_INTEGER_EVOLUTION_DERIVE_PROOF"):
            Path(destination).write_text(proof + "\n")

    def original(self, raws):
        request = b"".join(struct.pack("<I", len(raw)) + raw for raw in raws)
        result = subprocess.run([self.reference], input=request, check=True,
                                capture_output=True, timeout=60)
        self.assertEqual(result.stderr, b"")
        remaining, observed = result.stdout, []
        for _ in raws:
            self.assertTrue(remaining)
            code = remaining[0]
            payload = remaining[1:33] if not code else b""
            self.assertEqual(len(payload), 32 if not code else 0)
            observed.append((code, payload))
            remaining = remaining[1 + len(payload):]
        self.assertEqual(remaining, b"")
        self.proof["cases"] += len(raws)
        return observed

    def compare(self, raws, *, statuses=None, output_sizes=None, original=None):
        original = self.original(raws) if original is None else original
        if statuses is not None:
            self.assertEqual([r[0] for r in original], statuses)
        output_sizes = [MODEL_BYTES + 13] * len(raws) if output_sizes is None else output_sizes
        requests = [("f0", [raw, MARK * size, SCRATCH])
                    for raw, size in zip(raws, output_sizes, strict=True)]
        copies = {}
        for mode, module in self.modules.items():
            copies[mode] = []
            for start in range(0, len(requests), 16):
                batch = requests[start:start + 16]
                expected = original[start:start + 16]
                for offset, (got, (_, args), (code, digest)) in enumerate(zip(
                        module.call_many(batch, timeout=60), batch, expected, strict=True)):
                    with self.subTest(backend=mode, index=start+offset):
                        got.require_returned()
                        self.assertEqual(got.value, code)
                        self.assertEqual(got.arguments[0], args[0])
                        self.assertEqual(got.arguments[2], SCRATCH)
                        if code:
                            self.assertEqual(got.arguments[1], args[1])
                            copies[mode].append(b"")
                        else:
                            candidate = got.arguments[1][:MODEL_BYTES]
                            self.assertEqual(got.arguments[1][MODEL_BYTES:], args[1][MODEL_BYTES:])
                            self.assertEqual(model_id(candidate), digest)
                            copies[mode].append(candidate)
        self.assertEqual(copies["direct"], copies["selfhost"])
        return copies["selfhost"]

    def test_all_targets_ranks_masks_and_complete_original_witness_derivation(self):
        rng = random.Random(2601228)
        rows = []
        for target, rank, mask in itertools.product(range(5), (1, 2), range(1, 8)):
            coefficients = [rng.randint(-30000, 30000) for _ in range(COEFFICIENTS)]
            factors = [rng.randint(-4, 4) for _ in range(260 * rank)]
            rows.append(packet(self.family, [(target, rank, factors)], coefficients=coefficients,
                               parent_mask=8-mask, mask=mask, round_number=(1 << 64)-1))
        for targets in itertools.combinations(range(5), 3):
            rows.append(packet(self.family, [operation(t, row=t % 3, column=256-t, a=-7, b=3)
                                            for t in targets], mask=1))
        for first, second in itertools.combinations(range(5), 2):
            for ranks in ((1, 2), (2, 1)):
                rows.append(packet(self.family, [operation(first, ranks[0], a=-13),
                                                 operation(second, ranks[1], b=11)]))
        self.compare(rows, statuses=[0] * len(rows))

    def test_graph_only_transitions_and_semantic_noop_refusals(self):
        rows = [packet(self.family, [], parent_mask=p, mask=m)
                for p, m in itertools.product(range(1, 8), repeat=2)]
        codes = [34 if p == m else 0 for p, m in itertools.product(range(1, 8), repeat=2)]
        rows.extend([packet(self.family, [operation(0, a=0)], mask=1),
                     packet(self.family, [operation(0), operation(1, a=0)]),
                     packet(self.family, [operation(0, a=0), operation(1, a=32767, b=32767)])])
        codes.extend([33, 33, 33])
        # Rank-two factors can be nonzero while their complete BA is zero.
        cancel = [7, -7, 11, -11, 13, -13] + [3] * 514
        rows.append(packet(self.family, [(4, 2, cancel)], mask=1)); codes.append(33)
        self.compare(rows, statuses=codes)

    def test_signed_delta_model_bounds_late_failures_and_error_order(self):
        rows, codes = [], []
        for delta in (-32767, 32767):
            rows.append(packet(self.family, [operation(4, a=delta, row=2, column=256)])); codes.append(0)
            coefficients = [0] * COEFFICIENTS
            coefficients[-1] = 1 if delta > 0 else -1
            rows.append(packet(self.family, [operation(4, a=delta, row=2, column=256)],
                               coefficients=coefficients)); codes.append(32)
        for a, b in ((-32767, 32767), (32767, 32767), (-16384, 2), (16384, 2)):
            rows.append(packet(self.family, [operation(0), operation(4, a=a, b=b,
                                                                        row=2, column=256)])); codes.append(31)
        # The first changed coefficient reaches its model bound before a later
        # out-of-range delta; the original row-major error order is observable.
        factors = [2, 0, 0] + [1] + [0] * 255 + [32767]
        coefficients = [0] * COEFFICIENTS; coefficients[0] = 32767
        rows.append(packet(self.family, [(0, 1, factors)], coefficients=coefficients)); codes.append(32)
        # A large rank-two product cancels to a representable signed result.
        factors = [32767, -32766, 0, 0, 0, 0] + [32767] * 514
        rows.append(packet(self.family, [(1, 2, factors)])); codes.append(0)
        # The rank-two sum, not each term, is checked against the i16 range.
        factors = [32767, 32767, 0, 0, 0, 0] + [32767] * 514
        rows.append(packet(self.family, [(1, 2, factors)])); codes.append(31)
        self.compare(rows, statuses=codes)

    def test_original_wire_and_model_rejections_precede_all_output_writes(self):
        good = packet(self.family, [operation(0), operation(4)])
        split = len(good) - MODEL_BYTES
        cases = [(changed(good, 0, b"BAD!"), 12),
                 (changed(good, 6, b"\0"), 14), (changed(good, 7, b"\4"), 14),
                 (changed(good, 8, b"\1"), 12), (changed(good, 242, b"\5"), 14),
                 (changed(good, 243, b"\0"), 14), (changed(good, 243, b"\3"), 14),
                 (changed(good, 244, b"\0\x80"), 13),
                 (changed(good, 764, b"\0"), 13),
                 (changed(good, split, b"X"), 22),
                 (changed(good, split+6, bytes([good[split+6] ^ 1])), 23),
                 (changed(good, split+38, b"\1"), 23),
                 (changed(good, split+46, b"\0"), 24),
                 (changed(good, split+47, b"\1"), 23),
                 (changed(good, len(good)-2, b"\0\x80"), 25),
                 (changed(changed(good, split+46, b"\0"), len(good)-2, b"\0\x80"), 24)]
        # Deferred factor canonicality must not hide a later truncated body.
        cases.extend([(good[:-1], 11), (good+b"x", 11),
                      (changed(good, 244, b"\0\x80")[:-1], 11),
                      (packet(self.family, [operation(0, 2), operation(4, 2)]), 100)])
        self.compare([x[0] for x in cases], statuses=[x[1] for x in cases])

    def test_empty_scratch_exact_output_size_and_no_partial_publication(self):
        valid = packet(self.family, [operation(4, a=-7, row=2, column=256)], mask=3)
        [(code, digest)] = self.original([valid])
        self.assertEqual(code, 0)
        controls = [valid, valid, b"", valid[:7999]]
        self.compare(controls, output_sizes=[MODEL_BYTES-1, MODEL_BYTES, 3, MODEL_BYTES],
                     original=[(102, b""), (0, digest), (100, b""), (100, b"")])
        for mode, module in self.modules.items():
            with self.subTest(backend=mode):
                got = module.call("f0", [valid, MARK * MODEL_BYTES, b""]).require_returned()
                self.assertEqual((got.value, got.arguments[0], got.arguments[2]), (0, valid, b""))
                self.assertEqual(model_id(got.arguments[1]), digest)

    def test_candidate_bytes_chain_into_existing_native_ilm3_codec(self):
        raw = packet(self.family, [operation(1, 2, a=-17, row=2, column=256),
                                   operation(4, a=11, row=0, column=1)], mask=5)
        result = self.original([raw])
        [candidate] = self.compare([raw], original=result)
        codec = ROOT / "hia/src/state/integer_model_codec.hepta"
        source = b"IML1\3\1\0\0" + self.family + candidate
        for mode in ("direct", "selfhost"):
            with NativeModule(codec, backend=mode, byte_exports=("f0",)) as module:
                got = module.call("f0", [source, MARK*(MODEL_BYTES+32), b"\xe4"*9014]).require_returned()
                self.assertEqual(got.value, 0)
                self.assertEqual(got.arguments[1], result[0][1]+candidate)

    def test_opaque_authority_fields_do_not_become_numeric_admission_checks(self):
        valid = packet(self.family, [operation(3, a=-19, b=7)], mask=3)
        rows = [valid]
        # These fields are deliberately outside this numeric component. The
        # full original producer independently chooses/binds them from State.
        for offset in (42, 74, 106, 138, 170, 202):
            rows.append(changed(valid, offset, b"\x76" * 32))
        rows.append(changed(valid, 234, struct.pack("<Q", (1 << 64)-1)))
        observed = self.original(rows)
        self.assertEqual(observed, [observed[0]] * len(rows))
        self.assertEqual(observed[0][0], 0)
        candidates = self.compare(rows, original=observed)
        self.assertEqual(candidates, [candidates[0]] * len(rows))
