"""Exact active Worker commitment from Direct/Selfhost HIA and locked Rust.

The complete default suite requires the real pinned Rust original. Missing
tools never become a skip or a substituted oracle. Large native observations
use ordinary live allocations without widening the common fixture limits.
"""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.tests.native_support import NativeModule
from hia.tests.original_locked_graph import project_original_lock
from hia.tests.test_worker_audit_active_scope import active_block
from hia.tests import worker_original_current_graph as current_graph
from hia.tools.generate_worker_commitment_hash import generate
from hia.tools.ml_dsa_original import check_environment

SOURCE = ROOT / "hia/src/worker_agent/commitment_hash.hepta"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
ORIGINAL_SHA256 = "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"
LOCK_SHA256 = current_graph.LOCK_SHA256
CURRENT_READERS = (Path(__file__).resolve(), ORIGINAL,
                   ROOT / "hia/tests/test_worker_audit_active_scope.py", ROOT / "rust-toolchain.toml")
TAG, MAX, SHA_LIMIT = b"WCMTH001", (1 << 64) - 1, (1 << 61) - 1
FILL, SCRATCH, WORK_BYTES = b"\xa7", b"\x81", 1229
NAME = "trnm-worker-commitment-original"
MANIFEST = '''[package]
name="trnm-worker-commitment-original"
version="0.0.0"
edition="2021"
publish=false
[workspace]
[dependencies]
hex="=0.4.3"
sha2={version="=0.10.9",features=["asm"]}
'''


def digest(raw):
    return sha256(raw).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def frame(task, result, salt, worker):
    return TAG + struct.pack("<4Q", task, len(result), len(salt), len(worker)) + result + salt + worker


def expected(task, result, salt, worker):
    for value in (result, salt, worker):
        value.decode("utf-8")
    return sha256(str(task).encode() + b"|" + result + b"|" + salt + b"|" + worker).hexdigest().encode()


def vectors():
    numbers = sorted({0, 1, MAX, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63,
                      *(value for power in range(1, 20)
                        for value in (10 ** power - 1, 10 ** power, 10 ** power + 1))})
    rows = [(task, b"r", b"s", b"w") for task in numbers]
    special = (b"", b"nonhex", b"|", b"a|b|c", b"\0\n\r", b"'\\\"",
               "工🙂e\u0301é".encode(), b"ABCDEF", b"abcdef")
    for index, value in enumerate(special):
        rows.append((numbers[index % len(numbers)], value, value, value))
    # Every ASCII byte and UTF-8 width appears independently in every field.
    strings = [bytes([value]) for value in range(128)]
    strings += [chr(value).encode() for value in
                (0x80, 0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff)]
    for index, value in enumerate(strings):
        for field in range(3):
            parts = [b"result", b"salt", b"worker"]
            parts[field] = value
            rows.append((numbers[index % len(numbers)], *parts))
    # Padding and block boundaries occur at every possible segment placement.
    for task in (0, 9, 10, MAX):
        for total in (54, 55, 56, 57, 63, 64, 65, 119, 120, 121, 127, 128, 129, 1023, 1024, 1025):
            content = total - len(str(task)) - 3
            for sizes in ((content, 0, 0), (0, content, 0), (0, 0, content),
                          (content // 3, content // 3, content - 2 * (content // 3))):
                rows.append((task, b"a" * sizes[0], b"|" * sizes[1], b"\0" * sizes[2]))
    rng = random.Random(0x57434D31)
    alphabet = "aAz09|\0'\\\n中🙂é\u0301"
    for _ in range(64):
        parts = ["".join(rng.choice(alphabet) for _ in range(rng.randrange(80))).encode()
                 for _ in range(3)]
        rows.append((rng.getrandbits(64), *parts))
    rows += [(MAX, b"not-hex|\0" * 8193, b"S" * 65537, "界".encode() * 65537),
             (0, b"", b"", b"x" * 262145)]
    return rows


def large_vectors():
    return [(0, b"x" * ((1 << 20) + 1), b"", b""),
            (MAX, b"r" * 1310721, b"s|\0" * 349526, "界| \0".encode() * 131073),
            (MAX, b"", b"", "中🙂|".encode() * 300001)]


def run_retained(directory, label, argv, *, data=None, timeout=60, env=None):
    directory = Path(directory)
    started = time.monotonic()
    try:
        completed = subprocess.run(argv, input=data, capture_output=True, timeout=timeout, env=env)
        stdout, stderr, code, timed_out = completed.stdout, completed.stderr, completed.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
    (directory / (label + ".stdout.raw")).write_bytes(stdout)
    (directory / (label + ".stderr.raw")).write_bytes(stderr)
    if data is not None:
        (directory / (label + ".stdin.raw")).write_bytes(data)
    save(directory / (label + ".command.json"), {
        "argv": list(map(str, argv)), "seconds": time.monotonic() - started,
        "exit_code": code, "timed_out": timed_out, "timeout_seconds": timeout,
        "stdout_sha256": digest(stdout), "stderr_sha256": digest(stderr),
        "stdin_sha256": None if data is None else digest(data),
    })
    if timed_out or code:
        raise AssertionError((label, code, timed_out, stderr.decode(errors="replace")))
    return stdout, stderr


def registry_inputs(metadata, lock, directory):
    """Bind every actual cached source file to the locked crate archive."""
    rows = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    result = {}
    for package in metadata["packages"]:
        if package["source"] is None:
            continue
        row = rows[(package["name"], package["version"])]
        source = Path(package["manifest_path"]).parent
        label = package["name"] + "-" + package["version"]
        archive = source.parents[2] / "cache" / source.parent.name / (label + ".crate")
        packed = archive.read_bytes()
        if digest(packed) != row["checksum"]:
            raise AssertionError("Original locked crate archive differs: " + label)
        files = {}
        with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as stream:
            for member in stream:
                if member.isdir():
                    continue
                if not member.isfile() or not member.name.startswith(label + "/"):
                    raise AssertionError("Unexpected original crate member")
                relative = member.name[len(label) + 1:]
                target = source / relative
                if Path(relative).is_absolute() or ".." in Path(relative).parts or target.is_symlink():
                    raise AssertionError("Invalid original crate member path")
                raw = stream.extractfile(member).read()
                if target.read_bytes() != raw or relative in files:
                    raise AssertionError("Original cached source differs: " + label + "/" + relative)
                files[relative] = digest(raw)
        actual = {str(path.relative_to(source)) for path in source.rglob("*") if path.is_file()}
        if actual - {".cargo-checksum.json", ".cargo-ok"} != set(files):
            raise AssertionError("Unexpected cached source file: " + label)
        retained = directory / (label + ".crate")
        if not retained.exists():
            retained.write_bytes(packed)
        if retained.read_bytes() != packed:
            raise AssertionError("Retained crate archive changed")
        result[label] = {"archive_sha256": digest(packed), "files": files}
    return result


def original_source():
    main = ORIGINAL.read_bytes()
    if digest(main) != ORIGINAL_SHA256:
        raise AssertionError("Active original Worker main source changed")
    body = active_block(main, b"pub(crate) fn commitment(")
    driver = b"use sha2::{Digest, Sha256};\n" + body + br'''
use std::io::{self, Read, Write};
fn word(input: &[u8], offset: usize) -> u64 {
    u64::from_le_bytes(input[offset..offset + 8].try_into().unwrap())
}
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut rest = input.as_slice();
    let mut output = io::BufWriter::new(io::stdout().lock());
    while !rest.is_empty() {
        assert_eq!(&rest[..8], b"WCMTH001");
        let task = word(rest, 8);
        let first = usize::try_from(word(rest, 16)).unwrap();
        let second = usize::try_from(word(rest, 24)).unwrap();
        let third = usize::try_from(word(rest, 32)).unwrap();
        let salt_at = 40_usize.checked_add(first).unwrap();
        let worker_at = salt_at.checked_add(second).unwrap();
        let end = worker_at.checked_add(third).unwrap();
        let result = std::str::from_utf8(&rest[40..salt_at]).unwrap();
        let salt = std::str::from_utf8(&rest[salt_at..worker_at]).unwrap();
        let worker = std::str::from_utf8(&rest[worker_at..end]).unwrap();
        output.write_all(commitment(task, result, salt, worker).as_bytes())?;
        rest = &rest[end..];
    }
    output.flush()
}
'''
    return main, body, driver


def original_fixture(directory):
    directory = Path(directory)
    directory.mkdir()
    guard = check_environment(ROOT, os.environ)
    current = current_graph.capture(ROOT, "commitment", CURRENT_READERS)
    current_graph.retain_sources(directory, ROOT, current)
    main, body, driver = original_source()
    project = directory / "project"
    (project / "src").mkdir(parents=True)
    (project / "src/main.rs").write_bytes(driver)
    (project / "Cargo.toml").write_text(MANIFEST)
    (directory / "original-main.rs").write_bytes(main)
    lock = current_graph.projected_lock(ROOT, NAME, "commitment")
    (project / "Cargo.lock").write_bytes(lock)
    tools = {name: Path(shutil.which(name)).resolve(strict=True) for name in ("rustc", "cargo")}
    if tools["rustc"].parent != tools["cargo"].parent:
        raise AssertionError("Original toolchain families differ")
    versions, _ = run_retained(directory, "rustc-version", [tools["rustc"], "--version", "--verbose"], timeout=15)
    if not versions.startswith(b"rustc 1.95.0 ") or b"host: x86_64-unknown-linux-gnu\n" not in versions:
        raise AssertionError("Actual pinned Rust 1.95 GNU compiler required")
    tool_hashes = {name: digest(path.read_bytes()) for name, path in tools.items()}
    tool_inputs = current_graph.retain_tools(directory, tools)
    environment = {**os.environ, "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0", "CARGO_NET_OFFLINE": "true"}
    raw, _ = run_retained(directory, "metadata", [tools["cargo"], "metadata", "--offline", "--locked",
                         "--format-version=1", "--manifest-path", project / "Cargo.toml"], env=environment)
    metadata = json.loads(raw)
    locked = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    packages = {row["id"]: row for row in metadata["packages"]}
    features = {packages[row["id"]]["name"]: row["features"] for row in metadata["resolve"]["nodes"]}
    if (features["sha2"] != ["asm", "default", "sha2-asm", "std"]
            or features["hex"] != ["alloc", "default", "std"]
            or {(row["name"], row["version"]) for row in packages.values()} != set(locked)
            or any(row["source"] != locked[(row["name"], row["version"])].get("source") for row in packages.values())
            or len(metadata["resolve"]["nodes"]) != len(packages)
            or any(not set(row["dependencies"]) <= set(packages) for row in metadata["resolve"]["nodes"])):
        raise AssertionError("Original exact dependency graph/features differ")
    registry = directory / "registry"
    registry.mkdir()
    before = registry_inputs(metadata, lock, registry)
    run_retained(directory, "build", [tools["cargo"], "rustc", "--offline", "--locked", "--release",
                 "--manifest-path", project / "Cargo.toml", "--", "-Dwarnings"], timeout=120, env=environment)
    artifact = project / "target/release" / NAME
    if (registry_inputs(metadata, lock, registry) != before
            or ORIGINAL.read_bytes() != main or (project / "Cargo.lock").read_bytes() != lock
            or (project / "Cargo.toml").read_text() != MANIFEST or (project / "src/main.rs").read_bytes() != driver
            or any(digest(path.read_bytes()) != tool_hashes[name] for name, path in tools.items())
            or not artifact.read_bytes().startswith(b"\x7fELF\x02\x01")):
        raise AssertionError("Original compilation source/tool interval changed")
    if current_graph.capture(ROOT, "commitment", CURRENT_READERS) != current:
        raise AssertionError("Current commitment reference sources changed")
    save(directory / "receipt.json", {"schema": "trnm.worker-commitment-original.v2", "status": "PASS",
         "current_reference": current, "tools": tool_inputs,
         "manifest": current_graph.identity(project / "Cargo.toml"),
         "projected_lock": current_graph.identity(project / "Cargo.lock"),
         "commands": current_graph.command_records(directory),
         "main_sha256": ORIGINAL_SHA256, "unchanged_function_sha256": digest(body),
         "unchanged_function_bytes": len(body), "driver_sha256": digest(driver),
         "full_lock_sha256": LOCK_SHA256, "projected_lock_sha256": digest(lock),
         "tool_sha256": tool_hashes, "environment_guard": guard, "features": features,
         "registry": before, "artifact_sha256": digest(artifact.read_bytes()),
         "original_function_unchanged": True, "whole_original_workspace_tested": False})
    return artifact


def verify_original_current(directory, *, override=None):
    directory = Path(directory)
    proof = json.loads((directory / "receipt.json").read_bytes()) if override is None else override
    main, body, driver = original_source()
    current_graph.require((directory / "original-main.rs").read_bytes() == main
            and proof["main_sha256"] == ORIGINAL_SHA256
            and proof["unchanged_function_sha256"] == digest(body)
            and proof["unchanged_function_bytes"] == len(body)
            and proof["original_function_unchanged"] is True
            and proof["whole_original_workspace_tested"] is False,
            "unchanged commitment original scope/source differs")
    return current_graph.verify_build(directory, proof, root=ROOT, profile="commitment", readers=CURRENT_READERS,
        schema="trnm.worker-commitment-original.v2", manifest=MANIFEST, driver=driver, name=NAME)


def large_worker():
    import ctypes
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    request = json.load(sys.stdin)
    library_path = Path(request["library"])
    if digest(library_path.read_bytes()) != request["sha256"]:
        raise AssertionError("Native artifact identity changed")
    library = ctypes.CDLL(str(library_path))
    function = library.f0
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    observations = []
    for index, row in enumerate(large_vectors()):
        raw, answer = frame(*row), expected(*row)
        owned = ctypes.create_string_buffer(raw, len(raw))
        for capacity in request["capacities"]:
            before, work_before = FILL * capacity, SCRATCH * (WORK_BYTES + 31)
            output = ctypes.create_string_buffer(before, capacity)
            work = ctypes.create_string_buffer(work_before, len(work_before))
            started = time.monotonic()
            status = function(owned, len(raw), output, capacity, work, len(work_before))
            seconds = time.monotonic() - started
            want = 102 if capacity < 64 else 0
            expected_output = before if want else answer + FILL * (capacity - 64)
            if status != want or owned.raw != raw or output.raw != expected_output:
                raise AssertionError("Complete large commitment or owned input differs")
            if (want and work.raw != work_before) or work.raw[WORK_BYTES:] != SCRATCH * 31:
                raise AssertionError("Large capacity refusal or scratch tail differs")
            observations.append({"case": index, "capacity": capacity, "status": status,
                                 "input_bytes": len(raw), "input_sha256": digest(raw),
                                 "commitment": answer.decode(), "output_sha256": digest(output.raw),
                                 "seconds": seconds, "input_and_tails_preserved": True})
    print(json.dumps(observations))


class WorkerCommitmentHash(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retained = os.environ.get("HIA_WORKER_COMMITMENT_EVIDENCE")
        if retained:
            cls.directory = Path(retained)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-worker-commitment-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory = Path(cls.temporary.name)
        paths = [SOURCE, ORIGINAL, Path(__file__).resolve(), ROOT / "hia/components.json",
                 ROOT / "hia/tools/generate_worker_commitment_hash.py", ROOT / "hia/tools/toolchain.py",
                 ROOT / "hia/tools/ml_dsa_original.py", ROOT / "hia/tests/native_support.py",
                 ROOT / "hia/tests/original_locked_graph.py", ROOT / "hia/tests/test_worker_audit_active_scope.py",
                 ROOT / "hia/src/worker_agent/commitment_hash.md", ROOT / "hia/src/worker_agent/workflow_templates.hepta",
                 ROOT / "hia/src/worker_agent/execute_payload_digest.hepta", ROOT / "hia/src/codec/json_primitives.hepta",
                 ROOT / "hia/src/crypto/sha256_stream.hepta", ROOT / "rust-toolchain.toml",
                 ROOT / "trillionnium/Cargo.toml", ROOT / "trillionnium/Cargo.lock",
                 ROOT / "trillionnium/crates/trnm-worker-agent/Cargo.toml"]
        current = current_graph.capture(ROOT, "commitment", CURRENT_READERS)
        paths.extend(ROOT / name for name in current["source_inputs"])
        cls.source_before = {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in paths}
        save(cls.directory / "source-before.json", cls.source_before)
        cls.rows, cls.modules, cls.observations = vectors(), {}, []
        for backend in ("direct", "selfhost"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.modules[backend] = module
            shutil.copyfile(module.library, cls.directory / (backend + ".so"))
            save(cls.directory / (backend + "-receipt.json"), module.receipt)
            save(cls.directory / (backend + "-core.json"), module.document)

    @classmethod
    def tearDownClass(cls):
        current = {name: digest((ROOT / name).read_bytes()) for name in cls.source_before}
        save(cls.directory / "source-after.json", current)
        save(cls.directory / "observations.json", {"cases": cls.observations,
             "schema": "trnm.worker-commitment-observations.v2",
             "current_reference": current_graph.capture(ROOT, "commitment", CURRENT_READERS),
             "source_unchanged": current == cls.source_before, "whole_worker_native": False,
             "production_activation": False})
        if current != cls.source_before:
            raise AssertionError("Commitment qualification source interval changed")

    def check_success(self, rows, answers=None, label="values"):
        for backend, module in self.modules.items():
            for start in range(0, len(rows), 24):
                chunk = rows[start:start + 24]
                calls = [("f0", [frame(*row), FILL * (64 + i % 17), SCRATCH * (WORK_BYTES + 31)])
                         for i, row in enumerate(chunk)]
                for offset, (observed, row, call) in enumerate(zip(module.call_many(calls), chunk, calls, strict=True)):
                    answer = expected(*row) if answers is None else answers[start + offset]
                    with self.subTest(backend=backend, case=start + offset, group=label):
                        self.assertEqual(observed.require_returned().value, 0)
                        self.assertEqual(observed.arguments[0], call[1][0])
                        self.assertEqual(observed.arguments[1], answer + FILL * (len(call[1][1]) - 64))
                        self.assertEqual(observed.arguments[2][WORK_BYTES:], SCRATCH * 31)
                        self.assertEqual(observed.arguments[2][1168:1200], bytes.fromhex(answer.decode()))
                        decimal = str(row[0]).encode() + b"|"
                        self.assertEqual(observed.arguments[2][1208:1208 + len(decimal)], decimal)
                        self.assertEqual(observed.arguments[2][1208 + len(decimal):],
                                         SCRATCH * (WORK_BYTES + 31 - 1208 - len(decimal)))
                        self.observations.append({"group": label, "backend": backend, "case": start + offset,
                                                  "input_sha256": digest(call[1][0]), "commitment": answer.decode()})

    def native_large(self, label, capacities):
        module = self.modules["selfhost"]
        request = json.dumps({"library": str(module.library), "sha256": module.artifact_sha256,
                              "capacities": capacities}).encode()
        output, error = run_retained(self.directory, label,
            [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--large-worker"],
            data=request, timeout=65)
        self.assertFalse(error)
        rows = json.loads(output)
        self.assertTrue(all(row["input_bytes"] > 1 << 20 for row in rows))
        self.assertTrue(any(row["input_bytes"] > 2098176 for row in rows))
        self.observations.extend({"group": label, "backend": "selfhost", **row} for row in rows)
        return rows

    def test_generated_source_and_original_identity(self):
        self.assertEqual(SOURCE.read_text(), generate())
        self.assertEqual(digest(ORIGINAL.read_bytes()), ORIGINAL_SHA256)
        for module in self.modules.values():
            self.assertEqual(module.receipt["chain_migration"]["source_sha256"], digest(SOURCE.read_bytes()))
            self.assertEqual(module.receipt["chain_migration"]["toolchain_revision"],
                             "f33d8da316de8fdf27b504371f1a5310997ff548")
            row = (MAX, b"", b"", b"")
            observed = module.call("f0", [frame(*row), FILL * 64, SCRATCH * WORK_BYTES]).require_returned()
            self.assertEqual(observed.value, 0)
            self.assertEqual(observed.arguments[:2], [frame(*row), expected(*row)])
            self.assertEqual(observed.arguments[2][1208:], str(MAX).encode() + b"|")

    def test_complete_framing_utf8_decimal_and_digest(self):
        self.check_success(self.rows)

    def test_refusals_preserve_output_and_scratch(self):
        valid = frame(MAX, b"result", b"salt", b"worker")
        malformed = [valid[:length] for length in range(len(valid))]
        malformed += [valid + b"\0", b"badmagic" + valid[8:]]
        for offset in (16, 24, 32):
            for value in (MAX, 1 << 63, 0, 999):
                malformed.append(valid[:offset] + struct.pack("<Q", value) + valid[offset + 8:])
        bad_utf8 = (b"\x80", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xf0\x9f\x99")
        for value in bad_utf8:
            for field in range(3):
                parts = [b"valid", b"valid", b"valid"]
                parts[field] = value
                malformed.append(frame(7, *parts))
        cases = [(raw, 81, WORK_BYTES + 31, 100) for raw in malformed]
        cases += [(valid, capacity, WORK_BYTES + 31, 102) for capacity in (0, 1, 31, 63)]
        cases += [(valid, 81, capacity, 101) for capacity in (0, 1, 1207, 1208, 1228)]
        cases += [(b"", 0, 0, 100), (valid, 0, 0, 102)]
        for backend, module in self.modules.items():
            for start in range(0, len(cases), 24):
                chunk = cases[start:start + 24]
                calls = [("f0", [raw, FILL * capacity, SCRATCH * work]) for raw, capacity, work, _ in chunk]
                for observed, call, row in zip(module.call_many(calls), calls, chunk, strict=True):
                    self.assertEqual(observed.require_returned().value, row[3])
                    self.assertEqual(observed.arguments, call[1])
                    self.observations.append({"group": "atomic-refusal", "backend": backend,
                         "input_sha256": digest(row[0]), "output_bytes": row[1], "work_bytes": row[2], "status": row[3]})

    def test_checked_full_width_sha_domain(self):
        cases = []
        for decimal in (0, 1, 9, 19, 20, 21, MAX):
            for parts in ((0, 0, 0), (SHA_LIMIT - 23, 0, 0), (0, SHA_LIMIT - 23, 0),
                          (0, 0, SHA_LIMIT - 23), (SHA_LIMIT - 4, 0, 0), (SHA_LIMIT, 0, 0),
                          (MAX, 1, 0), (1 << 63, 1 << 63, 0), (SHA_LIMIT - 30, 3, 4)):
                cases.append((*parts, decimal))
        for backend in ("direct", "selfhost"):
            with NativeModule(SOURCE, backend=backend) as module:
                results = module.call_many([("wcm_total", list(case)) for case in cases])
                wanted = [sum(case[:3]) + case[3] + 3
                          if 1 <= case[3] <= 20 and sum(case[:3]) + case[3] + 3 <= SHA_LIMIT else MAX
                          for case in cases]
                self.assertEqual([row.require_returned().value for row in results], wanted)
                self.observations.append({"group": "scalar-full-domain", "backend": backend,
                                          "calls": len(cases), "artifact_sha256": module.artifact_sha256})

    def test_large_owned_native_calls(self):
        rows = self.native_large("large-owned", [63, 64, 83])
        self.assertEqual([row["status"] for row in rows], [102, 0, 0] * len(large_vectors()))

    def test_unchanged_locked_original_matches_native(self):
        binary = original_fixture(self.directory / "original")
        checked = verify_original_current(self.directory / "original")
        save(self.directory / "original-readback.json", checked)
        self.assertFalse(checked["native_code_executed_by_readback"])
        retained = json.loads((self.directory / "original/receipt.json").read_bytes())
        legacy = json.loads(json.dumps(retained))
        legacy["schema"] = "trnm.worker-commitment-original.v1"
        with self.assertRaisesRegex(ValueError, "namespace"):
            verify_original_current(self.directory / "original", override=legacy)
        missing = {key: value for key, value in retained.items() if key != "current_reference"}
        with self.assertRaisesRegex(ValueError, "source/profile"):
            verify_original_current(self.directory / "original", override=missing)
        stale = json.loads(json.dumps(retained))
        stale["current_reference"]["workspace_lock_profile"]["locks"]["trillionnium/Cargo.lock"]["sha256"] = \
            "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f"
        with self.assertRaisesRegex(ValueError, "source/profile"):
            verify_original_current(self.directory / "original", override=stale)
        boolean_exit = json.loads(json.dumps(retained))
        boolean_exit["commands"]["build"]["exit_code"] = False
        with self.assertRaisesRegex(ValueError, "command receipt"):
            verify_original_current(self.directory / "original", override=boolean_exit)
        rows = self.rows + large_vectors()
        raw = b"".join(frame(*row) for row in rows)
        binary_before = digest(binary.read_bytes())
        output, error = run_retained(self.directory, "original-values", [binary], data=raw)
        self.assertFalse(error)
        self.assertEqual(digest(binary.read_bytes()), binary_before)
        self.assertEqual(len(output), len(rows) * 64)
        answers = [output[index:index + 64] for index in range(0, len(output), 64)]
        self.assertEqual(answers, [expected(*row) for row in rows])
        self.check_success(self.rows, answers[:len(self.rows)], "unchanged-original")
        actual_large = self.native_large("original-large-owned", [64])
        self.assertEqual([row["commitment"].encode() for row in actual_large], answers[len(self.rows):])


if __name__ == "__main__":
    if sys.argv[1:] == ["--large-worker"]:
        large_worker()
    else:
        unittest.main()
