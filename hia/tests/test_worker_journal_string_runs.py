"""Actual-machine comparison of literal runs with the unchanged prior HIA loop.

This supplements the complete original Rust Ack/log/append qualifications. The
retained private helper is an exact historical HIA excerpt, not a Rust oracle.
Only ordinary owned buffers are passed to either native backend.
"""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

from hia.platform.worker_journal_ack_encode import build as ack_build
from hia.platform.worker_journal_ack_encode.authoring import generate_encoder
from hia.platform.worker_journal_ack_encode.qualification.cases import packet as ack_packet
from hia.platform.worker_journal_log_encode import build as log_build
from hia.platform.worker_journal_log_encode.qualification.cases import packet as log_packet
from hia.platform.worker_journal_write.contract import elf
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, checked_source, pinned_toolchain

ROOT = HIA_ROOT.parent
HERE = ROOT / "hia/platform/worker_journal_ack_encode"
LEGACY = HERE / "qualification/legacy_string.hepta.txt"
LEGACY_SHA256 = "d8dd9485f64fadc900b97b212a2edc1385c3a4b595b8f4d18b2261e2c2efb337"
UNCHANGED_ACK_FUNCTIONS_SHA256 = "cd6aea3e9e002dc2b89d3d1fe81f1754f075e30f79618f6ce6c404f64b66b2de"
OLD_COMPOSED = {
    "ack": "111cf6fdb46ae3f7c28fb225a35d47d3fe5f8c68b5f7065cd11f03c5b95b5b57",
    "log": "ac8552e9972be7966a249853e5c38caa9546072575bbf7bb78cd0586bee4c866",
}
OLD_OBJECT = {
    "ack": "df49b9baf223028e102856d726bfc78c77918e16a9b31c9be70db067270ab6fc",
    "log": "6a7dabc0c92aa98daaae75b0da9a95ae82787599d89f9c74669050cf9ef0242d",
}
U64 = (1 << 64) - 1
FUNCTION = re.compile(rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)")
PROBE_ENTRY = b'''fn f0(raw:readbuf,out:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(raw:readbuf,out:mutbuf,scratch:mutbuf)
  slot_at:u64 = const() {"value":32}
  slot:u64 = call(scratch,slot_at) {"function":"ja_mget"}
  ignored:u64 = call(raw,out,scratch,slot) {"function":"ja_string"}
  success:u32 = const() {"value":0}
  ret(success)
end
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": sha(raw)}


def functions(raw):
    matches = list(FUNCTION.finditer(raw))
    result = {m[1].decode(): m[0] for m in matches}
    if len(matches) != len(result):
        raise ValueError("Ambiguous fixture HIA function boundaries")
    return result


def replace_function(raw, name, body):
    old = functions(raw)[name]
    if raw.count(old) != 1 or set(functions(body)) != {name}:
        raise ValueError("Fixture substitution is not one exact HIA function")
    return raw.replace(old, body)


def source_interval():
    names = {"hia/" + n for n in {*ack_build.INPUTS, *log_build.INPUTS}}
    names.update((
        "hia/components.json", "hia/toolchain.lock.json", "hia/tools/toolchain.py",
        "hia/tests/native_support.py", "hia/tests/test_worker_journal_string_runs.py",
        "hia/platform/worker_journal_next_task/authoring/generate_state_parser.py",
        "hia/platform/worker_journal_ack_encode/authoring/generate_encoder.py",
        "hia/platform/worker_journal_ack_encode/qualification/legacy_string.hepta.txt",
        "hia/platform/worker_journal_ack_encode/build.py",
        "hia/platform/worker_journal_ack_encode/README.md",
        "hia/platform/worker_journal_ack_encode/qualification/cases.py",
        "hia/platform/worker_journal_log_encode/authoring/generate_encoder.py",
        "hia/platform/worker_journal_log_encode/build.py",
        "hia/platform/worker_journal_log_encode/README.md",
        "hia/platform/worker_journal_log_encode/qualification/cases.py",
        "hia/platform/worker_journal_log_append/README.md",
    ))
    return {name: identity(ROOT / name) for name in sorted(names)}


def runner(library, document):
    module = NativeModule.__new__(NativeModule)
    module.library = Path(library)
    module.functions = {fn["name"]: fn for fn in document["functions"]}
    module.exports = frozenset(("f0",))
    module.byte_exports = ("f0",)
    module.artifact_sha256 = sha(module.library.read_bytes())
    return module


def fixture_build(directory, raw, backend, expected_object=None):
    """Compile a retained HIA test fixture; never substitute a host result."""
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    from hepta.hia_program_native import build_program_machine

    directory.mkdir()
    (directory / "fixture.hepta").write_bytes(raw)
    checked = assemble_program(raw)
    document = checked.as_dict()
    save(directory / "core.json", document)
    obj, library = directory / "fixture.o", directory / "fixture.so"
    if backend == "direct":
        receipt = build_program_machine(checked, obj, kind="object", linker="ld",
                                        foreign_buffer_exports=(("f0", 1 << 20),))
        if receipt["ok"] is not True:
            raise ValueError("Actual Direct fixture compilation failed")
    elif backend == "selfhost":
        selected = dict(document)
        selected["module"] = "selfhost_elf"
        wire = render_assembly(selected).encode()
        (directory / "source.wire").write_bytes(wire)
        compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
        produced, receipt = ack_build.held_producer(directory / "producer", wire, compiler)
        if identity(compiler)["sha256"] != ack_build.COMPILER_SHA256:
            raise ValueError("Pinned native compiler changed during fixture emission")
        if expected_object is not None and sha(produced) != expected_object:
            raise ValueError("Exact historical native object was not reconstructed")
        obj.write_bytes(produced)
    else:
        raise ValueError("Unknown actual fixture backend")
    save(directory / "compiler.json", receipt)
    if backend == "selfhost":
        header, sections, symbols, _ = elf(obj.read_bytes())
        table = symbols(".symtab")
        exported = [r["name"] for r in table if r["section"] and r["info"] >> 4 == 1]
        if (header[1] != 1 or exported != ["f0"]
                or any(r["section"] == 0 and r["name"] for r in table)
                or any(s["type"] in (4, 9) for s in sections.values())):
            raise ValueError("Fixture native object imports/exports/relocations differ")
    linker = Path("/usr/bin/ld").resolve(strict=True)
    before = identity(linker)
    argv = [str(linker), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
            str(obj), "-lc", "-o", str(library)]
    result = subprocess.run(argv, capture_output=True, timeout=30, check=False)
    (directory / "link.stdout").write_bytes(result.stdout)
    (directory / "link.stderr").write_bytes(result.stderr)
    save(directory / "link.json", {"argv": argv, "exit_code": result.returncode,
                                  "timeout_seconds": 30, "linker": before})
    if result.returncode or result.stdout or result.stderr or identity(linker) != before:
        raise ValueError("Actual fixture link failed or linker identity changed")
    inspect_owned_shared_elf(library.read_bytes(), ("f0",))
    if backend == "selfhost":
        _, original, _, _ = elf(obj.read_bytes())
        _, linked, _, _ = elf(library.read_bytes())
        if original[".text"]["data"] != linked[".text"]["data"]:
            raise ValueError("Fixture link changed genuine HIA instructions")
    save(directory / "artifact.json", {"fixture": identity(directory / "fixture.hepta"),
                                      "object": identity(obj), "library": identity(library),
                                      "backend": backend, "test_fixture_only": True})
    return runner(library, document)


def private_case(text, *, cursor=0, phase=1, error=0, slot=0):
    raw = bytearray(b"\x73" * 256 + text)
    struct.pack_into("<QQ", raw, 128 + slot * 16, 0, len(text))
    scratch = bytearray(b"\xa7" * 160)
    struct.pack_into("<5Q", scratch, 0, cursor, phase, error, 0x123456789ABCDEF0, slot)
    # Huge cursors are used only for measurement or an already sticky refusal.
    # Every emitted write has a real ordinary allocation covering its full range.
    if phase == 1 and error == 0:
        if cursor > 32:
            raise ValueError("Measurement-only cursor cannot address an output fixture")
        capacity = cursor + 6 * len(text) + 19
    else:
        capacity = 37
    return [bytes(raw), b"\xa7" * capacity, bytes(scratch)]


class WorkerJournalStringRuns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("TRNM_JOURNAL_STRING_RUNS_EVIDENCE")
        cls.directory = ((Path(selected).absolute() if selected else
                          Path(tempfile.mkdtemp(prefix="trnm-journal-string-runs-"))) / "qualification")
        cls.directory.mkdir(parents=True, exist_ok=False)
        cls.before = source_interval()
        save(cls.directory / "source-before.json", cls.before)
        preflight = subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=ROOT,
                                   capture_output=True, timeout=30, check=False)
        (cls.directory / "preflight.stdout").write_bytes(preflight.stdout)
        (cls.directory / "preflight.stderr").write_bytes(preflight.stderr)
        if preflight.returncode:
            raise ValueError("Project preflight refused actual native qualification")
        pinned_toolchain()
        legacy = LEGACY.read_bytes()
        if sha(legacy) != LEGACY_SHA256:
            raise ValueError("Exact historical HIA helper excerpt differs")
        cls.modules = {}
        cls.composed = {}
        for name, owner in (("ack", ack_build), ("log", log_build)):
            checked, raw, _, _, _ = checked_source(HIA_ROOT / owner.SOURCE)
            old = replace_function(raw, "ja_string", legacy)
            if sha(old) != OLD_COMPOSED[name]:
                raise ValueError("Unchanged full legacy composition does not reconstruct exactly")
            cls.composed[name] = raw
            for backend in ("direct", "selfhost"):
                prefix = cls.directory / (name + "-" + backend)
                library, proof = owner.build(prefix, backend)
                cls.modules[name, backend, "new"] = runner(library, checked.as_dict())
                cls.modules[name, backend, "old"] = fixture_build(
                    cls.directory / (name + "-" + backend + "-legacy"), old, backend,
                    expected_object=OLD_OBJECT[name])
                if proof["source_inputs"] != proof["source_after"]:
                    raise ValueError("Product source changed during emission")
        for version, raw in (("new", cls.composed["ack"]),
                             ("old", replace_function(cls.composed["ack"], "ja_string", legacy))):
            probe = replace_function(raw, "f0", PROBE_ENTRY)
            for backend in ("direct", "selfhost"):
                cls.modules["probe", backend, version] = fixture_build(
                    cls.directory / ("probe-" + backend + "-" + version), probe, backend)
        cls.counts = {}

    @classmethod
    def tearDownClass(cls):
        after = source_interval()
        save(cls.directory / "source-after.json", after)
        save(cls.directory / "comparisons.json", cls.counts)
        if cls.before != after:
            raise AssertionError("Literal-run source interval changed")

    def compare(self, name, family, cases):
        observed = 0
        with gzip.open(self.directory / (name + ".jsonl.gz"), "xt", encoding="utf-8") as output:
            for backend in ("direct", "selfhost"):
                for begin in range(0, len(cases), 24):
                    part = cases[begin:begin + 24]
                    calls = [("f0", row) for row in part]
                    old = self.modules[family, backend, "old"].call_many(calls, timeout=60)
                    new = self.modules[family, backend, "new"].call_many(calls, timeout=60)
                    self.assertEqual(len(old), len(new))
                    for offset, (before, expected, actual) in enumerate(zip(part, old, new, strict=True)):
                        expected.require_returned()
                        actual.require_returned()
                        self.assertEqual((actual.value, actual.arguments),
                                         (expected.value, expected.arguments),
                                         (name, backend, begin + offset))
                        self.assertEqual(actual.arguments[0], before[0])
                        output.write(json.dumps({
                            "backend": backend, "case": begin + offset,
                            "status": actual.value,
                            "input": [base64.b64encode(x).decode() for x in before],
                            "output": [base64.b64encode(x).decode() for x in actual.arguments],
                            "legacy_identical": True}, separators=(",", ":")) + "\n")
                        observed += 1
        self.counts[name] = observed

    def test_canonical_generator_changes_only_the_pinned_string_function(self):
        raw = (HIA_ROOT / ack_build.SOURCE).read_bytes()
        self.assertEqual(raw, generate_encoder.generate().encode())
        own = functions(raw)
        unchanged = b"".join(body for name, body in own.items() if name != "ja_string")
        self.assertEqual(sha(unchanged), UNCHANGED_ACK_FUNCTIONS_SHA256)
        self.assertEqual(sha(LEGACY.read_bytes()), LEGACY_SHA256)
        self.assertEqual(own["ja_string"].count(b"buffer.copy_range("), 1)
        self.assertNotIn(b"buffer.copy_range(", LEGACY.read_bytes())
        self.assertEqual(log_build.INPUTS[ack_build.SOURCE], ack_build.SOURCE_SHA256)
        self.assertEqual(sha(raw), ack_build.SOURCE_SHA256)
        # This optimization adds no helper import or independent runtime owner.
        manifest = json.loads((HIA_ROOT / "components.json").read_bytes())
        self.assertEqual(manifest["includes"][ack_build.SOURCE], ack_build.INCLUDES)
        self.assertEqual(manifest["includes"][log_build.SOURCE], log_build.INCLUDES)

    def test_literal_runs_all_escapes_unicode_and_complete_private_buffers(self):
        strings = [b"", b"a", b"/", b"\x7f", "汉字🙂\u0080\u07ff\u0800\U0010ffff".encode()]
        strings.extend(b"x" * n for n in (7, 8, 9, 31, 32, 33, 127, 128, 255, 256, 257, 4096))
        for byte in (*range(32), 34, 92):
            strings.extend((b"" + bytes((byte,)), b"left" + bytes((byte,)) + b"right",
                            b"long" * 17 + bytes((byte,)) + "尾🙂".encode()))
        cases = [private_case(text, cursor=17, slot=i % 6) for i, text in enumerate(strings)]
        cases += [private_case(text, phase=0, slot=i % 6) for i, text in enumerate(strings)]
        self.compare("literal-and-escape", "probe", cases)

    def test_measurement_overflow_and_sticky_errors_match_all_scratch_bytes(self):
        strings = (b"", b"a", b"abcdef", b"abc\"def", b"ab\x00cd", b"\x01\x02", "汉🙂".encode())
        cases = []
        for cursor in (0, 1, 17, U64 - 15, U64 - 7, U64 - 6, U64 - 3, U64 - 2, U64 - 1, U64):
            for phase in (0, 2, U64):
                for error in (0, 7, 103, U64):
                    cases.extend(private_case(text, cursor=cursor, phase=phase, error=error)
                                 for text in strings)
        cases.extend(private_case(text, cursor=U64 - 1, phase=1, error=7) for text in strings)
        self.compare("overflow-and-sticky", "probe", cases)

    def test_public_ack_and_three_log_types_preserve_output_and_scratch(self):
        texts = ("", "a", "long" * 257, 'left"right', "before\\after", "\x00\b\t\n\f\r",
                 "汉字🙂\u2028\u2029", "".join(chr(n) for n in range(128)))
        ack, log = [], []
        for text in texts:
            raw = ack_packet((1 << 128) - 1, U64, (text, text, None, "", text), (4, 2, 3, 1, 0))
            ack.append([raw, b"\xa7" * (len(raw) * 6 + 1024), b"\xa7" * 160])
            ack.append([raw, b"\xa7" * 16, b"\xa7" * 160])
            for kind in (1, 2, 3):
                fields = (4, 3, 6)[kind - 1]
                raw = log_packet(kind, (1 << 128) - 1, U64, [text] * fields,
                                 nonce=U64 if kind == 3 else None,
                                 commit_rc=-(1 << 31) if kind == 1 else 0,
                                 reveal_rc=(1 << 31) - 1 if kind == 1 else 0,
                                 order=tuple(reversed(range(fields))))
                log.append([raw, b"\xa7" * (len(raw) * 6 + 1024), b"\xa7" * 160])
                log.append([raw, b"\xa7" * 16, b"\xa7" * 160])
        for rows, maker in ((ack, lambda value: ack_packet(strings=(value, None, None, None, None))),
                            (log, lambda value: log_packet(3, strings=[value] * 6))):
            for value in (b"valid" * 1024 + b"\xff", b"\xc0\x80", b"\xf4\x90\x80\x80"):
                rows.append([maker(value), b"\xa7" * 64, b"\xa7" * 160])
            for capacity in (0, 1, 31, 127):
                rows.append([maker(b"valid"), b"\xa7" * 1024, b"\xa7" * capacity])
        self.compare("public-ack", "ack", ack)
        self.compare("public-log-types", "log", log)


if __name__ == "__main__":
    unittest.main()
