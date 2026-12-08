"""Complete original CCH1/PQ API versus one private native process."""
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

from hia.tools.toolchain import HIA_ROOT

ROOT = HIA_ROOT.parent
REFERENCE = Path(__file__).with_name("rust_pq_content_checked_reference.rs")
RECORD = 1536
MAX_INPUT = 2 << 20
U64 = struct.Struct("<Q")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def original_sources():
    paths = [ROOT / "rust-toolchain.toml", ROOT / "trillionnium/Cargo.toml", ROOT / "trillionnium/Cargo.lock"]
    for name in ("trnm-crypto-primitives", "trnm-protocol", "trnm-types"):
        paths += list((ROOT / "trillionnium/crates" / name).rglob("*.rs"))
        paths.append(ROOT / "trillionnium/crates" / name / "Cargo.toml")
    paths += list((ROOT / "config/pon").glob("*.json"))
    return {**{path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in paths},
            "reference_adapter": sha(REFERENCE.read_bytes())}


def build_reference(directory):
    before = original_sources()
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    compiler = subprocess.run(["rustc", "-vV"], check=True, capture_output=True, text=True, timeout=10).stdout
    if compiler.split()[:2] != ["rustc", pin]:
        raise ValueError("Full original reference requires the pinned Rust compiler")
    manifest = ROOT / "trillionnium/Cargo.toml"
    metadata = subprocess.run(["cargo", "metadata", "--offline", "--locked", "--format-version=1",
                               "--filter-platform", "x86_64-unknown-linux-gnu", "--manifest-path", str(manifest)],
                              cwd=ROOT, capture_output=True, check=True, text=True, timeout=30)
    graph = json.loads(metadata.stdout)
    package, = [row for row in graph["packages"] if Path(row["manifest_path"]) ==
                ROOT / "trillionnium/crates/trnm-crypto-primitives/Cargo.toml"]
    node, = [row for row in graph["resolve"]["nodes"] if row["id"] == package["id"]]
    needed = {row["name"]: row["pkg"] for row in node["deps"] if row["name"] in {"trnm_protocol", "zeroize"}}
    needed["trnm_crypto_primitives"] = package["id"]
    build = subprocess.run(["cargo", "build", "--offline", "--locked", "--lib", "-p", "trnm-crypto-primitives",
                            "--manifest-path", str(manifest), "--message-format=json"],
                           cwd=ROOT, check=True, capture_output=True, timeout=240)
    artifacts = {}
    for row in map(json.loads, build.stdout.splitlines()):
        name = row.get("target", {}).get("name")
        if row.get("reason") == "compiler-artifact" and name in needed and row["package_id"] == needed[name]:
            artifacts.setdefault(name, set()).update(path for path in row["filenames"] if path.endswith(".rlib"))
    if set(artifacts) != set(needed) or any(len(value) != 1 for value in artifacts.values()):
        raise ValueError("Original Cargo dependency identities were missing or ambiguous")
    libraries = {name: Path(next(iter(value))).resolve(strict=True) for name, value in artifacts.items()}
    binary = directory / "pq-content-original"
    command = ["rustc", "--edition=2021", "-Dwarnings"]
    for dependency in sorted({path.parent for path in libraries.values()}):
        command += ["-L", "dependency=" + str(dependency)]
    for name, path in sorted(libraries.items()):
        command += ["--extern", name + "=" + str(path)]
    command += [str(REFERENCE), "-o", str(binary)]
    compiled = subprocess.run(command, cwd=ROOT, check=True, capture_output=True, timeout=45)
    if original_sources() != before:
        raise ValueError("Original source changed during complete crate compilation")
    return binary, {"rustc": compiler, "sources": before, "source_overlay": False,
                    "cargo_stdout_sha256": sha(build.stdout), "cargo_stderr_sha256": sha(build.stderr),
                    "rustc_stdout_sha256": sha(compiled.stdout), "rustc_stderr_sha256": sha(compiled.stderr),
                    "libraries": {name: sha(path.read_bytes()) for name, path in libraries.items()},
                    "binary_sha256": sha(binary.read_bytes())}


def change(raw, at, replacement):
    return raw[:at] + replacement + raw[at + len(replacement):]


def split(raw):
    end = 176 + U64.unpack_from(raw, 16)[0]
    header, keys, rows = raw[:176], raw[176:end], []
    at = end
    for _ in range(U64.unpack_from(raw, 24)[0]):
        e, w, n = struct.unpack_from("<QQQ", raw, at)
        row = {"context": raw[at+24:at+165], "claim": raw[at+165:at+378]}
        at += 378
        for name, count in (("expected", e), ("wire", w), ("content", n)):
            row[name] = raw[at:at+count]
            at += count
        rows.append(row)
    assert at == len(raw)
    return header, keys, rows


def batch(base, rows, *, reads=None, read_bytes=None, keys=None, header=None):
    h, k, _ = split(base)
    h = bytearray(h if header is None else header)
    k = k if keys is None else keys
    U64.pack_into(h, 16, len(k))
    U64.pack_into(h, 24, len(rows))
    if reads is not None:
        U64.pack_into(h, 32, reads)
    if read_bytes is not None:
        U64.pack_into(h, 40, read_bytes)
    out = bytes(h) + k
    for row in rows:
        out += struct.pack("<QQQ", len(row["expected"]), len(row["wire"]), len(row["content"]))
        out += b"".join(row[key] for key in ("context", "claim", "expected", "wire", "content"))
    return out


def statuses(raw):
    assert raw[:8] == b"PCRES001"
    count, global_code, global_detail = struct.unpack_from("<QQQ", raw, 8)
    assert len(raw) == 32 + count * RECORD
    if global_code:
        return [(global_code, global_detail)]
    return [struct.unpack_from("<QQ", raw, 32 + index * RECORD) for index in range(count)]


class PqContentCheckedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.platform.pq_content_checked.build import build
        subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=ROOT,
                       check=True, capture_output=True, timeout=20)
        cls.work = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="trnm-pq-content-checked-")))
        cls.reference, cls.proof = build_reference(cls.work)
        cls.image, cls.native_proof = build(cls.work / "native")
        cls.cache = {}
        cls.original_batches = cls.original_attempts = cls.native_processes = 0

    @classmethod
    def tearDownClass(cls):
        if original_sources() != cls.proof["sources"]:
            raise ValueError("Original source graph changed during differential execution")
        report = {"original_batches": cls.original_batches, "original_attempts": cls.original_attempts,
                  "native_processes": cls.native_processes, "artifact_sha256": cls.native_proof["artifact_sha256"],
                  "source_count": len(cls.proof["sources"]), "source_overlay": False,
                  "complete_original_crypto_build": True}
        print(json.dumps(report, sort_keys=True), flush=True)
        if path := os.environ.get("HIA_PQ_CONTENT_CHECKED_PROOF"):
            Path(path).write_text(json.dumps({"observation": report, "original": cls.proof,
                                            "native": cls.native_proof}, sort_keys=True, indent=2) + "\n")

    def fixture(self, algorithm=2, kind=2, signers=1, content=b"complete actual content"):
        key = algorithm, kind, signers, content
        if key not in self.cache:
            run = subprocess.run([self.reference, "--fixture", str(algorithm), str(kind), str(signers)],
                                 input=content, check=True, capture_output=True, timeout=30)
            self.assertEqual(run.stderr, b"")
            self.cache[key] = run.stdout
        return self.cache[key]

    def resign(self, raw):
        run = subprocess.run([self.reference, "--resign"], input=raw, check=True,
                             capture_output=True, timeout=30)
        self.assertEqual(run.stderr, b"")
        return run.stdout

    def compare(self, raw, expected=None):
        self.assertLessEqual(len(raw), MAX_INPUT)
        type(self).original_batches += 1
        type(self).original_attempts += U64.unpack_from(raw, 24)[0]
        original = subprocess.run([self.reference], input=raw, check=True, capture_output=True, timeout=30)
        type(self).native_processes += 1
        native = subprocess.run([self.image], input=raw, check=True, capture_output=True, timeout=30)
        self.assertEqual((original.stderr, native.stderr), (b"", b""))
        if native.stdout != original.stdout:
            mismatch = next((i for i, (a, b) in enumerate(zip(native.stdout, original.stdout)) if a != b),
                            min(len(native.stdout), len(original.stdout)))
            self.fail(f"Native/original output mismatch at byte {mismatch}: "
                      f"native={native.stdout[mismatch:mismatch+32].hex()} "
                      f"original={original.stdout[mismatch:mismatch+32].hex()}")
        observed = statuses(native.stdout)
        if expected is not None:
            self.assertEqual(observed, expected)
        return native.stdout

    def refuse(self, raw, *args):
        type(self).native_processes += 1
        run = subprocess.run([self.image, *args], input=raw, capture_output=True, timeout=30)
        self.assertEqual((run.returncode, run.stdout, run.stderr), (64, b"", b""))

    def test_actual_signatures_all_five_content_kinds_both_algorithms_and_multisigner_order(self):
        for algorithm in (2, 3):
            for kind in range(1, 6):
                for signers in (1, 2, 8):
                    with self.subTest(algorithm=algorithm, kind=kind, signers=signers):
                        self.compare(self.fixture(algorithm, kind, signers), [(0, 0)])

    def test_complete_claim_and_observation_context_bytes_are_bound(self):
        base = self.fixture()
        row = split(base)[2][0]
        for key in ("claim", "context"):
            rows = [row | {key: change(row[key], at, bytes([byte ^ 1]))}
                    for at, byte in enumerate(row[key])]
            for at in range(0, len(rows), 24):
                result = self.compare(batch(base, rows[at:at+24]))
                self.assertTrue(all(code in (1, 5, 6) for code, _ in statuses(result)))
        rows = [row | {"content": value} for value in (b"", b"altered actual content", row["content"] + b"\0")]
        self.compare(batch(base, rows), [(1, 0)] * len(rows))

    def test_genuine_signatures_cannot_override_content_profile_purpose_generation_or_full_record(self):
        for algorithm in (2, 3):
            base = self.fixture(algorithm)
            row = split(base)[2][0]
            malicious = []
            malicious.append(row | {"expected": change(row["expected"], 8, U64.pack(8))})
            malicious.append(row | {"expected": change(row["expected"], 0, struct.pack("<H", 9))})
            short = change(row["expected"][:128], 56, U64.pack(64)) + row["claim"][149:]
            malicious.append(row | {"expected": short})
            for label, kind in ((bytes([77]) * 64, 2), (row["claim"][4:68], 1)):
                context = change(change(row["context"], 4, label), 68, bytes([kind]))
                header = context + len(row["content"]).to_bytes(8, "big")
                claim = header + hashlib.sha512(b"TRNM/CPQ1/FullContent/SHA512/v1\0" + header + row["content"]).digest()
                expected = row["expected"][:128] + claim
                malicious.append(row | {"context": context, "claim": claim, "expected": expected})
            # Rust signs every complete malicious expected message. A copied
            # success byte or an invalid mathematical signature is not the cause.
            raw = self.resign(batch(base, malicious))
            self.compare(raw, [(1, 0)] * len(malicious))

    def test_original_wire_and_signature_errors_follow_successful_content_binding(self):
        base = self.fixture()
        row = split(base)[2][0]
        rows = [row | {"wire": value} for value in (b"", row["wire"][:-1], row["wire"] + b"x")]
        points = (0, 4, 8, 35, 100, len(row["wire"]) - 100, len(row["wire"]) - 1)
        rows += [row | {"wire": change(row["wire"], at, bytes([row["wire"][at] ^ 1]))} for at in points]
        rows += [row | {"expected": change(row["expected"], at, U64.pack(0))} for at in (8, 16, 24)]
        wrong_ids = change(row["expected"], 64, bytes([row["expected"][64] ^ 1]))
        rows.append(row | {"expected": wrong_ids})
        result = self.compare(batch(base, rows))
        self.assertTrue(all(code in (1, 2, 3) for code, _ in statuses(result)))
        self.assertIn((3, 7), statuses(result))
        self.assertIn((2, 12), statuses(result))

    def test_private_cumulative_signature_budget_and_binding_failures_are_never_refunded(self):
        base = self.fixture(content=b"")
        row = split(base)[2][0]
        self.compare(batch(base, [row] * 67), [(0, 0)] * 64 + [(2, 13)] * 3)
        wrong = row | {"content": b"wrong"}
        self.compare(batch(base, [wrong] * 64 + [row, wrong, row]), [(1, 0)] * 64 + [(2, 13)] * 3)
        self.compare(batch(base, [row | {"wire": b"x" * 131073}, row]), [(2, 13), (2, 13)])
        many = self.fixture(3, 4, 8, b"")
        eight = split(many)[2][0]
        self.compare(batch(many, [eight] * 10), [(0, 0)] * 8 + [(2, 13)] * 2)

    def test_read_budget_eof_charge_sticky_failure_and_decode_before_reservation(self):
        base = self.fixture(content=b"abc")
        row = split(base)[2][0]
        self.compare(batch(base, [row], reads=1, read_bytes=4), [(0, 0)])
        self.compare(batch(base, [row, row, row], reads=1, read_bytes=100), [(0, 0), (4, 4), (4, 4)])
        self.compare(batch(base, [row, row], reads=10, read_bytes=3), [(4, 4), (4, 4)])
        bad_claim = row | {"claim": b"BAD!" + row["claim"][4:]}
        bad_context = row | {"context": change(row["context"], 69, bytes(64))}
        self.compare(batch(base, [bad_claim, bad_context, row], reads=1, read_bytes=4), [(5, 3), (6, 2), (0, 0)])
        self.compare(batch(base, [row], reads=0), [(4, 4)])
        self.compare(batch(base, [row], read_bytes=0), [(4, 4)])
        empty = self.fixture(content=b"")
        empty_row = split(empty)[2][0]
        self.compare(batch(empty, [empty_row, empty_row], reads=2, read_bytes=1), [(0, 0), (4, 4)])

    def test_real_verifier_construction_pins_and_original_constructor_error_order(self):
        base = self.fixture()
        header, keys, rows = split(base)
        self.compare(batch(base, [], keys=U64.pack(0)), [(2, 12)])
        raw_key = keys[16:]
        short = U64.pack(1) + U64.pack(len(raw_key) - 1) + raw_key[:-1]
        self.compare(batch(base, rows, keys=short), [(2, 12)])
        duplicate = U64.pack(2) + (U64.pack(len(raw_key)) + raw_key) * 2
        self.compare(batch(base, rows, keys=duplicate), [(2, 12)])
        self.compare(batch(base, [], header=change(header, 48, bytes(32))), [(2, 4)])
        self.compare(batch(base, [], keys=U64.pack(0), header=change(header, 48, bytes(32))), [(2, 4)])
        legacy = change(change(header, 8, U64.pack(1)), 144, struct.pack("<I", 6))
        legacy = change(legacy, 148, b"\x01")
        self.compare(batch(base, rows, header=legacy), [(2, 6)])
        foreign = change(header, 48, b"\x09" * 32)
        self.compare(batch(base, rows, header=foreign), [(1, 0)])
        self.compare(batch(base, []), [])

    def test_seeded_mixed_raw_mutations_still_match_complete_original(self):
        rng = random.Random(0xCC4101)
        base = self.fixture(3)
        row = split(base)[2][0]
        rows = []
        for _ in range(240):
            changed = dict(row)
            for key in rng.sample(("context", "claim", "wire", "content"), rng.randrange(1, 4)):
                value = bytearray(changed[key])
                for _ in range(rng.randrange(1, 4)):
                    value[rng.randrange(len(value))] ^= rng.randrange(1, 256)
                changed[key] = bytes(value)
            rows.append(changed)
        for at in range(0, len(rows), 24):
            self.compare(batch(base, rows[at:at+24]))

    def test_exact_transport_extent_no_caller_capability_and_full_native_input_bound(self):
        base = self.fixture()
        header, keys, _ = split(base)
        row_at = len(header) + len(keys)
        cuts = set(range(0, 185)) | {len(base) - 1, row_at - 1, row_at, row_at + 24, row_at + 377}
        for size in sorted(cuts):
            self.refuse(base[:size])
        for at in (16, 24, row_at, row_at + 8, row_at + 16):
            for invalid in (2**63, 2**64 - 1):
                self.refuse(change(base, at, U64.pack(invalid)))
        for at in (48+102, 48+103, 48+120, row_at+378+2):
            self.refuse(change(base, at, b"\x01"))
        self.refuse(b"PQCCH002" + base[8:])
        self.refuse(base + bytes(262144))
        self.refuse(base, "caller-verified=true")
        overhead = len(self.fixture(content=b""))
        full = self.fixture(content=b"x" * (MAX_INPUT - overhead))
        self.assertEqual(len(full), MAX_INPUT)
        self.compare(full, [(0, 0)])
        over = self.fixture(content=b"x" * (MAX_INPUT - overhead + 1))
        self.assertEqual(len(over), MAX_INPUT + 1)
        self.assertEqual(statuses(subprocess.run([self.reference], input=over, capture_output=True,
                                               check=True, timeout=30).stdout), [(0, 0)])
        self.refuse(over)

    def test_fragmented_pipe_input_reaches_the_same_complete_private_consumer(self):
        raw = self.fixture(3, 5, 2)
        expected = self.compare(raw)
        type(self).native_processes += 1
        child = subprocess.Popen([self.image], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for at in range(0, len(raw), 137):
                child.stdin.write(raw[at:at+137])
                child.stdin.flush()
            child.stdin.close()
            child.stdin = None
            out, err = child.communicate(timeout=30)
            self.assertEqual((child.returncode, out, err), (0, expected, b""))
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate(timeout=3)


if __name__ == "__main__":
    unittest.main()
