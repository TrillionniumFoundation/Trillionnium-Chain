"""Author the synchronous HIA transaction/prepare state machine and fixed SQL."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re

from unique_ssa import unique_blocks
from generate_fold import AUTHOR, AUTHOR_SHA, ROW, PREFIX, replace_once

HERE = Path(__file__).resolve().parent.parent
SERVICE = "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs"
CONTEXT = "src/service_settlement/generation_recovery_context_v3.hepta"
CHECKPOINT = "src/service_settlement/generation_recovery_checkpoint_v3.hepta"
SHA512 = "src/crypto/sha512_arena.hepta"
CODEC = "src/service_settlement/generation_event_codec_v2.hepta"
CONTROL = "src/control_plane/core.hepta"
ROW_SHA = "5a84bf353a4b21423a7e8870faaf0f201508a768a760e49964d955f0262c8392"

PHASES = {
    1: "after_begin", 20: "after_lookup", 21: "after_clock", 22: "after_funding",
    23: "after_status", 24: "after_output", 25: "after_owner", 26: "after_provider",
    27: "after_remaining", 28: "after_deadline", 29: "after_claim", 30: "after_apply",
    31: "after_append_finish", 40: "committed", 41: "read_started", 42: "read_committed", 43: "commit_observed", 44: "codec_factory",
    100: "query_prepared", 101: "query_bound", 102: "query_started", 103: "query_stepped",
    104: "query_dropped", 110: "scan_initialized", 111: "scan_prepared",
    112: "scan_started", 113: "scan_stepped", 114: "scan_applied", 115: "scan_dropped",
    116: "scan_finished", 117: "state_current", 118: "state_original", 201: "column_meta", 202: "column_bytes",
    300: "write_prepared", 301: "write_bound", 302: "write_executed", 303: "write_dropped",
}
ACKS = {1, 40, 41, 42, 43, 100, 101, 102, 104, 111, 112, 115, 300, 301, 303}


def literals(reference):
    raw = (reference / SERVICE).read_text()
    def original(name):
        found = re.findall(r'^const ' + name + r': &str = "([^"]+)";', raw, re.M)
        if len(found) != 1:
            raise ValueError("Original schema declaration changed")
        return found[0]
    return {
        1: "BEGIN IMMEDIATE", 2: "COMMIT", 3: "ROLLBACK", 4: "PRAGMA application_id",
        5: "PRAGMA user_version",
        6: "SELECT sql FROM sqlite_master WHERE type='table' AND name=?1",
        7: "SELECT count(*) FROM sqlite_master WHERE name NOT GLOB 'sqlite_*'",
        8: "SELECT CASE WHEN typeof(journal)='blob' AND length(journal)=32 THEN journal ELSE NULL END FROM native_generation_meta_v2 WHERE singleton=1",
        9: "SELECT CASE WHEN typeof(configuration)='blob' AND length(configuration)<=16384 THEN configuration ELSE NULL END,sequence,CASE WHEN typeof(root)='blob' AND length(root)=32 THEN root ELSE NULL END FROM native_generation_meta_v2 WHERE singleton=1",
        10: "SELECT sequence,CASE WHEN typeof(payload)='blob' AND length(payload)<=16384 THEN payload ELSE NULL END,CASE WHEN typeof(root)='blob' AND length(root)=32 THEN root ELSE NULL END FROM native_generation_events_v2 ORDER BY sequence",
        11: "INSERT INTO native_generation_events_v2 VALUES(?1,?2,?3)",
        12: "UPDATE native_generation_meta_v2 SET sequence=?1,root=?2 WHERE singleton=1 AND sequence=?3 AND root=?4",
        13: "BEGIN DEFERRED", 15: "native_generation_meta_v2", 16: original("META"),
        17: "native_generation_events_v2", 18: original("EVENTS"),
        20: "status", 21: "output", 22: "owner", 23: "provider", 24: "remaining", 25: "deadline",
        26: "receipt", 27: "reserved",
    }


def literal_dsl(values):
    lines = ["def g32p_literal(c: mutbuf, key: u64, at: u64) -> u64:"]
    for key, value in values.items():
        raw = value.encode()
        lines.append(f"    if key == {key}:")
        n = len(raw) // 8 * 8
        for offset in range(0, n, 8):
            lines.append(f"        cp_put(c, at + {offset}, {int.from_bytes(raw[offset:offset+8], 'little')})")
        for offset in range(n, len(raw)):
            lines.append(f"        store_byte(c, at + {offset}, {raw[offset]})")
        lines.append(f"        return {len(raw)}")
    lines += ["    return 0", "", "def g32p_read_literal(r: readbuf, at: u64, key: u64) -> bool:"]
    for key in (26, 27):
        raw = values[key].encode()
        lines += [f"    if key == {key}:", f"        if length(r) != at + {len(raw)}:", "            return False"]
        for offset, value in enumerate(raw):
            lines += [f"        if byte(r, at + {offset}) != {value}:", "            return False"]
        lines.append("        return True")
    lines += ["    return False", "", "def g32p_column_literal(c: mutbuf, at: u64, key: u64) -> bool:"]
    lines += ["    if not any_bits(key == 16, key == 18):", "        return False",
              "    n = g32p_literal(c, key, 900000)",
              "    if cp_get(c, at) != 1:", "        return False",
              "    if cp_get(c, at + 8) != n:", "        return False",
              "    return g32p_self_equal(c, at + 16, 900000, n)", ""]
    return "\n".join(lines)


def entry_dsl():
    lines = [
        "def f0(r: readbuf, c: mutbuf, s: mutbuf) -> u32:",
        "    if length(c) != 1048576:", "        return 199",
        "    if length(s) != 1048576:", "        return 199",
        "    phase = cp_get(c, 0)", "    if phase == 0:", "        return g32p_start(r, c, s)",
        "    if phase == 899:", "        return g32p_cleanup_started(r, c, s)",
        "    if phase == 900:", "        return g32p_cleanup_dropped(r, c, s)",
        "    if phase == 901:", "        return g32p_cleanup_state(r, c, s)",
        "    if phase == 902:", "        return g32p_cleanup_rolled_back(r, c, s)",
        "    if length(r) < 8:", "        return g32p_fault(c, 50)",
        "    if cp_get(c, 8) != 32:", "        token = tr_read(r, 0)",
        "        if token != 0:", "            if length(r) != 16:", "                return g32p_fault(c, 51)",
        "            kind = tr_read(r, 8)", "            if any_bits(kind < 2, kind > 4):", "                return g32p_fault(c, 52)",
        "            return g32p_fail(c, kind, 0, token)",
        "    else:", "        if length(r) != 8:", "            return g32p_fault(c, 53)",
    ]
    for key, value in PHASES.items():
        lines.append(f"    if phase == {key}:")
        if key in ACKS:
            lines += ["        if length(r) != 8:", "            return g32p_fault(c, 54)"]
        lines.append(f"        return g32p_{value}(r, c, s)")
    lines += ["    return g32p_fault(c, 55)", ""]
    return "\n".join(lines)


def derive(reference_root):
    reference = Path(reference_root).resolve(strict=True)
    root = reference / "hia"
    author = (root / AUTHOR).read_bytes()
    if hashlib.sha256(author).hexdigest() != AUTHOR_SHA:
        raise ValueError("Pinned authoring translator differs")
    spec = importlib.util.spec_from_file_location("v32_prepare_author", root / AUTHOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    raw_row = (root / ROW).read_bytes()
    if hashlib.sha256(raw_row).hexdigest() != ROW_SHA:
        raise ValueError("Frozen journal-root primitive differs")
    row = raw_row.decode().replace("trnm_generation_sqlite_readback_row_binding_v8", "trnm_generation_streaming_prepare_root_v32", 1)
    row = replace_once(row, "fn gr8_row(", "fn g32p_hash_row(")
    row = replace_once(row, "  branch same emit_seq(ro,rw,ri,seq_word) bad_root()", "  jump emit_seq(ro,rw,ri,seq_word)")
    row = replace_once(row, 'block bad_root()\n  root_error:u32 = const() {"value":2}\n  ret(root_error)\n', '')
    manifest = json.loads((root / "components.json").read_bytes())["includes"]
    rows = [
        {"source": CONTROL, "functions": ["cp_get", "cp_put", "cp_copy", "cp_wcopy", "cp_wout"]},
        {"source": PREFIX + "root_hash.hepta", "functions": ["g32p_hash_row"]},
        {"source": CONTEXT, "functions": ["generation_recovery_hash_context"]},
        {"source": CHECKPOINT, "functions": ["generation_recovery_checkpoint_prefix"]},
        {"source": SHA512, "functions": [n for n in module.signatures((root / SHA512).read_text()) if n != "f0"]},
        {"source": CODEC, "functions": [n for n in module.signatures((root / CODEC).read_text()) if n != "f0"]},
    ]
    for source_row in [*manifest[ROW], *manifest[CODEC], *manifest[CONTEXT], *manifest[CHECKPOINT]]:
        existing = next((x for x in rows if x["source"] == source_row["source"]), None)
        if existing:
            existing["functions"] = sorted(set(existing["functions"]) | set(source_row["functions"]))
        else:
            rows.append(source_row)
    api = {}
    for included in rows:
        raw = row if included["source"] == PREFIX + "root_hash.hepta" else (root / included["source"]).read_text()
        sigs = module.signatures(raw)
        api.update({name: sigs[name] for name in included["functions"]})
    owned = unique_blocks((HERE / "authoring/prepare_owned.hepta.inc").read_text())
    api.update(module.signatures(owned))
    definitions = "\n".join((HERE / "authoring" / name).read_text() for name in ["prepare.dsl.py", "sql.dsl.py", "transaction.dsl.py", "state_equal.dsl.py"])
    definitions = entry_dsl() + "\n" + literal_dsl(literals(reference)) + "\n" + definitions
    code = module.compile_source(definitions, api, program="trnm_generation_streaming_prepare_v32")
    code = code.replace("effects(read,write,trap)", "effects(alloc,read,write,trap)") + "\n" + owned
    fragment = {PREFIX + "prepare.hepta": rows, PREFIX + "root_hash.hepta": manifest[ROW]}
    return {"prepare.hepta": code, "root_hash.hepta": row,
            "prepare-component-fragment.json": json.dumps(fragment, indent=2) + "\n"}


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
                raise ValueError("Authored prepare source differs: " + name)
        else:
            path.write_text(content)
    print(json.dumps({"files": {name: {"bytes": len(raw.encode()), "sha256": hashlib.sha256(raw.encode()).hexdigest()}
                                for name, raw in files.items()}, "native_execution_qualified": False}))


if __name__ == "__main__":
    main()
