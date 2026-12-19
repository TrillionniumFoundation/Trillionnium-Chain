"""Compose both measured transformations on frozen original V24 Core."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.pq_sign_twiddle_v28.authoring import derive as twiddle
from hia.platform.pq_sign_scalar_inline_v28.authoring import derive as scalar
from hia.tools import toolchain


def derive():
    toolchain.pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    products = {}
    record = {
        "schema": "trnm.pq-sign-optimized.v28.source-derivation",
        "baseline_head": "38d70ae2c253fcc42db52f05d316fb16ab99b3b6",
        "toolchain_revision": "f33d8da316de8fdf27b504371f1a5310997ff548",
        "transform_order": ["public_twiddle_two_nibble_tables", "five_checked_scalar_leaves"],
        "host_crypto_callbacks": False, "random_algorithm_changed": False,
        "compiler_budgets_changed": False, "whole_witness_deadline_qualified": False,
        "generator_inputs": {}, "sources": {},
    }
    for path in (Path(__file__).resolve(), Path(twiddle.__file__).resolve(), Path(scalar.__file__).resolve()):
        raw = path.read_bytes()
        record["generator_inputs"][path.relative_to(ROOT).as_posix()] = {
            "bytes": len(raw), "sha256": twiddle.digest(raw)}
    for name, expected in twiddle.INPUTS.items():
        path = ROOT / "hia/platform/pq_sign_matrix_cache_v24" / name
        raw = path.read_bytes()
        twiddle.need(twiddle.digest(raw) == expected, "The frozen V24 source changed")
        original = assemble_program(raw)
        lookup, lookup_record = twiddle.transform(original.as_dict())
        candidate, scalar_record = scalar.inline(lookup)
        counts = twiddle.admit(candidate)
        twiddle.need(counts["functions"] == (127 if name == "auth.hepta" else 84),
                     "Combined function count changed")
        twiddle.need(counts["operations"] == (7596 if name == "auth.hepta" else 5549),
                     "Combined operation count changed")
        twiddle.need(scalar_record["call_sites_expanded"] == 35,
                     "Combined scalar call census changed")
        candidate["module"] = "trnm_pq_sign_optimized_v28" + ("_probe" if name.startswith("cached") else "")
        text = render_assembly(candidate).encode()
        checked = assemble_program(text)
        twiddle.need(checked.as_dict() == candidate, "Combined Core round-trip changed")
        products[name] = text
        record["sources"][name] = {
            "input": {"path": path.relative_to(ROOT).as_posix(), "bytes": len(raw),
                      "sha256": twiddle.digest(raw)},
            "output": {"bytes": len(text), "sha256": twiddle.digest(text)},
            "core_sha256": checked.sha256, "counts_after": counts,
            "twiddle": lookup_record, "scalar_inline": scalar_record,
        }
    return products, record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    products, record = derive()
    products["source-derivation.json"] = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
    for name, raw in products.items():
        path = HERE / name
        if args.check:
            twiddle.need(path.read_bytes() == raw, "Combined source identity changed: " + name)
        else:
            twiddle.need(not path.exists(), "Refusing to overwrite a combined candidate: " + name)
            path.write_bytes(raw)
    print(json.dumps({"status": "V28_COMBINED_CHECKED" if args.check else "V28_COMBINED_WRITTEN",
                      "sources": {name: {key: row[key] for key in ("counts_after", "output")}
                                  for name, row in record["sources"].items()}}, sort_keys=True))


if __name__ == "__main__":
    main()
