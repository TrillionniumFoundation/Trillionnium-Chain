"""Bind the private static CAS owner to complete ordinary C/C++ consumers.

The original native DSO inspector remains unchanged in original_binding.py.
Runtime provenance is an actual build of the same C caller against that DSO.
This module does not claim Rust Cargo or whole Worker qualification.
"""
from collections import Counter
import struct
from . import original_binding as base

need = base.need
identity = base.identity
ENTRY = "trnm_worker_journal_replace_v1"
ROLES = ("cas", "writer", "encode", "digest")
ABSOLUTE_CONSTANTS = {
    "trnm_cas_owned_cas_local_WJR_STDIO": 0x100000000,
    "trnm_cas_owned_cas_local_WJR_SEMANTIC": 0x300000000,
    "trnm_cas_owned_cas_local_WJR_ABI": 0x400000000,
    "trnm_cas_owned_cas_local_WJR_ALLOCATION": 0x500000000,
    "trnm_cas_owned_cas_local_WJR_INTERNAL": 0x800000000,
    "trnm_cas_owned_cas_local_WJR_MAGIC": 0x00314c50524a5754,
    "trnm_cas_owned_cas_local_WJR_OWNER_LOCAL": 1552,
    "trnm_cas_owned_cas_local_WJR_NORMAL_LOCAL": 8480,
    "trnm_cas_owned_cas_local_WJR_STDIO_AT_FILE": 12288,
    "trnm_cas_owned_writer_local_STDIOTAG": 0x100000000,
    "trnm_cas_owned_writer_local_SEMANTICTAG": 0x300000000,
    "trnm_cas_owned_writer_local_ABITAG": 0x400000000,
    "trnm_cas_owned_writer_local_ALLOCTAG": 0x500000000,
    "trnm_cas_owned_writer_local_ENTROPYOSTAG": 0x700000000,
    "trnm_cas_owned_writer_local_ENTROPYINTERNALTAG": 0x800000000,
}
OWNED_GLOBALS = frozenset((ENTRY,) + tuple("trnm_cas_owned_" + name for name in (
    "wjr_lock_image", "wjr_normal_start", "wjr_reader_image", "wjr_reader_state",
    "trnm_worker_journal_atomic_write_v1", "wjr_writer_unused_start",
    "wjw_file_image", "wjw_file_state", "jie_escape", "wjr_encode",
    "tr_sha_rotr", "wjr_digest",
)))
SECTIONS = {
    "cas": {".text": ".wrcas_cas_text", ".wjl_rx": ".wrcas_cas_wjl_rx",
            ".wjr_read_rx": ".wrcas_cas_wjr_read_rx", ".wjr_read_rw": ".wrcas_cas_wjr_read_rw"},
    "writer": {name: ".wrcas_writer_" + name[1:] for name in
               (".text", ".wjf_rx", ".wjf_rw", ".wjs_rx", ".wjs_rw", ".data", ".rodata")},
    "encode": {".text": ".wrcas_encode_text"},
    "digest": {".text": ".wrcas_digest_text"},
}
ALLOCATED = frozenset(name for group in SECTIONS.values() for name in group.values())
TEXTS = tuple(SECTIONS[role][".text"] for role in ROLES)
IMAGE_GEOMETRY = (
    (SECTIONS["cas"][".wjl_rx"], 8192, 6),
    (SECTIONS["writer"][".wjf_rx"], 8192, 6),
    (SECTIONS["writer"][".wjf_rw"], 4096, 3),
    (SECTIONS["writer"][".wjs_rx"], 8192, 6),
    (SECTIONS["writer"][".wjs_rw"], 4096, 3),
    (SECTIONS["cas"][".wjr_read_rx"], 57344, 6),
    (SECTIONS["cas"][".wjr_read_rw"], 4096, 3),
)

class Image:
    def __init__(self, raw):
        self.raw = raw
        self.header, self.sections, self.symbols = base.elf(raw)
        h = self.header
        need(h[1] in (2, 3) and h[9] == 56 and h[10] > 0 and
             h[5] + h[10] * 56 <= len(raw), "complete executable program table")
        self.programs = [struct.unpack_from("<IIQQQQQQ", raw, h[5] + 56 * i)
                         for i in range(h[10])]
        self.loads = [p for p in self.programs if p[0] == 1]
        need(self.loads and all(p[1] in (4, 5, 6) and p[5] <= p[6] and
             p[2] + p[5] <= len(raw) and p[3] + p[6] <= 1 << 64
             for p in self.loads), "complete non-WX LOAD extents")
        need(all(p[7] in (0, 1) or (p[7] & (p[7] - 1) == 0 and
             (p[3] - p[2]) % p[7] == 0) for p in self.loads), "LOAD alignment")
        need([p[1] for p in self.programs if p[0] == 0x6474e551] == [6],
             "one nonexecutable RW stack")
        self.relro = [p for p in self.programs if p[0] == 0x6474e552]
        need(len(self.relro) == 1 and self.relro[0][1] == 4, "one GNU RELRO")
        need([raw[p[2]:p[2] + p[5]] for p in self.programs if p[0] == 3] ==
             [b"/lib/ld-linux-aarch64.so.1\0"], "ordinary AArch64 loader")
        need([n for n, s in self.sections.items() if s["row"][1] == 11] ==
             [".dynsym"], "one complete dynamic symbol table")
        self.syms = self.symbols(".symtab")
        self.dyn = self.symbols(".dynsym")
        for name, s in self.sections.items():
            r = s["row"]
            if r[2] & 2 and r[2] & 4 and r[5]:
                body, offset = self.mapped(r[3], r[5], 5)
                need(body == s["data"] and offset == r[4],
                     "whole executable section file/RX mapping: " + name)
        dynamic = self.sections[".dynamic"]
        need(dynamic["row"][1] == 6 and len(dynamic["data"]) % 16 == 0,
             "complete dynamic table")
        entries = list(struct.iter_unpack("<QQ", dynamic["data"]))
        need(any(t == 0 for t, v in entries), "terminated dynamic table")
        end = next(i for i, (t, v) in enumerate(entries) if t == 0)
        need(all((t, v) == (0, 0) for t, v in entries[end:]), "zero dynamic tail")
        self.entries = entries[:end]
        strings = self.sections[".dynstr"]["data"]
        def string(at):
            need(0 <= at < len(strings), "dynamic string offset")
            last = strings.find(b"\0", at)
            need(last >= at, "terminated dynamic string")
            return strings[at:last].decode("ascii")
        self.needed = [string(v) for t, v in self.entries if t == 1]
        need(len(set(self.needed)) == len(self.needed), "unique runtime libraries")
        need(not any(t in (15, 22, 29) for t, v in self.entries),
             "no search path or text relocation")
        need(any(t == 30 and v & 8 for t, v in self.entries) and
             any(t == 0x6ffffffb and v & 1 for t, v in self.entries),
             "complete eager runtime binding")
        self.imports = [s for s in self.dyn if s["name"] and not s["section"]]
        need(len({s["name"] for s in self.imports}) == len(self.imports),
             "unique complete runtime imports")
        self.exports = [s for s in self.dyn if s["name"] and s["section"]
                        and s["info"] >> 4 in (1, 2)]
        self.dynamic_relocations = []
        for name, section in self.sections.items():
            row = section["row"]
            need(row[1] != 9, "dynamic RELA-only image")
            if row[1] != 4:
                continue
            need(name in (".rela.dyn", ".rela.plt") and row[9] == 24 and
                 len(section["data"]) % 24 == 0 and
                 row[6] == self.sections[".dynsym"]["index"],
                 "declared complete dynamic relocation table")
            for address, info, addend in struct.iter_unpack("<QQq", section["data"]):
                index, kind = info >> 32, info & 0xffffffff
                need(index < len(self.dyn), "dynamic relocation symbol index")
                symbol = self.dyn[index]
                need(kind in (1025, 1026, 1027), "known ordinary runtime relocation")
                need((name == ".rela.plt") == (kind == 1026),
                     "PLT JUMP_SLOT relocation classification")
                if kind == 1027:
                    need(index == 0 and symbol["name"] == "", "relative runtime relocation")
                else:
                    need(symbol["name"] and not symbol["section"] and addend == 0,
                         "original runtime import relocation")
                    need(self.in_relro(address, 8), "whole imported dynamic slot in RELRO")
                self.mapped(address, 8, 6)
                self.dynamic_relocations.append((name, address, kind, symbol["name"], addend))
        locations = [r[1] for r in self.dynamic_relocations]
        need(len(locations) == len(set(locations)), "unique dynamic relocation locations")
        self.targets, self.plt_proof = self.plt_targets()

    def mapped(self, address, size, permissions):
        need(0 <= address < 1 << 64 and size > 0 and address + size <= 1 << 64,
             "valid full virtual interval")
        rows = [p for p in self.loads if p[3] < address + size and address < p[3] + p[6]]
        need(len(rows) == 1, "unique whole LOAD mapping")
        p = rows[0]
        need(p[1] == permissions and p[3] <= address and address + size <= p[3] + p[5],
             "exact permissions and fully file-backed LOAD")
        offset = p[2] + address - p[3]
        need(offset + size <= p[2] + p[5] and offset + size <= len(self.raw),
             "complete mapped file extent")
        return self.raw[offset:offset + size], offset

    def in_relro(self, address, size):
        r = self.relro[0]
        return r[3] <= address and address + size <= r[3] + r[6]

    def location(self, address, size=1):
        rows = [(name, s) for name, s in self.sections.items()
                if s["row"][2] & 2 and s["row"][3] <= address and
                address + size <= s["row"][3] + s["row"][5]]
        need(len(rows) == 1, "one complete allocated section coordinate")
        return (rows[0][0], address - rows[0][1]["row"][3])

    def plt_targets(self):
        slots = [(symbol, address) for table, address, kind, symbol, addend
                 in self.dynamic_relocations if kind == 1026]
        need(slots and len(set(n for n, a in slots)) == len(slots),
             "unique actual PLT import roster")
        section = self.sections[".plt"]
        row = section["row"]
        need(row[1] == 1 and row[2] == 6 and row[5] == 32 + 16 * len(slots),
             "complete original AArch64 PLT geometry")
        raw, offset = self.mapped(row[3], row[5], 5)
        need(raw == section["data"] and offset == row[4], "entire PLT file/RX mapping")
        def target(words, at, header=False):
            off = 1 if header else 0
            if header:
                need(words[0] == 0xa9bf7bf0 and words[5:] == (0xd503201f,) * 3,
                     "whole original resolver header")
            need(words[off] & 0x9f00001f == 0x90000010 and
                 words[off + 1] & 0xffc003ff == 0xf9400211 and
                 words[off + 2] & 0xffc003ff == 0x91000210 and
                 words[off + 3] == 0xd61f0220, "complete PLT entry instruction template")
            word = words[off]
            immediate = ((word >> 29) & 3) | (((word >> 5) & 0x7ffff) << 2)
            if immediate & (1 << 20):
                immediate -= 1 << 21
            page = ((at + 4 * off) & ~4095) + (immediate << 12)
            load = page + (((words[off + 1] >> 10) & 4095) * 8)
            add = page + ((words[off + 2] >> 10) & 4095)
            need(load == add, "PLT load/add exact common GOT target")
            return load
        need(target(struct.unpack("<8I", raw[:32]), row[3], True) ==
             min(address for name, address in slots) - 8, "exact resolver reserved GOT slot")
        targets = {}
        for i, (name, address) in enumerate(slots):
            at = row[3] + 32 + 16 * i
            body, file_offset = self.mapped(at, 16, 5)
            need(target(struct.unpack("<4I", body), at) == address,
                 "actual runtime name/PLT/GOT target equality")
            targets[name] = at
        return targets, {"section": identity(raw), "address": row[3], "file_offset": offset,
                         "imports": [name for name, address in slots],
                         "complete_header_and_every_entry": True}

def c_runtime(selected, reference, shared_dependency):
    """Compare an actual same-caller DSO build with its static archive build."""
    need(selected.header[1] == reference.header[1],
         "same actual C/C++ executable type as original runtime reference")
    need(isinstance(shared_dependency, str) and shared_dependency and
         reference.needed.count(shared_dependency) == 1, "exact actual reference DSO name")
    need(ENTRY in {s["name"] for s in reference.imports} and
         not any(n.startswith(".wrcas_") for n in reference.sections),
         "unselected actual same-caller shared owner reference")
    need(selected.needed == [n for n in reference.needed if n != shared_dependency],
         "same actual C/C++ runtime libraries minus sole owner DSO")
    expected_imports = ({s["name"] for s in reference.imports} - {ENTRY}) | base.PLATFORM
    need({s["name"] for s in selected.imports} == expected_imports,
         "whole actual runtime import closure plus ten CAS platform imports")
    def traits(s):
        return (s["name"], s["info"], s["other"], s["bytes"])
    original = {s["name"]: traits(s) for s in reference.imports if s["name"] != ENTRY}
    actual = {s["name"]: traits(s) for s in selected.imports}
    need(all(actual[name] == value for name, value in original.items()),
         "original runtime symbol attributes")
    need(sorted(map(traits, selected.exports)) == sorted(map(traits, reference.exports)),
         "whole original dynamic export inventory")
    need(not any(s["name"] == ENTRY or s["name"].startswith("trnm_cas_owned_")
                 for s in selected.dyn), "no owned dynamic definition or reference")
    def hooks(image):
        rows = []
        for tag, value in image.entries:
            if tag in (12, 13):
                if value:
                    image.mapped(value, 4, 5)
                    rows.append((tag, image.location(value, 4)))
            elif tag in (25, 26, 32):
                if value:
                    rows.append((tag, image.location(value, 8)))
            elif tag in (27, 28, 33):
                rows.append((tag, value))
        return rows
    need(hooks(selected) == hooks(reference), "only original runtime initialization/finalization")
    for image in (selected, reference):
        start = base.one(image.syms, "_start")
        need(image.header[4] == start["value"] and start["info"] & 15 == 2,
             "original CRT executable entry retained")
        image.mapped(start["value"], start["bytes"], 5)
    def got_runtime(image):
        section = image.sections[".got"]
        row = section["row"]
        need(row[1] == 1 and row[2] == 3 and row[8] == row[9] == 8 and
             row[5] >= 32 and row[5] % 8 == 0,
             "complete original combined GOT metadata")
        data, offset = image.mapped(row[3], row[5], 6)
        need(data == section["data"] and offset == row[4] and
             image.in_relro(row[3], row[5]), "whole GOT file mapping and RELRO")
        slots = [address for table, address, kind, name, addend
                 in image.dynamic_relocations if kind == 1026]
        need(len(slots) == len(image.targets) and
             sorted(slots) == [row[3] + 24 + 8 * i for i in range(len(slots))],
             "exact complete contiguous original PLT GOT prefix")
        tail_offset = 24 + 8 * len(slots)
        need(tail_offset + 8 <= row[5] and data[:24] == bytes(24) and
             data[24:tail_offset] == struct.pack("<Q", image.sections[".plt"]["row"][3]) * len(slots) and
             struct.unpack_from("<Q", data, tail_offset)[0] == image.sections[".dynamic"]["row"][3],
             "entire original GOT resolver prefix and dynamic-table anchor")
        tail = row[3] + tail_offset
        remaining = []
        for table, address, kind, name, addend in image.dynamic_relocations:
            if image.location(address, 8)[0] != ".got" or kind == 1026:
                continue
            need(tail + 8 <= address and address + 8 <= row[3] + row[5] and
                 (address - tail) % 8 == 0, "original runtime slot after exact PLT prefix")
            stored = struct.unpack_from("<Q", data, address - row[3])[0]
            need(stored == (addend if kind == 1027 else 0),
                 "entire original non-PLT GOT slot initial value")
            remaining.append(address)
        need(sorted(remaining) == list(range(tail + 8, row[3] + row[5], 8)),
             "every original GOT runtime cell has one complete relocation")
        return {"tail": tail, "prefix_bytes": tail_offset,
                "runtime_bytes": row[5] - tail_offset,
                "complete_bytes": row[5], "plt_slot_count": len(slots)}
    selected_got, reference_got = got_runtime(selected), got_runtime(reference)
    need(selected_got["runtime_bytes"] == reference_got["runtime_bytes"] and
         selected_got["complete_bytes"] - reference_got["complete_bytes"] ==
         8 * (selected_got["plt_slot_count"] - reference_got["plt_slot_count"]),
         "only actual PLT prefix growth before complete unchanged CRT GOT suffix")
    def nonplt(image, got):
        result = []
        for table, address, kind, name, addend in image.dynamic_relocations:
            if kind == 1026:
                continue
            value = image.location(addend) if kind == 1027 and addend else addend
            target = image.location(address, 8)
            if target[0] == ".got":
                target = (".got.runtime", address - got["tail"])
            result.append((kind, name, target, value))
        return Counter(result)
    need(nonplt(selected, selected_got) == nonplt(reference, reference_got),
         "entire original non-PLT runtime relocation graph")
    original_plt = {s for table, address, kind, s, addend in reference.dynamic_relocations
                    if kind == 1026} - {ENTRY}
    need(set(selected.targets) == original_plt | base.PLATFORM,
         "complete original and owned PLT call targets")
    return {"kind": "actual_same_c_cxx_caller_shared_owner_reference",
            "reference": identity(reference.raw), "selected": identity(selected.raw),
            "removed_owner_library": shared_dependency, "needed": selected.needed,
            "imports": sorted(expected_imports), "original_nonplt_graph_unchanged": True,
            "actual_got_runtime_coordinates": {"selected": selected_got, "reference": reference_got},
            "original_crt_entry_and_hooks_retained": True}

def bind_owned(image, merged, images, runtime):
    raw = image.raw
    h, sections, symbols = base.elf(merged)
    need(h[1] == 1 and h[10] == 0 and base.inventory(merged) ==
         {"defined": sorted(OWNED_GLOBALS), "undefined": sorted(base.PLATFORM)},
         "complete fixed private static object inventory")
    rows = symbols(".symtab")
    own_rows = [s for s in rows if s["name"] in OWNED_GLOBALS and s["section"]]
    need(len(own_rows) == 13 and all(s["info"] >> 4 == 1 and s["other"] == 2
         for s in own_rows), "all thirteen static owned globals hidden")
    allocated = {name for name, s in sections.items() if s["row"][2] & 2 and s["row"][5]}
    need(allocated == ALLOCATED and
         {n for n in image.sections if n.startswith(".wrcas_")} == ALLOCATED,
         "exact thirteen whole owned allocated sections")
    forbidden = {s["name"] for s in rows if s["name"] and s["section"] and
                 not s["name"].startswith(("$x", "$d"))}
    need(not any(s["name"] in forbidden for s in image.dyn),
         "no private owned symbol in any dynamic row")
    bases, section_proofs = {}, {}
    for name in sorted(ALLOCATED):
        before, final = sections[name], image.sections[name]
        a, b = before["row"], final["row"]
        need(a[1] == b[1] == 1 and a[2] == b[2] and a[5] == b[5] and
             a[8] == b[8] and a[9] == b[9], "complete owned section metadata: " + name)
        permissions = 5 if a[2] & 4 else (6 if a[2] & 1 else 4)
        body, offset = image.mapped(b[3], b[5], permissions)
        need(body == final["data"] and offset == b[4], "whole owned section file mapping")
        need(b[3] % max(1, a[8]) == 0, "original owned section alignment")
        if name not in TEXTS:
            need(body == before["data"], "entire original auxiliary/image section: " + name)
        bases[name] = b[3]
        section_proofs[name] = {"input": identity(before["data"]), "linked": identity(body),
                                "address": b[3], "file_offset": offset, "permissions": permissions}
    index_names = {s["index"]: name for name, s in sections.items()}
    files = [s for s in rows if s["info"] & 15 == 4]
    need(len(files) == 4 and {s["name"] for s in files} ==
         {role + "-private.o" for role in ROLES} and
         all(s["info"] == 4 and s["other"] == 0 and s["section"] == 0xfff1 and
             s["value"] == 0 and s["bytes"] == 0 for s in files),
         "exact four GNU merge input-file labels and complete metadata")
    for symbol in files:
        actual = base.one(image.syms, symbol["name"])
        need(all(actual[key] == symbol[key] for key in
                 ("name", "value", "bytes", "section", "info", "other")),
             "complete original GNU input-file metadata retained in final image")
    absolutes = [s for s in rows if s["section"] == 0xfff1 and s["info"] & 15 != 4]
    need(len(absolutes) == 15 and {s["name"] for s in absolutes} == set(ABSOLUTE_CONSTANTS),
         "exact fifteen original local absolute constants")
    for symbol in absolutes:
        need(symbol["info"] == 0 and symbol["other"] == 0 and symbol["bytes"] == 0 and
             symbol["value"] == ABSOLUTE_CONSTANTS[symbol["name"]],
             "complete original local absolute constant attributes")
        actual = base.one(image.syms, symbol["name"])
        need(all(actual[key] == symbol[key] for key in
                 ("name", "value", "bytes", "section", "info", "other")),
             "complete original absolute constant retained in final image")
    for symbol in rows:
        name, index = symbol["name"], symbol["section"]
        if not name or name.startswith(("$x", "$d")) or symbol["info"] & 15 in (3, 4):
            continue
        if index == 0:
            need(name in base.PLATFORM, "only fixed platform undefined symbols")
            continue
        if index == 0xfff1:
            need(name in ABSOLUTE_CONSTANTS, "only fully bound original absolute constants")
            continue
        need(index in index_names and index_names[index] in ALLOCATED,
             "every owned named definition belongs to a complete allocated section")
        section = index_names[index]
        actual = base.one(image.syms, name)
        need(actual["value"] == bases[section] + symbol["value"] and
             actual["bytes"] == symbol["bytes"] and actual["info"] & 15 == symbol["info"] & 15 and
             actual["section"] == image.sections[section]["index"],
             "entire owned symbol coordinate and size: " + name)
        if name in OWNED_GLOBALS:
            need((actual["info"] >> 4 == 1 and actual["other"] == 2) or
                 (actual["info"] >> 4 == 0 and actual["other"] in (0, 2)),
                 "final private owned symbol visibility")
    for name, size, flags in IMAGE_GEOMETRY:
        s = image.sections[name]["row"]
        need(s[2] == flags and s[5] == size and s[3] % 4096 == 0,
             "complete unchanged embedded image geometry")
    lock, file_rx, file_rw, stdio_rx, stdio_rw, reader_rx, reader_rw = (
        name for name, size, flags in IMAGE_GEOMETRY)
    need(bases[file_rx] == bases[lock] + 8192 and bases[file_rw] == bases[file_rx] + 8192 and
         bases[stdio_rx] == bases[file_rx] + 12288 and bases[stdio_rw] == bases[stdio_rx] + 8192 and
         bases[reader_rw] == bases[reader_rx] + 57344, "exact original shared image placement")
    def body(name):
        return image.sections[name]["data"]
    need(set(images) == {"lock", "file", "stdio", "reader"}, "complete actual embedded image inputs")
    need(body(lock) + body(file_rx) + body(file_rw) == images["lock"] and
         body(file_rx) + body(file_rw) == images["file"] and
         body(stdio_rx) + body(stdio_rw) == images["stdio"] and
         body(reader_rx) + body(reader_rw) == images["reader"], "whole actual image byte equality")
    for original, section in (("wjr_lock_image", lock), ("wjw_file_image", file_rx),
                              ("wjw_file_state", file_rw), ("wjr_reader_image", reader_rx),
                              ("wjr_reader_state", reader_rw)):
        need(base.one(image.syms, "trnm_cas_owned_" + original)["value"] == bases[section],
             "owned image symbol equals full image base")
    for table, address, kind, name, addend in image.dynamic_relocations:
        need(image.location(address, 8)[0] not in ALLOCATED,
             "no dynamic relocation into any owned instruction/image/auxiliary bytes")
    expected = {name: bytearray(sections[name]["data"]) for name in TEXTS}
    relocations = base.relocations(sections, rows)
    need(len(relocations) == 504, "all 504 original metadata-preserved relocations")
    seen = set()
    bound = []
    for r in relocations:
        section, offset, kind, symbol, addend = (
            r["section"], r["offset"], r["type"], r["symbol"], r["addend"])
        need(section in TEXTS and kind in (283, 275, 277) and offset % 4 == 0 and
             0 <= offset <= len(expected[section]) - 4 and (section, offset) not in seen,
             "unique complete original text relocation")
        seen.add((section, offset))
        if symbol["section"] == 0:
            need(symbol["name"] in base.PLATFORM and symbol["name"] in image.targets and
                 symbol["value"] == 0, "exact original imported PLT target")
            target = image.targets[symbol["name"]] + addend
        else:
            need(symbol["section"] in index_names and index_names[symbol["section"]] in ALLOCATED,
                 "whole bound static relocation target section")
            target_section = index_names[symbol["section"]]
            need(0 <= symbol["value"] + addend < sections[target_section]["row"][5],
                 "relocation target within complete actual input section")
            target = bases[target_section] + symbol["value"] + addend
        need(0 <= target < 1 << 64, "complete relocation target address")
        place = bases[section] + offset
        word = struct.unpack_from("<I", expected[section], offset)[0]
        if kind == 283:
            need(word & 0xfc000000 == 0x94000000, "actual original CALL26 opcode")
            delta = target - place
            need(delta % 4 == 0 and -(1 << 27) <= delta < 1 << 27, "actual complete CALL26 range")
            word = (word & 0xfc000000) | ((delta >> 2) & 0x03ffffff)
            image.mapped(target, 4, 5)
        elif kind == 275:
            need(word & 0x9f000000 == 0x90000000, "actual original ADRP opcode")
            pages = ((target & ~4095) - (place & ~4095)) >> 12
            need(-(1 << 20) <= pages < 1 << 20, "actual complete ADRP range")
            immediate = pages & 0x1fffff
            word = (word & ~((3 << 29) | (0x7ffff << 5))) | ((immediate & 3) << 29) | ((immediate >> 2) << 5)
        else:
            need(word & 0xffc00000 == 0x91000000, "actual original ADD low12 opcode")
            word = (word & ~(4095 << 10)) | ((target & 4095) << 10)
        struct.pack_into("<I", expected[section], offset, word)
        bound.append({"section": section, "offset": offset, "type": kind,
                      "symbol": symbol["name"], "addend": addend, "target": target, "place": place})
    for name in TEXTS:
        need(bytes(expected[name]) == image.sections[name]["data"],
             "complete original text including every nonrelocated byte: " + name)
    need(base.one(image.syms, ENTRY)["section"] == image.sections[SECTIONS["cas"][".text"]]["index"],
         "static public CAS callable in its complete private text")
    return {"schema": "trnm.worker-journal-replace.static-c-consumer.v1", "elf": identity(raw),
            "merged_object": identity(merged), "runtime": runtime, "complete_owned_sections": section_proofs,
            "complete_four_texts": {name: identity(bytes(expected[name])) for name in TEXTS},
            "all_relocations": bound, "private_global_count": 13, "complete_relocation_count": 504,
            "original_absolute_constant_count": 15,
            "whole_images": {name: identity(value) for name, value in images.items()},
            "plt": image.plt_proof, "all_nonrelocated_bytes_equal": True,
            "original_binding_module_changed": False, "rust_cargo_qualified": False}


def inspect_c_consumer(raw, merged, images, *, original_runtime, shared_dependency):
    image = Image(raw)
    reference = Image(original_runtime)
    runtime = c_runtime(image, reference, shared_dependency)
    return bind_owned(image, merged, images, runtime)

def inspect_normal_consumer(raw, merged, images, *, original_normal):
    image = Image(raw)
    reference = Image(original_normal)
    need(image.header[1] == reference.header[1] == 2, "actual standalone ordinary executable")
    need(image.needed == reference.needed == ["libc.so.6"],
         "same complete standalone libc dependency")
    for value in (image, reference):
        need({s["name"] for s in value.imports} == base.PLATFORM and not value.exports,
             "only ten standalone imports and no dynamic owner exports")
        need(set(value.targets) == base.PLATFORM and
             all(kind == 1026 for table, address, kind, name, addend in value.dynamic_relocations),
             "complete standalone PLT-only dynamic relocation graph")
        need(not any(tag in (12, 13, 25, 26, 32) and address
                     for tag, address in value.entries), "no standalone initializer hooks")
    need(reference.header[4] == base.one(reference.syms, "wjr_normal_start")["value"] and
         image.header[4] == base.one(image.syms, "trnm_cas_owned_wjr_normal_start")["value"],
         "same explicit original ordinary entry after private rename")
    runtime = {"kind": "actual_qualified_standalone_normal_reference",
               "reference": identity(original_normal), "selected": identity(raw),
               "needed": image.needed, "imports": sorted(base.PLATFORM),
               "no_dynamic_owner_export": True, "no_initializer_hook": True}
    result = bind_owned(image, merged, images, runtime)
    result["schema"] = "trnm.worker-journal-replace.static-normal-consumer.v1"
    return result
