"""Versioned pure typed Value encoder, independent public benchmark byte buffers.

Only positive typed JSON Value serialization and its existing finite typed-tape
controls are in scope. No JSON wire parser, authentication, hash, or authority
code is selected. The original codec and its historical qualification stay
unchanged; this is a separate development candidate, never a replacement pin.
"""
from __future__ import annotations
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
INPUTS = (
    ("hia/src/codec/json_value_encode.hepta", "c5bbfa3378698e689dedab8c14618b56c3b3f67b9b0d929285c0fd4209eef8fd",
     ("f0", "je_u32", "je_string_size", "je_key_order", "je_walk")),
    ("hia/src/codec/json_number.hepta", "c02560bebfabee74def99d26b2308f044b0598c9a3e07ac85c9a709e5cd3e0dd",
     ("jf_format64", "jf_odd", "jf_power", "jf_pow10_m", "jf_pow10_hi", "jf_pow10_lo", "jf_fixup")),
    ("hia/src/bench/workload.hepta", "8f5a2b5c819521a4e4a53336e547f6648f278d95a561cef68470b387083f76a3",
     ("bench_get", "bench_put", "bench_read")),
    ("hia/src/math/binary64.hepta", "c88559a356bf721ed4a124d9c88f232ef11a12d1a9669f0eb77b6f83022dd8e0",
     ("fp64_product_high",)),
    ("hia/src/codec/json_primitives.hepta", "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f",
     ("value_utf8", "value_integer_size", "value_integer_write", "value_word")),
    ("hia/src/state/json_string.hepta", "cfc6dc4302db90b8e183532f7e46ee757850a719f194dbd08ce4581d5f835fbd",
     ("json_short_escape", "json_ascii_encode")),
)
CALLS = {b'"function":"tr_get"': b'"function":"bench_get"',
         b'"function":"tr_put"': b'"function":"bench_put"',
         b'"function":"tr_read"': b'"function":"bench_read"'}
HEADER = b"hia-asm.v1 hepta.hia.program.v8 trnm_json_typed_value_encode_bench_buffers_v1\n"

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def own_functions(raw: bytes) -> dict[str, bytes]:
    declarations = [x.decode() for x in re.findall(rb"(?m)^fn ([A-Za-z_][A-Za-z_0-9]*)\(", raw)]
    matches = list(re.finditer(rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)", raw))
    functions = {x.group(1).decode(): x.group(0) for x in matches}
    if len(declarations) != len(set(declarations)) or len(matches) != len(functions) or set(functions) != set(declarations):
        raise ValueError("ambiguous public function boundaries")
    return functions

def compose(root: Path = ROOT) -> tuple[bytes, dict]:
    blocks, names, records = [], set(), {}
    replacements = {old: 0 for old in CALLS}
    for relative, expected, selected in INPUTS:
        path = root / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("missing exact public input")
        raw = path.read_bytes()
        if sha(raw) != expected:
            raise ValueError("public input identity differs: " + relative)
        own = own_functions(raw)
        records[relative] = {"sha256": expected, "bytes": len(raw), "functions": {}}
        for name in selected:
            if name in names or name not in own:
                raise ValueError("duplicate or missing selected function")
            names.add(name)
            original = own[name]
            selected_bytes = original
            if relative in (INPUTS[0][0], INPUTS[1][0]):
                for old, new in CALLS.items():
                    replacements[old] += selected_bytes.count(old)
                    selected_bytes = selected_bytes.replace(old, new)
            records[relative]["functions"][name] = {
                "original_sha256": sha(original), "selected_sha256": sha(selected_bytes)
            }
            blocks.append(selected_bytes.rstrip() + b"\n")
    result = HEADER + b"".join(blocks)
    called = {x.decode() for x in re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"', result)}
    if len(names) != 22 or called - names or any(x.startswith(("tr_", "jn_")) for x in names | called):
        raise ValueError("unexpected selected typed encoder closure")
    if tuple(replacements.values()) != (9, 12, 1):
        raise ValueError("literal helper call replacement roster differs")
    return result, {"source_inputs": records, "functions": sorted(names),
                   "call_targets": sorted(called), "literal_replacements": {key.decode(): count for key, count in replacements.items()}}

def verify_core(raw: bytes):
    from hia.tools.toolchain import pinned_toolchain
    pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program
    core = assemble_program(raw).as_dict()
    if len(core["functions"]) != 22:
        raise ValueError("Core function roster changed")
    return {
        "functions": len(core["functions"]),
        "blocks": sum(len(f["blocks"]) for f in core["functions"]),
        "ops": sum(len(b["ops"]) for f in core["functions"] for b in f["blocks"]),
    }
