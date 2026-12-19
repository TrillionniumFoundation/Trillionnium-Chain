"""Inline five checked scalar leaf bodies without changing their operations.

The input is the immutable V24 authority or its real diagnostic closure.
Names, types, operation attributes, checked arithmetic, traps, order, block
terminators and function definitions remain explicit Core data.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.tools import toolchain

LEAVES = ("md_div", "mp_add", "mp_mul", "mp_sub", "ms_norm")
MAX_NATIVE_OPERATIONS = 8192
SCALARS = {"bool", "u8", "u16", "u32", "u64", "usize"}
OPS = {
    "const", "int.div.checked", "int.add.checked", "int.mul.checked",
    "int.sub.checked", "int.rem.checked", "compare.gt", "int.sub.wrap", "select",
}
INPUTS = {
    "auth.hepta": "dbc11eb4b03f0f099f5ad18b471954898e690b6babbbba3b20a966cd9ff2d624",
    "cached-probe.hepta": "9de7536d4263352daa2a58396550e12cc19c68cf36367eb891fffbdd50191584",
}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def count_operations(program):
    return sum(len(block["ops"]) for fn in program["functions"] for block in fn["blocks"])


def leaf(function):
    need(set(function) == {"name", "params", "returns", "effects", "entry", "blocks"},
         "Unknown leaf function contract")
    need(len(function["blocks"]) == 1 and function["returns"] == ["u64"],
         "Leaf must have one block and one scalar return")
    block = function["blocks"][0]
    need(block["id"] == function["entry"] and block["params"] == function["params"],
         "Leaf entry arguments differ")
    need(all(param["type"] in SCALARS for param in function["params"]),
         "A buffer or resource cannot be inlined")
    need(block["term"]["op"] == "ret" and len(block["term"]["values"]) == 1,
         "Leaf must return exactly once")
    defined = {param["name"] for param in block["params"]}
    need(len(defined) == len(block["params"]) and block["ops"], "Ambiguous empty leaf")
    for instruction in block["ops"]:
        need(set(instruction) == {"op", "args", "out", "attrs"}
             and instruction["op"] in OPS and len(instruction["out"]) == 1,
             "Only known scalar operations are admitted")
        output = instruction["out"][0]
        need(output["type"] in SCALARS and output["name"] not in defined,
             "Non-scalar or duplicate leaf value")
        need(all(argument in defined for argument in instruction["args"]),
             "Leaf use precedes definition")
        defined.add(output["name"])
    returned = block["term"]["values"][0]
    need(returned == block["ops"][-1]["out"][0]["name"]
         and block["ops"][-1]["out"][0]["type"] == "u64",
         "Leaf result must be its final typed definition")
    return block


def inline(program, selected=LEAVES):
    """Expand only admitted calls; generate fresh names in the caller scope."""
    selected = tuple(selected)
    need(len(selected) == len(set(selected)) and set(selected) <= set(LEAVES),
         "Unknown or duplicate scalar leaf selection")
    functions = {fn["name"]: fn for fn in program["functions"]}
    need(len(functions) == len(program["functions"]), "Ambiguous function names")
    admitted = {name: leaf(functions[name]) for name in selected}
    result = copy.deepcopy(program)
    changes = []
    for function in result["functions"]:
        values = list(function["params"])
        for block in function["blocks"]:
            values += block["params"]
            values += [out for operation in block["ops"] for out in operation["out"]]
        types = {value["name"]: value["type"] for value in values}
        reserved = set(types)
        counter = 0
        for block in function["blocks"]:
            expanded = []
            for index, operation in enumerate(block["ops"]):
                callee_name = operation["attrs"].get("function") if operation["op"] == "call" else None
                if callee_name not in admitted:
                    expanded.append(operation)
                    continue
                callee = functions[callee_name]
                body = admitted[callee_name]
                need(operation["attrs"] == {"function": callee_name}
                     and len(operation["out"]) == 1
                     and operation["out"][0]["type"] == "u64"
                     and len(operation["args"]) == len(callee["params"]),
                     "Scalar call contract differs")
                need(all(types[argument] == parameter["type"] for argument, parameter
                         in zip(operation["args"], callee["params"])),
                     "Scalar call argument type differs")
                mapping = {parameter["name"]: argument for parameter, argument
                           in zip(callee["params"], operation["args"])}
                returned = body["term"]["values"][0]
                introduced = {}
                emitted = []
                for original in body["ops"]:
                    instruction = copy.deepcopy(original)
                    instruction["args"] = [mapping[name] for name in original["args"]]
                    local = original["out"][0]["name"]
                    if local == returned:
                        fresh = operation["out"][0]["name"]
                    else:
                        fresh = "v28_inline_" + str(counter)
                        counter += 1
                        while fresh in reserved:
                            fresh = "v28_inline_" + str(counter)
                            counter += 1
                        reserved.add(fresh)
                    mapping[local] = fresh
                    introduced[local] = fresh
                    instruction["out"][0]["name"] = fresh
                    types[fresh] = instruction["out"][0]["type"]
                    emitted.append(instruction)
                expanded.extend(emitted)
                changes.append({
                    "caller": function["name"], "block": block["id"], "index": index,
                    "callee": callee_name, "arguments": operation["args"],
                    "output": operation["out"], "renamed_definitions": introduced,
                    "original_operations": 1, "expanded_operations": len(emitted),
                })
            block["ops"] = expanded
    before, after = count_operations(program), count_operations(result)
    need(after == before + sum(row["expanded_operations"] - 1 for row in changes),
         "Operation census differs from exact call expansion")
    need(before <= MAX_NATIVE_OPERATIONS and after <= MAX_NATIVE_OPERATIONS,
         "Native compiler operation budget exceeded")
    return result, {
        "selected_leaves": list(selected), "operations_before": before,
        "operations_after": after, "call_sites_expanded": len(changes), "changes": changes,
        "function_definitions_removed": 0, "block_terminators_changed": 0,
        "arithmetic_operations_changed": False, "checked_traps_preserved": True,
        "native_operation_budget": MAX_NATIVE_OPERATIONS, "compiler_budget_changed": False,
    }


def derive():
    toolchain.pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    products = {}
    authority = {
        "schema": "trnm.pq-sign-scalar-inline.v28.source-derivation",
        "baseline_head": "38d70ae2c253fcc42db52f05d316fb16ab99b3b6",
        "toolchain_revision": "f33d8da316de8fdf27b504371f1a5310997ff548",
        "algorithm_changed": False, "rejection_sequence_changed": False,
        "matrix_cache_scope_changed": False, "private_work_bytes": 162056,
        "host_crypto_callbacks": False, "whole_witness_deadline_qualified": False,
        "sources": {},
    }
    for name, expected in INPUTS.items():
        source = ROOT / "hia/platform/pq_sign_matrix_cache_v24" / name
        raw = source.read_bytes()
        need(digest(raw) == expected, "Frozen V24 input changed: " + name)
        checked = assemble_program(raw)
        transformed, record = inline(checked.as_dict())
        transformed["module"] = "trnm_pq_sign_scalar_inline_v28" + ("_probe" if name.startswith("cached") else "")
        text = render_assembly(transformed).encode()
        admitted = assemble_program(text)
        need(admitted.as_dict() == transformed, "Core round-trip differs")
        products[name] = text
        authority["sources"][name] = {
            "input": {"path": source.relative_to(ROOT).as_posix(), "bytes": len(raw), "sha256": digest(raw)},
            "output": {"bytes": len(text), "sha256": digest(text)},
            "core_sha256": admitted.sha256, "functions": len(transformed["functions"]), **record,
        }
    return products, authority


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    products, authority = derive()
    products["source-derivation.json"] = (json.dumps(authority, sort_keys=True, indent=2) + "\n").encode()
    for name, raw in products.items():
        target = HERE / name
        if args.check:
            need(target.read_bytes() == raw, "Derived V28 source differs: " + name)
        else:
            need(not target.exists(), "Refusing to replace an existing derivation: " + name)
            target.write_bytes(raw)
    print(json.dumps({"status": "V28_DERIVATION_CHECKED" if args.check else "V28_DERIVATION_WRITTEN",
                      "sources": {name: {key: row[key] for key in ("functions", "operations_before",
                                  "operations_after", "call_sites_expanded", "output")}
                                  for name, row in authority["sources"].items()}}, sort_keys=True))


if __name__ == "__main__":
    main()
