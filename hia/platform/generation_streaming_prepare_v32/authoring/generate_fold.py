"""Author the V32 banked journal reducer without changing frozen components."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from unique_ssa import unique_blocks

HERE = Path(__file__).resolve().parent.parent
PREFIX = "platform/generation_streaming_prepare_v32/"
DISPATCH = "src/service_settlement/generation_replay_dispatch_v2.hepta"
INTENT = "src/service_settlement/generation_replay_intent_v2.hepta"
SETTLEMENT = "src/service_settlement/generation_replay_settlement_v2.hepta"
AUTHOR = "platform/model_state_owner/authoring/structured_ssa.py"
ROW = "platform/generation_sqlite_readback_v8/row_binding.hepta"
AUTHOR_SHA = "5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"
DISPATCH_SHA = "8dcae3871978259511e6fb823accabc5a2207f42220e1efff5f23e5a2ca2d82e"
INTENT_SHA = "b9294d8044b0202bfa9713da820e0b95dfc75f8b4883ec2db037d783450955cf"
SETTLEMENT_SHA = "ddb7053bdf4b113960f801c05e967b29696e0a7f75be257ac35915a99216d97f"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Frozen derivation point is not unique: " + before)
    return text.replace(before, after, 1)


def renamed_program(text, name):
    header, body = text.split("\n", 1)
    if not header.startswith("hia-asm.v1 hepta.hia.program.v8 "):
        raise ValueError("Frozen HIA program header differs")
    return "hia-asm.v1 hepta.hia.program.v8 " + name + "\n" + body


def derive(reference_root):
    root = Path(reference_root).resolve(strict=True) / "hia"
    author_raw = (root / AUTHOR).read_bytes()
    if digest(author_raw) != AUTHOR_SHA:
        raise ValueError("Pinned authoring translator changed")
    spec = importlib.util.spec_from_file_location("v32_frozen_structured_ssa", root / AUTHOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original = (root / DISPATCH).read_bytes()
    if digest(original) != DISPATCH_SHA:
        raise ValueError("Frozen dispatcher changed")
    dispatch = renamed_program(original.decode(), "trnm_generation_streaming_dispatch_v32")
    dispatch = replace_once(dispatch, "fn f0(", "fn g32_dispatch(")
    dispatch = replace_once(dispatch,
        "  operations_ok:bool = compare.le(operations,maximum_count)",
        '  maximum_operations:u64 = const() {"value":8192}\n'
        "  operations_ok:bool = compare.le(operations,maximum_operations)")
    if digest((root / INTENT).read_bytes()) != INTENT_SHA:
        raise ValueError("Frozen Intent reducer changed")
    if digest((root / SETTLEMENT).read_bytes()) != SETTLEMENT_SHA:
        raise ValueError("Frozen Settlement reducer changed")
    intent = renamed_program((root / INTENT).read_text(), "trnm_generation_streaming_intent_v32")
    intent = replace_once(intent, '  limit:u64 = const() {"value":4096}',
                          '  limit:u64 = const() {"value":8192}')
    intent = replace_once(intent, '  max:usize = const() {"value":131719}',
                          '  max:usize = const() {"value":262791}')
    settlement = renamed_program((root / SETTLEMENT).read_text(), "trnm_generation_streaming_settlement_v32")
    settlement = replace_once(settlement, '  max_keys:u64 = const() {"value":4096}',
                              '  max_keys:u64 = const() {"value":8192}')
    settlement = replace_once(settlement, '  max:usize = const() {"value":148335}',
                              '  max:usize = const() {"value":279407}')
    manifest = json.loads((root / "components.json").read_bytes())["includes"]
    substitutions = {INTENT: PREFIX + "intent.hepta", SETTLEMENT: PREFIX + "settlement.hepta"}
    retained = []
    for row in manifest[DISPATCH]:
        retained.append({"source": substitutions.get(row["source"], row["source"]),
                         "functions": row["functions"]})
    common = {"src/control_plane/core.hepta": ["cp_get", "cp_put", "cp_copy", "cp_wcopy", "cp_wout"]}
    fold_rows = [{"source": PREFIX + "dispatch.hepta", "functions": list(module.signatures(dispatch))},
                 {"source": PREFIX + "error_leaf.hepta", "functions": list(module.signatures((HERE / "error_leaf.hepta").read_text()))},
                 {"source": PREFIX + "codec.hepta", "functions": list(module.signatures((HERE / "codec.hepta").read_text()))},
                 {"source": ROW, "functions": ["gr8_row"]}, *retained]
    for row in manifest[ROW]:
        existing = next((x for x in fold_rows if x["source"] == row["source"]), None)
        if existing is None:
            fold_rows.append(row)
        else:
            existing["functions"] = sorted(set(existing["functions"]) | set(row["functions"]))
    fold_rows.extend({"source": source, "functions": functions} for source, functions in common.items())
    api = {}
    variants = {PREFIX + "dispatch.hepta": dispatch, PREFIX + "intent.hepta": intent,
                PREFIX + "settlement.hepta": settlement,
                PREFIX + "error_leaf.hepta": (HERE / "error_leaf.hepta").read_text()}
    variants[PREFIX + "codec.hepta"] = (HERE / "codec.hepta").read_text()
    for row in fold_rows:
        raw = variants[row["source"]] if row["source"] in variants else (root / row["source"]).read_text()
        signatures = module.signatures(raw)
        for name in row["functions"]:
            api[name] = signatures[name]
    api["g32_apply_owned"] = (["mutbuf", "mutbuf"], ["u32"])
    code = module.compile_source((HERE / "authoring/fold.dsl.py").read_text(), api,
                                 program="trnm_generation_streaming_fold_v32")
    code = code.replace("effects(read,write,trap)", "effects(alloc,read,write,trap)")
    code += "\n" + unique_blocks((HERE / "authoring/fold_owned.hepta.inc").read_text())
    fragment = {PREFIX + "fold.hepta": fold_rows, PREFIX + "dispatch.hepta": retained,
                PREFIX + "intent.hepta": manifest[INTENT],
                PREFIX + "settlement.hepta": manifest[SETTLEMENT],
                PREFIX + "error_leaf.hepta": [], PREFIX + "codec.hepta": []}
    return {"fold.hepta": code, "dispatch.hepta": dispatch, "intent.hepta": intent,
            "settlement.hepta": settlement,
            "component-fragment.json": json.dumps(fragment, indent=2) + "\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = derive(args.reference_root)
    for name, content in files.items():
        path = HERE / name
        if args.check:
            if path.read_text() != content:
                raise ValueError("Authored V32 source differs: " + name)
        else:
            path.write_text(content)
    print(json.dumps({"files": {name: {"bytes": len(value.encode()), "sha256": digest(value.encode())}
                                for name, value in files.items()}, "native_execution_qualified": False}))


if __name__ == "__main__":
    main()
