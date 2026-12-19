"""Derive settlement preparation HIA from unchanged V32/V33 transaction mechanics.

The structured source is authoring input only. Runtime business decisions are
compiled into settlement.hepta; neither this Python nor a Python state transition
is called by the production carrier.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]
V32 = ROOT / "hia/platform/generation_streaming_prepare_v32"
V33 = ROOT / "hia/platform/generation_streaming_local_mutation_v33"
PROFILE = "platform/generation_streaming_settlement_v42/settlement.hepta"
AUTHOR = "hia/platform/model_state_owner/authoring/structured_ssa.py"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def selected(source, names):
    tree = ast.parse(source)
    found = {node.name: ast.get_source_segment(source, node)
             for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names}
    if set(found) != set(names):
        raise ValueError("Frozen settlement derivation function set differs")
    return "\n\n".join(found.values())


def entry(phases, acks):
    lines = ["def f0(r: readbuf, c: mutbuf, s: mutbuf) -> u32:",
             "    if length(c) != 1048576:", "        return 199",
             "    if length(s) != 1048576:", "        return 199",
             "    phase = cp_get(c, 0)", "    if phase == 0:",
             "        return g42s_start(r, c, s)"]
    for pc, name in ((899, "cleanup_started"), (900, "cleanup_dropped"),
                     (901, "cleanup_state"), (902, "cleanup_rolled_back")):
        lines += [f"    if phase == {pc}:", f"        return g42s_{name}(r, c, s)"]
    lines += ["    if length(r) < 8:", "        return g42s_fault(c, 50)",
              "    if cp_get(c, 8) != 32:", "        token = tr_read(r, 0)",
              "        if token != 0:", "            if length(r) != 16:",
              "                return g42s_fault(c, 51)", "            kind = tr_read(r, 8)",
              "            if any_bits(kind < 2, kind > 4):",
              "                return g42s_fault(c, 52)",
              "            return g42s_fail(c, kind, 0, token)",
              "    else:", "        if length(r) != 8:",
              "            return g42s_fault(c, 53)"]
    for pc, name in sorted(phases.items()):
        lines.append(f"    if phase == {pc}:")
        if pc in acks:
            lines += ["        if length(r) != 8:", "            return g42s_fault(c, 54)"]
        lines.append(f"        return g42s_{name}(r, c, s)")
    return "\n".join(lines + ["    return g42s_fault(c, 55)", ""])


def derive():
    pins = json.loads((HERE / "frozen-inputs.json").read_bytes())["source_sha256"]
    for relative, expected in pins.items():
        if sha((ROOT / relative).read_bytes()) != expected:
            raise ValueError("Frozen settlement derivation input changed: " + relative)
    author = module("g42s_structured_author", ROOT / AUTHOR)
    sys.path.insert(0, str(V32 / "authoring"))
    shared = module("g42s_v32_author", V32 / "authoring/generate_prepare.py")
    retained = module("g42s_v33_author", V33 / "authoring/generate.py")
    unique = module("g42s_unique", V32 / "authoring/unique_ssa.py")
    rows = json.loads((V33 / "component-fragment.json").read_bytes())[
        "platform/generation_streaming_local_mutation_v33/mutate.hepta"]
    # Dispatch never calls the old event codec: the separately admitted fold
    # owns full event decoding. Retain only the explicitly needed dependencies.
    rows = [row for row in rows if row["source"] not in (
        "src/service_settlement/generation_event_codec_v2.hepta",
        "src/verification/closed_round.hepta")]
    api = {}
    for row in rows:
        signatures = author.signatures((ROOT / "hia" / row["source"]).read_text())
        api.update({name: signatures[name] for name in row["functions"]})
    prepare = (V32 / "authoring/prepare.dsl.py").read_text()
    common = selected(prepare, {
        "g32p_nonzero", "g32p_equal", "g32p_self_equal", "g32p_deadline",
        "g32p_issue", "g32p_fault", "g32p_after_clock", "g32p_after_funding",
        "g32p_field", "g32p_after_status", "g32p_hex", "g32p_after_output",
        "g32p_after_owner", "g32p_after_provider", "g32p_after_remaining"})
    local = selected((V33 / "authoring/mutate.dsl.py").read_text(), {
        "g33m_after_begin", "g33m_making", "g33m_after_lookup", "g33m_replay",
        "g33m_append", "g33m_after_apply", "g33m_after_append_finish"})
    common = retained.one(common, "if not any_bits(receipt, reserved):", "if not receipt:")
    local = retained.one(local, "cp_wcopy(c, 2048, 8248, n)", "cp_wcopy(c, 720000, 8248, n)")
    transaction = (V32 / "authoring/transaction.dsl.py").read_text()
    for before, after in (
            ("cp_wcopy(c, 2048, 8216, 866)", "cp_wcopy(c, 720000, 8216, cp_get(c, 376))"),
            ("return g32p_issue(c, 301, 2, 890)", "return g32p_issue(c, 301, 2, 24 + cp_get(c, 376))"),
            ("fill(frame, 0, 986, 0)", "fill(frame, 0, 120 + cp_get(c, 376), 0)"),
            ("cp_wout(c, 2048, frame, 120, 866)", "cp_wout(c, 720000, frame, 120, cp_get(c, 376))"),
            ("cp_put(c, 24, 72)", "cp_put(c, 4168, cp_get(c, 384))\n    cp_put(c, 24, 80)")):
        transaction = retained.one(transaction, before, after)
    original_owned = (V32 / "authoring/prepare_owned.hepta.inc").read_text()
    owned = "\n".join(retained.function(original_owned, name)
                      for name in ("g32p_fence_owned", "g32p_root_owned"))
    owned = retained.one(owned, '  size:usize = const() {"value":986}',
        '  payload_at:u64 = const() {"value":376}\n'
        '  payload:u64 = call(c,payload_at) {"function":"cp_get"}\n'
        '  header:u64 = const() {"value":120}\n'
        '  extent:u64 = int.add.wrap(header,payload)\n'
        '  size:usize = int.cast(extent) {"mode":"wrap"}')
    owned = owned.replace("g32p_", "g42s_").replace(
        '"function":"g42s_hash_row"', '"function":"g32p_hash_row"')
    owned = unique.unique_blocks(owned)
    api.update(author.signatures(owned))
    phases = {**retained.PHASES, **{i: shared.PHASES[i] for i in range(21, 30)}}
    phases[29] = "after_wire"
    source = "\n\n".join((entry(phases, retained.ACKS),
        shared.literal_dsl(shared.literals(ROOT)), common, local,
        (HERE / "authoring/settlement.dsl.py").read_text(),
        (V32 / "authoring/sql.dsl.py").read_text(), transaction,
        (V32 / "authoring/state_equal.dsl.py").read_text()))
    source = source.replace("g32p_", "g42s_").replace("g33m_", "g42s_")
    code = author.compile_source(source, api, program="trnm_generation_streaming_settlement_v42")
    code = code.replace("effects(read,write,trap)", "effects(alloc,read,write,trap)") + "\n" + owned
    return {"settlement.hepta": code,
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
                raise ValueError("Derived settlement source differs: " + name)
        else:
            path.write_text(content)
    print(json.dumps({"files": {name: {"bytes": len(raw.encode()), "sha256": sha(raw.encode())}
                               for name, raw in values.items()}, "native_executed": False}))


if __name__ == "__main__":
    main()
