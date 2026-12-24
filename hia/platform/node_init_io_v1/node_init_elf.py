"""Strict ELF/archive validation for the scoped Node initialization qualifier."""
from __future__ import annotations
import hashlib
import struct

SCHEMA = "trnm.node-init-io.static-publication.v1"
MEMBERS = ("node_init_io_step.o", "node_init_marker_encode.o", "node_init_io_transport.o")
PUBLIC = ("trnm_node_init_write_sync_hia_v1", "trnm_node_init_read_prefix_hia_v1",
          "trnm_node_init_sync_hia_v1", "trnm_node_init_marker_encode_hia_v1")
STEP = "trnm_node_init_io_step_hia_v1"
TRANSPORT = "trnm_node_init_io_transport_v1"
PINS = {
    MEMBERS[0]: (13488, "0167a1e922dbe1c4b5df6af51e55e4fad86925d1b6e7a90d780350f3c68d3730"),
    MEMBERS[1]: (6240, "9ff65d0e250710e9d7043dd640a3ac608ab62abdae27fa9e5e898df09d7a854f"),
    MEMBERS[2]: (1296, "80546e42e700425c608340bf8e0f6e6730c23e9402dc8f9fbd07c23c58ad582d"),
}
ARCHIVE_PIN = (21590, "071c52bf31dd65dbbb4bdc579f077e449e3d93718fd435fa4a35a98c536920c6")
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"

def require(condition, diagnostic):
    if not condition:
        raise ValueError(diagnostic)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def pin(raw, expected, label):
    require(identity(raw) == {"bytes": expected[0], "sha256": expected[1]}, label)

class Elf:
    def __init__(self, raw):
        self.raw = raw
        require(len(raw) >= 64 and raw[:7] == b"\x7fELF\x02\x01\x01", "invalid ELF64 header")
        require(struct.unpack_from("<H", raw, 18)[0] == 62, "ELF is not x86_64")
        self.kind = struct.unpack_from("<H", raw, 16)[0]
        off = struct.unpack_from("<Q", raw, 40)[0]
        width, count, strings = struct.unpack_from("<HHH", raw, 58)
        require(width == 64 and count > 0 and strings < count and off + width * count <= len(raw),
                "invalid ELF section table")
        self.sections = []
        for index in range(count):
            n, t, flags, address, start, size, link, info, align, entsize = struct.unpack_from(
                "<IIQQQQIIQQ", raw, off + index * width)
            require(t == 8 or start + size <= len(raw), "ELF section exceeds file")
            self.sections.append(dict(index=index, name_offset=n, type=t, flags=flags,
                                      address=address, offset=start, size=size, link=link,
                                      info=info, align=align, entsize=entsize))
        names = self.bytes(self.sections[strings])
        for section in self.sections:
            section["name"] = self.string(names, section["name_offset"])
        self.tables = {}
        self.symbols = []
        for section in self.sections:
            if section["type"] != 2:
                continue
            require(section["entsize"] == 24 and section["size"] % 24 == 0
                    and section["link"] < len(self.sections), "invalid ELF symbol table")
            names = self.bytes(self.sections[section["link"]])
            rows = []
            for index in range(section["size"] // 24):
                n, info, other, ndx, value, size = struct.unpack_from(
                    "<IBBHQQ", raw, section["offset"] + index * 24)
                row = dict(name=self.string(names, n), info=info, other=other,
                           section=ndx, value=value, size=size, index=index)
                rows.append(row)
                self.symbols.append(row)
            self.tables[section["index"]] = rows
        require(bool(self.tables), "ELF lacks retained symbol table")
        self.segments = []
        phoff = struct.unpack_from("<Q", raw, 32)[0]
        width, count = struct.unpack_from("<HH", raw, 54)
        require(count == 0 or width == 56, "invalid ELF program header width")
        require(phoff + count * width <= len(raw), "ELF program table exceeds file")
        for index in range(count):
            t, flags, off, va, pa, fs, ms, align = struct.unpack_from(
                "<IIQQQQQQ", raw, phoff + index * width)
            require(off + fs <= len(raw) and fs <= ms, "ELF segment exceeds file")
            self.segments.append(dict(type=t, flags=flags, offset=off, vaddr=va,
                                      filesz=fs, memsz=ms, align=align,
                                      header_offset=phoff + index * width))

    @staticmethod
    def string(raw, index):
        require(0 <= index < len(raw), "ELF string offset exceeds table")
        end = raw.find(b"\0", index)
        require(end >= 0, "unterminated ELF string")
        try:
            return raw[index:end].decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("invalid ELF string encoding") from error

    def bytes(self, section):
        return self.raw[section["offset"]:section["offset"] + section["size"]]

    def section(self, name):
        rows = [s for s in self.sections if s["name"] == name]
        require(len(rows) == 1, "ELF section missing or duplicated: " + name)
        return rows[0]

    def symbol(self, name):
        rows = [s for s in self.symbols if s["name"] == name and s["section"] != 0]
        require(len(rows) == 1, "ELF symbol missing or duplicated: " + name)
        return rows[0]

    def relocations(self, section):
        rows = []
        for item in self.sections:
            if item["type"] not in (4, 9) or item["info"] != section["index"]:
                continue
            require(item["type"] == 4 and item["entsize"] == 24 and item["size"] % 24 == 0
                    and item["link"] in self.tables, "invalid native relocation section")
            table = self.tables[item["link"]]
            for index in range(item["size"] // 24):
                off, info, addend = struct.unpack_from("<QQq", self.raw, item["offset"] + index * 24)
                require(info >> 32 < len(table), "relocation symbol index exceeds table")
                rows.append(dict(offset=off, type=info & 0xffffffff,
                                 symbol=table[info >> 32]["name"], addend=addend))
        return rows

def ar_members(raw):
    require(raw.startswith(b"!<arch>\n"), "invalid static archive")
    cursor, names, result, order = 8, b"", {}, []
    while cursor < len(raw):
        require(cursor + 60 <= len(raw), "truncated archive header")
        header = raw[cursor:cursor + 60]
        require(header[58:60] == b"\x60\n", "invalid archive header trailer")
        try:
            size = int(header[48:58].strip())
            name = header[:16].rstrip().decode("ascii")
        except (ValueError, UnicodeDecodeError) as error:
            raise ValueError("invalid archive member header") from error
        require(size >= 0 and cursor + 60 + size <= len(raw), "archive member exceeds extent")
        body = raw[cursor + 60:cursor + 60 + size]
        cursor += 60 + size
        if cursor & 1:
            require(cursor < len(raw) and raw[cursor:cursor + 1] == b"\n", "invalid archive padding")
            cursor += 1
        if name == "/":
            continue
        if name == "//":
            require(not names, "duplicate archive filename table")
            names = body
            continue
        if name.startswith("/") and name[1:].isdigit():
            off = int(name[1:])
            require(off < len(names), "archive filename index exceeds table")
            end = names.find(b"/\n", off)
            require(end >= 0, "unterminated archive filename")
            name = names[off:end].decode("ascii")
        elif name.endswith("/"):
            name = name[:-1]
        require(name in MEMBERS and name not in result, "unexpected or duplicate archive member")
        result[name] = body
        order.append(name)
    require(cursor == len(raw) and tuple(order) == MEMBERS, "archive member roster differs")
    return result

def validate_archive(encoded, manifest):
    require(manifest.get("schema") == SCHEMA and manifest.get("status") == "EMITTED_NOT_EXECUTED",
            "native manifest schema or emission status differs")
    require(manifest.get("profile") == "selfhost" and manifest.get("target") == "x86_64-unknown-linux-gnu",
            "native manifest profile differs")
    require(manifest.get("member_order") == list(MEMBERS)
            and set(manifest.get("archive_members", {})) == set(MEMBERS), "native manifest member roster differs")
    require(manifest.get("public_symbols") == list(PUBLIC) and manifest.get("private_step_symbol") == STEP,
            "native symbol contract differs")
    require(manifest.get("transport_call") == dict(offset=122, relocation="R_X86_64_PLT32", addend=-4, target=STEP),
            "native transport call contract differs")
    require(manifest.get("compiler", {}).get("sha256") == COMPILER_SHA, "native compiler pin differs")
    for field in ("whole_node_qualified", "production_activation", "native_io_executed_by_this_build"):
        require(manifest.get(field) is False, "native emission makes an unsupported qualification claim")
    require(manifest.get("source_interval_unchanged") is True, "native emission source interval is not closed")
    require(identity(encoded) == manifest.get("archive_hex"), "native archive hex identity differs")
    try:
        require(encoded.endswith(b"\n") and encoded.count(b"\n") == 1, "native archive hex framing differs")
        raw = bytes.fromhex(encoded[:-1].decode("ascii"))
    except (ValueError, UnicodeDecodeError) as error:
        raise ValueError("native archive hex encoding differs") from error
    require(encoded == raw.hex().encode("ascii") + b"\n", "native archive hex is not canonical")
    pin(raw, ARCHIVE_PIN, "reviewed native archive bytes differ")
    require(identity(raw) == manifest.get("archive"), "native archive manifest identity differs")
    members = ar_members(raw)
    expected_defined = ({STEP}, {PUBLIC[3]}, set(PUBLIC[:3]))
    for name, declared in zip(MEMBERS, expected_defined):
        body = members[name]
        pin(body, PINS[name], "reviewed native object bytes differ: " + name)
        row = manifest["archive_members"][name]
        parsed = Elf(body)
        require(parsed.kind == 1, "native archive member is not ET_REL")
        text = parsed.section(".text")
        require(identity(body) == row.get("object") and identity(parsed.bytes(text)) == row.get("text"),
                "native object manifest text differs: " + name)
        actual = {s["name"] for s in parsed.symbols if s["section"] != 0 and s["info"] >> 4 in (1, 2)}
        require(actual == declared and set(row.get("defined_symbols", [])) == declared,
                "native object export roster differs: " + name)
        relocs = {s["name"]: identity(parsed.bytes(s)) for s in parsed.sections
                  if s["type"] in (4, 9) and s["size"]}
        require(relocs == row.get("relocation_sections"), "native object relocation identity differs")
        if name != MEMBERS[2]:
            require(not relocs, "pure HIA object gained a relocation")
    return raw, members

def inspect_elf(raw, members, mode):
    require(mode in ("default", "selected"), "unknown Node artifact role")
    linked = Elf(raw)
    require(linked.kind in (2, 3), "Node artifact is not executable ELF")
    names = {s["name"] for s in linked.symbols}
    if mode == "default":
        require(not names.intersection(set(PUBLIC) | {STEP, TRANSPORT}),
                "default ELF contains Node initialization HIA symbols")
        return {"mode": mode, "native_entries_absent": True, "elf": identity(raw)}
    target_text = linked.section(".text")
    require(target_text["flags"] & 4 and not target_text["flags"] & 1, "native text section is not executable read-only")
    rows = []
    for name, anchor in zip(MEMBERS, (STEP, PUBLIC[3], PUBLIC[0])):
        parsed = Elf(members[name])
        text = parsed.section(".text")
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text", "native object contains unexpected allocated section")
        original_symbol = parsed.symbol(anchor)
        selected_symbol = linked.symbol(anchor)
        require(original_symbol["section"] == text["index"]
                and selected_symbol["section"] == target_text["index"], "native entry section differs")
        start = selected_symbol["value"] - original_symbol["value"]
        expected = bytearray(parsed.bytes(text))
        relocations = parsed.relocations(text)
        require(len(relocations) == (1 if name == MEMBERS[2] else 0), "native relocation count differs")
        for relocation in relocations:
            require(relocation == dict(offset=122, type=4, symbol=STEP, addend=-4),
                    "native transport relocation differs")
            off = relocation["offset"]
            require(expected[off - 1] == 0xe8, "native transport CALL opcode differs")
            destination = linked.symbol(STEP)["value"]
            displacement = destination - 4 - (start + off)
            require(-(1 << 31) <= displacement < (1 << 31), "native transport CALL exceeds signed rel32")
            struct.pack_into("<i", expected, off, displacement)
            relocation["resolved_target"] = destination
        if name == MEMBERS[2]:
            for symbol in (*PUBLIC[1:3], TRANSPORT):
                require(linked.symbol(symbol)["value"] - parsed.symbol(symbol)["value"] == start,
                        "native transport entries no longer share the full original text")
        require(target_text["address"] <= start
                and start + len(expected) <= target_text["address"] + target_text["size"],
                "native text exceeds linked executable section")
        offset = target_text["offset"] + start - target_text["address"]
        require(raw[offset:offset + len(expected)] == expected, "native text differs: " + name)
        segments = [p for p in linked.segments if p["type"] == 1 and p["vaddr"] <= start
                    and start + len(expected) <= p["vaddr"] + p["filesz"]]
        require(len(segments) == 1 and segments[0]["flags"] == 5,
                "native text lacks one complete R-X PT_LOAD mapping")
        segment = segments[0]
        mapped = segment["offset"] + start - segment["vaddr"]
        require(raw[mapped:mapped + len(expected)] == expected, "native actual PT_LOAD bytes differ: " + name)
        rows.append(dict(member=name, anchor=anchor, address=start, file_offset=offset,
                         complete_text=identity(bytes(expected)), mapped_file_offset=mapped,
                         segment=segment, relocations=relocations))
    return {"mode": mode, "elf": identity(raw), "objects": rows}

def exact_refusal(operation, diagnostic):
    try:
        operation()
    except ValueError as error:
        require(str(error) == diagnostic, "negative control reported an unrelated diagnostic")
        return {"status": "PASS", "diagnostic": diagnostic}
    raise ValueError("negative control was accepted")
