"""Actual Direct/Selfhost equivalence for the sp_string ordinary-run change.

The reference is one exact historical HIA function. Both variants select the
same current helper bodies, including sp_utf8, whose separate optimization is
qualified independently. Full original Rust decoder qualification remains a
separate mandatory integration gate.
"""
import ast
import base64
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import time
import unittest

from hia.platform.worker_journal_next_task.authoring import generate_state_parser as author
from hia.platform.worker_journal_write.contract import elf
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, pinned_toolchain

ROOT = HIA_ROOT.parent
SOURCE = HIA_ROOT / "src/worker_agent/journal_state_parse.hepta"
LEGACY = HIA_ROOT / "platform/worker_journal_next_task/qualification/legacy_string.hepta.txt"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
LEGACY_SHA256 = "8b5a75e4b2cdf020607de0803bfd224aaa7bd6b4b73c25e1b9dead653238f307"
STRING_SHA256 = "7f42e2d795313904d4fb7c82e458f87e06b6d4f4559d3d3cecf686054547a30a"
UNCHANGED_OTHER_SHA256 = "43014268ff548ff54a9c1f0f2fc5de1241d51740f8b0bedacd5cce21d08b3ca6"
HELPERS = ("sp_get", "sp_put", "sp_peek", "sp_scalar", "sp_utf8", "sp_hex", "sp_string")
FIXED_HELPERS = {
    "sp_get": "d0dd5c9845e0ce08f145769a99a3180ad59be118a49f8b552147d3477d4ea968",
    "sp_put": "2a9311ee644d1dd422f0875173a2e864c001a82387e5e2b7b0a685fd4aa55c06",
    "sp_peek": "54cdceeba6ecaa7f17a46fdfacf4bd24d8722d77f7b53a283f927e3ebabc5d32",
    "sp_scalar": "f804577120572d366f1b5364f759f6115700b4050f75eeffd6ff34e8cce78d36",
    "sp_hex": "8fddd78d78bfef0c9b3b7957e1c6fa023caa17575e78592796880665d1cf3195",
}
U64 = (1 << 64) - 1
FUNCTION = re.compile(rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)")
ENTRY = b'''fn f0(raw:readbuf,ctx:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(raw:readbuf,ctx:mutbuf,scratch:mutbuf)
  status:u64 = call(raw,ctx,scratch) {"function":"sp_string"}
  narrow:u32 = int.cast(status) {"mode":"wrap"}
  ret(narrow)
end
'''


def require(value, message):
    if not value:
        raise ValueError(message)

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

def runner(library, document):
    module = NativeModule.__new__(NativeModule)
    module.library = Path(library)
    module.functions = {fn["name"]: fn for fn in document["functions"]}
    module.exports = frozenset(("f0",))
    module.byte_exports = ("f0",)
    module.artifact_sha256 = sha(module.library.read_bytes())
    return module

def held_producer(directory,wire,compiler):
    raw=compiler.read_bytes()
    require(sha(raw)==COMPILER_SHA256,"Exact string probe native compiler required")
    directory.mkdir()
    (directory/"native-compiler.elf").write_bytes(raw)
    (directory/"compiler.stdin.raw").write_bytes(wire)
    fd=os.memfd_create("trnm-string-probe-compiler",os.MFD_ALLOW_SEALING)
    try:
        at=0
        while at<len(raw):
            count=os.write(fd,raw[at:]);require(count>0,"Short fixed compiler capture");at+=count
        os.fchmod(fd,0o500)
        fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
        seals=fcntl.fcntl(fd,getattr(fcntl,"F_GET_SEALS",1034))
        require(seals==15,"Fixed native compiler capture is not sealed")
        argv=["/proc/self/fd/"+str(fd)]
        started=time.monotonic()
        try:
            p=subprocess.run(argv,input=wire,capture_output=True,timeout=30,
                             cwd=HIA_ROOT.parent,env={"PATH":""},pass_fds=(fd,))
            stdout,stderr,code,timed_out=p.stdout,p.stderr,p.returncode,False
        except subprocess.TimeoutExpired as error:
            stdout,stderr,code,timed_out=error.stdout or b"",error.stderr or b"",None,True
        for name,data in (("stdout",stdout),("stderr",stderr)):
            (directory/("compiler."+name+".raw")).write_bytes(data)
        proof={"argv":argv,"cwd":str(HIA_ROOT.parent),"environment":{"PATH":""},
               "pass_fds":[fd],"seals":seals,"compiler_sha256":sha(raw),
               "timeout_seconds":30,"timed_out":timed_out,"exit_code":code,
               "seconds":time.monotonic()-started,"stdin_sha256":sha(wire),
               "stdout_sha256":sha(stdout),"stderr_sha256":sha(stderr)}
        save(directory/"compiler.receipt.json",proof)
        require(code==0 and not timed_out and not stderr,"Actual held HIA compilation failed")
        return stdout,proof
    finally:
        os.close(fd)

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
        produced, receipt = held_producer(directory / "producer", wire, compiler)
        if identity(compiler)["sha256"] != COMPILER_SHA256:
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


def case(label, body, mode, *, expected=None, prefix=b'{"value":"', suffix=b""):
    raw = prefix + body + suffix
    ctx = bytearray((i * 29 + 113) & 255 for i in range(544))
    struct.pack_into("<Q", ctx, author.FIELDS["cursor"], len(prefix))
    struct.pack_into("<Q", ctx, author.FIELDS["string_mode"], mode)
    return {"label": label + ":mode=" + str(mode), "mode": mode, "prefix": len(prefix),
            "arguments": [raw, bytes(ctx), b"\xa7" * (len(raw) + 37)], "expected": expected}


def field(ctx, name):
    return struct.unpack_from("<Q", ctx, author.FIELDS[name])[0]


def sources():
    paths = {SOURCE, LEGACY, Path(__file__), Path(author.__file__),
             HIA_ROOT / "toolchain.lock.json", HIA_ROOT / "tools/toolchain.py",
             HIA_ROOT / "tests/native_support.py", HIA_ROOT / "platform/worker_journal_write/contract.py"}
    pending = [p for p in paths if p.suffix == ".py"]
    visited = set()
    while pending:
        path = pending.pop()
        if path in visited:
            continue
        visited.add(path)
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module] + [node.module + "." + alias.name for alias in node.names]
            for name in names:
                if not name.startswith("hia."):
                    continue
                base = ROOT.joinpath(*name.split("."))
                for candidate in (base.with_suffix(".py"), base / "__init__.py"):
                    if candidate.is_file() and candidate not in paths:
                        paths.add(candidate)
                        pending.append(candidate)
    return {p.relative_to(ROOT).as_posix(): identity(p) for p in sorted(paths)}


class WorkerJournalStringDecodeRuns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("TRNM_JOURNAL_STRING_DECODE_RUNS_EVIDENCE")
        cls.directory = ((Path(selected).absolute() if selected else
                          Path(tempfile.mkdtemp(prefix="trnm-string-decode-runs-"))) / "qualification")
        cls.directory.mkdir(parents=True, exist_ok=False)
        cls.before = sources()
        save(cls.directory / "source-before.json", cls.before)
        preflight = subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=ROOT,
                                   capture_output=True, timeout=30, check=False)
        (cls.directory / "preflight.stdout").write_bytes(preflight.stdout)
        (cls.directory / "preflight.stderr").write_bytes(preflight.stderr)
        require(preflight.returncode == 0, "Project preflight refused string probes")
        pinned_toolchain()
        own = functions(SOURCE.read_bytes())
        legacy = LEGACY.read_bytes()
        require(sha(legacy) == LEGACY_SHA256, "Exact legacy sp_string differs")
        require(sha(own["sp_string"]) == STRING_SHA256, "Exact ordinary-run sp_string differs")
        require(all(sha(own[n]) == expected for n, expected in FIXED_HELPERS.items()),
                "Unchanged parser helper bodies differ")
        cls.modules, cls.counts = {}, {}
        cls.helper_hashes = {name: sha(own[name]) for name in HELPERS}
        for version in ("old", "new"):
            selected = {name: own[name] for name in HELPERS}
            if version == "old":
                selected["sp_string"] = legacy
            raw = (b"hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_string_decode_probe_v1\n"
                   + ENTRY + b"\n".join(selected.values()))
            for backend in ("direct", "selfhost"):
                cls.modules[backend, version] = fixture_build(
                    cls.directory / (backend + "-" + version), raw, backend)
        save(cls.directory / "scope.json", {
            "current_helpers": cls.helper_hashes, "legacy_string_sha256": LEGACY_SHA256,
            "same_current_utf8_helper_used_on_both_sides": True,
            "utf8_transformation_qualified_by_this_module": False,
            "full_original_rust_parser_qualified_by_this_module": False,
            "stock_foreign_span_limit": 1 << 20, "call_timeout_seconds": 60})

    @classmethod
    def tearDownClass(cls):
        after = sources()
        save(cls.directory / "source-after.json", after)
        save(cls.directory / "comparisons.json", cls.counts)
        require(after == cls.before, "String run probe source interval changed")

    def compare(self, name, rows):
        observed = 0
        with gzip.open(self.directory / (name + ".jsonl.gz"), "xt", encoding="utf-8") as stream:
            for backend in ("direct", "selfhost"):
                for start in range(0, len(rows), 48):
                    part = rows[start:start + 48]
                    calls = [("f0", row["arguments"]) for row in part]
                    old = self.modules[backend, "old"].call_many(calls, timeout=60)
                    new = self.modules[backend, "new"].call_many(calls, timeout=60)
                    for row, prior, current in zip(part, old, new, strict=True):
                        prior.require_returned()
                        current.require_returned()
                        self.assertEqual((current.value, current.arguments), (prior.value, prior.arguments),
                                         (name, backend, row["label"]))
                        self.assertEqual(current.arguments[0], row["arguments"][0])
                        expectation = row["expected"]
                        if expectation is not None:
                            self.assertEqual(current.value, expectation["status"], row["label"])
                            for key in ("cursor", "position", "string_len"):
                                if key in expectation:
                                    value = expectation[key] + (row["prefix"] if key in ("cursor", "position") else 0)
                                    self.assertEqual(field(current.arguments[1], key), value, row["label"])
                            if "decoded" in expectation:
                                decoded = expectation["decoded"] if row["mode"] else b""
                                self.assertEqual(current.arguments[2], decoded + row["arguments"][2][len(decoded):])
                                self.assertEqual(field(current.arguments[1], "string_len"), len(decoded))
                        if row["mode"] == 0:
                            self.assertEqual(current.arguments[2], row["arguments"][2])
                        stream.write(json.dumps({
                            "backend": backend, "case": row["label"], "status": current.value,
                            "input": [base64.b64encode(v).decode() for v in row["arguments"]],
                            "output": [base64.b64encode(v).decode() for v in current.arguments],
                            "legacy_identical": True}, separators=(",", ":")) + "\n")
                        observed += 1
        self.counts[name] = observed

    def test_exact_generated_function_and_frozen_reference(self):
        raw = SOURCE.read_bytes()
        self.assertEqual(raw, author.generate().encode())
        own = functions(raw)
        self.assertEqual(sha(own["sp_string"]), STRING_SHA256)
        self.assertEqual(sha(LEGACY.read_bytes()), LEGACY_SHA256)
        # The separately owned sp_utf8 change can compose with this function.
        # Every remaining function must retain its exact original body.
        unchanged = b"".join(body for name, body in own.items() if name not in ("sp_string", "sp_utf8"))
        self.assertEqual(sha(unchanged), UNCHANGED_OTHER_SHA256)
        self.assertEqual(own["sp_string"].count(b"buffer.copy_range("), 1)
        self.assertNotIn(b"buffer.copy_range(", LEGACY.read_bytes())

    def test_literal_runs_all_escape_forms_and_complete_context(self):
        values = ["", "plain", "\"\\/", "汉字🙂\u0080\u07ff\u0800\ud7ff\ue000\U0010ffff",
                  "left\x00middle\nright", "".join(chr(i) for i in range(128))]
        values += ["x" * n for n in (1, 7, 8, 9, 31, 32, 127, 128, 255, 256, 257, 4096, 8192)]
        values += ["left" + chr(i) + "right🙂" for i in range(32)]
        rows = []
        for i, text in enumerate(values):
            for escaped in (False, True):
                body = json.dumps(text, ensure_ascii=escaped).encode()[1:]
                expected = {"status": 0, "cursor": len(body), "decoded": text.encode()}
                for mode in (0, 1, U64):
                    rows.append(case("literal-" + str(i) + "-" + str(escaped), body, mode,
                                     expected=expected, suffix=b',"tail":1}'))
        self.compare("literal-and-escapes", rows)

    def test_truncations_bad_escape_and_surrogate_state(self):
        seeds = [b'plain"', b'left\\nright"', b'left\\uD834\\uDD1Eright"',
                 'left汉🙂right"'.encode(), b'left\\u0041right"']
        rows = []
        for i, seed in enumerate(seeds):
            for end in range(len(seed) + 1):
                for mode in (0, 1, 2):
                    rows.append(case("truncated-" + str(i) + "-" + str(end), seed[:end], mode))
        broken = [b"\\", b"\\u", b"\\u0", b"\\u001", b'\\uZZZZ"', b'\\uD800x"',
                  b'\\uD800\\x"', b'\\uD800\\u0000"', b'\\uD800\\uD800"', b'\\uDC00"',
                  b'\\uD800\\uDC00"', b'\\uDBFF\\uDFFF"']
        broken += [b"left\\" + bytes((byte,)) + b'right"' for byte in range(256)]
        for i, body in enumerate(broken):
            for mode in (0, 1, U64):
                rows.append(case("escape-" + str(i), body, mode))
        self.compare("truncation-and-surrogates", rows)

    def test_control_error_positions_and_deferred_utf8_in_ignored_mode(self):
        rows = []
        for byte in range(32):
            for mode in (0, 1, U64):
                at = 2 + int(mode != 0)
                rows.append(case("control-" + str(byte), b"ab" + bytes((byte,)) + b'"', mode,
                                 expected={"status": 14, "cursor": at, "position": at}))
        invalid = [bytes((v,)) for v in (*range(128, 194), *range(245, 256))]
        invalid += [b"\xc2", b"\xe0\x80\x80", b"\xed\xa0\x80", b"\xf0\x80\x80\x80",
                    b"\xf4\x90\x80\x80", b"\xf0\x9f\x99", b"\xe1A\x80", b"\xc2A"]
        for i, bad in enumerate(invalid):
            for mode in (0, 1, 2):
                body = b"left" + bad + b'right"'
                expected = {"status": 0 if mode == 0 else 13, "cursor": len(body)}
                if mode:
                    expected["position"] = len(body)
                rows.append(case("utf8-" + str(i), body, mode, expected=expected))
                # The later raw control character wins before closing-quote
                # UTF-8 validation, even if the buffered prefix is not UTF-8.
                at = 4 + len(bad) + int(mode != 0)
                rows.append(case("utf8-control-" + str(i), b"left" + bad + b'\x00"', mode,
                                 expected={"status": 14, "cursor": at, "position": at}))
        for mode in (0, 1, U64):
            rows.append(case("empty-input", b"", mode, prefix=b"",
                             expected={"status": 3, "cursor": 0, "position": 0, "string_len": 0}))
        self.compare("control-and-utf8-order", rows)


if __name__ == "__main__":
    unittest.main()
