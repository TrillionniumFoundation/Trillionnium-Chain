"""Bind the complete TaskLock archive and final executable to the qualified inputs."""
from collections import Counter
import json
import struct
from hia.platform.worker_process_aarch64_v1.elf_binding import (
    need, ident, regular, elf_parts, unique_symbol, virtual, executable_policy,
)
from . import contract
from . import elf_binding as shared

PRIVATE = ("wtl_abort", "wtl_decimal_size", "wtl_memcpy", "wtl_path_hia")


def _named_symbol(ep, symbol):
    result = dict(symbol)
    index = result.pop("index")
    result["section"] = ep["names"][index] if index < 0xff00 else index
    return result


def _symbol_multiset(ep, localize=()):
    values = []
    for symbol in ep["symbols"]:
        current = _named_symbol(ep, symbol)
        if current["name"] in localize:
            need(current["bind"] == 1 and symbol["index"] > 0,
                 "only defined global private helpers may be localized")
            current["bind"] = 0
        values.append(json.dumps(current, sort_keys=True))
    return Counter(values)


def _relocation_records(ep, localize=()):
    values = []
    for relocation in ep["relocations"]:
        current = dict(relocation)
        current["target_section"] = ep["names"][current["target_section"]]
        symbol = _named_symbol(ep, current["symbol"])
        if symbol["name"] in localize:
            need(symbol["bind"] == 1, "private relocation binding before localization")
            symbol["bind"] = 0
        current["symbol"] = symbol
        values.append(json.dumps(current, sort_keys=True))
    return Counter(values)


def inspect_localization(before, after):
    """Permit exactly four global-to-local changes, including relocation associations."""
    old, new = elf_parts(before), elf_parts(after)
    need(old["header"][0] == new["header"][0] == 1, "relocatable localization input")
    need(all(a == b for i, (a, b) in enumerate(zip(old["header"], new["header"]))
             if i not in (5, 12)), "localization changed semantic ELF header")
    need(set(old["names"]) == set(new["names"]), "localization changed section roster")
    metadata = {".symtab", ".strtab", ".shstrtab"}
    rows = []
    for name in old["names"]:
        oi, os = shared._section(old, name)
        ni, ns = shared._section(new, name)
        need((os[1:4], os[8:10]) == (ns[1:4], ns[8:10]),
             "localization changed section semantics: " + name)
        need(old["names"][os[6]] == new["names"][ns[6]], "section link association")
        if os[1] in (4, 9):
            need(old["names"][os[7]] == new["names"][ns[7]],
                 "relocation target association")
        elif os[1] != 2:
            need(os[7] == ns[7], "section info changed")
        if name not in (".strtab", ".shstrtab"):
            need(os[5] == ns[5], "localization changed section extent")
        if name not in metadata and os[1] not in (4, 9, 8):
            need(old["section"](oi) == new["section"](ni),
                 "localization changed non-metadata bytes")
        if os[2] & 2 and os[5]:
            need(os[1] != 8 and old["section"](oi) == new["section"](ni),
                 "localization changed allocated bytes")
            rows.append({"section": name, "identity": ident(old["section"](oi)),
                         "flags": os[2], "alignment": os[8]})
    need(_symbol_multiset(old, PRIVATE) == _symbol_multiset(new),
         "complete symbol semantics differ beyond the four private bindings")
    need(_relocation_records(old, PRIVATE) == _relocation_records(new),
         "complete relocation semantics differ after localizing helpers")
    for name in PRIVATE:
        a, b = unique_symbol(old, name), unique_symbol(new, name)
        need(a["bind"] == 1 and b["bind"] == 0, "exact private localization")
    return {"before": ident(before), "after": ident(after),
            "private_symbols": list(PRIVATE), "allocated_sections": rows,
            "all_symbols_bound": True, "all_relocations_bound": True,
            "instructions_changed": False}


def inspect_merged_object(raw, platform_raw, original_path_raw, renamed_path_raw, image,
                          *, localized):
    """Check ordinary ld -r composition, every source instruction and every relocation."""
    contract.image_holes(platform_raw)
    contract.lock_image(image)
    adaptation = shared.path_symbol_adaptation(original_path_raw, renamed_path_raw)
    result, platform, path = map(elf_parts, (raw, platform_raw, renamed_path_raw))
    need(all(ep["header"][0] == 1 for ep in (result, platform, path)),
         "static inputs must remain AArch64 relocatable objects")
    ti, ts = shared._section(result, ".text")
    oi, os = shared._section(platform, ".text")
    pi, ps = shared._section(path, ".text")
    need(ts[2] == os[2] == ps[2] == 6, "complete static text must be AX")
    first = contract.PUBLIC[0]
    platform_base = unique_symbol(result, first)["value"] - unique_symbol(platform, first)["value"]
    path_base = unique_symbol(result, "wtl_path_hia")["value"] - unique_symbol(path, "wtl_path_hia")["value"]
    need(platform_base == 0 and ps[8] > 0 and ps[8] & (ps[8] - 1) == 0,
         "ordinary merged object section origin")
    aligned = (os[5] + ps[8] - 1) & -ps[8]
    need(path_base == aligned and ts[5] == path_base + ps[5],
         "merged object contains unexpected executable bytes")
    merged_text = result["section"](ti)
    need(merged_text[:os[5]] == platform["section"](oi)
         and merged_text[path_base:] == path["section"](pi),
         "relocatable composition changed source instruction bytes")
    padding = merged_text[os[5]:path_base]
    need(len(padding) % 4 == 0
         and all(word in (0, 0xd503201f) for (word,) in struct.iter_unpack("<I", padding)),
         "only ordinary aligned zero/NOP text padding is admitted")
    actual_allocated = {result["names"][i] for i, row in enumerate(result["sections"])
                        if row[2] & 2 and row[5]}
    need(actual_allocated == {".text", ".wtl_lock_rx", ".wtl_lock_rw"},
         "merged archive has an unexpected allocated section")
    image_sections = {}
    for name, size, start, flags in ((".wtl_lock_rx", 16384, 0, 6),
                                    (".wtl_lock_rw", 4096, 16384, 3)):
        ri, rs = shared._section(result, name)
        need((rs[5], rs[2], rs[8]) == (size, flags, 4096)
             and result["section"](ri) == image[start:start + size],
             "merged object changed embedded Journal image or cache")
        image_sections[name] = ri
    globals_expected = set(contract.PUBLIC) | (set() if localized else set(PRIVATE))
    need({s["name"] for s in result["symbols"] if s["bind"] == 1 and 0 < s["index"] < 0xff00}
         == globals_expected, "static object global definition roster")
    need(not [s for s in result["symbols"] if s["name"] and s["index"] == 0],
         "static TaskLock archive may not import a runtime symbol")
    functions = []
    for original, section, base in ((platform, oi, platform_base), (path, pi, path_base)):
        for old in original["symbols"]:
            if old["type"] != 2 or old["index"] != section:
                continue
            rows = [s for s in result["symbols"] if s["name"] == old["name"]
                    and s["type"] == 2 and s["index"] == ti
                    and s["value"] == base + old["value"] and s["size"] == old["size"]]
            need(len(rows) == 1, "complete merged function identity: " + old["name"])
            current = rows[0]
            wanted = 0 if localized and old["name"] in PRIVATE else old["bind"]
            visibility = old["other"]
            if old["name"] == "wtl_path_hia":
                declarations = [symbol for symbol in platform["symbols"]
                                if symbol["name"] == "wtl_path_hia"]
                need(len(declarations) == 1
                     and declarations[0] == {"name": "wtl_path_hia", "bind": 1,
                                            "type": 0, "other": 2, "index": 0,
                                            "value": 0, "size": 0}
                     and old["bind"] == 1 and old["other"] == 0,
                     "the exact platform declaration must require a hidden HIA path")
                visibility = declarations[0]["other"]
            need(current["bind"] == wanted and current["other"] == visibility,
                 "merged function binding or declared visibility differs")
            functions.append({"name": old["name"], "offset": current["value"],
                              "bytes": current["size"], "binding": current["bind"],
                              "source_visibility": old["other"],
                              "resolved_visibility": current["other"]})
    def target(ep, symbol, addend, base, source_text):
        if symbol["index"] == 0:
            found = unique_symbol(result, symbol["name"])
            need(found["index"] == ti, "private source import not resolved to merged text")
            return ".text", found["value"] + addend
        name = ep["names"][symbol["index"]]
        need(name in (".text", ".wtl_lock_rx", ".wtl_lock_rw"), "bound relocation target")
        return name, symbol["value"] + addend + (base if symbol["index"] == source_text else 0)
    expected = []
    for original, section, base, kinds in ((platform, oi, platform_base, (282, 283)),
                                           (path, pi, path_base, (283,))):
        for rel in original["relocations"]:
            need(rel["target_section"] == section and rel["type"] in kinds,
                 "original whole-text relocation roster")
            name, offset = target(original, rel["symbol"], rel["addend"], base, section)
            expected.append((".text", base + rel["offset"], rel["type"], name, offset))
    observed = []
    for rel in result["relocations"]:
        need(rel["target_section"] == ti and rel["type"] in (282, 283),
             "merged relocation scope")
        name, offset = target(result, rel["symbol"], rel["addend"], 0, ti)
        observed.append((".text", rel["offset"], rel["type"], name, offset))
    need(len(expected) == 41 and Counter(expected) == Counter(observed),
         "all 41 source relocation targets must survive ordinary composition")
    return {"artifact": ident(raw), "platform": ident(platform_raw),
            "original_path": ident(original_path_raw), "private_path": ident(renamed_path_raw),
            "path_adaptation": adaptation, "text_bytes": ts[5],
            "platform_text_bytes": os[5], "path_text_bytes": ps[5],
            "alignment_padding": ident(padding), "functions": functions,
            "relocation_count": len(expected), "all_relocations_bound": True,
            "global_definitions": sorted(globals_expected), "runtime_imports": [],
            "private_localized": localized, "one_shared_cache": True}


def _final_functions(original, output, section, base):
    rows = []
    for symbol in original["symbols"]:
        if symbol["index"] != section or symbol["type"] != 2:
            continue
        found = [s for s in output["symbols"] if s["name"] == symbol["name"]
                 and s["type"] == 2 and s["index"] > 0
                 and s["value"] == base + symbol["value"] and s["size"] == symbol["size"]]
        need(len(found) == 1, "complete final function identity: " + symbol["name"])
        current = found[0]
        need(current["bind"] == (1 if symbol["name"] in contract.PUBLIC else 0),
             "final public/private function binding differs")
        rows.append({"name": symbol["name"], "address": current["value"],
                     "bytes": current["size"], "binding": current["bind"]})
    return rows


def inspect_static_consumer(executable, platform_raw, original_path_raw, renamed_path_raw, image):
    """Allow consumer libraries while forbidding imports or relocation of TaskLock code."""
    raw = regular(executable)
    ep, ob, pb = map(elf_parts, (raw, platform_raw, renamed_path_raw))
    contract.image_holes(platform_raw)
    contract.lock_image(image)
    adaptation = shared.path_symbol_adaptation(original_path_raw, renamed_path_raw)
    need(ep["header"][0] in (2, 3), "ordinary executable or PIE required")
    policy = executable_policy(executable)
    need(policy["gnu_stack_flags"] == 6, "exact RW GNU stack")
    h = ep["header"]
    ph = [struct.unpack_from("<IIQQQQQQ", raw, h[4] + i * h[8]) for i in range(h[9])]
    need(sum(row[0] == 0x6474e552 for row in ph) == 1, "one actual GNU RELRO")
    ti, ts = shared._section(ob, ".text")
    pi, ps = shared._section(pb, ".text")
    base = unique_symbol(ep, contract.PUBLIC[0])["value"] - unique_symbol(ob, contract.PUBLIC[0])["value"]
    path_base = unique_symbol(ep, "wtl_path_hia")["value"] - unique_symbol(pb, "wtl_path_hia")["value"]
    private = {}
    for name in PRIVATE:
        symbol = unique_symbol(ep, name)
        need(symbol["bind"] == 0 and symbol["other"] in (0, 2),
             "static TaskLock helper must be local and unambiguous")
        private[name] = symbol["value"]
    dynamic = shared._dynamic(ep)
    need(not [s for s in dynamic if s["name"] in set(contract.PUBLIC) | set(PRIVATE)],
         "the TaskLock archive must not resolve or export through the dynamic namespace")
    images = []
    section_bases = {ti: base}
    protected = [(base, base + ts[5]), (path_base, path_base + ps[5])]
    for name, size, start, flags in ((".wtl_lock_rx", 16384, 0, 6),
                                    (".wtl_lock_rw", 4096, 16384, 3)):
        oi, os = shared._section(ob, name)
        ei, es = shared._section(ep, name)
        need((es[5], es[2], es[8]) == (size, flags, 4096),
             "final embedded image geometry")
        expected = image[start:start + size]
        need(ob["section"](oi) == ep["section"](ei) == expected
             and virtual(raw, ep, es[3], size, flags == 6) == expected,
             "final embedded image or cache differs")
        owners = [load for load in ep["loads"] if load["address"] <= es[3]
                  and es[3] + size <= load["address"] + load["file_bytes"]]
        need(len(owners) == 1 and owners[0]["flags"] == (5 if flags == 6 else 6),
             "final embedded RX/RW protection")
        section_bases[oi] = es[3]
        images.append({"section": name, "address": es[3], "identity": ident(expected)})
        protected.append((es[3], es[3] + size))
    need(images[1]["address"] == images[0]["address"] + 16384,
         "final TaskLock must keep the one shared File statx cache")
    need(not [rel for rel in ep["relocations"]
              if any(start <= rel["offset"] < end for start, end in protected)],
         "the dynamic loader may not relocate any TaskLock instruction or cache")
    platform = shared._relocated_text(raw, ob, ep, ti, base, section_bases,
                                     {"wtl_path_hia": private["wtl_path_hia"]}, (282, 283))
    path = shared._relocated_text(raw, pb, ep, pi, path_base, {pi: path_base},
                                 {n: private[n] for n in ("wtl_abort", "wtl_memcpy")}, (283,))
    platform["functions"] = _final_functions(ob, ep, ti, base)
    path["functions"] = _final_functions(pb, ep, pi, path_base)
    need(len(platform["relocations"]) == 5 and len(path["relocations"]) == 36,
         "complete final TaskLock relocation roster")
    need(any(r["symbol"] == "wtl_path_hia" for r in platform["relocations"]),
         "the final platform must call the genuine HIA path")
    return {"schema": "trnm.worker-task-lock-arm64.static-consumer-binding.v1",
            "status": "PASS", "artifact": ident(raw), "policy": policy,
            "platform": platform, "genuine_hia_path": path,
            "embedded_journal_image": images, "path_adaptation": adaptation,
            "task_runtime_imports": [], "task_dynamic_exports": [],
            "one_shared_file_statx_cache": True, "relro": True,
            "whole_worker_qualified": False, "emitted_literals_are_business_hia": False}
