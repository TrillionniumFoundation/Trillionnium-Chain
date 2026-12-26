"""Exact original ordinary Worker shell-name policy versus both native HIA backends.

The oracle compiles the three actual retained Rust function bodies after verifying
their exact hashes. This test does not execute any shell or external program.
"""
import hashlib
import os
from pathlib import Path
import random
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
WORKER = ROOT / "trillionnium/crates/trnm-worker-agent/src"
SOURCE = ROOT / "hia/src/worker_agent/shell_program_classification.hepta"
ORIGINALS = [('command_runtime_parse.rs', 'pub(crate) fn is_forbidden_shell_program(', '1b6d47940b66a2a97f70b18868fdceed3ee53e95f3b4d7c65efc900d30af1fb0'), ('llm_runtime_exec.rs', 'fn is_forbidden_shell_program(', '69994bb66c6dea8aba679396a53f4264c8b747314a46fe93382e77fb34351108'), ('main.rs', 'fn is_forbidden_shell_program_original(', '2e9589ca691177accbc58b6b32655346ad67d46cfce3f77f2734e39e85214c01')]
OUTPUT = b"\xa5" * 7
SCRATCH = b"\x7d" * 17
SHELLS = ("sh", "bash", "zsh", "dash", "ksh", "csh", "tcsh", "fish", "cmd",
          "powershell", "pwsh")


def original_function(path, declaration):
    raw = path.read_bytes()
    start = raw.index(declaration.encode())
    end = raw.index(b"\n}\n", start) + 2
    return raw[start:end]


def rust_reference(directory):
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    rustc = os.environ.get("RUSTC", "rustc")
    version = subprocess.run([rustc, "--version"], check=True, capture_output=True,
                             text=True, timeout=10).stdout.split()
    if version[:2] != ["rustc", pin]:
        raise ValueError("Original Worker oracle requires pinned rustc")
    src = directory / "oracle.rs"
    modules = []
    for index, (relative, declaration, digest) in enumerate(ORIGINALS):
        body = original_function(WORKER / relative, declaration)
        if hashlib.sha256(body).hexdigest() != digest:
            raise ValueError("Original shell classifier source identity changed: " + relative)
        function_name = declaration.split("fn ", 1)[1].split("(", 1)[0]
        modules.append(f"mod original_{index} {{\nuse std::path::Path;\n".encode()
                       + body
                       + ("\npub fn evaluate(program: &str) -> bool { " + function_name
                          + "(program) }\n}\n").encode())
    src.write_bytes(b"".join(modules) + br"""
use std::io::{self, Read, Write};
fn main() -> io::Result<()> {
    let mut packets = Vec::new();
    io::stdin().read_to_end(&mut packets)?;
    let mut stream = packets.as_slice();
    let mut result = Vec::new();
    while !stream.is_empty() {
        let (size, bytes) = stream.split_at(4);
        let n = u32::from_le_bytes(size.try_into().unwrap()) as usize;
        let (packet, remaining) = bytes.split_at(n);
        let program = std::str::from_utf8(packet).expect("valid Rust string input");
        let a = original_0::evaluate(program);
        let b = original_1::evaluate(program);
        let c = original_2::evaluate(program);
        assert_eq!((a,a),(b,c), "ordinary Rust shell classifiers diverged");
        result.push(u8::from(a));
        stream = remaining;
    }
    io::stdout().write_all(&result)
}
""")
    exe = directory / "oracle"
    subprocess.run([rustc, "--edition=2021", "-Dwarnings", str(src), "-o", str(exe)],
                   check=True, capture_output=True, timeout=25)
    return exe


class WorkerShellProgram(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix="trnm-worker-shell-")
        cls.addClassCleanup(tmp.cleanup)
        cls.original = rust_reference(Path(tmp.name))
        cls.native = {}
        for backend in ("selfhost", "direct"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.native[backend] = module

    def parity(self, programs, known=None):
        packets = [s.encode("utf-8") for s in programs]
        payload = b"".join(len(path).to_bytes(4, "little") + path for path in packets)
        expected = subprocess.run([str(self.original)], input=payload, check=True,
                                  capture_output=True, timeout=20).stdout
        self.assertEqual(len(expected), len(programs))
        if known is not None:
            self.assertEqual(expected, bytes(known))
        for backend, native in self.native.items():
            with self.subTest(backend=backend):
                self.assertEqual(native.exports, frozenset({"f0"}))
                results = native.call_many(
                    [("f0", (path, OUTPUT, SCRATCH)) for path in packets], timeout=60)
                for actual, path, want in zip(results, packets, expected, strict=True):
                    actual.require_returned()
                    self.assertEqual((actual.value, tuple(actual.arguments)),
                                     (want, (path, OUTPUT, SCRATCH)), repr(path[:120]))

    def test_original_shell_basename_semantics(self):
        positive = []
        for name in SHELLS:
            positive.extend((name, name.upper(), "/usr/bin/" + name, "./" + name,
                             "a//" + name + "///./.", "中文/" + name,
                             "\x00/" + name))
        negative = ["", ".", "..", "/", "///", "././", "bash/..", "bash/../.",
                    "bash.exe", "powershell.exe", "fishcake", "unbash", "x/sh/y",
                    "C:\\Windows\\cmd", "bash\\", "b\x00ash", "sh\x00",
                    "ＢＡＳＨ", " bAsh", "bash ", "bäsh", "bash/../.."]
        positive.extend(("C:/Windows/cmd", "a/../bash", "bash/.", "/bin//Sh///"))
        self.parity(positive + negative, [1] * len(positive) + [0] * len(negative))

    def test_seeded_lexical_differential(self):
        rng = random.Random(4814726)
        tokens = ("", ".", "..", "/", "//", "./", "\\", "\x00", "目录", "é", "A",
                  "q", " ", "cmd.exe", "ＰＷＳＨ", *SHELLS, *(s.upper() for s in SHELLS))
        paths = ["".join(rng.choices(tokens, k=rng.randrange(1, 14))) for _ in range(768)]
        paths.extend(("x" * 65536 + "/bash", "z/" * 32768 + "CSh",
                      "powershell" + "/." * 32768, "x" * 65536, "dash/" + "." * 8192))
        self.parity(paths)

    def test_ascii_case_permutations(self):
        paths = []
        for name in SHELLS:
            for bits in range(1 << len(name)):
                paths.append("".join(c.upper() if bits & (1 << j) else c
                                     for j, c in enumerate(name)))
        self.parity(paths, [1] * len(paths))

    def test_full_path_and_leaf_profiles_link_with_distinct_contracts(self):
        from hia.tools.toolchain import build_native
        with tempfile.TemporaryDirectory(prefix="trnm-worker-shell-colink-") as temporary:
            directory = Path(temporary)
            objects = []
            for source, symbol in (
                (SOURCE, "trnm_worker_shell_program_hia_v1"),
                (ROOT / "hia/src/worker_agent/shell_program.hepta",
                 "trnm_worker_shell_leaf_hia_v1"),
            ):
                original = directory / (symbol + "-original.o")
                renamed = directory / (symbol + ".o")
                receipt, _ = build_native(
                    source, original, kind="object", byte_exports=("f0",),
                    backend="selfhost", compiler=os.environ.get("HIA_NATIVE_COMPILER"),
                    compiler_sha256=os.environ.get("HIA_NATIVE_COMPILER_SHA256"))
                self.assertTrue(receipt["claims"]["self_hosted"])
                self.assertFalse(receipt["claims"]["fallback_used"])
                subprocess.run(["objcopy", "--redefine-sym", "f0=" + symbol,
                                str(original), str(renamed)],
                               check=True, capture_output=True, timeout=30)
                objects.extend(("-C", "link-arg=" + str(renamed)))
            executable = directory / "both-profiles"
            subprocess.run([
                os.environ.get("RUSTC", "rustc"), "--edition=2021", "--test",
                "-Dwarnings", "-C", "opt-level=2",
                str(ROOT / "hia/tests/rust_worker_shell_profiles_coexist.rs"),
                *objects, "-o", str(executable),
            ], check=True, capture_output=True, timeout=30)
            subprocess.run([str(executable)], check=True, capture_output=True, timeout=30)
