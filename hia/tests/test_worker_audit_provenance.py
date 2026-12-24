"""Compare complete ordinary Worker provenance projection with the original Rust."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import tempfile
import tomllib
import unittest
from unittest import mock
from hia.tests.native_support import NativeModule

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/worker_agent/audit_provenance.hepta"
EVIDENCE_ROOT = None
INVALID, CAPACITY = 0xffffffff, 0xfffffffe
PAD = bytes((i * 73 + 0xa5) % 256 for i in range(173))
SCRATCH = bytes((i * 37 + 11) % 256 for i in range(193))
FUNCTION_PINS = {
    "is_invisible_filler": "1064a78befdcc1194eb7ee6bedb593f46329f120fee1b91e96e8c9d1a4bf799c",
    "normalized_optional_field": "c59e5a45832adb590e0455eb5ad2e93fbfe32db927fa7fc7b2b2879033c11070",
    "trim_boundary_audit_fillers": "9aee024c4e24f5f1df7fdb8b55e70aabb6b24fa4228f9e5af037e82e4cdda32c",
    "normalized_provider_request_id": "6242ae538c0c279235f719e7f95ba467c0afb0a6e3994f4498187ee17da4407a",
    "normalized_agent_protocol": "aef246b670223da85aa2b72204f801ba8f8fa108ce651fd0baef166e032f9bef",
    "normalized_compliance_profile": "a0d3b09c4397baa2b6b3d21745b69a61983ed7107dac24856c30c47e9286e490",
}
RUST_MAIN = r'''
use std::io::{self, Read, Write};
fn malformed() -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, "invalid WPP1 oracle request")
}
fn main() -> io::Result<()> {
    let mut input = Vec::new();
    io::stdin().read_to_end(&mut input)?;
    let mut at = 0usize;
    let mut output = Vec::new();
    while at < input.len() {
        let head = input.get(at..at.checked_add(8).ok_or_else(malformed)?)
            .ok_or_else(malformed)?;
        let n = usize::try_from(u64::from_le_bytes(head.try_into().unwrap()))
            .map_err(|_| malformed())?;
        at += 8;
        let frame = input.get(at..at.checked_add(n).ok_or_else(malformed)?)
            .ok_or_else(malformed)?;
        at += n;
        if frame.len() < 6 || &frame[..4] != b"WPP1" || frame[4] > 2 {
            return Err(malformed());
        }
        let raw = match frame[5] {
            0 if frame.len() == 6 => None,
            1 => Some(std::str::from_utf8(&frame[6..]).map_err(|_| malformed())?),
            _ => return Err(malformed()),
        };
        let projected = match frame[4] {
            0 => normalized_provider_request_id(raw),
            1 => normalized_agent_protocol(raw),
            2 => normalized_compliance_profile(raw),
            _ => unreachable!(),
        };
        let mut value = Vec::new();
        match projected {
            None => value.push(0),
            Some(text) => { value.push(1); value.extend(text.as_bytes()); }
        };
        let length = u32::try_from(value.len()).map_err(|_| malformed())?;
        output.extend(length.to_le_bytes());
        output.extend(value);
    }
    io::stdout().write_all(&output)
}
'''

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def frame(kind, text):
    if type(kind) is not int or kind not in range(3):
        raise ValueError("unknown WPP1 projection kind")
    if text is not None and not isinstance(text, (str, bytes)):
        raise TypeError("WPP1 payload must be text, bytes or None")
    payload = text.encode("utf-8") if isinstance(text, str) else text or b""
    return b"WPP1" + bytes((kind, text is not None)) + payload

def original_functions(root):
    path = root / "trillionnium/crates/trnm-worker-agent/src/main.rs"
    if not path.is_file() or path.stat().st_nlink != 1 or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("ordinary Worker normalization source is not a regular single-link file")
    raw = path.read_bytes()
    result = {}
    for name, wanted in FUNCTION_PINS.items():
        pattern = rb"(?ms)^(?:pub\(crate\) )?fn " + name.encode() + rb"\([^\n]*\n.*?^}\n"
        matches = re.findall(pattern, raw)
        if len(matches) != 1 or hashlib.sha256(matches[0]).hexdigest() != wanted:
            raise ValueError("ordinary Worker normalization source differs: " + name)
        result[name] = matches[0]
    return result

def protocol_aliases(functions):
    text = functions["normalized_agent_protocol"].decode()
    first, second = text.split('=> Some("mcp".to_string()),')
    aliases = {
        "mcp": re.findall(r'"([a-z0-9]+)"', first.split("match alias_key", 1)[1]),
        "a2a": re.findall(r'"([a-z0-9]+)"', second.split('=> Some("a2a".to_string()),', 1)[0]),
    }
    if (len(aliases["mcp"]), len(aliases["a2a"])) != (176, 204):
        raise ValueError("original protocol alias roster differs")
    for values in aliases.values():
        if {value.rstrip("0123456789") for value in values} != {
            value for value in values if not value[-1].isdigit()
        }:
            raise ValueError("original trailing-digit alias projection differs")
    return aliases

def hia_function(raw, name):
    matches = re.findall(rb"(?ms)^fn " + name.encode() + rb"\([^\n]*\n.*?^end(?:\n|$)", raw)
    if len(matches) != 1:
        raise ValueError("HIA function count differs: " + name)
    return matches[0]

def build_rust_oracle(out, root=None):
    root = ROOT if root is None else root
    functions = original_functions(root)
    joined = b"\n".join(functions.values())
    rust = os.environ.get("RUSTC", "rustc")
    pinned = tomllib.loads((root / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version_cmd = [rust, "--version"]
    version = subprocess.run(version_cmd, capture_output=True, check=False, timeout=10)
    (out / "rustc-version.stdout.raw").write_bytes(version.stdout)
    (out / "rustc-version.stderr.raw").write_bytes(version.stderr)
    if version.returncode or version.stdout.decode().split()[:2] != ["rustc", pinned]:
        raise ValueError("ordinary Worker normalization oracle requires pinned rustc")
    source = b"#![allow(dead_code)]\n" + joined + RUST_MAIN.encode()
    (out / "original-functions.rs").write_bytes(joined)
    (out / "oracle.rs").write_bytes(source)
    exe = out / "oracle"
    cmd = [rust, "--edition=2021", "-Dwarnings", "-O", str(out / "oracle.rs"), "-o", str(exe)]
    built = subprocess.run(cmd, capture_output=True, check=False, timeout=60)
    (out / "rustc.stdout.raw").write_bytes(built.stdout)
    (out / "rustc.stderr.raw").write_bytes(built.stderr)
    proof = {
        "function_sources": {name: identity(raw) for name, raw in functions.items()},
        "source": identity(source), "original_joined": identity(joined),
        "version_command": version_cmd, "version_returncode": version.returncode,
        "version_stdout": version.stdout.decode(), "command": cmd,
        "returncode": built.returncode,
    }
    if built.returncode == 0:
        proof["executable"] = identity(exe.read_bytes())
    (out / "proof.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    if built.returncode:
        raise AssertionError("ordinary Worker normalization oracle compilation failed")
    return exe, proof

def ask_oracle(exe, frames, evidence=None):
    request = b"".join(struct.pack("<Q", len(item)) + item for item in frames)
    command = [str(exe)]
    answer = subprocess.run(command, input=request, capture_output=True, check=False, timeout=60)
    if evidence is not None:
        evidence.mkdir(exist_ok=False)
        (evidence / "request.raw").write_bytes(request)
        (evidence / "stdout.raw").write_bytes(answer.stdout)
        (evidence / "stderr.raw").write_bytes(answer.stderr)
        (evidence / "command.json").write_text(json.dumps({
            "command": command, "returncode": answer.returncode,
            "executable": identity(exe.read_bytes()), "request": identity(request),
            "stdout": identity(answer.stdout), "stderr": identity(answer.stderr),
        }, indent=2, sort_keys=True) + "\n")
    if answer.returncode:
        raise AssertionError(("ordinary Worker normalization oracle execution failed", answer.returncode))
    offset, values = 0, []
    for _ in frames:
        if offset + 4 > len(answer.stdout):
            raise AssertionError("oracle result is incomplete")
        length, = struct.unpack_from("<I", answer.stdout, offset)
        offset += 4
        value = answer.stdout[offset:offset + length]
        if len(value) != length or not 1 <= length <= 129 or value[0] not in (0, 1):
            raise AssertionError("oracle value framing differs")
        if value[0] == 0 and value != b"\0" or value[0] == 1 and len(value) == 1:
            raise AssertionError("oracle Option encoding differs")
        value[1:].decode("ascii")
        values.append(value)
        offset += length
    if offset != len(answer.stdout):
        raise AssertionError("oracle has trailing results")
    return values

def generated_protocol_matchers(aliases):
    entries = []
    for canonical, values in aliases.items():
        for text in values:
            if text[-1].isdigit():
                continue
            words = tuple(int.from_bytes(text.encode()[8*i:8*i+8], "little") for i in range(6))
            entries.append((text, canonical, words))
    if len(entries) != 300 or max(len(item[0]) for item in entries) != 48:
        raise ValueError("effective original alias roster differs")
    grouped = {}
    for entry in entries:
        grouped.setdefault(entry[2][0], []).append(entry)
    groups = [(key, rows, "ap_protocol_group_" + str(i))
              for i, (key, rows) in enumerate(sorted(grouped.items()))]
    if len(groups) != 41:
        raise ValueError("original alias first-word groups differ")
    group_source = ""
    for _, rows, name in groups:
        initial = ",".join(f"w{i}:u64" for i in range(1, 6))
        group_source += (
            f"fn {name}({initial}) -> (u8) effects() entry(entry)\n"
            f"block entry({initial})\n  jump case_0(w1,w2,w3,w4,w5)\n"
        )
        for i, (_, canonical, words) in enumerate(rows):
            prefix = "c" + str(i)
            params = ",".join(f"{prefix}_w{j}:u64" for j in range(1, 6))
            group_source += f"block case_{i}({params})\n"
            prior = None
            for j in range(1, 6):
                group_source += (
                    f'  {prefix}_v{j}:u64 = const() {{"value":{words[j]}}}\n'
                    f"  {prefix}_e{j}:bool = compare.eq({prefix}_w{j},{prefix}_v{j})\n"
                )
                if prior:
                    group_source += f"  {prefix}_a{j}:bool = bool.and({prior},{prefix}_e{j})\n"
                    prior = f"{prefix}_a{j}"
                else:
                    prior = f"{prefix}_e{j}"
            tail = (f"case_{i+1}(" + ",".join(f"{prefix}_w{j}" for j in range(1, 6)) + ")"
                    if i+1 < len(rows) else "no()")
            group_source += f"  branch {prior} {canonical}() {tail}\n"
        results = dict.fromkeys(row[1] for row in rows)
        for canonical in results:
            group_source += (
                f"block {canonical}()\n"
                f'  {canonical}_result:u8 = const() {{"value":{1 if canonical == "mcp" else 2}}}\n'
                f"  ret({canonical}_result)\n"
            )
        group_source += 'block no()\n  no_result:u8 = const() {"value":0}\n  ret(no_result)\nend\n'
    counter, blocks = 0, []
    def fresh():
        nonlocal counter
        value = "n" + str(counter)
        counter += 1
        return value
    def params(label):
        return ",".join(f"{label}_w{i}:u64" for i in range(6))
    def args(label):
        return ",".join(f"{label}_w{i}" for i in range(6))
    def dest(label, source):
        return f"{label}({args(source)})" if label else "no()"
    def tree(items):
        label = fresh()
        middle = len(items) // 2
        word, _, group_name = items[middle]
        left = tree(items[:middle]) if middle else None
        right = tree(items[middle+1:]) if middle+1 < len(items) else None
        call_label = fresh()
        call_params = ",".join(f"{call_label}_w{i}:u64" for i in range(1, 6))
        call_args = ",".join(f"{call_label}_w{i}" for i in range(1, 6))
        blocks.append(
            f"block {call_label}({call_params})\n"
            f'  {call_label}_result:u8 = call({call_args}) {{"function":"{group_name}"}}\n'
            f"  ret({call_label}_result)"
        )
        call = f"{call_label}(" + ",".join(f"{label}_w{i}" for i in range(1, 6)) + ")"
        lines = (
            f"block {label}({params(label)})\n"
            f'  {label}_pivot:u64 = const() {{"value":{word}}}\n'
            f"  {label}_equal:bool = compare.eq({label}_w0,{label}_pivot)\n"
        )
        if left and right:
            cmp = fresh()
            lines += f"  branch {label}_equal {call} {dest(cmp,label)}"
            blocks.append(lines)
            blocks.append(
                f"block {cmp}({params(cmp)})\n"
                f'  {cmp}_pivot:u64 = const() {{"value":{word}}}\n'
                f"  {cmp}_less:bool = compare.lt({cmp}_w0,{cmp}_pivot)\n"
                f"  branch {cmp}_less {dest(left,cmp)} {dest(right,cmp)}"
            )
        else:
            lines += f"  branch {label}_equal {call} {dest(left or right,label)}"
            blocks.append(lines)
        return label
    top = tree(groups)
    return (
        "fn ap_protocol_match(w0:u64,w1:u64,w2:u64,w3:u64,w4:u64,w5:u64) -> (u8) effects() entry(entry)\n"
        "block entry(w0:u64,w1:u64,w2:u64,w3:u64,w4:u64,w5:u64)\n"
        f"  jump {top}(w0,w1,w2,w3,w4,w5)\n" + "\n".join(blocks) +
        '\nblock no()\n  no_result:u8 = const() {"value":0}\n  ret(no_result)\nend\n' +
        group_source
    ).encode()

def typed_cases(functions):
    seeds = [
        (0, None, b"\0"), (0, "", b"\0"),
        (0, "\0\u200bReq_7.v2\u2069\x7f", b"\x01Req_7.v2"),
        (0, "-req", b"\0"), (0, "REQ..__--7", b"\x01REQ..__--7"),
        (1, " \u3000Model Context Protocol v2.79\u0085", b"\x01mcp"),
        (1, "Google-Agent-to-Agent-HTTPv17", b"\x01a2a"),
        (1, "M\tCP", b"\0"), (1, "\u200bMCP", b"\0"),
        (2, "\u2001EU.AUDIT_1\u2029", b"\x01eu-audit-1"),
        (2, "a b", b"\x01a-b"), (2, "a  b", b"\0"),
        (2, "a\tb", b"\0"), (2, "9-z", b"\0"),
        (2, "a\\b/C.d_e", b"\x01a-b-c-d-e"),
    ]
    cases = [frame(kind, value) for kind, value, _ in seeds]
    expected = [value for _, _, value in seeds]
    aliases = protocol_aliases(functions)
    for values in aliases.values():
        for alias in values:
            for value in (
                alias, alias.upper(), "-".join(alias), alias + ".9.27",
                "\u3000" + alias + "\u0085", alias + "X", "9" + alias,
                alias + "." * (128 - len(alias)),
                alias + "." * (129 - len(alias)),
            ):
                cases.append(frame(1, value))
    fillers = [int(value, 16) for value in re.findall(
        rb"'\\u\{([0-9A-Fa-f]+)\}'", functions["is_invisible_filler"])]
    whitespace = [9, 10, 11, 12, 13, 32, 133, 160, 5760, *range(8192, 8203),
                  8232, 8233, 8239, 8287, 12288]
    edges = set(range(256))
    for cp in fillers + whitespace + [0x7ff, 0x800, 0xd7ff, 0xe000, 0xffff, 0x10000, 0x10ffff]:
        edges.update(range(max(0, cp - 2), min(0x10ffff, cp + 2) + 1))
    for cp in sorted(edges):
        if 0xd800 <= cp <= 0xdfff:
            continue
        char = chr(cp)
        for kind, base in ((0, "Req-7"), (1, "MCP"), (2, "EU-GDPR")):
            for value in (char + base + char, char + base, base + char,
                          base[:1] + char + base[1:], char):
                cases.append(frame(kind, value))
    punct = " !\"#$%&'()*+,-./:;<=>?@[\\]^_\x60{|}~"
    for alias in ("mcp", "a2a", "anthropicmodelcontextprotocol", "googleagenttoagentprotocolhttpv"):
        for char in punct:
            cases.append(frame(1, alias[:2] + char + alias[2:]))
    for left in "-_./\\ ":
        for right in "-_./\\ ":
            cases.extend((frame(2, "A" + left + right + "x"),
                          frame(2, "A" + left + "x" + right + "4")))
    for kind in range(3):
        for value in (None, "", " ", "\u3000" * 10000, "\0" * 10000,
                      "x" * 10000, "é😀", "\ufeff\u200b\u2069"):
            cases.append(frame(kind, value))
    for length in (1, 2, 63, 64, 65, 127, 128, 129, 130):
        value = "R" * length
        cases.extend((frame(0, value), frame(0, "\0\u200b" * 2500 + value + "\x7f\ufeff" * 2500)))
        profile = "a-" + "z" * max(0, length - 2)
        cases.extend((frame(2, profile), frame(2, "\u3000" * 5000 + profile + "\u0085" * 5000)))
    for length in (127, 128, 129):
        cases.extend((frame(1, "MCP" + "9" * (length - 3)),
                      frame(1, "." * (length - 3) + "MCP"),
                      frame(1, "M" + "." * (length - 3) + "CP")))
    rng = random.Random(0xA9D17)
    alphabet = "AaZz019._-/\\ !$\t\n\0\u0085\u200b\u3000é😀"
    for _ in range(384):
        value = "".join(rng.choices(alphabet, k=rng.randrange(150)))
        cases.extend(frame(kind, value) for kind in range(3))
    coverage = {
        "original_protocol_aliases": sum(map(len, aliases.values())),
        "effective_protocol_aliases": sum(len({v.rstrip("0123456789") for v in values}) for values in aliases.values()),
        "filler_codepoints": len(fillers), "whitespace_codepoints": len(whitespace),
        "unicode_edge_codepoints": len(edges), "typed_vectors": len(cases),
    }
    return cases, expected, coverage

class WorkerAuditProvenance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = original_functions(ROOT)
        if EVIDENCE_ROOT is None:
            temp = tempfile.TemporaryDirectory(prefix="worker-audit-provenance-")
            cls.addClassCleanup(temp.cleanup)
            cls.evidence = None
            oracle_dir = Path(temp.name)
        else:
            cls.evidence = Path(EVIDENCE_ROOT)
            oracle_dir = cls.evidence / "oracle"
            oracle_dir.mkdir(exist_ok=False)
        cls.oracle, cls.oracle_proof = build_rust_oracle(oracle_dir)
        cls.modules = []
        for backend in ("selfhost", "direct"):
            module = NativeModule(SOURCE, backend=backend, byte_exports=("f0",))
            cls.addClassCleanup(module.close)
            cls.modules.append((backend, module))
            if cls.evidence is not None:
                (cls.evidence / (backend + ".so")).write_bytes(module.library.read_bytes())
                (cls.evidence / (backend + ".receipt.json")).write_text(
                    json.dumps(module.receipt, indent=2, sort_keys=True) + "\n")
                (cls.evidence / (backend + ".core.json")).write_text(
                    json.dumps(module.document, sort_keys=True) + "\n")
        print("ordinary provenance Rust oracle " + json.dumps(cls.oracle_proof, sort_keys=True), flush=True)

    def test_complete_original_typed_projection_on_both_native_backends(self):
        cases, independent, coverage = typed_cases(self.original)
        evidence = None if self.evidence is None else self.evidence / "typed-oracle"
        expected = ask_oracle(self.oracle, cases, evidence)
        self.assertEqual(expected[:len(independent)], independent)
        for backend, native in self.modules:
            expected_exports = {"f0"}
            if backend == "direct":
                expected_exports.update({"ap_boundary", "ap_alpha", "ap_alnum",
                                         "ap_lower", "ap_protocol_match", "or_space"})
                expected_exports.update("ap_protocol_group_" + str(i) for i in range(41))
            self.assertEqual(native.exports, frozenset(expected_exports))
            for start in range(0, len(cases), 128):
                inputs = cases[start:start + 128]
                values = expected[start:start + 128]
                calls = native.call_many([("f0", (raw, PAD, SCRATCH)) for raw in inputs])
                for result, raw, want in zip(calls, inputs, values, strict=True):
                    result.require_returned()
                    self.assertEqual((result.value, tuple(result.arguments)),
                                     (len(want), (raw, want + PAD[len(want):], SCRATCH)),
                                     (backend, raw[:160]))
        coverage["native_calls"] = 2 * len(cases)
        if self.evidence is not None:
            (self.evidence / "typed-coverage.json").write_text(
                json.dumps(coverage, indent=2, sort_keys=True) + "\n")
        print("ordinary provenance typed coverage " + json.dumps(coverage, sort_keys=True), flush=True)

    def test_atomic_transport_capacity_utf8_and_none_contract(self):
        invalid = [b"WPP1\0\1"[:n] for n in range(6)]
        invalid += [b"BAD!\0\1abc", b"WPP1\3\1abc", b"WPP1\0\2",
                    b"WPP1\0\0x", b"WPP1\1\0x", b"WPP1\2\0x"]
        bad_utf8 = [b"\xff", b"\x80", b"\xc0\xa0", b"\xe0\x80\x80",
                    b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xe2\x80",
                    b"\xf0\x9f\x98", b"Req-7" + b" " * 25000 + b"\xff"]
        invalid.extend(frame(kind, value) for kind in range(3) for value in bad_utf8)
        cases = [(raw, initial, SCRATCH, INVALID, initial)
                 for raw in invalid for initial in (b"", PAD[:1], PAD)]
        valid = [frame(0, None), frame(1, ""), frame(2, " "),
                 frame(0, "A" * 128), frame(1, "Anthropic MCP Websocket v999"),
                 frame(2, "A-" + "z" * 62)]
        expected = ask_oracle(self.oracle, valid,
                             None if self.evidence is None else self.evidence / "capacity-oracle")
        for raw, want in zip(valid, expected, strict=True):
            for size in range(len(want)):
                initial = PAD[:size]
                cases.append((raw, initial, SCRATCH, CAPACITY, initial))
            for scratch in (b"", b"\x5a", SCRATCH):
                for initial in (PAD[:len(want)], PAD):
                    cases.append((raw, initial, scratch, len(want), want + initial[len(want):]))
        for backend, native in self.modules:
            for start in range(0, len(cases), 128):
                batch = cases[start:start + 128]
                calls = native.call_many([("f0", (raw, initial, scratch))
                                          for raw, initial, scratch, _, _ in batch])
                for result, (raw, initial, scratch, value, output) in zip(calls, batch, strict=True):
                    result.require_returned()
                    self.assertEqual((result.value, tuple(result.arguments)),
                                     (value, (raw, output, scratch)),
                                     (backend, raw[:100], len(initial)))
        counts = {"cases": len(cases), "native_calls": 2 * len(cases),
                  "invalid_cases": sum(row[3] == INVALID for row in cases),
                  "capacity_cases": sum(row[3] == CAPACITY for row in cases),
                  "successful_cases": sum(row[3] not in (INVALID, CAPACITY) for row in cases)}
        if self.evidence is not None:
            (self.evidence / "transport-coverage.json").write_text(
                json.dumps(counts, indent=2, sort_keys=True) + "\n")
        print("ordinary provenance transport coverage " + json.dumps(counts, sort_keys=True), flush=True)

    def test_original_alias_table_helpers_and_oracle_sources_are_exact(self):
        source = SOURCE.read_bytes()
        marker = b"fn ap_protocol_match("
        self.assertEqual(source.count(marker), 1)
        self.assertEqual(source[source.index(marker):],
                         generated_protocol_matchers(protocol_aliases(self.original)))
        points = [int(value, 16) for value in re.findall(
            rb"'\\u\{([0-9A-Fa-f]+)\}'", self.original["is_invisible_filler"])]
        emitted = [int(value) for value in re.findall(
            rb'filler_[0-9]+:u64 = const\(\) \{"value":([0-9]+)\}',
            hia_function(source, "ap_boundary"))]
        self.assertEqual(emitted, points)
        owner = (ROOT / "hia/src/oracle/values.hepta").read_bytes()
        for original_name, new_name in (("or_trim_start", "ap_trim_start"),
                                        ("or_trim_end", "ap_trim_end")):
            original = hia_function(owner, original_name)
            wanted = original.replace(("fn " + original_name + "(").encode(),
                                      ("fn " + new_name + "(").encode(), 1)
            wanted = wanted.replace(b'"function":"or_space"', b'"function":"ap_boundary"')
            self.assertEqual(hia_function(source, new_name), wanted)
        joined = b"\n".join(self.original.values())
        with tempfile.TemporaryDirectory(prefix="worker-audit-provenance-source-") as temp:
            root = Path(temp)
            main = root / "trillionnium/crates/trnm-worker-agent/src/main.rs"
            main.parent.mkdir(parents=True)
            for name, original in self.original.items():
                changed = original.replace(b"{", b"{ ", 1)
                main.write_bytes(joined.replace(original, changed, 1))
                with mock.patch.object(subprocess, "run") as run:
                    with self.assertRaisesRegex(ValueError,
                            "^ordinary Worker normalization source differs: " + name + "$"):
                        build_rust_oracle(root, root=root)
                    run.assert_not_called()
        print("ordinary provenance frozen-source guard: 6 originals, 380 aliases, 300 exact keys, 21 fillers", flush=True)


if __name__ == "__main__":
    unittest.main()
