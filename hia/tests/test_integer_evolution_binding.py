"""Actual original producer versus HIA recomputed model and context value bindings."""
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
from hia.tests.test_integer_evolution_derive import (
    COEFFICIENTS, MODEL_BYTES, model_id, operation, original_sources, packet, sha,
)
from hia.tests.test_integer_model_codec import changed
from hia.tests.test_verification_profile_registry import ROOT

SOURCE = ROOT / "hia/src/state/integer_evolution_binding.hepta"
REFERENCE = Path(__file__).with_name("rust_integer_evolution_binding_reference.rs")
OUTPUT, WORK = 7886, 9200
MARK, FILL = b"\xa5", b"\x49"


def source_snapshot():
    return {**original_sources(), REFERENCE.relative_to(ROOT).as_posix(): sha(REFERENCE.read_bytes())}


def build_reference(work):
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.run(["rustc", "-vV"], capture_output=True, check=True,
                             text=True, timeout=10).stdout
    if version.split()[:2] != ["rustc", pin]:
        raise ValueError("full original M06 binding reference requires pinned Rust")
    before = source_snapshot()
    command = ["cargo", "build", "--offline", "--locked", "--lib", "-p", "trnm-mvcc-fee",
               "--manifest-path", str(ROOT / "trillionnium/Cargo.toml"), "--message-format=json"]
    run = subprocess.run(command, capture_output=True, check=True, timeout=180, cwd=ROOT)
    wanted, artifacts = {"trnm_mvcc_fee", "trnm_protocol", "serde_json", "hex"}, {}
    for row in map(json.loads, run.stdout.splitlines()):
        if row.get("reason") != "compiler-artifact" or row["target"]["name"] not in wanted:
            continue
        matches = [Path(path) for path in row["filenames"] if path.endswith(".rlib")]
        if matches:
            [artifact] = matches
            artifacts[row["target"]["name"]] = artifact
    if set(artifacts) != wanted or source_snapshot() != before:
        raise ValueError("original source graph changed or a complete library is missing")
    directories = {path.parent for path in artifacts.values()}
    search = [part for path in sorted(directories) for part in ("-L", f"dependency={path}")]
    flags = [part for name, path in sorted(artifacts.items()) for part in ("--extern", f"{name}={path}")]
    binary = work / "original-evolution-binding"
    subprocess.run(["rustc", "--edition=2024", "-Dwarnings", *search, *flags,
                    str(REFERENCE), "-o", str(binary)], check=True, timeout=45)
    if source_snapshot() != before:
        raise ValueError("original source changed while linking the binding reference")
    return binary, dict(rustc=version, sources=before, cargo_stdout_sha256=sha(run.stdout),
                        cargo_stderr_sha256=sha(run.stderr), executable_sha256=sha(binary.read_bytes()),
                        libraries={name: sha(path.read_bytes()) for name, path in artifacts.items()},
                        complete_original_m06_build=True, source_overlay=False, runs=[])


class IntegerEvolutionBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-evolution-bind-")))
        cls.reference, cls.proof = build_reference(work)
        cls.context = subprocess.run([cls.reference, "--context"], capture_output=True,
                                     check=True, timeout=30).stdout
        if len(cls.context) != 168 or cls.context[:8] != b"EVCB0001":
            raise ValueError("the real original context is not the declared local value profile")
        cls.family = cls.context[72:104]
        cls.modules = {mode: cls.enterClassContext(NativeModule(
            SOURCE, backend=mode, byte_exports=("f0",))) for mode in ("direct", "selfhost")}
        if len({mod.artifact_sha256 for mod in cls.modules.values()}) != 2:
            raise ValueError("both independently emitted HIA images are required")
        cls.proof["native"] = {k: v.artifact_sha256 for k, v in cls.modules.items()}

    @classmethod
    def tearDownClass(cls):
        if source_snapshot() != cls.proof["sources"]:
            raise ValueError("the original source graph changed during native comparisons")
        encoded = json.dumps(cls.proof, sort_keys=True)
        print(json.dumps(dict(original_cases=sum(r["count"] for r in cls.proof["runs"]),
                              native=cls.proof["native"], source_count=len(cls.proof["sources"]),
                              proof_sha256=sha(encoded.encode()), source_overlay=False,
                              complete_original_m06_build=True), sort_keys=True), flush=True)
        if destination := os.environ.get("HIA_INTEGER_EVOLUTION_BINDING_PROOF"):
            Path(destination).write_text(encoded+"\n")

    def base(self, operations, *, context=None, **kwargs):
        return packet(self.family, operations, **kwargs) + (self.context if context is None else context)

    def reference_cases(self, raws, *, check):
        request = b"".join(bytes([int(check)]) + struct.pack("<I", len(raw)) + raw for raw in raws)
        run = subprocess.run([self.reference], input=request, check=True,
                             capture_output=True, timeout=60)
        self.assertEqual(run.stderr, b"")
        rest, observed = run.stdout, []
        for raw in raws:
            self.assertTrue(rest)
            code, rest = rest[0], rest[1:]
            if code:
                observed.append((code, b"", b""))
            else:
                n = struct.unpack_from("<I", rest)[0]
                self.assertEqual(n, len(raw)-MODEL_BYTES-168)
                witness, identities = rest[4:4+n], rest[4+n:4+n+128]
                self.assertEqual((len(witness), len(identities)), (n, 128))
                observed.append((0, witness+raw[n:], identities))
                rest = rest[4+n+128:]
        self.assertEqual(rest, b"")
        self.proof["runs"].append(dict(mode="check" if check else "produce", count=len(raws),
                                       request_sha256=sha(request), stdout_sha256=sha(run.stdout)))
        return observed

    def produced(self, raws):
        result = self.reference_cases(raws, check=False)
        self.assertEqual([x[0] for x in result], [0]*len(raws))
        return [x[1] for x in result], result

    def compare(self, raws, *, expected=None, codes=None, capacities=None):
        expected = self.reference_cases(raws, check=True) if expected is None else expected
        if codes is not None:
            self.assertEqual([x[0] for x in expected], codes)
        capacities = [(OUTPUT+11, WORK+13)]*len(raws) if capacities is None else capacities
        calls = [("f0", [raw, MARK*n, FILL*w])
                 for raw, (n, w) in zip(raws, capacities, strict=True)]
        observations = {}
        for mode, module in self.modules.items():
            observations[mode] = []
            for start in range(0, len(calls), 8):
                batch = calls[start:start+8]
                wanted = expected[start:start+8]
                for offset, (result, (_, args), (code, _, identities)) in enumerate(zip(
                        module.call_many(batch, timeout=60), batch, wanted, strict=True)):
                    with self.subTest(backend=mode, index=start+offset):
                        result.require_returned()
                        self.assertEqual(result.value, code)
                        self.assertEqual(result.arguments[0], args[0])
                        self.assertEqual(result.arguments[2][WORK:], args[2][WORK:])
                        if code:
                            self.assertEqual(result.arguments[1], args[1])
                            observations[mode].append(b"")
                        else:
                            output = result.arguments[1][:OUTPUT]
                            self.assertEqual(result.arguments[1][OUTPUT:], args[1][OUTPUT:])
                            self.assertEqual(output[:128], identities)
                            self.assertEqual(model_id(output[128:]), identities[32:64])
                            observations[mode].append(output)
        self.assertEqual(observations["direct"], observations["selfhost"])
        return observations["selfhost"]

    def test_full_original_producer_for_every_target_rank_and_maximum_operation_budget(self):
        rng = random.Random(2601229)
        source = []
        for target, rank, mask in itertools.product(range(5), (1, 2), (1, 7)):
            coefficients = [rng.randint(-20000, 20000) for _ in range(COEFFICIENTS)]
            factors = [rng.randint(-4, 4) for _ in range(260*rank)]
            source.append(self.base([(target, rank, factors)], coefficients=coefficients,
                                    mask=mask, parent_mask=4, round_number=(1 << 64)-1))
        source += [self.base([operation(0, 2, a=-3), operation(4, b=7)], mask=2),
                   self.base([operation(0), operation(2, a=-11), operation(4, b=13)], mask=6),
                   self.base([], parent_mask=7, mask=1, round_number=0)]
        valid, _ = self.produced(source)
        self.compare(valid, codes=[0]*len(valid))

    def test_equivalent_factor_bases_ranks_and_allocation_roots_keep_normalized_identity(self):
        rank_two = [2, 0, 0, 0, 0, 0] + [3] + [0]*256 + [17]*257
        source = [self.base([operation(0, a=3, b=2)]),
                  self.base([operation(0, a=6)]),
                  self.base([(0, 2, rank_two)])]
        source += [changed(source[0], 202, b"\x99"*32)]
        valid, expected = self.produced(source)
        self.assertEqual([e[2] for e in expected], [expected[0][2]]*len(expected))
        output = self.compare(valid, codes=[0]*len(valid))
        self.assertEqual(output, [output[0]]*len(output))

    def test_sender_round_network_and_parameter_domains_bind_their_original_fields(self):
        first = self.base([operation(3, 2, a=-17, row=2, column=256)], round_number=7)
        source = [first]
        # Different supplied domains are valid value fixtures. The complete
        # original producer receives exactly the corresponding context values.
        for offset in (8, 40, 136):
            source.append(first[:-168] + changed(self.context, offset, bytes([offset])*32))
        source += [changed(first, 234, struct.pack("<Q", 0)),
                   changed(first, 234, struct.pack("<Q", (1 << 64)-1))]
        valid, expected = self.produced(source)
        identities = [row[2] for row in expected]
        self.assertEqual([value[:64] for value in identities], [identities[0][:64]]*len(identities))
        self.assertEqual(identities[3][64:96], identities[0][64:96])
        self.assertNotEqual(identities[3][96:], identities[0][96:])
        for index in (1, 2, 4, 5):
            self.assertNotEqual(identities[index][64:96], identities[0][64:96])
            self.assertNotEqual(identities[index][96:], identities[0][96:])
        self.compare(valid, codes=[0]*len(valid))

    def test_every_declared_identity_byte_is_compared_with_actual_native_computation(self):
        [valid], _ = self.produced([self.base([operation(0, a=19), operation(4, 2, a=-7)])])
        cases, codes = [], []
        for field, code in ((74, 41), (106, 42), (138, 42), (170, 42)):
            for index in range(32):
                at = field+index
                cases.append(changed(valid, at, bytes([valid[at] ^ 1])))
                codes.append(code)
        self.compare(cases, codes=codes)

    def test_parent_and_context_tampering_cannot_reuse_old_computed_identities(self):
        [valid], _ = self.produced([self.base([operation(1, a=3)], mask=4)])
        parent_at, context_at = len(valid)-7926, len(valid)-168
        cases = [(changed(valid, 10, bytes([valid[10] ^ 1])), 40),
                 (changed(valid, 42, b"\x55"*32), 41),
                 (changed(valid, parent_at+6, b"\x11"*32), 23),
                 (changed(valid, parent_at+48, b"\x01\0"), 41),
                 (changed(valid, parent_at+7756, b"\xff\x7f"), 41),
                 (changed(valid, context_at, b"BAD!"), 100),
                 (changed(valid, context_at+8, b"\x87"*32), 42),
                 (changed(valid, context_at+40, b"\x95"*32), 42),
                 (changed(valid, context_at+72, b"\x51"*32), 40),
                 (changed(valid, context_at+104, b"\x17"*32), 41),
                 (changed(valid, context_at+136, b"\x13"*32), 42),
                 (changed(valid, 234, struct.pack("<Q", 2)), 42)]
        self.compare([r[0] for r in cases], codes=[r[1] for r in cases])

    def test_a_new_consistent_parent_and_context_is_another_value_not_owner_authority(self):
        operations = [operation(2, a=-13)]
        first = self.base(operations)
        coefficients = [0]*COEFFICIENTS
        coefficients[0], coefficients[-1] = 257, -257
        context = changed(self.context, 104, b"\x71"*32)
        second = self.base(operations, coefficients=coefficients, context=context)
        valid, expected = self.produced([first, second])
        self.assertNotEqual(expected[0][2][:32], expected[1][2][:32])
        self.assertNotEqual(expected[0][2][32:], expected[1][2][32:])
        self.compare(valid, codes=[0, 0])

    def test_parent_binding_precedes_numeric_failure_and_computed_binding_follows_it(self):
        arithmetic = self.base([operation(0, a=32767, b=32767)])
        parent_at, context_at = len(arithmetic)-7926, len(arithmetic)-168
        actual_parent = model_id(arithmetic[parent_at:context_at])
        anchored = changed(arithmetic, 74, actual_parent)
        zero = self.base([operation(0, a=0)], mask=1)
        zero_parent_at = len(zero)-7926
        zero = changed(zero, 74, model_id(zero[zero_parent_at:-168]))
        no_change = self.base([])
        no_change = changed(no_change, 74, model_id(no_change[242:-168]))
        cases = [(arithmetic, 41), (anchored, 31), (zero, 33), (no_change, 34),
                 (changed(anchored, parent_at, b"X"), 22),
                 (changed(changed(anchored, 10, b"\0"*32), 0, b"X"), 12)]
        self.compare([r[0] for r in cases], codes=[r[1] for r in cases])

    def test_exact_capacities_suffix_canaries_and_refusal_output_atomicity(self):
        [valid], [expected] = self.produced([self.base([operation(4, a=-19)], mask=3)])
        cases = [valid, valid, valid, b"", valid[:8167], valid+b"x"]
        wanted = [(102, b"", b""), (102, b"", b""), expected,
                  (100, b"", b""), (100, b"", b""), (100, b"", b"")]
        sizes = [(OUTPUT-1, WORK), (OUTPUT, WORK-1), (OUTPUT, WORK),
                 (3, WORK+5), (OUTPUT, WORK), (OUTPUT, WORK)]
        self.compare(cases, expected=wanted, capacities=sizes)
        for mode, module in self.modules.items():
            for output_size, scratch_size in sizes[:2]:
                with self.subTest(backend=mode, out=output_size, scratch=scratch_size):
                    args = [valid, MARK*output_size, FILL*scratch_size]
                    result = module.call("f0", args).require_returned()
                    self.assertEqual((result.value, result.arguments), (102, args))

    def test_real_numeric_result_is_shared_with_the_prior_native_derivation(self):
        [valid], _ = self.produced([self.base([operation(1, 2, a=27, row=2, column=256),
                                              operation(4, a=-11, row=1, column=19)], mask=2)])
        [bound] = self.compare([valid], codes=[0])
        source = ROOT / "hia/src/state/integer_evolution_derive.hepta"
        for mode in ("direct", "selfhost"):
            with NativeModule(source, backend=mode, byte_exports=("f0",)) as module:
                got = module.call("f0", [valid[:-168], MARK*MODEL_BYTES, b""]).require_returned()
                self.assertEqual((got.value, got.arguments[1]), (0, bound[128:]))
