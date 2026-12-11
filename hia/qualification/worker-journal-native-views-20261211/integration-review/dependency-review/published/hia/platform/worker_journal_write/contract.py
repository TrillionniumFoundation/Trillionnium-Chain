"""Source-bound native atomic replacement and its explicit platform boundary."""
import hashlib
import struct
from hia.platform.worker_journal_file import contract as file_contract

REQUEST = b"WJWOBJ01"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
ASSEMBLY_SHA256 = "233cdfbb207b50f1c9084a1456795e5dd8b25a6c38006f737634d7f177885eb7"
OBJECT_BYTES = 22032
OBJECT_SHA256 = "4fa0d28a48e8d564c47dc2bc80bf0c52ac0e6b26361a7059f67e2139bc3f4e49"
FILE_IMAGE_SHA256 = "505a9683d21385e8f5a58e051e6c4c7fb91dee8bc0a2c0e365533116c3d93df6"
ENTRY = "trnm_worker_journal_atomic_write_v1"
INTERPRETER = "/lib64/ld-linux-x86-64.so.2"
IMPORTS = {"__errno_location", "__libc_start_main", "abort", "close", "dlsym",
           "open", "poll", "read", "syscall"}
NATIVE_FILES = (
    "adapter_linux_x64.S", "authoring/generate_emitter.py", "emitter.hepta",
    "build.py", "contract.py", "abi.json", "worker_journal_write.h", "README.md",
    "owned.map", "owner_sections.ld",
)
OWN_FILES = NATIVE_FILES + (
    "original.py", "rust_reference.rs", "observe.py", "qualify.py", "verification.py",
    "qualification/entropy_provider.c", "qualification/build_provider.py",
    "qualification/caller.c",
)
BUILD_INPUTS = tuple("platform/worker_journal_write/"+name for name in NATIVE_FILES) + tuple(
    "platform/worker_journal_file/"+name for name in file_contract.NATIVE_FILES
) + (
    "platform/worker_proc_identity/authoring/generate_emitter.py",
    "platform/build.py", "platform/qualification_preflight.py",
    "platform/elf_object_storage.py", "platform/elf_object_storage.md",
    "tests/test_elf_object_storage.py",
    "tests/native_support.py", "tools/toolchain.py", "toolchain.lock.json",
    "qualification/compiler-binding.json",
)
ROOT_INPUTS = file_contract.ROOT_INPUTS


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def elf(raw):
    require(len(raw) >= 64, "Short writer ELF")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(header[0] == b"\x7fELF\x02\x01\x01"+bytes(9)
            and header[2:4] == (62, 1) and header[8] == 64 and header[11] == 64,
            "Writer ELF machine/header differs")
    shoff, shnum, names_at = header[6], header[12], header[13]
    require(shnum > 0 and names_at < shnum and shoff+64*shnum <= len(raw),
            "Writer ELF section table is out of range")
    rows = [struct.unpack_from("<IIQQQQIIQQ", raw, shoff+64*i) for i in range(shnum)]
    names_row = rows[names_at]
    names = raw[names_row[4]:names_row[4]+names_row[5]]
    def string(table, at):
        require(0 <= at < len(table), "ELF string offset outside table")
        end = table.find(b"\0", at)
        require(end >= 0, "ELF string is unterminated")
        return table[at:end].decode("ascii")
    sections = {}
    for index, row in enumerate(rows):
        name = string(names, row[0])
        require(name not in sections, "Duplicate ELF section name")
        require(row[1] == 8 or row[4]+row[5] <= len(raw), "ELF section outside file")
        sections[name] = {"index": index, "type": row[1], "flags": row[2],
            "address": row[3], "offset": row[4], "bytes": row[5], "link": row[6],
            "alignment": row[8], "entry_bytes": row[9],
            "data": raw[row[4]:row[4]+row[5]] if row[1] != 8 else bytes(row[5])}
    def symbols(name):
        section = sections[name]
        require(section["entry_bytes"] == 24 and section["bytes"] % 24 == 0,
                "Writer ELF symbol table shape differs")
        require(section["link"] < len(rows), "Writer ELF symbol strings absent")
        strings_row = rows[section["link"]]
        strings = raw[strings_row[4]:strings_row[4]+strings_row[5]]
        result = []
        for at in range(0, section["bytes"], 24):
            n, info, other, index, value, size = struct.unpack_from("<IBBHQQ", section["data"], at)
            result.append({"name": string(strings, n), "info": info, "other": other,
                           "section": index, "value": value, "bytes": size})
        return result
    return header, sections, symbols, string


def inspect_object(raw):
    require((len(raw), digest(raw)) == (OBJECT_BYTES, OBJECT_SHA256),
            "Complete HIA-emitted writer object differs from reviewed native object")
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 1 and header[5] == 0 and header[10] == 0,
            "Writer delivery must be a relocatable ELF object")
    syms = symbols(".symtab")
    undefined = {row["name"] for row in syms if row["section"] == 0 and row["name"]}
    defined = {row["name"] for row in syms if row["section"] and row["info"] >> 4 == 1}
    require(undefined == IMPORTS and defined == {"_start", ENTRY, "wjw_file_image", "wjw_file_state"},
            "Native writer object imports/exports differ")
    dependency = sections[".wjf_rx"]["data"] + sections[".wjf_rw"]["data"]
    file_contract.inspect_image(dependency)
    require(digest(dependency) == FILE_IMAGE_SHA256, "Writer's complete file dependency differs")
    return {"format": "ELF64LE", "machine": "x86_64", "type": "ET_REL",
            "imports": sorted(undefined), "defined_global": sorted(defined),
            "file_image_sha256": digest(dependency)}


def inspect_linked(raw, kind):
    require(kind in ("shared", "normal"), "Unknown writer linked profile")
    header, sections, symbols, string = elf(raw)
    require(header[1] == (3 if kind == "shared" else 2), "Writer ELF type differs")
    require(header[9] == 56 and header[5]+header[10]*56 <= len(raw),
            "Writer program headers differ")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5]+56*i) for i in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    require(loads and all(row[1] in (4, 5, 6) and row[2]+row[5] <= len(raw)
                         and row[5] <= row[6] for row in loads),
            "Writer load segment permissions or extent differ")
    require([row[1] for row in programs if row[0] == 0x6474e551] == [6],
            "Writer stack must be non-executable")
    relro = [row for row in programs if row[0] == 0x6474e552]
    require(len(relro) == 1 and relro[0][1] == 4, "Writer lacks actual GNU RELRO")
    interpreters = [raw[row[2]:row[2]+row[5]] for row in programs if row[0] == 3]
    require(interpreters == ([] if kind == "shared" else [INTERPRETER.encode()+b"\0"]),
            "Writer interpreter boundary differs")
    rx, rw = sections[".wjf_rx"], sections[".wjf_rw"]
    require((rx["bytes"], rx["flags"], rw["bytes"], rw["flags"]) == (8192, 6, 4096, 3)
            and rx["address"] % 4096 == 0 and rw["address"] == rx["address"]+8192,
            "Writer's qualified file RX/RW offsets or permissions differ")
    for section, flags in ((rx, 5), (rw, 6)):
        require(any(row[1] == flags and row[3] <= section["address"]
                    and section["address"]+section["bytes"] <= row[3]+row[6]
                    and section["offset"]-row[2] == section["address"]-row[3]
                    for row in loads), "Writer file section is not mapped with required permissions")
    dependency = rx["data"]+rw["data"]
    file_contract.inspect_image(dependency)
    require(digest(dependency) == FILE_IMAGE_SHA256, "Linked file dependency differs")
    syms = symbols(".dynsym")
    undefined = {row["name"] for row in syms if row["section"] == 0 and row["name"]}
    exports = {row["name"] for row in syms if row["section"] and row["info"] >> 4 == 1}
    require(undefined == IMPORTS and exports == ({ENTRY} if kind == "shared" else set()),
            "Linked writer has an unexpected dynamic callable/import boundary")
    dynamic = sections[".dynamic"]["data"]
    require(len(dynamic) % 16 == 0, "Writer dynamic table shape differs")
    entries = [struct.unpack_from("<QQ", dynamic, at) for at in range(0, len(dynamic), 16)]
    strings = sections[".dynstr"]["data"]
    needed = [string(strings, value) for tag, value in entries if tag == 1]
    require(needed == ["libc.so.6"] and not any(tag in (15, 22, 29) for tag, _ in entries),
            "Writer dynamic dependencies, search paths or text relocations differ")
    require(any(tag == 30 and value & 8 for tag, value in entries)
            and any(tag == 0x6ffffffb and value & 1 for tag, value in entries),
            "Writer platform functions must bind before first invocation")
    require(not any(tag in (12, 13, 25, 26) and value for tag, value in entries),
            "Writer may not add hidden dynamic constructors/destructors")
    seen = []
    for section in sections.values():
        if section["type"] not in (4, 9):
            continue
        require(section["type"] == 4 and section["entry_bytes"] == 24,
                "Unexpected writer runtime relocation encoding")
        for at in range(0, section["bytes"], 24):
            address, info, addend = struct.unpack_from("<QQq", section["data"], at)
            index, typ = info >> 32, info & 0xffffffff
            require(index < len(syms) and typ == 7 and addend == 0,
                    "Writer runtime relocation is not a bound platform function")
            require(relro[0][3] <= address and address+8 <= relro[0][3]+relro[0][6],
                    "Writer platform relocation is outside read-only-after-linking storage")
            seen.append(syms[index]["name"])
    require(sorted(seen) == sorted(IMPORTS), "Writer platform relocations are missing or duplicated")
    return {"format": "ELF64LE", "machine": "x86_64", "type": "ET_DYN" if kind == "shared" else "ET_EXEC",
            "imports": sorted(undefined), "exports": sorted(exports), "needed": needed,
            "interpreter": None if kind == "shared" else INTERPRETER,
            "gnu_relro": True, "bind_now": True, "rwx": False,
            "file_image_sha256": digest(dependency), "file_rx_address": rx["address"],
            "file_rw_address": rw["address"], "instruction_semantics_verified_by_this_check": False}
