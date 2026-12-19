"""Actual HIA SHA-256 snapshot comparison, including the full journal limit."""
from pathlib import Path
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/journal_snapshot_digest.hepta"
LIMIT = 64 << 20
FILL = b"\xa7"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fixture(size):
    block = bytes((index * 73 + index // 17 + 19) % 256 for index in range(4096))
    return (block * ((size + len(block) - 1) // len(block)))[:size]


def large_worker():
    import ctypes
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    request = json.load(sys.stdin)
    library_path = Path(request["library"])
    if sha(library_path.read_bytes()) != request["sha256"]:
        raise AssertionError("Native product identity changed")
    library = ctypes.CDLL(str(library_path))
    function = library.f0
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    raw = fixture(request["size"])
    digest = hashlib.sha256(raw).digest()
    expected = bytes([digest[0] ^ 1]) + digest[1:] if request["changed"] else digest
    output_before, work_before = expected + FILL * 49, FILL * 1240
    source = ctypes.create_string_buffer(raw, max(1, len(raw)))
    output = ctypes.create_string_buffer(output_before, len(output_before))
    work = ctypes.create_string_buffer(work_before, len(work_before))
    started = time.monotonic()
    status = function(source, len(raw), output, len(output_before), work, len(work_before))
    seconds = time.monotonic() - started
    if source.raw[:len(raw)] != raw or output.raw[:32] != expected or output.raw[64:] != FILL * 17:
        raise AssertionError("Owned input or result canary changed")
    if status == 101:
        if output.raw != output_before or work.raw != work_before:
            raise AssertionError("Oversize refusal changed caller-owned output")
    else:
        if status != int(request["changed"]) or output.raw[32:64] != digest or work.raw[1208:] != FILL * 32:
            raise AssertionError("Full-length HIA digest differs")
    Path(request["input_file"]).write_bytes(raw)
    Path(request["output_file"]).write_bytes(output.raw)
    print(json.dumps({"status": status, "seconds": seconds, "input_bytes": len(raw),
                      "input_sha256": sha(raw), "expected_hex": expected.hex(),
                      "observed_hex": output.raw[32:64].hex(), "output_sha256": sha(output.raw),
                      "input_unchanged": True, "tails_unchanged": True}))


class JournalSnapshotDigest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.tests.native_support import NativeModule
        retained = os.environ.get("HIA_WORKER_SNAPSHOT_DIGEST_EVIDENCE")
        if retained:
            cls.directory = Path(retained)
            cls.directory.mkdir(parents=True, exist_ok=False)
        else:
            cls.temporary = tempfile.TemporaryDirectory(prefix="trnm-snapshot-digest-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory = Path(cls.temporary.name)
        cls.modules, cls.observations = {}, []
        for backend in ("direct", "selfhost"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.modules[backend] = module
            cls.addClassCleanup(module.close)
            shutil.copyfile(module.library, cls.directory / (backend + ".so"))
            (cls.directory / (backend + "-receipt.json")).write_text(json.dumps(module.receipt, indent=2) + "\n")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "observations"):
            (cls.directory / "observations.json").write_text(json.dumps(cls.observations, indent=2) + "\n")

    def test_complete_digest_and_every_comparison_byte(self):
        inputs = [b"", b"abc", b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"]
        inputs += [fixture(size) for size in sorted(set(range(1, 130)) | {255,256,257,511,512,513,4095,4096,4097,65535})]
        rng = random.Random(20261211)
        inputs += [rng.randbytes(rng.randrange(0, 10000)) for _ in range(60)]
        cases = [(raw, hashlib.sha256(raw).digest(), 0) for raw in inputs]
        raw = fixture(127)
        exact = hashlib.sha256(raw).digest()
        for index in range(32):
            changed = bytearray(exact)
            changed[index] ^= 1 << (index % 8)
            cases.append((raw, bytes(changed), 1))
        for backend, module in self.modules.items():
            for start in range(0, len(cases), 24):
                chunk = cases[start:start+24]
                calls = [("f0", [raw, expected + FILL * 49, FILL * 1240]) for raw, expected, _ in chunk]
                for sent, row, case in zip(calls, module.call_many(calls, timeout=60), chunk, strict=True):
                    raw, expected, status = case
                    with self.subTest(backend=backend, size=len(raw), status=status):
                        row.require_returned()
                        self.assertEqual(row.value, status)
                        self.assertEqual(row.arguments[0], raw)
                        self.assertEqual(row.arguments[1], expected + hashlib.sha256(raw).digest() + FILL * 17)
                        self.assertEqual(row.arguments[2][1208:], FILL * 32)
                        self.observations.append({"test": self._testMethodName, "backend": backend,
                            "input_hex": raw.hex(), "expected_hex": expected.hex(), "status": row.value,
                            "digest_hex": row.arguments[1][32:64].hex()})

    def test_refusals_preserve_all_allocations(self):
        for backend, module in self.modules.items():
            cases = [(cap, work) for cap in (0, 1, 31, 32, 63, 64, 81)
                     for work in (0, 1, 1207, 1208, 1240) if cap < 64 or work < 1208]
            calls = [("f0", [b"abc", FILL * cap, FILL * work]) for cap, work in cases]
            for sent, observed in zip(calls, module.call_many(calls), strict=True):
                observed.require_returned()
                self.assertEqual(observed.value, 100)
                self.assertEqual(observed.arguments, sent[1])
                self.observations.append({"test": self._testMethodName, "backend": backend,
                    "output_bytes": len(sent[1][1]), "scratch_bytes": len(sent[1][2]), "status": 100})

    def test_full_capacity_and_one_over(self):
        module = self.modules["selfhost"]
        for size, changed in ((2098177, False), (LIMIT, False), (LIMIT, True), (LIMIT+1, False)):
            name = f"size-{size}-changed-{int(changed)}"
            request = {"library": str(module.library), "sha256": module.artifact_sha256,
                       "size": size, "changed": changed,
                       "input_file": str(self.directory / (name + ".input.raw")),
                       "output_file": str(self.directory / (name + ".output.raw"))}
            started = time.monotonic()
            completed = subprocess.run([sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()),
                                        "--native-large-worker"], input=json.dumps(request), text=True,
                                       capture_output=True, timeout=65)
            (self.directory / (name + ".request.json")).write_text(json.dumps(request, indent=2) + "\n")
            (self.directory / (name + ".stdout.raw")).write_text(completed.stdout)
            (self.directory / (name + ".stderr.raw")).write_text(completed.stderr)
            (self.directory / (name + ".command.json")).write_text(json.dumps({
                "exit_code": completed.returncode, "seconds": time.monotonic() - started,
                "timeout_seconds": 65, "native_cpu_seconds": 60}, indent=2) + "\n")
            self.assertEqual(completed.returncode, 0, completed.stderr)
            observed = json.loads(completed.stdout)
            self.assertEqual(observed["status"], 101 if size > LIMIT else int(changed))
            self.assertEqual(observed["input_bytes"], size)
            self.assertEqual(sha(Path(request["input_file"]).read_bytes()), observed["input_sha256"])
            self.observations.append({"test": self._testMethodName, "backend": "selfhost", **observed})


if __name__ == "__main__":
    if sys.argv[1:] == ["--native-large-worker"]:
        large_worker()
    else:
        unittest.main()
