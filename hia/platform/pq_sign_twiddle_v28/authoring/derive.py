"""Derive two small public twiddle decision trees from the actual original Core.

Only mp_twiddle changes. The original computes 1753**reverse8(index) mod 8380417.
Each table is produced by executing that original Core, then every low byte and
representative high bits are compared by the real Core interpreter.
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

INPUTS = {
    "auth.hepta": "dbc11eb4b03f0f099f5ad18b471954898e690b6babbbba3b20a966cd9ff2d624",
    "cached-probe.hepta": "9de7536d4263352daa2a58396550e12cc19c68cf36367eb891fffbdd50191584",
}
MODULUS = 8380417
BUDGETS = {"functions": 128, "blocks": 1536, "operations": 8192, "blocks_per_function": 256}
HIGH_LOW_BYTES = (0, 1, 15, 16, 17, 63, 127, 128, 129, 254, 255)
HIGH_PARTS = (1 << 8, 1 << 32, 1 << 63, ((1 << 64) - 1) ^ 255)


def need(value, reason):
    if not value:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def census(program):
    fs = program["functions"]
    return {"functions": len(fs), "blocks": sum(len(f["blocks"]) for f in fs),
            "operations": sum(len(b["ops"]) for f in fs for b in f["blocks"]),
            "blocks_per_function": max(len(f["blocks"]) for f in fs)}


def admit(program):
    counts = census(program)
    need(all(counts[key] <= limit for key, limit in BUDGETS.items()),
         "The fixed native compiler budget would be exceeded")
    return counts


def closure(program, twiddle=None):
    functions = {f["name"]: f for f in program["functions"]}
    params = [{"name": "index", "type": "usize"}]
    wrapper = {"name": "f0", "params": params, "returns": ["u64"], "effects": ["trap"],
               "entry": "entry", "blocks": [
                   {"id": "entry", "params": params, "ops": [
                       {"op": "call", "args": ["index"], "out": [{"name": "result", "type": "u64"}],
                        "attrs": {"function": "mp_twiddle"}}],
                    "term": {"op": "ret", "values": ["result"]}}]}
    return {"schema": program["schema"], "module": "v28_original_twiddle_control",
            "functions": [wrapper, copy.deepcopy(twiddle or functions["mp_twiddle"]),
                          copy.deepcopy(functions["mp_mul"])]}


def run_scalar(checked, value):
    from hepta.hia_program_runtime import execute_program
    result = execute_program(checked, "f0", [value])
    need(result["status"] == "returned" and len(result["values"]) == 1,
         "The actual Core twiddle did not return one value")
    return result["values"][0]


def op(name, result, kind, args=(), attrs=None):
    return {"op": name, "args": list(args), "out": [{"name": result, "type": kind}],
            "attrs": attrs or {}}


def const(name, value):
    return op("const", name, "u64", attrs={"value": value})


def lookup_function(low, high):
    need(len(low) == len(high) == 16 and all(type(x) is int and 0 < x < MODULUS for x in low + high),
         "Only the two complete public NTT tables are admitted")
    params = [{"name": "index", "type": "usize"}]
    blocks = [{"id": "entry", "params": params, "ops": [
        op("int.cast", "index64", "u64", ["index"], {"mode": "wrap"}),
        const("mask4", 15), op("bit.and", "low4", "u64", ["index64", "mask4"]),
        const("shift4", 4), op("int.shr.checked", "upper", "u64", ["index64", "shift4"]),
        op("bit.and", "high4", "u64", ["upper", "mask4"])],
        "term": {"op": "jump", "target": "low_0_16", "args": ["low4", "high4"]}}]

    def tree(label, start, stop, table):
        identifier = f"{label}_{start}_{stop}"
        index, carry = identifier + "_index", identifier + "_carry"
        local = [{"name": index, "type": "u64"}, {"name": carry, "type": "u64"}]
        if stop - start == 1:
            factor = identifier + "_factor"
            target = "high_0_16" if label == "low" else "done"
            arguments = [carry, factor]
            blocks.append({"id": identifier, "params": local, "ops": [const(factor, table[start])],
                           "term": {"op": "jump", "target": target, "args": arguments}})
            return
        middle = (start + stop) // 2
        pivot, condition = identifier + "_pivot", identifier + "_less"
        blocks.append({"id": identifier, "params": local,
                       "ops": [const(pivot, middle), op("compare.lt", condition, "bool", [index, pivot])],
                       "term": {"op": "branch", "cond": condition,
                                "then": {"target": f"{label}_{start}_{middle}", "args": [index, carry]},
                                "else": {"target": f"{label}_{middle}_{stop}", "args": [index, carry]}}})
        tree(label, start, middle, table)
        tree(label, middle, stop, table)

    tree("low", 0, 16, low)
    tree("high", 0, 16, high)
    done_params = [{"name": "low_factor", "type": "u64"}, {"name": "high_factor", "type": "u64"}]
    blocks.append({"id": "done", "params": done_params,
                   "ops": [const("modulus", MODULUS),
                           op("int.mul.checked", "product", "u64", ["low_factor", "high_factor"]),
                           op("int.rem.checked", "result", "u64", ["product", "modulus"])],
                   "term": {"op": "ret", "values": ["result"]}})
    return {"name": "mp_twiddle", "params": params, "returns": ["u64"], "effects": ["trap"],
            "entry": "entry", "blocks": blocks}


def transform(program):
    from hepta.hia_program import verify_program
    originals = {f["name"]: f for f in program["functions"]}
    original = originals["mp_twiddle"]
    need(original["params"] == [{"name": "index", "type": "usize"}]
         and original["returns"] == ["u64"] and original["effects"] == ["trap"],
         "The original typed twiddle contract changed")
    checked = verify_program(closure(program))
    low = [run_scalar(checked, i) for i in range(16)]
    high = [run_scalar(checked, i << 4) for i in range(16)]
    candidate = lookup_function(low, high)
    replacement = verify_program(closure(program, candidate))
    indices = list(range(256)) + [hi | lo for hi in HIGH_PARTS for lo in HIGH_LOW_BYTES]
    comparisons = []
    for index in indices:
        before, after = run_scalar(checked, index), run_scalar(replacement, index)
        need(before == after, "Original and candidate Core differ at index " + str(index))
        comparisons.append({"index": index, "original": before, "candidate": after})
    callers = []
    for function in program["functions"]:
        for block in function["blocks"]:
            for position, instruction in enumerate(block["ops"]):
                if instruction["op"] == "call" and instruction["attrs"].get("function") == "mp_twiddle":
                    callers.append({"function": function["name"], "block": block["id"], "position": position,
                                    "call": instruction, "full_caller_sha256": digest(canonical(function))})
    need([(c["function"], c["block"]) for c in callers] == [("mp_forward", "twiddle"), ("mp_inverse", "twiddle")],
         "The full authority's actual twiddle callers changed")
    result = copy.deepcopy(program)
    for i, function in enumerate(result["functions"]):
        if function["name"] == "mp_twiddle":
            result["functions"][i] = candidate
    before, after = admit(program), admit(result)
    record = {"counts_before": before, "counts_after": after, "fixed_native_limits": BUDGETS,
              "original_twiddle_sha256": digest(canonical(original)),
              "original_mul_sha256": digest(canonical(originals["mp_mul"])),
              "candidate_twiddle_sha256": digest(canonical(candidate)),
              "low_nibble_factors_from_original_core": low,
              "high_nibble_factors_from_original_core": high,
              "original_core_comparisons": comparisons, "actual_callers": callers,
              "ntt_forward_indices": {"first": 1, "last": 255},
              "ntt_inverse_indices": {"first": 255, "last": 1},
              "general_usize_behavior": "The original performs exactly eight low-bit reversal steps; all upper bits are discarded.",
              "typed_cast": "usize to u64 with mode wrap, unchanged",
              "constant_scope": "Public NTT index only; no message, secret, random or attempt-dependent table",
              "maximum_checked_product": (MODULUS - 1) ** 2,
              "unchanged_functions": len(program["functions"]) - 1}
    return result, record


def derive():
    toolchain.pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    products = {}
    report = {"schema": "trnm.pq-sign-twiddle.v28.source-derivation",
              "baseline_head": "38d70ae2c253fcc42db52f05d316fb16ab99b3b6",
              "toolchain_revision": "f33d8da316de8fdf27b504371f1a5310997ff548",
              "host_crypto_callbacks": False, "random_algorithm_changed": False,
              "whole_witness_deadline_qualified": False, "sources": {}}
    for name, expected in INPUTS.items():
        source = ROOT / "hia/platform/pq_sign_matrix_cache_v24" / name
        raw = source.read_bytes()
        need(digest(raw) == expected, "Frozen original V24 input changed: " + name)
        original = assemble_program(raw)
        candidate, record = transform(original.as_dict())
        candidate["module"] = "trnm_pq_sign_twiddle_v28" + ("_probe" if name.startswith("cached") else "")
        text = render_assembly(candidate).encode()
        admitted = assemble_program(text)
        need(admitted.as_dict() == candidate, "Core round-trip differs")
        products[name] = text
        report["sources"][name] = {
            "input": {"path": source.relative_to(ROOT).as_posix(), "bytes": len(raw), "sha256": digest(raw)},
            "output": {"bytes": len(text), "sha256": digest(text)}, "core_sha256": admitted.sha256, **record}
    return products, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    products, record = derive()
    products["source-derivation.json"] = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
    for name, raw in products.items():
        target = HERE / name
        if args.check:
            need(target.read_bytes() == raw, "Derived twiddle source changed: " + name)
        else:
            need(not target.exists(), "Refusing to overwrite an existing candidate: " + name)
            target.write_bytes(raw)
    print(json.dumps({"status": "V28_TWIDDLE_CHECKED" if args.check else "V28_TWIDDLE_WRITTEN",
                      "sources": {name: {key: row[key] for key in ("counts_before", "counts_after", "output")}
                                  for name, row in record["sources"].items()}}, sort_keys=True))


if __name__ == "__main__":
    main()
