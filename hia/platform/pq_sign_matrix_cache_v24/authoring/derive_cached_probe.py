"""Derive a diagnostic call graph from the actual V24 cache authority.

Only counters and stage entry points are added; cryptographic stage bodies are
the actual separately generated authority. This is not an owned Witness API.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import derive_cache

CALL = re.compile(r'"function":"([A-Za-z_][A-Za-z_0-9]*)"')


def derive():
    raw, authority = derive_cache.derive()
    if (HERE / "auth.hepta").read_text() != raw:
        raise ValueError("Cached authority does not match its reproducible derivation")
    functions = {match.group(1): match.group() for match in derive_cache.FUNCTION.finditer(raw)}
    helper = derive_cache.helper_module()
    api = helper.signatures(raw)
    del api["f0"]
    probe = (HERE / "authoring/probe.dsl.py").read_text()
    offsets = {131328: 162056, 131336: 162064, 131344: 162072,
               131352: 162080, 131360: 162088}
    probe = re.sub(r"\b(?:131328|131336|131344|131352|131360)\b",
                   lambda match: str(offsets[int(match.group())]), probe)
    authored = helper.compile_source(probe, api, program="trnm_pq_sign_matrix_cache_v24_cached_probe")
    observed = {match.group(1): match.group() for match in derive_cache.FUNCTION.finditer(authored)}
    for function, old, new in (("ms_sign_loaded", "ms_attempt", "pr24_attempt"),
                              ("mk_matrix_row", "mk_sample_a", "pr24_sample"),
                              ("ms24_cached_sample", "mk_sample_a", "pr24_sample")):
        functions[function] = derive_cache.replace_once(functions[function],
            '"function":"' + old + '"', '"function":"' + new + '"', function)
    available = {**functions, **observed}
    needed, pending = set(), ["f0"]
    while pending:
        name = pending.pop()
        if name in needed:
            continue
        if name not in available:
            raise ValueError("Missing real cached HIA callee: " + name)
        needed.add(name)
        pending.extend(CALL.findall(available[name]))
    ordered = [name for name in observed if name in needed]
    ordered += [name for name in functions if name in needed and name not in observed]
    text = authored.splitlines()[0] + "\n" + "".join(available[name] for name in ordered)
    binding = {"schema": "trnm.pq-sign-matrix-cache.v24.cached-probe-inputs",
               "diagnostic_only": True, "production_api": False,
               "authority_sha256": authority["auth_sha256"],
               "frozen_composed_sha256": authority["frozen_composed_sha256"],
               "source_inputs": authority["source_inputs"],
               "functions": len(ordered), "private_work_bytes": 162056,
               "counter_bytes": 32, "counter_offset": 162056, "probe_work_bytes": 162088,
               "probe_sha256": hashlib.sha256(text.encode()).hexdigest()}
    return text, binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text, binding = derive()
    files = {"cached-probe.hepta": text,
             "cached-probe-inputs.json": json.dumps(binding, indent=2, sort_keys=True) + "\n"}
    for name, value in files.items():
        if args.check:
            if (HERE / name).read_text() != value:
                raise ValueError("Cached probe source differs: " + name)
        else:
            (HERE / name).write_text(value)
    print(json.dumps({"mode": "check" if args.check else "write", "functions": binding["functions"],
                      "probe_sha256": binding["probe_sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
