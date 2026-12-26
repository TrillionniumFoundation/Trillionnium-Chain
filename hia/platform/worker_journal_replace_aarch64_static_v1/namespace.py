"""Exact metadata-only namespace for the four qualified AArch64 CAS objects.

This module parses ELF bytes; it never invokes tools or executes an ELF.
The returned plan is JSON-serializable and retains the complete pinned inputs
so every public proof can independently authenticate the same whole plan.
"""
from collections import Counter
from pathlib import PurePath
import json
import re
import struct
from . import original_binding as base

SCHEMA = "trnm.worker-journal-replace-aarch64-static-namespace.v1"
ROLES = ("cas", "writer", "encode", "digest")
PUBLIC = "trnm_worker_journal_replace_v1"
PREFIX = "trnm_cas_owned_"
NORMAL_ENTRY = PREFIX + "wjr_normal_start"
TEXT_SECTIONS = {role: ".wrcas_" + role + "_text" for role in ROLES}
MEMBER = "worker-journal-cas-v1.o"
PLATFORM_IMPORTS = tuple(sorted(base.PLATFORM))
INPUT_IDENTITIES = {
    "cas": {"bytes": 74256, "sha256": "8bfb4708c6f059463c709f021e6c8c31ff9723be9bff30afaaa5afcdef74608d"},
    "writer": {"bytes": 32560, "sha256": "34183a3951d46e9e3551d4e9fa6efe6f0d0dc9fdec95883703f5afbc58326336"},
    "encode": {"bytes": 84960, "sha256": "f074c308d2df0de0d42a8aa27c96e8164223bd3d3964b624f2ec3a5f5cf1aad0"},
    "digest": {"bytes": 106752, "sha256": "e5538e7e923372cb945ef6b922c139dc8899b457084a00b3c52aacd94f7548a1"},
}
OWNED_DEFINITIONS = {
    "cas": (PUBLIC, "wjr_lock_image", "wjr_reader_image", "wjr_normal_start", "wjr_reader_state"),
    "writer": ("wjr_writer_unused_start", "trnm_worker_journal_atomic_write_v1", "wjw_file_image", "wjw_file_state"),
    "encode": ("wjr_encode", "jie_escape"),
    "digest": ("wjr_digest", "tr_sha_rotr"),
}
ALLOCATED_INPUTS = {
    "cas": ((".text", 1, 6, 1604, 4), (".wjl_rx", 1, 6, 8192, 4096),
            (".wjr_read_rx", 1, 6, 57344, 4096), (".wjr_read_rw", 1, 3, 4096, 4096)),
    "writer": ((".text", 1, 6, 3500, 4), (".data", 1, 3, 12, 8),
               (".rodata", 1, 2, 52, 1), (".wjf_rx", 1, 6, 8192, 4096),
               (".wjf_rw", 1, 3, 4096, 4096), (".wjs_rx", 1, 6, 8192, 4096),
               (".wjs_rw", 1, 3, 4096, 4096)),
    "encode": ((".text", 1, 6, 75772, 16),),
    "digest": ((".text", 1, 6, 100868, 16),),
}
RELOCATION_COUNTS = {"cas": 24, "writer": 47, "encode": 253, "digest": 180}
SYMBOL_COUNTS = {"cas": 42, "writer": 64, "encode": 60, "digest": 25}
TABLE_TYPES = frozenset((2, 3, 4))
MAPPING = re.compile(r"^\$(?:x|d)(?:\..*)?$")
need = base.need
identity = base.identity

def _key(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))

def _same_rows(left, right, message):
    need(Counter(map(_key, left)) == Counter(map(_key, right)), message)

def _section(model, index):
    if 0 < index < 0xff00:
        names = [n for n, r in model["sections"].items() if r["index"] == index]
        need(len(names) == 1, "one complete section index")
        return names[0]
    need(index in (0, 0xfff1, 0xfff2), "ordinary/reserved static symbol section")
    return {"reserved": index}

def _linked(model, index):
    if not index:
        return None
    value = _section(model, index)
    need(isinstance(value, str), "ordinary linked table section")
    return value

def _symbol(model, symbol, section_names=None, symbol_names=None, hidden=False):
    value = dict(symbol)
    name = value["name"]
    value["name"] = (symbol_names or {}).get(name, name)
    section = _section(model, value["section"])
    value["section"] = (section_names or {}).get(section, section) if isinstance(section, str) else section
    if hidden and value["info"] >> 4 == 1 and value["section"] != {"reserved": 0}:
        value["other"] = 2
    return value

def _model(raw, merged=False):
    need(type(raw) is bytes, "immutable complete ELF bytes")
    h, sections, syms = base.elf(raw)
    need(h[1:6] == (1, 183, 1, 0, 0) and h[7] == 0 and h[8] == 64
         and h[9] == h[10] == 0 and h[11] == 64, "ordinary static AArch64 ET_REL header")
    need(h[6] % 8 == 0 and h[6] + h[12] * 64 == len(raw), "entire section table at file end")
    need(sections.get("", {}).get("index") == 0 and sections[""]["row"] == (0,) * 10,
         "one exact null section")
    need({".symtab", ".strtab", ".shstrtab"} <= set(sections), "complete original tables")
    need(sections[".shstrtab"]["index"] == h[13], "exact section string table")
    need(all(v["row"][1] in (0, 1, 2, 3, 4, 8)
             and v["row"][3] == (52 if merged and name == ".note.GNU-stack" else 0)
             for name, v in sections.items()),
         "ordinary static sections; only exact merged empty stack-marker address 52")
    need([n for n, s in sections.items() if s["row"][1] == 2] == [".symtab"],
         "one full static symbol table")
    need({n for n, s in sections.items() if s["row"][1] == 3} == {".strtab", ".shstrtab"},
         "only original string tables")
    ranges = [(0, 64), (h[6], len(raw))]
    for name, item in sections.items():
        row = item["row"]
        if name:
            need(row[8] > 0 and row[8] & (row[8] - 1) == 0, "power-of-two section alignment")
        if row[5] and row[1] != 8:
            # ET_REL sh_addralign constrains section placement, not its serialized file offset.
            ranges.append((row[4], row[4] + row[5]))
    cursor = 0
    for start, end in sorted(ranges):
        need(cursor <= start <= end <= len(raw), "complete disjoint ELF file ranges")
        need(not any(raw[cursor:start]), "only zero unclaimed ELF padding")
        cursor = end
    need(cursor == len(raw), "no unclaimed ELF suffix")
    symbols = syms(".symtab")
    need(symbols and symbols[0] == {"name": "", "info": 0, "other": 0, "section": 0, "value": 0, "bytes": 0},
         "exact sole null symbol")
    need(all(s["info"] >> 4 in (0, 1) and s["other"] in (0, 2) for s in symbols),
         "original local/global bindings and default/hidden visibility")
    locals_count = sum(s["info"] >> 4 == 0 for s in symbols)
    need(sections[".symtab"]["row"][7] == locals_count
         and all(s["info"] >> 4 == 0 for s in symbols[:locals_count])
         and all(s["info"] >> 4 == 1 for s in symbols[locals_count:]),
         "complete local/global symbol partition")
    model = {"raw": raw, "header": h, "sections": sections, "symbols": symbols}
    need(_linked(model, sections[".symtab"]["row"][6]) == ".strtab", "whole symbol string linkage")
    for index, s in enumerate(symbols):
        section = _section(model, s["section"])
        if isinstance(section, str):
            need(s["value"] <= sections[section]["row"][5]
                 and s["bytes"] <= sections[section]["row"][5] - s["value"],
                 "whole defined symbol within its section")
        if index and not s["name"]:
            need(s["info"] == 3 and s["other"] == 0 and isinstance(section, str)
                 and s["value"] == s["bytes"] == 0, "ordinary anonymous section symbol")
    def strings(name, references):
        table = sections[name]["data"]
        need(table and table[0] == 0 and table[-1] == 0, "complete terminated ELF string table")
        covered = bytearray(len(table))
        for offset in references:
            need(0 <= offset < len(table), "string table reference range")
            end = table.find(b"\0", offset)
            need(end >= offset, "terminated complete table reference")
            covered[offset:end + 1] = b"\1" * (end + 1 - offset)
        need(all(b == 0 or covered[i] for i, b in enumerate(table)), "no unreferenced nonzero string bytes")
    strings(".shstrtab", [s["row"][0] for s in sections.values()])
    sym_data = sections[".symtab"]["data"]
    strings(".strtab", [struct.unpack_from("<I", sym_data, i)[0] for i in range(0, len(sym_data), 24)])
    relocations = base.relocations(sections, symbols)
    need(all(r["type"] in (275, 277, 283) and r["offset"] % 4 == 0
             and r["offset"] + 4 <= sections[r["section"]]["row"][5] for r in relocations),
         "complete original AArch64 four-byte relocation coordinates")
    need(len({(r["section"], r["offset"]) for r in relocations}) == len(relocations),
         "one relocation per original instruction word")
    model["relocations"] = relocations
    return model

def _objects(objects):
    need(isinstance(objects, (list, tuple)) and len(objects) == 4,
         "exact ordered four-object list")
    need([r.get("label") for r in objects] == list(ROLES), "original CAS/Writer/encode/digest order")
    need(all(type(r.get("bytes")) is bytes for r in objects), "whole immutable input object bytes")
    return {r["label"]: r["bytes"] for r in objects}

def _make_plan(raws):
    models = {}
    for role in ROLES:
        need(identity(raws[role]) == INPUT_IDENTITIES[role], "exact qualified original " + role)
        models[role] = _model(raws[role])
    global_names = {}
    definitions = {}
    for role, model in models.items():
        defined = [s for s in model["symbols"] if s["name"] and s["section"] and s["info"] >> 4 == 1]
        need(sorted(s["name"] for s in defined) == sorted(OWNED_DEFINITIONS[role]),
             "complete original global definitions " + role)
        need(len(model["symbols"]) == SYMBOL_COUNTS[role]
             and len(model["relocations"]) == RELOCATION_COUNTS[role],
             "entire original symbol and relocation counts " + role)
        allocated = [(name, x["row"][1], x["row"][2], x["row"][5], x["row"][8])
                     for name, x in model["sections"].items() if x["row"][2] & 2 and x["row"][5]]
        need(allocated == list(ALLOCATED_INPUTS[role]), "all original nonempty allocated sections " + role)
        for s in defined:
            name = s["name"]
            need(name not in definitions, "unique four-object global provider")
            definitions[name] = {"role": role, "symbol": _symbol(model, s)}
            global_names[name] = name if name == PUBLIC else PREFIX + name
    need(len(global_names) == len(set(global_names.values())) == 13, "exact thirteen owned globals")
    imports = {s["name"] for m in models.values() for s in m["symbols"]
               if s["name"] and s["section"] == 0 and s["name"] not in global_names}
    need(imports == set(PLATFORM_IMPORTS), "complete ten original platform imports")
    entries = {}
    allocated_sections = []
    for role, m in models.items():
        section_names = {n: (".wrcas_" + role + "_" + n[1:]
                            if x["row"][2] & 2 and x["row"][5] else n)
                         for n, x in m["sections"].items()}
        for name, row in m["sections"].items():
            if row["row"][1] == 4:
                target = _linked(m, row["row"][7])
                need(name == ".rela" + target, "canonical original RELA section name")
                section_names[name] = ".rela" + section_names[target]
        need(len(set(section_names.values())) == len(section_names), "one-to-one section namespace")
        symbol_names = {}
        for s in m["symbols"]:
            name = s["name"]
            if not name:
                continue
            if name in global_names:
                renamed = global_names[name]
            elif s["section"] == 0:
                need(name in PLATFORM_IMPORTS, "only closed platform import")
                renamed = name
            elif MAPPING.fullmatch(name):
                renamed = name
            else:
                need(s["info"] >> 4 == 0, "every other definition is local")
                renamed = PREFIX + role + "_local_" + name
            need(not re.search(r"\s", name + renamed), "plain objcopy symbol spelling")
            need(name not in symbol_names or symbol_names[name] == renamed, "one exact symbol-name mapping")
            symbol_names[name] = renamed
        need(len(set(symbol_names.values())) == len(symbol_names), "no renamed symbol collision")
        entries[role] = {"identity": identity(raws[role]), "original_hex": raws[role].hex(),
                         "section_names": section_names, "symbol_names": symbol_names,
                         "symbol_count": len(m["symbols"]), "relocation_count": len(m["relocations"])}
        for name, x in m["sections"].items():
            s = x["row"]
            if s[2] & 2 and s[5]:
                allocated_sections.append({"role": role, "original": name, "name": section_names[name],
                    "type": s[1], "flags": s[2], "bytes": s[5], "alignment": s[8],
                    "identity": identity(x["data"])})
    need(len(allocated_sections) == 13
         and len({s["name"] for s in allocated_sections}) == 13,
         "all thirteen distinct nonempty allocated output sections")
    return {"schema": SCHEMA, "roles": list(ROLES), "public": PUBLIC, "prefix": PREFIX,
            "objects": entries, "global_names": dict(sorted(global_names.items())),
            "global_definitions": definitions, "owned_globals": sorted(global_names.values()),
            "platform_imports": list(PLATFORM_IMPORTS), "allocated_sections": allocated_sections,
            "relocation_count": 504, "input_symbol_count": 191}

def plan(objects):
    """Return the complete deterministic namespace plan for the four fixed inputs."""
    return _make_plan(_objects(objects))

def _checked_plan(p):
    need(isinstance(p, dict) and p.get("schema") == SCHEMA and isinstance(p.get("objects"), dict)
         and set(p["objects"]) == set(ROLES), "complete namespace plan schema")
    raws = {}
    for role in ROLES:
        text = p["objects"][role].get("original_hex")
        need(isinstance(text, str) and len(text) == INPUT_IDENTITIES[role]["bytes"] * 2
             and re.fullmatch(r"[0-9a-f]+", text) is not None, "complete canonical original bytes in plan")
        raws[role] = bytes.fromhex(text)
    expected = _make_plan(raws)
    need(p == expected, "whole namespace plan rederived from exact originals")
    return raws

def _relocation(model, row, section_names=None, symbol_names=None):
    return {"section": (section_names or {}).get(row["section"], row["section"]),
            "offset": row["offset"], "type": row["type"], "addend": row["addend"],
            "symbol": _symbol(model, row["symbol"], section_names, symbol_names)}

def _metadata_spans(model):
    raw = model["raw"]
    spans = [{"kind": "ELF header", "offset": 0, "bytes": 64, "hex": raw[:64].hex()}]
    for name, section in model["sections"].items():
        row = section["row"]
        if row[1] in TABLE_TYPES and row[5]:
            spans.append({"kind": name, "offset": row[4], "bytes": row[5],
                          "hex": section["data"].hex()})
    start = model["header"][6]
    spans.append({"kind": "complete section table", "offset": start,
                  "bytes": len(raw) - start, "hex": raw[start:].hex()})
    return sorted(spans, key=lambda x: x["offset"])

def _reconstruction(target, providers):
    """Rebuild every file byte from target metadata and authenticated section bytes."""
    output = bytearray(len(target["raw"]))
    spans = _metadata_spans(target)
    for s in spans:
        raw = bytes.fromhex(s["hex"])
        need(len(raw) == s["bytes"], "complete metadata reconstruction span")
        output[s["offset"]:s["offset"] + len(raw)] = raw
    carried = []
    for name, section in target["sections"].items():
        row = section["row"]
        if row[1] in TABLE_TYPES or not row[5]:
            continue
        need(name in providers, "every complete non-table section has a provider")
        provider = providers[name]
        raw = provider["bytes"]
        need(raw == section["data"] and len(raw) == row[5], "entire reconstruction section equality")
        if row[1] != 8:
            output[row[4]:row[4] + row[5]] = raw
        else:
            need(not any(raw), "zero NOBITS section")
        carried.append({"section": name, "offset": row[4], "identity": identity(raw),
                        "source": provider["source"]})
    need(bytes(output) == target["raw"], "whole ELF exact reconstruction including all padding")
    return {"identity": identity(bytes(output)), "metadata_spans": spans,
            "non_table_spans": carried, "complete_file_equal": True}

def rename_proof(before, after, role, p):
    """Prove complete original-to-namespace symbol, section, relocation and byte equality."""
    originals = _checked_plan(p)
    need(role in ROLES and type(before) is bytes and before == originals[role],
         "rename proof starts at exact original")
    b = _model(before)
    a = _model(after)
    maps = p["objects"][role]
    sections = maps["section_names"]
    symbols = maps["symbol_names"]
    need(b["header"][:6] == a["header"][:6] and b["header"][7:13] == a["header"][7:13],
         "rename retains all semantic header fields")
    need(set(a["sections"]) == set(sections.values()), "complete renamed section roster")
    section_rows = []
    for old, source in b["sections"].items():
        new = sections[old]
        target = a["sections"][new]
        x, y = source["row"], target["row"]
        need(x[1:4] == y[1:4] and x[8:] == y[8:],
             "rename retains section type flags address alignment entry size")
        old_link = _linked(b, x[6])
        need((sections.get(old_link, old_link)) == _linked(a, y[6]),
             "rename retains every section link by name")
        if x[1] == 4:
            need(sections[_linked(b, x[7])] == _linked(a, y[7]), "rename retains RELA target by name")
        else:
            need(x[7] == y[7], "rename retains non-RELA section info")
        if x[1] != 3:
            need(x[5] == y[5], "rename retains every non-string section size")
        if x[1] not in TABLE_TYPES:
            need(source["data"] == target["data"], "rename retains all non-table bytes: " + old)
        section_rows.append({"before": old, "after": new, "before_index": source["index"],
                             "after_index": target["index"], "before_header": list(x),
                             "after_header": list(y)})
    expected_symbols = [_symbol(b, s, sections, symbols) for s in b["symbols"]]
    actual_symbols = [_symbol(a, s) for s in a["symbols"]]
    _same_rows(expected_symbols, actual_symbols, "all renamed symbols retain complete attributes")
    expected_relocations = [_relocation(b, r, sections, symbols) for r in b["relocations"]]
    actual_relocations = [_relocation(a, r) for r in a["relocations"]]
    _same_rows(expected_relocations, actual_relocations, "all renamed relocations retain complete targets and addends")
    forward = _reconstruction(a, {sections[n]: {"bytes": s["data"], "source": {"role": role, "section": n}}
                                  for n, s in b["sections"].items() if s["row"][1] not in TABLE_TYPES})
    inverse = _reconstruction(b, {n: {"bytes": a["sections"][sections[n]]["data"],
                                      "source": {"role": role, "section": sections[n]}}
                                  for n, s in b["sections"].items() if s["row"][1] not in TABLE_TYPES})
    return {"status": "EXACT_METADATA_ONLY_RENAME", "role": role, "before": identity(before),
            "after": identity(after), "sections": section_rows, "symbols": actual_symbols,
            "relocations": actual_relocations, "symbol_count": len(actual_symbols),
            "relocation_count": len(actual_relocations), "forward": forward, "inverse": inverse,
            "all_non_table_bytes_equal": True, "complete_symbol_and_relocation_equivalence": True}

def visibility_source(p):
    """Return only .globl/.hidden declarations for all thirteen owned definitions."""
    _checked_plan(p)
    return "".join(".globl " + name + "\n.hidden " + name + "\n"
                   for name in p["owned_globals"]).encode("ascii")

def _visibility_proof(raw, p):
    m = _model(raw)
    allowed = {"": (0, 0), ".text": (1, 6), ".data": (1, 3), ".bss": (8, 3),
               ".note.GNU-stack": (1, 0)}
    need(set(m["sections"]) == set(allowed) | {".symtab", ".strtab", ".shstrtab"},
         "visibility object has only ordinary empty sections and tables")
    for name, (kind, flags) in allowed.items():
        row = m["sections"][name]["row"]
        need(row[1] == kind and row[2] == flags and row[3] == row[5] == row[6] == row[7] == row[9] == 0,
             "visibility object carries no allocated or other non-table bytes")
        if name:
            need(row[8] in (1, 4, 8), "ordinary empty assembly section alignment")
    need(not m["relocations"], "visibility object has no relocations")
    globals_ = [s for s in m["symbols"] if s["info"] >> 4 == 1]
    expected = [{"name": n, "info": 16, "other": 2, "section": 0, "value": 0, "bytes": 0}
                for n in p["owned_globals"]]
    _same_rows(globals_, expected, "exact thirteen undefined global hidden declarations")
    locals_ = m["symbols"][1:len(m["symbols"]) - len(globals_)]
    need(all(not s["name"] and s["info"] == 3 and s["other"] == 0
             and _section(m, s["section"]) in (".text", ".data", ".bss", ".note.GNU-stack")
             and s["value"] == s["bytes"] == 0 for s in locals_),
         "visibility contains only optional ordinary empty-section local symbols")
    need(len({s["section"] for s in locals_}) == len(locals_), "unique visibility section symbols")
    for name in (".symtab", ".strtab", ".shstrtab"):
        row = m["sections"][name]["row"]
        need(row[2] == row[3] == 0 and row[8] == (8 if name == ".symtab" else 1)
             and row[9] == (24 if name == ".symtab" else 0), "visibility ordinary table attributes")
        if name != ".symtab":
            need(row[6] == row[7] == 0, "visibility string table linkage")
    return m, {"identity": identity(raw), "source": identity(visibility_source(p)),
               "symbols": [_symbol(m, s) for s in m["symbols"]], "nonempty_allocated_sections": 0,
               "relocations": 0, "owned_global_hidden_declarations": list(p["owned_globals"])}

def _resolved_relocation(row, models, p):
    result = dict(row)
    symbol = dict(row["symbol"])
    name = symbol["name"]
    if symbol["info"] >> 4 == 1:
        if name in p["owned_globals"]:
            providers = [s for m in models.values() for s in m["symbols"]
                         if s["name"] == name and s["section"] and s["info"] >> 4 == 1]
            pairs = [(m, s) for m in models.values() for s in m["symbols"]
                     if s["name"] == name and s["section"] and s["info"] >> 4 == 1]
            need(len(providers) == len(pairs) == 1, "one complete merged relocation provider")
            symbol = _symbol(pairs[0][0], pairs[0][1], hidden=True)
        else:
            need(name in PLATFORM_IMPORTS and symbol["section"] == {"reserved": 0},
                 "only original unresolved platform relocation")
    result["symbol"] = symbol
    return result

def merged_proof(namespaced_objects, merged, visibility, p):
    """Prove a complete ld -r result; visibility is the actual as-produced ELF bytes."""
    originals = _checked_plan(p)
    renamed = _objects(namespaced_objects)
    rename_results = {role: rename_proof(originals[role], renamed[role], role, p) for role in ROLES}
    models = {role: _model(renamed[role]) for role in ROLES}
    vis, vis_result = _visibility_proof(visibility, p)
    m = _model(merged, merged=True)
    all_models = dict(models)
    all_models["visibility"] = vis
    non_tables = {}
    contributors = {}
    for role, model in all_models.items():
        for name, section in model["sections"].items():
            row = section["row"]
            if not name or row[1] in TABLE_TYPES:
                continue
            if name in non_tables:
                prior = non_tables[name]
                need(row[5] == prior["row"][5] == 0 and row[1:4] == prior["row"][1:4]
                     and row[6:8] == prior["row"][6:8] and row[9] == prior["row"][9],
                     "only compatible empty sections may merge")
                if row[8] > prior["row"][8]:
                    non_tables[name] = section
            else:
                non_tables[name] = section
            contributors.setdefault(name, []).append(role)
    expected_relocations = []
    for role, model in models.items():
        for row in model["relocations"]:
            expected_relocations.append(_resolved_relocation(_relocation(model, row), models, p))
    rela_targets = {r["section"] for r in expected_relocations}
    need(len(rela_targets) == 4 and len(expected_relocations) == 504, "four complete relocation targets and 504 rows")
    expected_names = {""} | set(non_tables) | {".rela" + n for n in rela_targets} | {".symtab", ".strtab", ".shstrtab"}
    need(set(m["sections"]) == expected_names, "complete merged section roster without new sections")
    section_proofs = []
    for name, source in non_tables.items():
        target = m["sections"][name]
        x, y = source["row"], target["row"]
        need(x[1:3] == y[1:3] and y[3] == (52 if name == ".note.GNU-stack" else x[3])
             and x[5:] == y[5:] and source["data"] == target["data"],
             "complete merged non-table attributes and bytes: " + name)
        section_proofs.append({"name": name, "contributors": contributors[name],
                               "header": list(y), "identity": identity(target["data"])})
    allocated = {name for name, s in m["sections"].items() if s["row"][2] & 2 and s["row"][5]}
    need(allocated == {s["name"] for s in p["allocated_sections"]} and len(allocated) == 13,
         "exact thirteen complete nonempty allocated merged sections")
    for target in rela_targets:
        section = m["sections"][".rela" + target]
        row = section["row"]
        count = sum(r["section"] == target for r in expected_relocations)
        need(row[1:4] == (4, 64, 0) and row[5] == 24 * count and row[8:] == (8, 24)
             and _linked(m, row[6]) == ".symtab" and _linked(m, row[7]) == target,
             "complete merged RELA section metadata")
    for name in (".symtab", ".strtab", ".shstrtab"):
        row = m["sections"][name]["row"]
        need(row[1] == (2 if name == ".symtab" else 3) and row[2] == row[3] == 0
             and row[8:] == ((8, 24) if name == ".symtab" else (1, 0)),
             "ordinary complete merged table attributes")
        if name != ".symtab":
            need(row[6] == row[7] == 0, "complete merged string table attributes")
    file_symbols = []
    input_paths = {}
    for item in namespaced_objects:
        path = item.get("path")
        need(isinstance(path, (str, PurePath)), "actual ld input path or pathlib path")
        path = str(path)
        need(path.startswith("/") and not path.endswith("/") and "\0" not in path,
             "actual complete ld input path for its STT_FILE label")
        input_paths[item["label"]] = path
        file_symbols.append({"name": PurePath(path).name, "info": 4, "other": 0,
                             "section": {"reserved": 0xfff1}, "value": 0, "bytes": 0})
    need(len({s["name"] for s in file_symbols}) == 4, "four distinct exact ld input file labels")
    expected_symbols = [{"name": "", "info": 0, "other": 0, "section": {"reserved": 0}, "value": 0, "bytes": 0}]
    expected_symbols += file_symbols
    expected_symbols += [{"name": "", "info": 3, "other": 0, "section": name, "value": 0, "bytes": 0}
                         for name in non_tables]
    expected_symbols += [_symbol(model, s) for model in models.values() for s in model["symbols"]
                         if s["name"] and s["info"] >> 4 == 0]
    expected_symbols += [_symbol(model, s, hidden=True) for model in models.values() for s in model["symbols"]
                         if s["name"] and s["section"] and s["info"] >> 4 == 1]
    imports = {}
    for model in models.values():
        for s in model["symbols"]:
            if s["name"] in PLATFORM_IMPORTS and s["section"] == 0:
                row = _symbol(model, s)
                need(s["name"] not in imports or imports[s["name"]] == row, "same complete platform import attributes")
                imports[s["name"]] = row
    need(set(imports) == set(PLATFORM_IMPORTS), "all ten platform imports retained")
    expected_symbols += list(imports.values())
    actual_symbols = [_symbol(m, s) for s in m["symbols"]]
    _same_rows(expected_symbols, actual_symbols, "complete merged symbol roster with only section canonicalization and global resolution")
    owned = [s for s in actual_symbols if s["info"] >> 4 == 1 and s["section"] != {"reserved": 0}]
    need(sorted(s["name"] for s in owned) == p["owned_globals"] and all(s["other"] == 2 for s in owned),
         "all thirteen owned definitions remain global and hidden")
    actual_relocations = [_relocation(m, r) for r in m["relocations"]]
    need(len(actual_relocations) == len(expected_relocations) == 504, "all merged relocation rows retained")
    actual_by_offset = {(r["section"], r["offset"]): r for r in actual_relocations}
    need(len(actual_by_offset) == 504 and set(actual_by_offset) == {(r["section"], r["offset"]) for r in expected_relocations},
         "every original relocation instruction coordinate retained")
    relocation_proofs = []
    for expected in expected_relocations:
        actual = actual_by_offset[(expected["section"], expected["offset"])]
        need(actual["type"] == expected["type"], "every original relocation kind retained")
        mode = "exact-complete-symbol"
        if actual != expected:
            a, e = actual["symbol"], expected["symbol"]
            need(e["info"] >> 4 == 0 and e["name"] and isinstance(e["section"], str)
                 and a == {"name": "", "info": 3, "other": 0, "section": e["section"], "value": 0, "bytes": 0}
                 and actual["addend"] == expected["addend"] + e["value"],
                 "only exact local-symbol to same-section-plus-value RELA canonicalization")
            mode = "exact-local-section-plus-value"
        relocation_proofs.append({"expected": expected, "actual": actual, "projection": mode})
    forward = _reconstruction(m, {n: {"bytes": s["data"], "source": {"roles": contributors[n], "section": n}}
                                  for n, s in non_tables.items()})
    inverses = {}
    for role, model in all_models.items():
        inverses[role] = _reconstruction(model, {
            n: {"bytes": m["sections"][n]["data"], "source": {"merged_section": n}}
            for n, s in model["sections"].items() if n and s["row"][1] not in TABLE_TYPES})
    return {"status": "EXACT_METADATA_ONLY_FOUR_OBJECT_MERGE",
            "merged": identity(merged), "visibility": vis_result,
            "inputs": {role: identity(raw) for role, raw in renamed.items()},
            "input_paths": input_paths, "exact_ld_file_symbols": file_symbols,
            "empty_stack_marker_address": 52,
            "rename_proofs": rename_results, "sections": section_proofs,
            "nonempty_allocated_sections": 13, "symbol_count": len(actual_symbols),
            "symbols": actual_symbols, "owned_globals": owned,
            "platform_imports": sorted(imports), "relocation_count": 504,
            "relocations": relocation_proofs, "forward": forward, "inverse_inputs": inverses,
            "all_non_table_bytes_equal": True, "all_owned_global_hidden": True}
