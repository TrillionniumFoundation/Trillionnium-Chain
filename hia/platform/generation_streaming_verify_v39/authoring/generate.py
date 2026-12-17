"""Derive V39 verify HIA from actual pinned V32 SQLite/transaction mechanics.

This candidate has not been compiled or qualified. It keeps the original
reference store in a separate source root and never changes the V32 sources.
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
V32 = "hia/platform/generation_streaming_prepare_v32"
PREFIX = "platform/generation_streaming_verify_v39/"
AUTHOR = "hia/platform/model_state_owner/authoring/structured_ssa.py"
AUTHOR_SHA = "5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"
ORIGINAL = "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs"
ORIGINAL_SHA = "05f0896425d3495124758396c3513d52949f29550e84eef7fe9d6790715c2257"
SHA = "src/crypto/sha256_stream.hepta"
SHA_SHA = "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe"
PROFILE = "trnm-w1-risc0-3.0.6-poseidon2-join-v2"

V32_GIT_BLOBS = {
    "authoring/generate_prepare.py": "74baea91ce0f595fbc9235c22a8b57732d9025f1",
    "authoring/generate_fold.py": "d650169f7dd4b4d01b07a824aea45baddbe429c4",
    "authoring/unique_ssa.py": "242b567fdc704e3f8c6ea78380b575451512bbf2",
    "authoring/prepare.dsl.py": "418cb227a419b8c104158afcd1a2bdad6b08265d",
    "authoring/sql.dsl.py": "5b27fd42a7d21236f512dad8451d649cec5e4bee",
    "authoring/transaction.dsl.py": "564c8875b8ecd53c69a88fcde2d023bf71c36bf5",
    "authoring/state_equal.dsl.py": "bfdbe641ac4295a431d5e3fd9b535d3e73bfc94e",
    "authoring/prepare_owned.hepta.inc": "55f26cfadfd685674a803ab6eb6dcaf7e7be79fd",
    "prepare-component-fragment.json": "4d21dce49aa91c7621279b4dcc1032c0ffd8cc7d",
}
PHASES = {
    1: "after_begin", 20: "after_lookup", 21: "after_clock", 22: "after_funding",
    23: "after_status", 24: "after_output", 25: "after_owner", 26: "after_provider",
    27: "after_remaining", 28: "after_deadline", 30: "after_apply",
    31: "after_append_finish", 40: "committed", 41: "read_started",
    42: "read_committed", 43: "commit_observed", 44: "codec_factory",
    45: "after_record", 46: "initial_read_committed",
    50: "after_evidence_page", 51: "hash_continue", 52: "hash_ready",
    60: "preverifier_clock", 61: "write_started", 62: "after_verifier",
    63: "after_profile", 64: "after_sdk",
    100: "query_prepared", 101: "query_bound", 102: "query_started",
    103: "query_stepped", 104: "query_dropped", 110: "scan_initialized",
    111: "scan_prepared", 112: "scan_started", 113: "scan_stepped",
    114: "scan_applied", 115: "scan_dropped", 116: "scan_finished",
    117: "state_current", 118: "state_original", 201: "column_meta",
    202: "column_bytes", 300: "write_prepared", 301: "write_bound",
    302: "write_executed", 303: "write_dropped",
}
ACKS = {1, 40, 41, 42, 43, 46, 51, 52, 61, 100, 101, 102, 104, 111, 112, 115, 300, 301, 303}


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def one(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise ValueError("Exact V32 derivation anchor differs: " + before)
    return text.replace(before, after, 1)


def module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def function(raw: str, name: str) -> str:
    start = raw.index("fn " + name + "(")
    end = raw.index("\nend\n", start) + 5
    return raw[start:end]


def entry() -> str:
    lines = [
        "def f0(r: readbuf, c: mutbuf, s: mutbuf) -> u32:",
        "    if length(c) != 1048576:", "        return 199",
        "    if length(s) != 1048576:", "        return 199",
        "    phase = cp_get(c, 0)",
        "    if phase == 0:", "        return g39v_start(r, c, s)",
    ]
    for pc, name in ((899, "cleanup_started"), (900, "cleanup_dropped"),
                     (901, "cleanup_state"), (902, "cleanup_rolled_back")):
        lines += [f"    if phase == {pc}:", f"        return g39v_{name}(r, c, s)"]
    lines += [
        "    if length(r) < 8:", "        return g39v_fault(c, 50)",
        "    if cp_get(c, 8) != 32:", "        token = tr_read(r, 0)",
        "        if token != 0:", "            if length(r) != 16:",
        "                return g39v_fault(c, 51)", "            kind = tr_read(r, 8)",
        "            if any_bits(kind < 2, kind > 4):",
        "                return g39v_fault(c, 52)",
        "            return g39v_fail(c, kind, 0, token)",
        "    else:", "        if length(r) != 8:",
        "            return g39v_fault(c, 53)",
    ]
    for pc, name in PHASES.items():
        lines += [f"    if phase == {pc}:"]
        if pc in ACKS:
            lines += ["        if length(r) != 8:", "            return g39v_fault(c, 54)"]
        lines += [f"        return g39v_{name}(r, c, s)"]
    return "\n".join(lines + ["    return g39v_fault(c, 55)", ""])


def hash_owned() -> str:
    # Copy only the live 1208-byte native SHA state. The original evidence
    # remains borrowed in the carrier; each supplied page is hashed by HIA.
    results = []
    for mode in ("init", "update", "final"):
        name = "g39v_hash_" + mode + "_owned"
        args = "r:readbuf,c:mutbuf" if mode == "update" else "c:mutbuf"
        vars_ = "r,c" if mode == "update" else "c"
        blocks = [
            f"fn {name}({args}) -> (u32) effects(alloc,read,write,trap) entry(entry)",
            f"block entry({args})",
            '  size:usize = const() {"value":1208}',
            "  arena:buffer,okay:bool = buffer.try_new(size)",
            f"  branch okay work({vars_},arena) bad_arena(arena)",
            f"block work({args},arena:buffer)",
            "  work:mutbuf = borrow.mut(arena)",
            '  zero:u64 = const() {"value":0}',
            '  state_at:u64 = const() {"value":730000}',
            '  state_bytes:u64 = const() {"value":1208}',
        ]
        if mode != "init":
            blocks += ['  _restore:u64 = call(c,state_at,work,zero,state_bytes) {"function":"cp_wout"}']
        if mode == "init":
            blocks += ['  code:u64 = call(work) {"function":"tr_sha_init"}']
        elif mode == "update":
            blocks += [
                '  count_at:u64 = const() {"value":710088}',
                '  count:u64 = call(c,count_at) {"function":"cp_get"}',
                '  payload_at:u64 = const() {"value":24}',
                '  code:u64 = call(r,payload_at,count,work) {"function":"tr_sha_update_full"}',
            ]
        else:
            blocks += ['  code:u64 = call(work) {"function":"tr_sha_final_full"}']
        blocks += [
            "  valid:bool = compare.eq(code,zero)",
            "  branch valid retain(c,arena,work) failed(arena,work)",
            "block retain(c:mutbuf,arena:buffer,work:mutbuf)",
            '  zero:u64 = const() {"value":0}',
            '  state_at:u64 = const() {"value":730000}',
            '  state_bytes:u64 = const() {"value":1208}',
            '  _retain:u64 = call(work,zero,c,state_at,state_bytes) {"function":"cp_wout"}',
        ]
        if mode == "final":
            blocks += [
                '  digest_at:u64 = const() {"value":1168}',
                '  retained_at:u64 = const() {"value":710096}',
                '  digest_bytes:u64 = const() {"value":32}',
                '  _digest:u64 = call(work,digest_at,c,retained_at,digest_bytes) {"function":"cp_wout"}',
            ]
        blocks += [
            "  _ = loan.end(work)", "  _ = owner.drop(arena)",
            '  okay:u32 = const() {"value":0}', "  ret(okay)",
            "block failed(arena:buffer,work:mutbuf)",
            "  _ = loan.end(work)", "  jump bad_arena(arena)",
            "block bad_arena(arena:buffer)", "  _ = owner.drop(arena)",
            '  failure:u32 = const() {"value":199}', "  ret(failure)", "end", "",
        ]
        results.append("\n".join(blocks))
    return "\n".join(results)


def derive(v32_root: Path, reference_root: Path) -> dict[str, str]:
    current = v32_root.resolve(strict=True)
    reference = reference_root.resolve(strict=True)
    if digest((reference / ORIGINAL).read_bytes()) != ORIGINAL_SHA:
        raise ValueError("Actual independent a78 original method source differs")
    if digest((reference / AUTHOR).read_bytes()) != AUTHOR_SHA:
        raise ValueError("Original structured authoring translator differs")
    for name, expected in V32_GIT_BLOBS.items():
        raw = (current / V32 / name).read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if actual != expected:
            raise ValueError("Actual pinned V32 source differs: " + name)
    if digest((current / "hia" / SHA).read_bytes()) != SHA_SHA:
        raise ValueError("Pinned native streaming SHA source differs")
    author = module("v39_structured_author", reference / AUTHOR)
    sys.path.insert(0, str(current / V32 / "authoring"))
    shared = module("v39_original_sql_author", current / V32 / "authoring/generate_prepare.py")
    unique = module("v39_original_unique_ssa", current / V32 / "authoring/unique_ssa.py")
    rows = json.loads((current / V32 / "prepare-component-fragment.json").read_bytes())[
        "platform/generation_streaming_prepare_v32/prepare.hepta"
    ]
    sha_row = next(row for row in rows if row["source"] == SHA)
    sha_row["functions"] = sorted(set(sha_row["functions"]) | {"tr_sha_update_full", "tr_sha_final_full"})
    removed = {"gev2_codec", "gev2_prepare_id", "gev2_read_u32", "gev2_span",
               "gev2_validate", "utf8", "tr_sha_rotr"}
    selected = {name for row in rows for name in row["functions"]}
    if not removed <= selected:
        raise ValueError("The original V39 unused import roster differs")
    rows = [{**row, "functions": [name for name in row["functions"] if name not in removed]}
            for row in rows]
    rows = [row for row in rows if row["functions"]]
    api = {}
    for row in rows:
        path = current / "hia" / row["source"]
        if not path.is_file():
            path = reference / "hia" / row["source"]
        signatures = author.signatures(path.read_text())
        api.update({name: signatures[name] for name in row["functions"]})
    prepare = (current / V32 / "authoring/prepare.dsl.py").read_text()
    keep = {
        "g32p_nonzero", "g32p_equal", "g32p_self_equal", "g32p_deadline",
        "g32p_issue", "g32p_fault", "g32p_after_clock", "g32p_after_funding",
        "g32p_field", "g32p_after_status", "g32p_hex", "g32p_after_output",
        "g32p_after_owner", "g32p_after_provider", "g32p_after_remaining",
    }
    functions = [node for node in ast.parse(prepare).body if isinstance(node, ast.FunctionDef) and node.name in keep]
    if {node.name for node in functions} != keep:
        raise ValueError("Original helper set differs")
    common = "\n\n".join(ast.get_source_segment(prepare, node) for node in functions)
    transaction = (current / V32 / "authoring/transaction.dsl.py").read_text()
    transaction = one(transaction, "cp_wcopy(c, 2048, 8216, 866)", "cp_wcopy(c, 2048, 8216, cp_get(c, 376))")
    transaction = one(transaction, "return g32p_issue(c, 301, 2, 890)", "return g32p_issue(c, 301, 2, 24 + cp_get(c, 376))")
    transaction = one(transaction, "fill(frame, 0, 986, 0)", "fill(frame, 0, 120 + cp_get(c, 376), 0)")
    transaction = one(transaction, "cp_wout(c, 2048, frame, 120, 866)", "cp_wout(c, 2048, frame, 120, cp_get(c, 376))")
    transaction = one(transaction, "    cp_put(c, 24, 72)", "    cp_put(c, 4168, 1)\n    cp_put(c, 24, 80)")
    original_owned = (current / V32 / "authoring/prepare_owned.hepta.inc").read_text()
    owned = function(original_owned, "g32p_fence_owned") + "\n" + function(original_owned, "g32p_root_owned")
    owned = one(
        owned, '  size:usize = const() {"value":986}',
        '  payload_at:u64 = const() {"value":376}\n'
        '  payload:u64 = call(c,payload_at) {"function":"cp_get"}\n'
        '  header:u64 = const() {"value":120}\n'
        '  extent:u64 = int.add.wrap(header,payload)\n'
        '  size:usize = int.cast(extent) {"mode":"wrap"}',
    )
    owned = owned.replace("g32p_", "g39v_").replace('"function":"g39v_hash_row"', '"function":"g32p_hash_row"')
    owned += "\n" + hash_owned()
    owned = unique.unique_blocks(owned)
    api.update(author.signatures(owned))
    literals = shared.literals(reference)
    literals.update({28: PROFILE, 29: "3.0.6"})
    definitions = "\n\n".join((
        entry(), shared.literal_dsl(literals), common,
        (HERE / "authoring/verify.dsl.py").read_text(),
        (current / V32 / "authoring/sql.dsl.py").read_text(),
        transaction, (current / V32 / "authoring/state_equal.dsl.py").read_text(),
    )).replace("g32p_", "g39v_")
    compact = module("v39_exact_tail_compaction", HERE / "authoring/compact_tail.py")
    definitions, expansion = compact.compact(definitions)
    code = author.compile_source(definitions, api, program="trnm_generation_streaming_verify_v39")
    code = code.replace("effects(read,write,trap)", "effects(alloc,read,write,trap)") + "\n" + owned
    return {
        "verify.hepta": code,
        "tail-expansion.json": expansion,
        "component-fragment.json": json.dumps({PREFIX + "verify.hepta": rows}, indent=2) + "\n",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v32-root", type=Path, required=True)
    parser.add_argument("--reference-root", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    results = derive(args.v32_root, args.reference_root)
    for name, content in results.items():
        path = HERE / name
        if args.check:
            if path.read_text() != content:
                raise ValueError("Derived V39 source differs: " + name)
        else:
            path.write_text(content)
    print(json.dumps({
        "files": {name: {"bytes": len(raw.encode()), "sha256": digest(raw.encode())} for name, raw in results.items()},
        "native_execution_qualified": False, "node_integrated": False,
    }))


if __name__ == "__main__":
    main()
