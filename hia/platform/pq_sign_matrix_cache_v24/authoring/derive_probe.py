"""Derive a diagnostic stage probe from the exact frozen PQ signing functions.

This probe is not an owned production API. It retains the actual key state and
counts actual rejection attempts and A-polynomial samples without host crypto.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.tools.toolchain import checked_source

FROZEN_COMPOSED_SHA = "1864c90c1872a3d96cf565ae23bda2a6e5f34e30c5d88c6565bcb6f0eed2ab17"
HELPER_SHA = "5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"
FUNCTION = re.compile(r"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)")
CALL = re.compile(r'"function":"([A-Za-z_][A-Za-z_0-9]*)"')


def derive():
    _, raw, _, _, inputs = checked_source(ROOT / "hia/src/crypto/pq_auth_owner.hepta")
    if hashlib.sha256(raw).hexdigest() != FROZEN_COMPOSED_SHA:
        raise ValueError("Frozen composed PQ authority changed")
    helper = ROOT / "hia/platform/model_state_owner/authoring/structured_ssa.py"
    if hashlib.sha256(helper.read_bytes()).hexdigest() != HELPER_SHA:
        raise ValueError("Frozen structured author changed")
    spec = importlib.util.spec_from_file_location("v24_probe_ssa", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    frozen = {m.group(1): m.group() for m in FUNCTION.finditer(raw.decode())}
    api = module.signatures(raw.decode())
    del api["f0"]
    authored = module.compile_source((HERE / "authoring/probe.dsl.py").read_text(), api,
                                     program="trnm_pq_sign_matrix_cache_v24_probe")
    observed = {m.group(1): m.group() for m in FUNCTION.finditer(authored)}
    for function, old, new in (("ms_sign_loaded", "ms_attempt", "pr24_attempt"),
                                ("mk_matrix_row", "mk_sample_a", "pr24_sample")):
        before = '"function":"' + old + '"'
        after = '"function":"' + new + '"'
        if frozen[function].count(before) != 1:
            raise ValueError("Ambiguous frozen probe site: " + function)
        frozen[function] = frozen[function].replace(before, after)
    available = {**frozen, **observed}
    needed, pending = set(), ["f0"]
    while pending:
        name = pending.pop()
        if name in needed:
            continue
        if name not in available:
            raise ValueError("Missing actual HIA callee: " + name)
        needed.add(name)
        pending.extend(CALL.findall(available[name]))
    ordered = [name for name in observed if name in needed]
    ordered += [name for name in frozen if name in needed and name not in observed]
    text = authored.splitlines()[0] + "\n" + "".join(available[name] for name in ordered)
    binding = {"schema": "trnm.pq-sign-matrix-cache-probe.v24.inputs",
               "diagnostic_only": True, "production_api": False,
               "frozen_composed_sha256": FROZEN_COMPOSED_SHA,
               "source_inputs": {p.relative_to(ROOT).as_posix(): hashlib.sha256(value).hexdigest()
                                 for p, value in inputs if p.name != "components.json"},
               "helper_sha256": HELPER_SHA, "functions": len(ordered),
               "counter_bytes": 32, "counter_offset": 131328,
               "probe_sha256": hashlib.sha256(text.encode()).hexdigest()}
    return text, binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text, binding = derive()
    files = {"diagnostic-probe.hepta": text,
             "diagnostic-probe-inputs.json": json.dumps(binding, indent=2, sort_keys=True) + "\n"}
    for name, value in files.items():
        if args.check:
            if (HERE / name).read_text() != value:
                raise ValueError("Diagnostic source differs: " + name)
        else:
            (HERE / name).write_text(value)
    print(json.dumps({"mode": "check" if args.check else "write", "functions": binding["functions"],
                      "probe_sha256": binding["probe_sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
