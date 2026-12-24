"""Exact fixed-object AArch64 bindings for four original initialization validators."""
from pathlib import Path
import hashlib, re, stat, struct, subprocess

PROFILE = "trnm.node-init-validation.direct-aarch64-borrowed-rust-slices.v1"
CORE_PINS = {
    "path": {
        "raw_object": {
            "bytes": 9032,
            "sha256": "9b6de07c08df1999be01f17ef30c7127274d851270540df658a6968ecc3fadbc"
        },
        "text": {
            "bytes": 7776,
            "sha256": "d576f17617322c09a39dbceee4f59b9751bf98ec3fbd6a58606eac93bf68c012"
        },
        "entry": {
            "bind": 0,
            "index": 1,
            "name": "__hia_aarch64_fn_0",
            "other": 2,
            "size": 1156,
            "type": 2,
            "value": 0
        },
        "wrappers": [
            {
                "bind": 1,
                "index": 1,
                "name": "f0",
                "other": 0,
                "size": 736,
                "type": 2,
                "value": 7040
            }
        ],
        "call26_count": 14,
        "core_symbol": "trnm_node_init_path_core_aarch64_v1",
        "public_symbol": "trnm_node_init_path_validate_hia_v1",
        "core_member": "np_core.o",
        "abi_member": "np_abi.o"
    },
    "guard": {
        "raw_object": {
            "bytes": 13328,
            "sha256": "ba19502a5b40b99d3aaf68a4797e81122bb38b250b187afb095ecd6fae549950"
        },
        "text": {
            "bytes": 11576,
            "sha256": "51926724fcf4d36be5d18b190ba1a0dce14e04bb9dbc06e30614b332e4385ddf"
        },
        "entry": {
            "bind": 0,
            "index": 1,
            "name": "__hia_aarch64_fn_0",
            "other": 2,
            "size": 1108,
            "type": 2,
            "value": 0
        },
        "wrappers": [
            {
                "bind": 1,
                "index": 1,
                "name": "f0",
                "other": 0,
                "size": 736,
                "type": 2,
                "value": 10840
            }
        ],
        "call26_count": 31,
        "core_symbol": "trnm_node_init_guard_core_aarch64_v1",
        "public_symbol": "trnm_node_init_guards_validate_hia_v1",
        "core_member": "ng_core.o",
        "abi_member": "ng_abi.o"
    },
    "marker": {
        "raw_object": {
            "bytes": 13664,
            "sha256": "67b5ae96159a5391745f9ccc7bb9c2088e3803b43b67e38f040c51a2074fe9a6"
        },
        "text": {
            "bytes": 12264,
            "sha256": "250328d1235e3a76ac279884f41c5ea61131b141c03d50f15585cf8faf0046bb"
        },
        "entry": {
            "bind": 0,
            "index": 1,
            "name": "__hia_aarch64_fn_0",
            "other": 2,
            "size": 1156,
            "type": 2,
            "value": 0
        },
        "wrappers": [
            {
                "bind": 1,
                "index": 1,
                "name": "f0",
                "other": 0,
                "size": 736,
                "type": 2,
                "value": 11528
            }
        ],
        "call26_count": 20,
        "core_symbol": "trnm_node_init_marker_core_aarch64_v1",
        "public_symbol": "trnm_node_init_marker_validate_hia_v1",
        "core_member": "nm_core.o",
        "abi_member": "nm_abi.o"
    },
    "schema": {
        "raw_object": {
            "bytes": 26536,
            "sha256": "44d67ce750d9aafd3775576d72acb5bf2b1d28754a1b6e297885c3e944331679"
        },
        "text": {
            "bytes": 22968,
            "sha256": "3345ed62464fa63ba6f939285e3d1328b019d77fb4a427d4adc57de9fbe497b7"
        },
        "entry": {
            "bind": 0,
            "index": 1,
            "name": "__hia_aarch64_fn_0",
            "other": 2,
            "size": 1024,
            "type": 2,
            "value": 0
        },
        "wrappers": [
            {
                "bind": 1,
                "index": 1,
                "name": "f0",
                "other": 0,
                "size": 736,
                "type": 2,
                "value": 21948
            },
            {
                "bind": 1,
                "index": 1,
                "name": "ns_min",
                "other": 0,
                "size": 84,
                "type": 2,
                "value": 22684
            },
            {
                "bind": 1,
                "index": 1,
                "name": "ns_next",
                "other": 0,
                "size": 84,
                "type": 2,
                "value": 22884
            },
            {
                "bind": 1,
                "index": 1,
                "name": "ns_offsets",
                "other": 0,
                "size": 116,
                "type": 2,
                "value": 22768
            }
        ],
        "call26_count": 88,
        "core_symbol": "trnm_node_init_schema_core_aarch64_v1",
        "public_symbol": "trnm_node_init_schema_validate_hia_v1",
        "core_member": "ns_core.o",
        "abi_member": "ns_abi.o"
    }
}

def need(ok,message):
    if not ok:
        raise ValueError(message)

def ident(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def regular(path):
    p=Path(path);before=p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"single regular file required: "+str(p))
    raw=p.read_bytes();after=p.lstat()
    need((before.st_dev,before.st_ino,before.st_mode,before.st_nlink,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_mode,after.st_nlink,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"file changed during read")
    return raw

def elf_parts(raw):
 need(raw[:7]==b"\x7fELF\x02\x01\x01","ELF64 little endian required")
 h=struct.unpack_from("<HHIQQQIHHHHHH",raw,16);need(h[1]==183 and h[10]==64,"AArch64 section geometry")
 sections=[struct.unpack_from("<IIQQQQIIQQ",raw,h[5]+i*h[10]) for i in range(h[11])]
 def section(i):
  s=sections[i];need(s[1]!=8 and s[4]+s[5]<=len(raw),"section extent");return raw[s[4]:s[4]+s[5]]
 names=section(h[12])
 def name(s):
  n=s[0];end=names.find(b"\0",n);need(end>=n,"section name");return names[n:end].decode()
 tables={};symbols=[]
 for j,s in enumerate(sections):
  if s[1] not in (2,11):continue
  strings=section(s[6]);rows=[]
  for n,info,other,idx,value,size in struct.iter_unpack("<IBBHQQ",section(j)):
   end=strings.find(b"\0",n);need(end>=n,"symbol name")
   x={"name":strings[n:end].decode(errors="replace"),"bind":info>>4,"type":info&15,"other":other,"index":idx,"value":value,"size":size};rows.append(x)
   if s[1]==2:symbols.append(x)
  tables[j]=rows
 rel=[]
 for j,s in enumerate(sections):
  if s[1]==4:
   need(s[9]==24,"RELA entry size")
   for offset,info,addend in struct.iter_unpack("<QQq",section(j)):rel.append({"target_section":s[7],"offset":offset,"type":info&0xffffffff,"symbol":tables[s[6]][info>>32],"addend":addend})
 loads=[]
 if h[9]:
  need(h[8]==56,"program header size")
  for i in range(h[9]):
   typ,flags,off,va,pa,fs,ms,al=struct.unpack_from("<IIQQQQQQ",raw,h[4]+i*h[8])
   if typ==1:loads.append({"offset":off,"address":va,"file_bytes":fs,"memory_bytes":ms,"flags":flags})
 return {"header":h,"sections":sections,"names":[name(s) for s in sections],"symbols":symbols,"relocations":rel,"loads":loads,"section":section}

def unique_symbol(ep,name):
 found=[s for s in ep["symbols"] if s["name"]==name and s["index"]>0];need(len(found)==1,"unique symbol required: "+name);return found[0]

def virtual(raw,ep,address,size,rx=False):
 found=[s for s in ep["loads"] if s["address"]<=address and address+size<=s["address"]+s["file_bytes"]]
 need(len(found)==1,"complete PT_LOAD mapping");s=found[0]
 if rx:need(s["flags"]&5==5 and not s["flags"]&2,"complete native code is not RX")
 off=s["offset"]+address-s["address"];return raw[off:off+size]

def executable_policy(path):
 raw=regular(path);e=elf_parts(raw);need(e["header"][0] in (2,3),"native executable type")
 need(e["loads"] and all(not (x["flags"]&1 and x["flags"]&2) for x in e["loads"]),"no writable executable LOAD")
 h=e["header"];stack=[]
 for i in range(h[9]):
  row=struct.unpack_from("<IIQQQQQQ",raw,h[4]+i*h[8])
  if row[0]==0x6474e551:stack.append(row[1])
 need(len(stack)==1 and not stack[0]&1,"nonexecuting GNU stack")
 return {"executable":ident(raw),"load_segments":e["loads"],"gnu_stack_flags":stack[0],"writable_executable_loads":0}

def core_symbol_adaptation(before_raw, after_raw, component):
    """Bind one pinned Core promotion and every original exported wrapper."""
    need(component in CORE_PINS, "explicit validator component")
    pin = CORE_PINS[component]
    need(ident(before_raw) == pin["raw_object"], "exact reviewed original direct object")
    before, after = elf_parts(before_raw), elf_parts(after_raw)
    bh, ah = before["header"], after["header"]
    need(bh[0] == ah[0] == 1 and before_raw[:16] == after_raw[:16], "original ELF identification/type")
    need(all(x == y for i, (x, y) in enumerate(zip(bh, ah)) if i not in (5, 12)), "ELF semantic header changed")
    need(len(before["names"]) == len(set(before["names"])) and set(before["names"]) == set(after["names"]), "complete section-name roster")
    section_index_map = {i: after["names"].index(name) for i, name in enumerate(before["names"])}
    need(section_index_map[0] == 0 and section_index_map[1] == 1, "null and complete text indices unchanged")
    entry = "__hia_aarch64_fn_0"
    renamed = pin["core_symbol"]
    original_entry = unique_symbol(before, entry)
    need(original_entry == pin["entry"], "fixed reviewed Core entry geometry")
    wrapper_names = [row["name"] for row in pin["wrappers"]]
    need(sorted(s["name"] for s in before["symbols"] if s["bind"] == 1 and s["index"] > 0) == sorted(wrapper_names), "complete original global definition roster")
    for row in pin["wrappers"]:
        need(unique_symbol(before, row["name"]) == row, "fixed original wrapper geometry")
    wrapper = unique_symbol(before, "f0")
    def transformed(row):
        row = dict(row)
        if 0 < row["index"] < len(before["names"]):
            row["index"] = section_index_map[row["index"]]
        if row["name"] == entry:
            row["name"], row["bind"] = renamed, 1
        elif row["name"] in wrapper_names:
            need(row["bind"] == 1 and row["type"] == 2 and row["index"] > 0, "original wrapper definition")
            row["bind"] = 0
        return row
    # Symbol-table order may change when objcopy moves the local/global boundary.
    unused = set(range(len(after["symbols"])))
    symbols = []
    for i, symbol in enumerate(before["symbols"]):
        expected = transformed(symbol)
        matches = [j for j in unused if after["symbols"][j] == expected]
        need(len(matches) == 1, "full original symbol has no exact adapted counterpart")
        j = matches[0]; unused.remove(j)
        symbols.append({"before_index": i, "after_index": j, "before": symbol, "after": expected})
    need(not unused, "extra symbols introduced by adaptation")
    need(sorted(s["name"] for s in after["symbols"] if s["bind"] == 1 and s["index"] > 0) == [renamed], "exact adapted global definition")
    changes, allocations = [], []
    for i, name in enumerate(before["names"]):
        j = after["names"].index(name)
        x, y = before["sections"][i], after["sections"][j]
        if i == 0 or x[2] & 2:
            need(i == j, "allocated and null section indices must remain exact")
        # GNU objcopy may reorder nonallocated section tables. Every association
        # below is checked by the complete unique name/index mapping.
        # File offsets may move; section type, address, alignment and entry size may not.
        need(all(x[k] == y[k] for k in (1, 3, 8, 9)), "section type/address/alignment/entry size changed")
        need(before["names"][x[6]] == after["names"][y[6]], "section link changed")
        if x[1] == 2:
            for table, ep in ((x, before), (y, after)):
                boundary = table[7]
                need(0 <= boundary <= len(ep["symbols"]), "local/global boundary range")
                need(all(s["bind"] == 0 for s in ep["symbols"][:boundary]) and all(s["bind"] != 0 for s in ep["symbols"][boundary:]), "local/global boundary content")
        elif x[1] == 4:
            need(before["names"][x[7]] == after["names"][y[7]], "relocation target association")
        else:
            need(x[7] == y[7], "section info changed")
        if x[1] == 4:
            need((x[2], y[2]) in ((0, 64), (64, 64)), "only SHF_INFO_LINK normalization allowed")
            if x[2] != y[2]:
                changes.append({"section": name, "field": "sh_flags", "before": x[2], "after": y[2]})
        else:
            need(x[2] == y[2], "section flags changed")
        if name not in (".strtab", ".shstrtab"):
            need(x[5] == y[5], "section length changed")
        if name not in (".symtab", ".strtab", ".shstrtab", ".rela.text"):
            need(before["section"](i) == after["section"](j), "non-symbol/relocation section bytes changed")
        if x[2] & 2:
            need(before["section"](i) == after["section"](j), "allocated machine bytes changed")
            allocations.append({"section": name, "identity": ident(before["section"](i)), "flags": x[2], "alignment": x[8]})
    need(len(allocations) == 1 and allocations[0]["section"] == ".text" and allocations[0]["identity"] == pin["text"], "entire original text required")
    need(len(before["relocations"]) == len(after["relocations"]) == pin["call26_count"], "exact complete relocation roster")
    relocations = []
    for x, y in zip(before["relocations"], after["relocations"]):
        expected = {**x, "target_section": section_index_map[x["target_section"]],
                    "symbol": transformed(x["symbol"])}
        need(y == expected and x["type"] == 283 and x["addend"] == 0, "CALL26 symbol/target/addend association changed")
        relocations.append({"before": x, "after": y})
    wrapper_calls = [x for x in before["relocations"] if wrapper["value"] <= x["offset"] < wrapper["value"] + wrapper["size"]]
    need(len(wrapper_calls) == 1 and wrapper_calls[0]["offset"] == wrapper["value"] + 620 and wrapper_calls[0]["symbol"] == original_entry, "retained bounded wrapper must call the fixed reviewed Core")
    return {"before": ident(before_raw), "after": ident(after_raw), "profile": PROFILE, "component": component, "entry_renamed": {"from": entry, "to": renamed}, "wrappers_localized": wrapper_names, "allocated_sections": allocations, "complete_symbols": symbols, "complete_relocations": relocations, "complete_section_index_mapping": [{"name": name, "before": i, "after": section_index_map[i]} for i, name in enumerate(before["names"])], "standard_metadata_changes": changes, "all_original_machine_code_unchanged": True, "original_bounded_wrapper_machine_code_retained": True, "symbol_table_order_changes_fully_bound": True}

def bind_complete_object(object_raw, executable, anchor, allowed_imports):
    """Bind every allocated byte and each original CALL26 in one input object."""
    raw = regular(executable)
    obj, linked = elf_parts(object_raw), elf_parts(raw)
    need(obj["header"][0] == 1 and linked["header"][0] in (2, 3), "object/executable types")
    alloc = [(i, s) for i, s in enumerate(obj["sections"]) if s[2] & 2 and s[5]]
    need(len(alloc) == 1 and obj["names"][alloc[0][0]] == ".text" and alloc[0][1][2] == 6, "single complete RX object allocation")
    index, _ = alloc[0]; code = obj["section"](index)
    original_anchor, final_anchor = unique_symbol(obj, anchor), unique_symbol(linked, anchor)
    base = final_anchor["value"] - original_anchor["value"]
    actual = virtual(raw, linked, base, len(code), True)
    functions = []
    for symbol in obj["symbols"]:
        if symbol["index"] != index or symbol["type"] != 2:
            continue
        matches = [s for s in linked["symbols"] if s["name"] == symbol["name"] and s["type"] == 2 and s["index"] > 0 and s["value"] == base + symbol["value"] and s["size"] == symbol["size"]]
        need(len(matches) == 1, "complete object-relative function mapping: " + symbol["name"])
        final = matches[0]
        # A final static link may internalize a hidden global; no public symbol is relaxed.
        hidden_localized = symbol["bind"] == 1 and symbol["other"] & 3 == 2 and final["bind"] == 0
        need(final["bind"] == symbol["bind"] or hidden_localized, "unreviewed linked symbol binding")
        need(final["other"] & 3 == symbol["other"] & 3 or hidden_localized, "unreviewed linked symbol visibility")
        functions.append({"name": symbol["name"], "object_offset": symbol["value"], "linked_address": final["value"], "bytes": symbol["size"], "object_binding": symbol["bind"], "linked_binding": final["bind"], "hidden_global_internalized": hidden_localized})
    external = {}
    for rel in obj["relocations"]:
        symbol = rel["symbol"]
        if symbol["index"] != 0:
            continue
        name = symbol["name"]
        need(name in allowed_imports, "undeclared external call: " + name)
        if name in external:
            continue
        found = [s for s in linked["symbols"] if s["name"] == name and s["index"] > 0]
        if found:
            need(len(found) == 1, "ambiguous external definition")
            external[name] = {"address": found[0]["value"], "route": "defined_symbol"}
        else:
            need(name == "abort", "only abort may use the dynamic PLT")
            result = subprocess.run(["/usr/bin/objdump", "-d", "-j", ".plt", str(executable)], check=True, capture_output=True, timeout=60)
            need(not result.stderr, "PLT observer diagnostics")
            matches = re.findall(rb"(?m)^([0-9a-f]+) <abort@plt>:$", result.stdout)
            need(len(matches) == 1, "unique abort PLT")
            external[name] = {"address": int(matches[0], 16), "route": "abort@plt"}
        virtual(raw, linked, external[name]["address"], 4, True)
    expected = bytearray(code); calls = []
    for rel in obj["relocations"]:
        need(rel["target_section"] == index and rel["type"] == 283 and rel["addend"] == 0, "exact CALL26 relocation only")
        offset, symbol = rel["offset"], rel["symbol"]
        need(offset % 4 == 0 and offset + 4 <= len(code), "CALL26 extent")
        need(struct.unpack_from("<I", code, offset)[0] & 0xfc000000 == 0x94000000, "original BL opcode")
        need(symbol["index"] in (0, index), "unexpected relocation target section")
        target = base + symbol["value"] if symbol["index"] == index else external[symbol["name"]]["address"]
        delta = target - (base + offset)
        need(delta % 4 == 0 and -(1 << 27) <= delta < (1 << 27), "CALL26 displacement")
        word = 0x94000000 | ((delta >> 2) & 0x03ffffff)
        struct.pack_into("<I", expected, offset, word)
        need(struct.unpack_from("<I", actual, offset)[0] == word, "actual linked CALL26 target")
        calls.append({"object_offset": offset, "symbol": symbol["name"], "target": target, "instruction": word})
    need(bytes(expected) == actual, "entire linked object text after relocations differs")
    return {"object": ident(object_raw), "anchor": anchor, "linked_base": base, "full_text_bytes": len(code), "linked_text": ident(actual), "functions": functions, "external_calls": external, "call26": calls, "all_non_relocation_text_bytes_equal": True, "complete_pt_load_rx": True}
