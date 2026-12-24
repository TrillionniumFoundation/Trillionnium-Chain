"""Derive the complete public readback and its single SQLite snapshot in HIA.

The generated program selects all I/O and constructs all nine original public
fields from the independently replayed native record bank. Python only authors
the source; it supplies no production readback result.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]
V32 = ROOT / "hia/platform/generation_streaming_prepare_v32"
V33 = ROOT / "hia/platform/generation_streaming_local_mutation_v33"
PROFILE = "platform/generation_streaming_readback_v44/readback.hepta"
AUTHOR = "hia/platform/model_state_owner/authoring/structured_ssa.py"
PHASES = {
    1: "after_begin", 20: "after_lookup", 40: "committed", 44: "codec_factory",
    45: "after_record", 100: "query_prepared", 101: "query_bound",
    102: "query_started", 103: "query_stepped", 104: "query_dropped",
    110: "scan_initialized", 111: "scan_prepared", 112: "scan_started",
    113: "scan_stepped", 114: "scan_applied", 115: "scan_dropped",
    116: "scan_finished", 201: "column_meta", 202: "column_bytes",
}
ACKS = {1, 40, 100, 101, 102, 104, 111, 112, 115}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def selected(source, names, *, exclude=False):
    definitions = {node.name: ast.get_source_segment(source, node)
                   for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}
    if not set(names) <= set(definitions):
        raise ValueError("Frozen readback function set differs")
    return "\n\n".join(raw for name, raw in definitions.items()
                       if (name in names) != exclude)


def entry():
    lines = ["def f0(r: readbuf, c: mutbuf, s: mutbuf) -> u32:",
             "    if length(c) != 1048576:", "        return 199",
             "    if length(s) != 1048576:", "        return 199",
             "    phase = cp_get(c, 0)", "    if phase == 0:",
             "        return g44b_start(r, c, s)"]
    for pc, name in ((899, "cleanup_started"), (900, "cleanup_dropped"),
                     (901, "cleanup_state"), (902, "cleanup_rolled_back")):
        lines += [f"    if phase == {pc}:", f"        return g44b_{name}(r, c, s)"]
    lines += ["    if length(r) < 8:", "        return g44b_fault(c, 50)",
              "    if cp_get(c, 8) != 32:", "        token = tr_read(r, 0)",
              "        if token != 0:", "            if length(r) != 16:",
              "                return g44b_fault(c, 51)", "            kind = tr_read(r, 8)",
              "            if any_bits(kind < 2, kind > 4):",
              "                return g44b_fault(c, 52)",
              "            return g44b_fail(c, kind, 0, token)",
              "    else:", "        if length(r) != 8:",
              "            return g44b_fault(c, 53)"]
    for pc, name in sorted(PHASES.items()):
        lines.append(f"    if phase == {pc}:")
        if pc in ACKS:
            lines += ["        if length(r) != 8:", "            return g44b_fault(c, 54)"]
        lines.append(f"        return g44b_{name}(r, c, s)")
    return "\n".join(lines + ["    return g44b_fault(c, 55)", ""])


def derive():
    pins = json.loads((HERE / "frozen-inputs.json").read_bytes())["source_sha256"]
    for relative, expected in pins.items():
        if sha((ROOT / relative).read_bytes()) != expected:
            raise ValueError("Frozen readback derivation input changed: " + relative)
    author = module("g44b_structured_author", ROOT / AUTHOR)
    sys.path.insert(0, str(V32 / "authoring"))
    shared = module("g44b_v32_author", V32 / "authoring/generate_prepare.py")
    retained = module("g44b_v33_author", V33 / "authoring/generate.py")
    unique = module("g44b_unique", V32 / "authoring/unique_ssa.py")
    rows = json.loads((V33 / "component-fragment.json").read_bytes())[
        "platform/generation_streaming_local_mutation_v33/mutate.hepta"]
    wanted = {"cp_get", "cp_put", "cp_copy", "cp_wcopy", "cp_wout", "tr_read",
              "generation_recovery_hash_context", "generation_recovery_checkpoint_prefix",
              "sha512_arena", "sha512_compress", "sha512_load64", "sha512_padding_byte",
              "sha512_rotr64", "sha512_state_init", "sha512_store64",
              "sha512_work_load64", "sha512_work_store64"}
    rows = [{"source": row["source"], "functions": [n for n in row["functions"] if n in wanted]}
            for row in rows if set(row["functions"]) & wanted]
    if {name for row in rows for name in row["functions"]} != wanted:
        raise ValueError("Frozen readback imports differ")
    api = {}
    for row in rows:
        signatures = author.signatures((ROOT / "hia" / row["source"]).read_text())
        api.update({name: signatures[name] for name in row["functions"]})
    common = selected((V32 / "authoring/prepare.dsl.py").read_text(), {
        "g32p_equal", "g32p_self_equal", "g32p_issue", "g32p_fault"})
    local = selected((V33 / "authoring/mutate.dsl.py").read_text(), {"g33m_after_lookup"})
    sql = selected((V32 / "authoring/sql.dsl.py").read_text(), {
        "g32p_scan_initialized", "g32p_scan_applied", "g32p_scan_finished"}, exclude=True)
    cleanup = selected((V32 / "authoring/transaction.dsl.py").read_text(), {
        "g32p_fail", "g32p_cleanup_started", "g32p_cleanup_dropped", "g32p_cleanup_state",
        "g32p_cleanup_rolled_back", "g32p_publish_error", "g32p_fold_failure",
        "g32p_codec_factory", "g32p_get32", "g32p_put32", "g32p_checkpoint"})
    owned = retained.function((V32 / "authoring/prepare_owned.hepta.inc").read_text(),
                              "g32p_fence_owned").replace("g32p_", "g44b_")
    owned = unique.unique_blocks(owned)
    api.update(author.signatures(owned))
    source_model = (ROOT / shared.SERVICE).read_text()
    profile = re.findall(r'^pub const PROFILE: &str = "([^\"]+)";', source_model, re.M)
    if profile != ["trnm-w1-risc0-3.0.6-poseidon2-join-v2"] or 'v.sdk == "3.0.6"' not in source_model:
        raise ValueError("Original admitted verifier profile or SDK differs")
    literals = shared.literals(ROOT) | {28: profile[0], 29: "3.0.6"}
    source = "\n\n".join((entry(), shared.literal_dsl(literals), common, local,
                          (HERE / "authoring/readback.dsl.py").read_text(), sql, cleanup))
    source = source.replace("g32p_", "g44b_").replace("g33m_", "g44b_")
    code = author.compile_source(source, api, program="trnm_generation_streaming_readback_v44")
    code = code.replace("effects(read,write,trap)", "effects(alloc,read,write,trap)") + "\n" + owned
    return {"readback.hepta": code,
            "component-fragment.json": json.dumps({PROFILE: rows}, indent=2) + "\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    values = derive()
    for name, content in values.items():
        path = HERE / name
        if args.check:
            if path.read_text() != content:
                raise ValueError("Derived readback source differs: " + name)
        else:
            path.write_text(content)
    print(json.dumps({"files": {name: {"bytes": len(raw.encode()), "sha256": sha(raw.encode())}
                               for name, raw in values.items()}, "native_executed": False}))


if __name__ == "__main__":
    main()
