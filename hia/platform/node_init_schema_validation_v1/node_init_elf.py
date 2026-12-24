"""Strict nine-member ELF/archive validation for ordinary initialization schema intake.

The complete parser and all prior-generation validation are retained.
The added owner is checked across its entire text and actual R-X mapping.
"""
from __future__ import annotations
import hashlib
import struct

SCHEMA = "trnm.node-init-io.complete-schema-static-publication.v6"
MEMBERS = ("node_init_io_step.o", "node_init_marker_encode.o", "node_init_io_transport.o",
           "node_init_cleanup_step.o", "node_init_cleanup_transport.o",
           "node_init_marker_validation.o", "node_init_path_validation.o",
           "node_init_guard_validation.o", "node_init_schema_validation.o")
PUBLIC = ("trnm_node_init_write_sync_hia_v1", "trnm_node_init_read_prefix_hia_v1",
          "trnm_node_init_sync_hia_v1", "trnm_node_init_marker_encode_hia_v1",
          "trnm_node_init_cleanup_hia_v1", "trnm_node_init_marker_validate_hia_v1",
          "trnm_node_init_path_validate_hia_v1", "trnm_node_init_guards_validate_hia_v1",
          "trnm_node_init_schema_validate_hia_v1")
MARKER_ENTRY = PUBLIC[5]
PATH_ENTRY = PUBLIC[6]
GUARD_ENTRY = PUBLIC[7]
SCHEMA_ENTRY = PUBLIC[8]
STEP = "trnm_node_init_io_step_hia_v1"
CLEANUP_STEP = "trnm_node_init_cleanup_step_hia_v1"
STEPS = (STEP, CLEANUP_STEP)
CALLS = {
    MEMBERS[2]: dict(offset=122, relocation="R_X86_64_PLT32", addend=-4, target=STEP),
    MEMBERS[4]: dict(offset=81, relocation="R_X86_64_PLT32", addend=-4, target=CLEANUP_STEP),
}
TRANSPORT = "trnm_node_init_io_transport_v1"
PINS = {
    MEMBERS[0]: (13488, "0167a1e922dbe1c4b5df6af51e55e4fad86925d1b6e7a90d780350f3c68d3730"),
    MEMBERS[1]: (6240, "9ff65d0e250710e9d7043dd640a3ac608ab62abdae27fa9e5e898df09d7a854f"),
    MEMBERS[2]: (1296, "80546e42e700425c608340bf8e0f6e6730c23e9402dc8f9fbd07c23c58ad582d"),
    MEMBERS[3]: (24464, "ca3010a3056756c16c761631719aff82b157681f474ca28b71402f7b9053dd5e"),
    MEMBERS[4]: (1120, "01eb3f7c9a32d199d18d867cf80bc0953eb532ef480bc9f88dcbf50f1f7a8988"),
    MEMBERS[5]: (10968, "f2372be2e7eea96ee8511b86889537dd881008a567243ee21fe46af536c1265b"),
    MEMBERS[6]: (7000, "b0979922dd426bfb89202be396eb3d4751a707f5627859a870e4b661f958e8d6"),
    MEMBERS[7]: (10584, "0e6272e0db78ddc1d03f007bdf415806773c64576dc850fb2f805ad599903f5f"),
    MEMBERS[8]: (20400, "c130b60497d534e80ff283304034905b9359935028f2a50096a21c82142bb569"),
}
ARCHIVE_PIN = (96904, "05d416499f77babc1d9c8e753cdd470f3ccf15b635a1da9eb0c572fd5db605a3")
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

def manifest_state(manifest, schema):
    require(isinstance(manifest, dict), "native manifest is not an object")
    require(manifest.get("schema") == schema and manifest.get("status") == "EMITTED_NOT_EXECUTED",
            "native manifest schema or emission status differs")
    require(manifest.get("profile") == "selfhost" and manifest.get("target") == "x86_64-unknown-linux-gnu",
            "native manifest profile differs")
    require(manifest.get("compiler", {}).get("sha256") == COMPILER_SHA, "native compiler pin differs")
    for field in ("whole_node_qualified", "production_activation", "native_io_executed_by_this_build"):
        require(manifest.get(field) is False, "native emission makes an unsupported qualification claim")
    require(manifest.get("source_interval_unchanged") is True, "native emission source interval is not closed")

def validate_three_predecessor(manifest):
    prior = manifest.get("prior_three_manifest")
    manifest_state(prior, "trnm.node-init-io.static-publication.v1")
    require(manifest.get("prior_three_archive_unchanged") is True, "three-member predecessor preservation absent")
    require(prior.get("archive") == {"bytes": 21590, "sha256": "071c52bf31dd65dbbb4bdc579f077e449e3d93718fd435fa4a35a98c536920c6"}
            and prior.get("archive_hex") == {"bytes": 43181, "sha256": "2f037ef209c3ba4a2091fade5450fd2078375e7e33e80fce9ed4fcc14d951879"},
            "three-member predecessor archive identity differs")
    require(prior.get("member_order") == list(MEMBERS[:3])
            and prior.get("archive_members") == {name: manifest["archive_members"][name] for name in MEMBERS[:3]},
            "three-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(PUBLIC[:4]) and prior.get("private_step_symbol") == STEP
            and prior.get("transport_call") == CALLS[MEMBERS[2]], "three-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"), "predecessor compiler identity differs")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "predecessor and complete source binding differ: " + group)
    original_sources = prior.get("source_files")
    current_sources = manifest.get("source_files")
    require(isinstance(original_sources, dict) and len(original_sources) == 6
            and isinstance(current_sources, dict) and len(current_sources) == 11
            and all(current_sources.get(name) == value for name, value in original_sources.items()),
            "predecessor six-source binding was changed or reduced")
    prior_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(prior_builds, dict) and set(prior_builds) == {"node_init_io_step", "node_init_marker_encode"}
            and isinstance(builds, dict) and set(builds) == set(prior_builds) | {"node_init_cleanup_step"}
            and all(builds[name] == value for name, value in prior_builds.items()),
            "predecessor build records were changed or reduced")
    cleanup = builds["node_init_cleanup_step"]
    require(cleanup.get("renamed") == {"bytes": PINS[MEMBERS[3]][0], "sha256": PINS[MEMBERS[3]][1]}
            and cleanup.get("export") == CLEANUP_STEP, "cleanup step build record differs")

def validate_five_predecessor(manifest):
    prior = manifest.get("prior_five_manifest")
    manifest_state(prior, "trnm.node-init-io.complete-cleanup-static-publication.v2")
    require(manifest.get("prior_five_archive_unchanged") is True,
            "five-member predecessor preservation absent")
    require(prior.get("archive") == {
        "bytes": 47426, "sha256": "ef3f0b0168dd3ec047c1a57d0f7acb2eb01bd9e454c6a173f230f0591cecd0f4"}
        and prior.get("archive_hex") == {
        "bytes": 94853, "sha256": "2c25852b9f2c6115f80a984b3e646a0b77c9766e59584fa87fee78aedb6d6237"},
        "five-member predecessor archive identity differs")
    require(prior.get("member_order") == list(MEMBERS[:5])
            and prior.get("archive_members") == {
                name: manifest["archive_members"][name] for name in MEMBERS[:5]},
            "five-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(PUBLIC[:5])
            and prior.get("private_step_symbols") == list(STEPS)
            and prior.get("transport_calls") == CALLS
            and "transport_call" not in prior and "private_step_symbol" not in prior,
            "five-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"),
            "five-member predecessor compiler identity differs")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "five-member predecessor and complete source binding differ: " + group)
    old_sources, sources = prior.get("source_files"), manifest.get("source_files")
    marker_sources = {
        "hia/platform/node_init_marker_validation_v1/" + name
        for name in ("validate.hepta", "CONTRACT.md", "static_build.py")
    }
    require(isinstance(old_sources, dict) and len(old_sources) == 11
            and isinstance(sources, dict) and len(sources) == 14
            and set(sources) - set(old_sources) == marker_sources
            and all(sources.get(name) == value for name, value in old_sources.items()),
            "five-member predecessor eleven-source binding was changed or reduced")
    old_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(old_builds, dict) and set(old_builds) == {
                "node_init_io_step", "node_init_marker_encode", "node_init_cleanup_step"}
            and isinstance(builds, dict) and set(builds) == set(old_builds) | {"node_init_marker_validation"}
            and all(builds[name] == value for name, value in old_builds.items()),
            "five-member predecessor build records were changed or reduced")
    marker = builds["node_init_marker_validation"]
    original = {"bytes": 10936, "sha256": "7cd84219efbff32ce9bf64d94670002d90fcfc43c6ef1231a827e0c815030354"}
    require(marker.get("original") == original
            and marker.get("renamed") == {"bytes": PINS[MEMBERS[5]][0], "sha256": PINS[MEMBERS[5]][1]}
            and marker.get("export") == MARKER_ENTRY, "marker owner build record differs")
    receipt = marker.get("receipt", {})
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"] and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == original["bytes"]
            and receipt.get("artifact_sha256") == original["sha256"]
            and receipt.get("object_sha256") == original["sha256"], "marker owner emission receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "marker owner emission scope differs")
    chain = receipt.get("chain_migration", {})
    marker_source = "hia/platform/node_init_marker_validation_v1/validate.hepta"
    components = manifest["support_files"].get("hia/components.json")
    require(isinstance(components, dict) and set(components) == {"bytes", "sha256"},
            "marker registry source binding is absent")
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == sources[marker_source]["sha256"]
            and chain.get("composed_source_sha256") == sources[marker_source]["sha256"]
            and chain.get("inputs") == [
                {"path": marker_source.removeprefix("hia/"), "sha256": sources[marker_source]["sha256"]},
                {"path": "components.json", "sha256": components["sha256"]},
            ], "marker owner emission does not bind complete current sources")
    validate_three_predecessor(prior)

def validate_six_predecessor(manifest):
    prior = manifest.get("prior_six_manifest")
    manifest_state(prior, "trnm.node-init-io.complete-marker-static-publication.v3")
    require(manifest.get("prior_six_archive_unchanged") is True,
            "six-member predecessor preservation absent")
    require(prior.get("archive") == {
        "bytes": 58526, "sha256": "602cc2a8bf58764cb1bcff57a0e9ab4c7645d2c9d72c787f36e8cc827979cb9e"}
        and prior.get("archive_hex") == {
        "bytes": 117053, "sha256": "063bb4ab7f8d24cf03c83e1277f73fef9b8cbf1f6df92e87ae6f87b9ad7c4639"},
        "six-member predecessor archive identity differs")
    require(prior.get("member_order") == list(MEMBERS[:6])
            and prior.get("archive_members") == {
                name: manifest["archive_members"][name] for name in MEMBERS[:6]},
            "six-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(PUBLIC[:6])
            and prior.get("private_step_symbols") == list(STEPS)
            and prior.get("transport_calls") == CALLS
            and "transport_call" not in prior and "private_step_symbol" not in prior,
            "six-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"),
            "six-member predecessor compiler identity differs")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "six-member predecessor and complete source binding differ: " + group)
    old_sources, sources = prior.get("source_files"), manifest.get("source_files")
    path_sources = {
        "hia/platform/node_init_path_validation_v1/" + name
        for name in ("validate.hepta", "CONTRACT.md", "static_build.py")
    }
    require(isinstance(old_sources, dict) and len(old_sources) == 14
            and isinstance(sources, dict) and len(sources) == 17
            and set(sources) - set(old_sources) == path_sources
            and all(sources.get(name) == value for name, value in old_sources.items()),
            "six-member predecessor fourteen-source binding was changed or reduced")
    old_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(old_builds, dict) and set(old_builds) == {
                "node_init_io_step", "node_init_marker_encode", "node_init_cleanup_step", "node_init_marker_validation"}
            and isinstance(builds, dict) and set(builds) == set(old_builds) | {"node_init_path_validation"}
            and all(builds[name] == value for name, value in old_builds.items()),
            "six-member predecessor build records were changed or reduced")
    marker = builds["node_init_path_validation"]
    original = {"bytes": 6968, "sha256": "fe6c35564f6086dbdffd91bb0b31cc379728fe1e5d687e36e8dcad7127769b00"}
    require(marker.get("original") == original
            and marker.get("renamed") == {"bytes": PINS[MEMBERS[6]][0], "sha256": PINS[MEMBERS[6]][1]}
            and marker.get("export") == PATH_ENTRY, "pathname owner build record differs")
    receipt = marker.get("receipt", {})
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"] and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == original["bytes"]
            and receipt.get("artifact_sha256") == original["sha256"]
            and receipt.get("object_sha256") == original["sha256"], "pathname owner emission receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "pathname owner emission scope differs")
    chain = receipt.get("chain_migration", {})
    marker_source = "hia/platform/node_init_path_validation_v1/validate.hepta"
    components = manifest["support_files"].get("hia/components.json")
    require(isinstance(components, dict) and set(components) == {"bytes", "sha256"},
            "pathname registry source binding is absent")
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == sources[marker_source]["sha256"]
            and chain.get("composed_source_sha256") == sources[marker_source]["sha256"]
            and chain.get("inputs") == [
                {"path": marker_source.removeprefix("hia/"), "sha256": sources[marker_source]["sha256"]},
                {"path": "components.json", "sha256": components["sha256"]},
            ], "pathname owner emission does not bind complete current sources")
    validate_five_predecessor(prior)

def validate_seven_predecessor(manifest):
    prior = manifest.get("prior_seven_manifest")
    manifest_state(prior, "trnm.node-init-io.complete-path-static-publication.v4")
    require(manifest.get("prior_seven_archive_unchanged") is True,
            "seven-member predecessor preservation absent")
    require(prior.get("archive") == {
        "bytes": 65656, "sha256": "1c8b4c6cb118e6fa47482107e3ce249cbc4e49df98c08bfcd10d49cca6656426"}
        and prior.get("archive_hex") == {
        "bytes": 131313, "sha256": "ff2062246aa2914d85b36285395a531d982a7dd613b5ca3112033582115899b6"},
        "seven-member predecessor archive identity differs")
    require(prior.get("member_order") == list(MEMBERS[:7])
            and prior.get("archive_members") == {
                name: manifest["archive_members"][name] for name in MEMBERS[:7]},
            "seven-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(PUBLIC[:7])
            and prior.get("private_step_symbols") == list(STEPS)
            and prior.get("transport_calls") == CALLS
            and "transport_call" not in prior and "private_step_symbol" not in prior,
            "seven-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"),
            "seven-member predecessor compiler identity differs")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "seven-member predecessor and complete source binding differ: " + group)
    old_sources, sources = prior.get("source_files"), manifest.get("source_files")
    guard_sources = {
        "hia/platform/node_init_guard_validation_v1/" + name
        for name in ("validate.hepta", "CONTRACT.md", "static_build.py")
    }
    require(isinstance(old_sources, dict) and len(old_sources) == 17
            and isinstance(sources, dict) and len(sources) == 20
            and set(sources) - set(old_sources) == guard_sources
            and all(sources.get(name) == value for name, value in old_sources.items()),
            "seven-member predecessor seventeen-source binding was changed or reduced")
    old_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(old_builds, dict) and set(old_builds) == {
                "node_init_io_step", "node_init_marker_encode", "node_init_cleanup_step", "node_init_marker_validation", "node_init_path_validation"}
            and isinstance(builds, dict) and set(builds) == set(old_builds) | {"node_init_guard_validation"}
            and all(builds[name] == value for name, value in old_builds.items()),
            "seven-member predecessor build records were changed or reduced")
    guard = builds["node_init_guard_validation"]
    original = {"bytes": 10552, "sha256": "dc81e5f8ac14f7c9991e4217fe198b6c575b7ffda359e8e7a8cc6690d4114384"}
    require(guard.get("original") == original
            and guard.get("renamed") == {"bytes": PINS[MEMBERS[7]][0], "sha256": PINS[MEMBERS[7]][1]}
            and guard.get("export") == GUARD_ENTRY, "guard owner build record differs")
    receipt = guard.get("receipt", {})
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"] and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == original["bytes"]
            and receipt.get("artifact_sha256") == original["sha256"]
            and receipt.get("object_sha256") == original["sha256"], "guard owner emission receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "guard owner emission scope differs")
    chain = receipt.get("chain_migration", {})
    guard_source = "hia/platform/node_init_guard_validation_v1/validate.hepta"
    components = manifest["support_files"].get("hia/components.json")
    require(isinstance(components, dict) and set(components) == {"bytes", "sha256"},
            "guard registry source binding is absent")
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == sources[guard_source]["sha256"]
            and chain.get("composed_source_sha256") == sources[guard_source]["sha256"]
            and chain.get("inputs") == [
                {"path": guard_source.removeprefix("hia/"), "sha256": sources[guard_source]["sha256"]},
                {"path": "components.json", "sha256": components["sha256"]},
            ], "guard owner emission does not bind complete current sources")
    validate_six_predecessor(prior)

def validate_predecessor(manifest):
    prior = manifest.get("prior_eight_manifest")
    manifest_state(prior, "trnm.node-init-io.complete-guards-static-publication.v5")
    require(manifest.get("prior_eight_archive_unchanged") is True,
            "eight-member predecessor preservation absent")
    require(prior.get("archive") == {
        "bytes": 76372, "sha256": "d415878b1f0f5c6caaa8c37e2657e235973930c94913cdaa50bf89882fb2fcd3"}
        and prior.get("archive_hex") == {
        "bytes": 152745, "sha256": "ee37dcb6a92af6c7491d182927bce130c64176fcb491444bb679cb062c68387c"},
        "eight-member predecessor archive identity differs")
    require(prior.get("member_order") == list(MEMBERS[:8])
            and prior.get("archive_members") == {
                name: manifest["archive_members"][name] for name in MEMBERS[:8]},
            "eight-member predecessor member bytes differ")
    require(prior.get("public_symbols") == list(PUBLIC[:8])
            and prior.get("private_step_symbols") == list(STEPS)
            and prior.get("transport_calls") == CALLS
            and "transport_call" not in prior and "private_step_symbol" not in prior,
            "eight-member predecessor symbol/relocation differs")
    require(prior.get("compiler") == manifest.get("compiler"),
            "eight-member predecessor compiler identity differs")
    for group in ("support_files", "tooling_files", "caller_sources"):
        current = manifest.get(group)
        require(isinstance(current, dict) and bool(current) and prior.get(group) == current,
                "eight-member predecessor and complete source binding differ: " + group)
    old_sources, sources = prior.get("source_files"), manifest.get("source_files")
    schema_sources = {
        "hia/platform/node_init_schema_validation_v1/" + name
        for name in ("validate.hepta", "CONTRACT.md", "static_build.py")
    }
    require(isinstance(old_sources, dict) and len(old_sources) == 20
            and isinstance(sources, dict) and len(sources) == 23
            and set(sources) - set(old_sources) == schema_sources
            and all(sources.get(name) == value for name, value in old_sources.items()),
            "eight-member predecessor twenty-source binding was changed or reduced")
    old_builds, builds = prior.get("build_records"), manifest.get("build_records")
    require(isinstance(old_builds, dict) and set(old_builds) == {
                "node_init_io_step", "node_init_marker_encode", "node_init_cleanup_step", "node_init_marker_validation", "node_init_path_validation", "node_init_guard_validation"}
            and isinstance(builds, dict) and set(builds) == set(old_builds) | {"node_init_schema_validation"}
            and all(builds[name] == value for name, value in old_builds.items()),
            "eight-member predecessor build records were changed or reduced")
    schema_owner = builds["node_init_schema_validation"]
    original = {"bytes": 20368, "sha256": "e6636c25f51a4cf45213d050426c67deba4ffc73a474e395106bc4f955697c92"}
    require(schema_owner.get("original") == original
            and schema_owner.get("renamed") == {"bytes": PINS[MEMBERS[8]][0], "sha256": PINS[MEMBERS[8]][1]}
            and schema_owner.get("export") == SCHEMA_ENTRY, "schema owner build record differs")
    receipt = schema_owner.get("receipt", {})
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"] and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == original["bytes"]
            and receipt.get("artifact_sha256") == original["sha256"]
            and receipt.get("object_sha256") == original["sha256"], "schema owner emission receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "schema owner emission scope differs")
    chain = receipt.get("chain_migration", {})
    schema_source = "hia/platform/node_init_schema_validation_v1/validate.hepta"
    components = manifest["support_files"].get("hia/components.json")
    require(isinstance(components, dict) and set(components) == {"bytes", "sha256"},
            "schema registry source binding is absent")
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == sources[schema_source]["sha256"]
            and chain.get("composed_source_sha256") == sources[schema_source]["sha256"]
            and chain.get("inputs") == [
                {"path": schema_source.removeprefix("hia/"), "sha256": sources[schema_source]["sha256"]},
                {"path": "components.json", "sha256": components["sha256"]},
            ], "schema owner emission does not bind complete current sources")
    validate_seven_predecessor(prior)

def validate_archive(encoded, manifest):
    manifest_state(manifest, SCHEMA)
    require(manifest.get("member_order") == list(MEMBERS)
            and set(manifest.get("archive_members", {})) == set(MEMBERS), "native manifest member roster differs")
    require(manifest.get("public_symbols") == list(PUBLIC) and manifest.get("private_step_symbols") == list(STEPS),
            "native symbol contract differs")
    require(manifest.get("transport_calls") == CALLS and "transport_call" not in manifest
            and "private_step_symbol" not in manifest, "native transport call contract differs")
    validate_predecessor(manifest)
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
    expected_defined = ({STEP}, {PUBLIC[3]}, set(PUBLIC[:3]), {CLEANUP_STEP}, {PUBLIC[4]}, {MARKER_ENTRY}, {PATH_ENTRY}, {GUARD_ENTRY}, {SCHEMA_ENTRY})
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
        actual_relocations = parsed.relocations(text)
        if name in CALLS:
            call = CALLS[name]
            require(actual_relocations == [dict(offset=call["offset"], type=4, symbol=call["target"], addend=-4)],
                    "native transport object relocation differs: " + name)
        else:
            require(not relocs and not actual_relocations, "pure HIA object gained a relocation")
    return raw, members

def inspect_elf(raw, members, mode):
    require(mode in ("default", "selected"), "unknown Node artifact role")
    require(tuple(members) == MEMBERS, "complete nine-member inspection roster differs")
    linked = Elf(raw)
    require(linked.kind in (2, 3), "Node artifact is not executable ELF")
    names = {s["name"] for s in linked.symbols}
    if mode == "default":
        require(not names.intersection(set(PUBLIC) | set(STEPS) | {TRANSPORT}),
                "default ELF contains Node initialization HIA symbols")
        return {"mode": mode, "native_entries_absent": True, "elf": identity(raw)}
    target_text = linked.section(".text")
    require(target_text["flags"] & 4 and not target_text["flags"] & 1, "native text section is not executable read-only")
    rows = []
    for name, anchor in zip(MEMBERS, (STEP, PUBLIC[3], PUBLIC[0], CLEANUP_STEP, PUBLIC[4], MARKER_ENTRY, PATH_ENTRY, GUARD_ENTRY, SCHEMA_ENTRY)):
        pin(members[name], PINS[name], "reviewed native object bytes differ: " + name)
        parsed = Elf(members[name])
        text = parsed.section(".text")
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text", "native object contains unexpected allocated section")
        original_symbol = parsed.symbol(anchor)
        selected_symbol = linked.symbol(anchor)
        require(original_symbol["section"] == text["index"]
                and selected_symbol["section"] == target_text["index"], "native entry section differs")
        if name == MEMBERS[5]:
            require(0 <= original_symbol["value"] < text["size"],
                    "marker entry is outside its complete original text")
        if name == MEMBERS[6]:
            require(0 <= original_symbol["value"] < text["size"],
                    "pathname entry is outside its complete original text")
        if name == MEMBERS[7]:
            require(0 <= original_symbol["value"] < text["size"],
                    "guard entry is outside its complete original text")
        if name == MEMBERS[8]:
            require(0 <= original_symbol["value"] < text["size"],
                    "schema entry is outside its complete original text")
        start = selected_symbol["value"] - original_symbol["value"]
        expected = bytearray(parsed.bytes(text))
        relocations = parsed.relocations(text)
        require(len(relocations) == (1 if name in CALLS else 0), "native relocation count differs")
        for relocation in relocations:
            call = CALLS[name]
            require(relocation == dict(offset=call["offset"], type=4, symbol=call["target"], addend=-4),
                    "native transport relocation differs")
            off = relocation["offset"]
            require(expected[off - 1] == 0xe8, "native transport CALL opcode differs")
            destination = linked.symbol(call["target"])["value"]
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
