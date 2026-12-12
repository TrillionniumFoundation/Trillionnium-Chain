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
    COEFFICIENTS, operation, original_sources, sha,
)
from hia.tests.test_integer_model_codec import canonical, changed, values
from hia.tests.test_verification_profile_registry import ROOT

SOURCE = ROOT / "hia/src/state/integer_factor_binding.hepta"
REFERENCE = Path(__file__).with_name("rust_integer_factor_binding_reference.rs")
MODEL_BYTES, OUTPUT, WORK = 7756, 9426, 40000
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
    binary = work / "original-factor-binding"
    subprocess.run(["rustc", "--edition=2024", "-Dwarnings", *search, *flags,
                    str(REFERENCE), "-o", str(binary)], check=True, timeout=45)
    if source_snapshot() != before:
        raise ValueError("original source changed while linking the binding reference")
    return binary, dict(rustc=version, sources=before, cargo_stdout_sha256=sha(run.stdout),
                        cargo_stderr_sha256=sha(run.stderr), executable_sha256=sha(binary.read_bytes()),
                        libraries={name: sha(path.read_bytes()) for name, path in artifacts.items()},
                        complete_original_m06_build=True, actual_original_admit=True, source_overlay=False, runs=[])


class IntegerFactorBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-factor-bind-")))
        cls.reference, cls.proof = build_reference(work)
        cls.context = subprocess.run([cls.reference, "--context"], capture_output=True,
                                     check=True, timeout=30).stdout
        if len(cls.context) != 168 or cls.context[:8] != b"FDCB0001":
            raise ValueError("the real original context is not the declared local value profile")
        cls.family = cls.context[72:104]
        cls.modules = {mode: cls.enterClassContext(NativeModule(
            SOURCE, backend=mode, byte_exports=("f0",))) for mode in ("direct", "selfhost")}
        if len({mod.artifact_sha256 for mod in cls.modules.values()}) != 2:
            raise ValueError("both independently emitted HIA images are required")
        cls.proof["native"] = {k: v.artifact_sha256 for k, v in cls.modules.items()}
        cls.proof["native_receipts"] = {k: v.receipt for k, v in cls.modules.items()}
        cls.proof["native_calls"] = {k: 0 for k in cls.modules}
        cls.proof["native_source_inputs"] = {
            k: v.receipt["chain_migration"]["inputs"] for k, v in cls.modules.items()
        }

    @classmethod
    def tearDownClass(cls):
        if source_snapshot() != cls.proof["sources"]:
            raise ValueError("the original source graph changed during native comparisons")
        encoded = json.dumps(cls.proof, sort_keys=True)
        print(json.dumps(dict(original_cases=sum(r["count"] for r in cls.proof["runs"]),
                              native=cls.proof["native"], source_count=len(cls.proof["sources"]),
                              native_calls=cls.proof["native_calls"],
                              proof_sha256=sha(encoded.encode()), source_overlay=False,
                              complete_original_m06_build=True, actual_original_admit=True), sort_keys=True), flush=True)
        if destination := os.environ.get("HIA_INTEGER_FACTOR_BINDING_PROOF"):
            Path(destination).write_text(encoded+"\n")

    def base(self, slot=0, rank=1, *, factors=None, coefficients=None, context=None, round_number=1):
        factors = operation(slot, rank)[2] if factors is None else factors
        coefficients = [0]*COEFFICIENTS if coefficients is None else coefficients
        header = (b"ILF2\x02\0" + bytes([rank, slot]) + b"\0\x04" + self.family +
                  b"\x2a"*32 + b"\x35"*160 + struct.pack("<Q", round_number))
        return header + values(factors) + canonical(2, self.family, values(coefficients)) + (
            self.context if context is None else context)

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
                witness, identities = rest[4:4+n], rest[4+n:4+n+OUTPUT]
                self.assertEqual((len(witness), len(identities)), (n, OUTPUT))
                observed.append((0, witness+raw[n:], identities))
                rest = rest[4+n+OUTPUT:]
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
                actual = module.call_many(batch, timeout=60)
                self.proof["native_calls"][mode] += len(actual)
                for offset, (result, (_, args), (code, _, identities)) in enumerate(zip(
                        actual, batch, wanted, strict=True)):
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
                            self.assertEqual(output, identities)
                            observations[mode].append(output)
        self.assertEqual(observations["direct"], observations["selfhost"])
        return observations["selfhost"]

    def test_full_original_admit_every_slot_rank_and_signed_parent(self):
        rng = random.Random(22601229)
        source = []
        for slot, rank, round_number in itertools.product(range(3), (1, 2), (0, (1 << 64)-1)):
            coefficients = [rng.randint(-20000, 20000) for _ in range(COEFFICIENTS)]
            factors = [rng.randint(-4, 4) for _ in range(260*rank)]
            source.append(self.base(slot, rank, factors=factors, coefficients=coefficients,
                                    round_number=round_number))
        valid, expected = self.produced(source)
        output = self.compare(valid, codes=[0]*len(valid))
        self.assertEqual(output, [row[2] for row in expected])

    def test_factor_bases_rank_and_sender_preserve_the_normal_function_identity(self):
        first = self.base(factors=operation(0, a=3, b=2)[2])
        second = self.base(factors=operation(0, a=6)[2])
        rank_two = [2, 0, 0, 0, 0, 0] + [3] + [0]*256 + [17]*257
        third = self.base(rank=2, factors=rank_two)
        fourth = first[:-168] + changed(self.context, 136, b"\x62"*32)
        valid, expected = self.produced([first, second, third, fourth])
        outputs = [item[2] for item in expected]
        self.assertEqual(outputs[:3], [outputs[0]]*3)
        self.assertEqual(outputs[3][:96], outputs[0][:96])
        self.assertNotEqual(outputs[3][96:128], outputs[0][96:128])
        self.assertEqual(outputs[3][128:], outputs[0][128:])
        self.compare(valid, codes=[0]*len(valid))

    def test_components_root_is_bound_in_original_v2_contribution(self):
        first = self.base(2, 2, factors=operation(2, 2, a=-17, row=2, column=256)[2])
        second = changed(first, 202, b"\x97"*32)
        valid, expected = self.produced([first, second])
        self.assertEqual(expected[0][2][:96], expected[1][2][:96])
        self.assertNotEqual(expected[0][2][96:128], expected[1][2][96:128])
        self.assertEqual(expected[0][2][128:], expected[1][2][128:])
        self.compare(valid, codes=[0, 0])
        self.compare([changed(valid[0], 202, b"\x97"*32)], codes=[42])

    def test_network_parameters_round_and_slot_bind_original_domains(self):
        first = self.base(0, factors=operation(0, a=19)[2], round_number=7)
        source = [first]
        for offset in (8, 40):
            source.append(first[:-168] + changed(self.context, offset, bytes([offset])*32))
        source.extend([changed(first, 234, struct.pack("<Q", 0)),
                       changed(first, 234, struct.pack("<Q", (1 << 64)-1)),
                       changed(first, 7, b"\x02")])
        valid, expected = self.produced(source)
        outputs = [row[2] for row in expected]
        for index in (1, 2, 3, 4):
            self.assertEqual(outputs[index][:64], outputs[0][:64])
            self.assertEqual(outputs[index][128:], outputs[0][128:])
        for value in outputs[1:]:
            self.assertNotEqual(value[64:96], outputs[0][64:96])
            self.assertNotEqual(value[96:128], outputs[0][96:128])
        self.assertNotEqual(outputs[5][32:64], outputs[0][32:64])
        self.assertEqual(outputs[5][128:1670], outputs[0][128:1670])
        self.compare(valid, codes=[0]*len(valid))

    def test_every_declared_identity_byte_requires_actual_computation(self):
        [valid], _ = self.produced([self.base(2, 2, factors=operation(2, 2, a=-7)[2])])
        cases, codes = [], []
        for field, code in ((74, 41), (106, 42), (138, 42), (170, 42)):
            for index in range(32):
                at = field+index
                cases.append(changed(valid, at, bytes([valid[at] ^ 1])))
                codes.append(code)
        self.compare(cases, codes=codes)

    def test_large_intermediate_cancellation_and_exact_model_limits(self):
        factors = [32767, 32767, 0, 0, 0, 0] + [32767] + [0]*256 + [-32767] + [0]*256
        factors[-1] = 1
        source = [self.base(rank=2, factors=factors)]
        for value in (-32767, 32767):
            source.append(self.base(2, factors=operation(2, a=value, row=2, column=256)[2]))
        valid, _ = self.produced(source)
        outputs = self.compare(valid, codes=[0]*len(valid))
        self.assertEqual(struct.unpack_from("<h", outputs[0], 128)[0], 0)
        self.assertEqual(struct.unpack_from("<h", outputs[0], 128+2*256)[0], 32767)
        for value, result in zip((-32767, 32767), outputs[1:], strict=True):
            self.assertEqual(struct.unpack_from("<h", result, OUTPUT-2)[0], value)

    def test_original_numeric_error_order_and_late_output_atomicity(self):
        [valid], _ = self.produced([self.base()])
        # Restore valid parent/context bindings while deliberately leaving the
        # now-stale computed candidate/update/contribution identities in place.
        overflow = changed(valid, 242, values(operation(0, a=32767, b=32767)[2]))
        noop = changed(valid, 242, bytes(520))
        model_parent = [0]*COEFFICIENTS
        model_parent[2*771] = 32767
        [near_limit], _ = self.produced([self.base(factors=operation(0, a=-1)[2],
                                                 coefficients=model_parent)])
        model_error = changed(near_limit, 242, values(operation(0, a=1)[2]))
        bad_parent = changed(overflow, 74, b"\0"*32)
        late_factors = operation(0, a=32767, b=2, row=2, column=256)[2]
        late = changed(valid, 242, values(late_factors))
        self.compare([bad_parent, overflow, noop, model_error, late], codes=[41, 31, 33, 32, 31])

    def test_canonical_witness_parent_and_context_refusals(self):
        [valid], _ = self.produced([self.base(1, 2, factors=operation(1, 2, a=13)[2])])
        parent_at, context_at = len(valid)-7924, len(valid)-168
        cases = [(changed(valid, 0, b"X"), 12),
                 (changed(valid, 6, b"\0"), 14),
                 (changed(valid, 7, b"\x03"), 14),
                 (changed(valid, 242, b"\0\x80"), 13),
                 (changed(valid, 10, b"\0"*32), 40),
                 (changed(valid, 42, b"\0"*32), 41),
                 (changed(valid, parent_at, b"X"), 22),
                 (changed(valid, parent_at+6, b"\0"*32), 23),
                 (changed(valid, parent_at+46, b"\0\x80"), 25),
                 (changed(valid, parent_at+46, b"\x01\0"), 41),
                 (changed(valid, context_at, b"BAD!"), 100),
                 (changed(valid, context_at+8, b"\x99"*32), 42),
                 (changed(valid, context_at+40, b"\x87"*32), 42),
                 (changed(valid, context_at+72, b"\0"*32), 40),
                 (changed(valid, context_at+104, b"\0"*32), 41),
                 (changed(valid, context_at+136, b"\0"*32), 42)]
        self.compare([row[0] for row in cases], codes=[row[1] for row in cases])

    def test_replacing_all_parent_and_context_values_does_not_establish_state_authority(self):
        first = self.base()
        coefficients = [0]*COEFFICIENTS
        coefficients[0], coefficients[-1] = 257, -257
        context = changed(self.context, 104, b"\x71"*32)
        second = self.base(coefficients=coefficients, context=context)
        valid, expected = self.produced([first, second])
        self.assertNotEqual(expected[0][2][:32], expected[1][2][:32])
        self.assertNotEqual(expected[0][2][32:128], expected[1][2][32:128])
        self.compare(valid, codes=[0, 0])

    def test_exact_capacities_private_framing_and_suffix_canaries(self):
        [valid], [expected] = self.produced([self.base(2, factors=operation(2, a=-19)[2])])
        cases = [valid, valid, valid, b"", valid[:8685], valid+b"x"]
        wanted = [(102, b"", b""), (102, b"", b""), expected,
                  (100, b"", b""), (100, b"", b""), (100, b"", b"")]
        sizes = [(OUTPUT-1, WORK), (OUTPUT, WORK-1), (OUTPUT, WORK),
                 (3, WORK+5), (OUTPUT, WORK), (OUTPUT, WORK)]
        self.compare(cases, expected=wanted, capacities=sizes)
        for mode, module in self.modules.items():
            for output_size, scratch_size in sizes[:2]:
                with self.subTest(backend=mode, output=output_size, scratch=scratch_size):
                    args = [valid, MARK*output_size, FILL*scratch_size]
                    result = module.call("f0", args).require_returned()
                    self.proof["native_calls"][mode] += 1
                    self.assertEqual((result.value, result.arguments), (102, args))
