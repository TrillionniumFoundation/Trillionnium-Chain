"""Derive a separate PQ authority with a private, per-call ML-DSA-65 A cache.

The pinned predecessor remains byte-for-byte unchanged. The original sampling,
polynomial arithmetic, rejection order, encoding and self-verifier are retained.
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
OLD_WORK, CACHE_OFFSET, CACHE_BYTES, MASK_OFFSET, WORK_BYTES = 131328, 131328, 30720, 162048, 162056
OWNER_EXTENTS = {"f0": 3, "pa_public_init": 4, "pa_seed": 5, "pa_sign": 3,
                 "pa_pending_clear": 1, "pa_begin": 1, "pa_finish": 1}


def helper_module():
    path = ROOT / "hia/platform/model_state_owner/authoring/structured_ssa.py"
    if hashlib.sha256(path.read_bytes()).hexdigest() != HELPER_SHA:
        raise ValueError("Frozen structured author changed")
    spec = importlib.util.spec_from_file_location("v24_cache_ssa", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise ValueError("Ambiguous frozen derivation site: " + label)
    return text.replace(old, new)


def derive():
    _, raw, _, _, inputs = checked_source(ROOT / "hia/src/crypto/pq_auth_owner.hepta")
    if hashlib.sha256(raw).hexdigest() != FROZEN_COMPOSED_SHA:
        raise ValueError("Frozen composed PQ authority changed")
    frozen = {match.group(1): match.group() for match in FUNCTION.finditer(raw.decode())}
    if len(frozen) != 125:
        raise ValueError("Frozen PQ function inventory changed")
    authored = helper_module().compile_source((HERE / "authoring/cache.dsl.py").read_text(),
                 helper_module().signatures(raw.decode()), program="trnm_pq_sign_matrix_cache_v24")
    extra = {match.group(1): match.group() for match in FUNCTION.finditer(authored)}
    if set(extra) != {"ms24_cached_sample"}:
        raise ValueError("Unexpected cache helper")
    derived = dict(frozen)
    changes = {}
    for name, expected in OWNER_EXTENTS.items():
        old, new = '{"value":131328}', '{"value":162056}'
        if derived[name].count(old) != expected:
            raise ValueError("Frozen owner work extent changed: " + name)
        derived[name] = derived[name].replace(old, new)
        changes[name] = {"work_extent_constants": expected}
    if sum(value.count('{"value":131328}') for value in frozen.values()) != 18:
        raise ValueError("Additional frozen work extent is unaccounted for")
    derived["ms_attempt"] = replace_once(derived["ms_attempt"],
        '"function":"mk_matrix_row"', '"function":"ms24_matrix_row"', "ms_attempt")
    changes["ms_attempt"] = {"matrix_row_call": "ms24_matrix_row"}
    matrix = replace_once(frozen["mk_matrix_row"], "fn mk_matrix_row(", "fn ms24_matrix_row(", "matrix name")
    matrix = replace_once(matrix, '"function":"mk_sample_a"',
                          '"function":"ms24_cached_sample"', "matrix sampler")
    # Hoist the immutable cache address once per column, alongside the unchanged
    # sampler. Carry only this address through the coefficient loop. All original
    # multiply/accumulate/inverse operations and rejection branches remain exact.
    matrix = replace_once(matrix, '  jump b6(v43,v44,v45,v46,v47,v48,v49,v51)\n',
        '  v104:u64 = const() {"value":5}\n'
        '  v105:u64 = int.mul.wrap(v45,v104)\n'
        '  v106:u64 = int.add.wrap(v105,v49)\n'
        '  v107:u64 = const() {"value":1024}\n'
        '  v108:u64 = int.mul.wrap(v106,v107)\n'
        '  v109:u64 = const() {"value":131328}\n'
        '  v110:u64 = int.add.wrap(v109,v108)\n'
        '  jump b6(v43,v44,v45,v46,v47,v48,v49,v51,v110)\n', "matrix cached coefficient base")
    matrix = replace_once(matrix,
        'block b6(v52:mutbuf,v53:u64,v54:u64,v55:u64,v56:u64,v57:u64,v58:u64,v59:u64)\n',
        'block b6(v52:mutbuf,v53:u64,v54:u64,v55:u64,v56:u64,v57:u64,v58:u64,v59:u64,v111:u64)\n',
        "matrix coefficient loop address parameter")
    matrix = replace_once(matrix,
        '  branch v61 b7(v52,v53,v54,v55,v56,v57,v58,v59) b8(v52,v53,v54,v55,v56,v57,v58)\n',
        '  branch v61 b7(v52,v53,v54,v55,v56,v57,v58,v59,v111) b8(v52,v53,v54,v55,v56,v57,v58)\n',
        "matrix coefficient address edge")
    matrix = replace_once(matrix,
        'block b7(v62:mutbuf,v63:u64,v64:u64,v65:u64,v66:u64,v67:u64,v68:u64,v69:u64)\n'
        '  v78:u64 = const() {"value":3072}\n',
        'block b7(v62:mutbuf,v63:u64,v64:u64,v65:u64,v66:u64,v67:u64,v68:u64,v69:u64,v112:u64)\n',
        "matrix coefficient block address parameter")
    matrix = replace_once(matrix, '  v81:u64 = int.add.wrap(v78,v80)\n',
                          '  v81:u64 = int.add.wrap(v112,v80)\n', "matrix coefficient load")
    matrix = replace_once(matrix, '  jump b6(v62,v63,v64,v65,v66,v67,v68,v98)\n',
                          '  jump b6(v62,v63,v64,v65,v66,v67,v68,v98,v112)\n', "matrix coefficient address backedge")
    extra["ms24_matrix_row"] = matrix
    text = 'hia-asm.v1 hepta.hia.program.v8 trnm_pq_sign_matrix_cache_v24\n'
    text += ''.join(derived.values()) + ''.join(extra.values())
    if len(FUNCTION.findall(text)) != 127:
        raise ValueError("Derived program exceeds the pinned function inventory")
    changes = {name: {**details,
                      "before_sha256": hashlib.sha256(frozen[name].encode()).hexdigest(),
                      "after_sha256": hashlib.sha256(derived[name].encode()).hexdigest()}
               for name, details in changes.items()}
    unchanged = {name: hashlib.sha256(body.encode()).hexdigest()
                 for name, body in frozen.items() if name not in changes}
    binding = {
        "schema": "trnm.pq-sign-matrix-cache.v24.inputs",
        "cache_scope": "one-private-signing-call", "cache_contains": "public-A-hat-polynomials",
        "frozen_composed_sha256": FROZEN_COMPOSED_SHA, "functions": 127,
        "old_work_bytes": OLD_WORK, "work_bytes": WORK_BYTES, "cache_offset": CACHE_OFFSET,
        "cache_bytes": CACHE_BYTES, "mask_offset": MASK_OFFSET, "valid_mask_bits": 30,
        "source_inputs": {path.relative_to(ROOT).as_posix(): hashlib.sha256(value).hexdigest()
                          for path, value in inputs if path.name != "components.json"},
        "helper_sha256": HELPER_SHA, "changed_frozen_functions": changes,
        "unchanged_frozen_functions": unchanged,
        "new_functions": {name: hashlib.sha256(body.encode()).hexdigest() for name, body in extra.items()},
        "auth_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "original_rejection_sequence_retained": True, "signature_self_verification_retained": True,
        "start_and_exit_work_zeroization_bytes": WORK_BYTES,
        "qualified": False, "owned_carrier_integrated": False, "deadline_performance_closed": False,
        "whole_chain_native": False}
    return text, binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text, binding = derive()
    files = {"auth.hepta": text, "cache-source-inputs.json": json.dumps(binding, indent=2, sort_keys=True) + "\n"}
    for name, value in files.items():
        if args.check:
            if (HERE / name).read_text() != value:
                raise ValueError("Cache source differs: " + name)
        else:
            (HERE / name).write_text(value)
    print(json.dumps({"mode": "check" if args.check else "write", "functions": 127,
                      "auth_sha256": binding["auth_sha256"], "work_bytes": WORK_BYTES}, sort_keys=True))


if __name__ == "__main__":
    main()
