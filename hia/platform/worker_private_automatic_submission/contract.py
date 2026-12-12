"""Private automatic owner framing and source-bound native composition checks."""
from pathlib import Path
import hashlib
import json
import struct
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_clock.elf_profile import inspect_owned_shared_elf
from hia.platform.worker_journal_next_task.contract import verify_renamed_object

PUBLIC = ("trnm_worker_private_automatic_submission_v1",
          "trnm_worker_private_manual_append_v1",
          "trnm_worker_private_owner_context_v1")
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
SOURCE_SHA256 = "843b1139818ba54085c8fb8b775f05ba3a74722344f36d93b877a1f342b75b08"
RESULT = struct.Struct("<40Q")
MAGIC = int.from_bytes(b"WPAUTO01", "little")
IMPORTS = ("__errno_location", "calloc", "clock_gettime", "free")
HERE = Path(__file__).resolve().parent


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def request(task, worker, result, salt):
    return struct.pack("<8s5Q", b"WARPQ001", task, len(worker), len(result), len(salt), 0) + worker + result + salt


def frozen_dependencies(root):
    root = Path(root)
    pins = json.loads((HERE / "dependency-pins.json").read_bytes())
    require(pins["schema"] == "trnm.private-automatic-frozen-dependencies.v1", "Frozen dependency schema changed")
    result = {}
    for family in ("manual", "clock", "record"):
        for name, expected in pins[family].items():
            raw = (root / name).read_bytes()
            observed = {"bytes": len(raw), "sha256": digest(raw)}
            require(observed == expected, "Frozen " + family + " source changed: " + name)
            result[name] = observed
    require(digest((root / "trillionnium/crates/trnm-worker-agent/src/commit_salt.rs").read_bytes()) == SOURCE_SHA256,
            "Full active automatic/manual Rust source changed")
    manifest = json.loads((root / "hia/components.json").read_bytes())
    require(manifest["includes"].get("src/worker_agent/automatic_submission_record.hepta") == pins["record_includes"],
            "Explicit frozen new-record helper declarations are not registered")
    return result


def verify_renamed_hia_object(before, after, old, new):
    """Verify the exact observed GNU objcopy SHT_RELA metadata normalization.

    The pinned native emitter writes .rela.text with zero flags. GNU objcopy
    sets SHF_INFO_LINK because sh_info identifies its .text section. No code,
    constants, symbol values, relocation bytes or target identity may change.
    The unchanged strict verifier checks every other rename property.
    """
    header, original, _, _ = elf(before)
    changed_header, changed, _, _ = elf(after)
    normalized = bytearray(before)
    normalization = []
    for name, section in original.items():
        if section["type"] not in (4, 9) or not section["bytes"]:
            continue
        require(name == ".rela.text" and name in changed and section["type"] == 4
                and section["flags"] == 0 and changed[name]["flags"] == 64
                and section["entry_bytes"] == changed[name]["entry_bytes"] == 24,
                "Unreviewed genuine HIA relocation section normalization")
        initial_info = struct.unpack_from("<I", before, header[6] + section["index"] * 64 + 44)[0]
        final_info = struct.unpack_from("<I", after, changed_header[6] + changed[name]["index"] * 64 + 44)[0]
        require(initial_info == original[".text"]["index"] and final_info == changed[".text"]["index"],
                "Actual allocation relocation no longer addresses its own .text")
        struct.pack_into("<Q", normalized, header[6] + section["index"] * 64 + 8, 64)
        normalization.append({"section": name, "original_flags": 0, "objcopy_flags": 64,
                              "target": ".text", "relocation_bytes_unchanged": section["data"] == changed[name]["data"]})
    proof = verify_renamed_object(bytes(normalized), after, old, new)
    return {**proof, "source_sha256": digest(before), "metadata_normalized_source_sha256": digest(normalized),
            "reviewed_relocation_metadata": normalization,
            "actual_original_instruction_constant_relocation_bytes_unchanged": True}


def plt_targets(sections, symbols):
    """Identify actual standard GNU x86-64 PLT destinations and their GOT slots."""
    table = symbols(".dynsym")
    relocations = sections[".rela.plt"]["data"]
    plt = sections[".plt"]
    require(len(relocations) % 24 == 0 and plt["bytes"] == 16 * (len(relocations) // 24 + 1),
            "Combined owner PLT shape changed")
    result = {}
    for index, offset in enumerate(range(0, len(relocations), 24)):
        slot, information, addend = struct.unpack_from("<QQq", relocations, offset)
        symbol_index, kind = information >> 32, information & 0xffffffff
        require(kind == 7 and addend == 0 and symbol_index < len(table), "Unexpected PLT relocation")
        name = table[symbol_index]["name"]
        require(name in IMPORTS and name not in result, "Unreviewed PLT target")
        at = (index + 1) * 16
        address = plt["address"] + at
        code = plt["data"][at:at + 16]
        require(code[:2] == b"\xff\x25" and address + 6 + struct.unpack_from("<i", code, 2)[0] == slot,
                "PLT instruction does not address its declared dynamic import")
        result[name] = address
    require(set(result) == set(IMPORTS), "Missing exact composed platform imports")
    return result


def verify_hia_text(library, objects):
    """Reapply only proved calloc/free PLT32 fixups, then compare every code byte."""
    raw = Path(library).read_bytes()
    _, sections, symbols, _ = elf(raw)
    linked_symbols = symbols(".symtab")
    targets = plt_targets(sections, symbols)
    observed = {}
    for name, path in objects.items():
        _, original, original_symbols, _ = elf(Path(path).read_bytes())
        table = original_symbols(".symtab")
        entries = [s for s in table if s["name"] == "f0" and s["section"]]
        require(len(entries) == 1 and entries[0]["value"] == 0
                and entries[0]["section"] == original[".text"]["index"],
                "Genuine HIA entry no longer begins its complete text: " + name)
        final = [s for s in linked_symbols if s["name"] == name and s["section"]]
        require(len(final) == 1, "Missing or duplicate composed genuine HIA entry: " + name)
        entry = final[0]
        linked_section = next(s for s in sections.values() if s["index"] == entry["section"])
        require(linked_section["flags"] == 6, "Genuine HIA text is not read/execute")
        body = bytearray(original[".text"]["data"])
        relocations = []
        positions = set()
        for section_name, section in original.items():
            if section["type"] not in (4, 9) or not section["bytes"]:
                continue
            require(section_name == ".rela.text" and section["type"] == 4
                    and section["entry_bytes"] == 24 and section["bytes"] % 24 == 0,
                    "Unreviewed genuine HIA relocation section: " + section_name)
            for at in range(0, section["bytes"], 24):
                position, information, addend = struct.unpack_from("<QQq", section["data"], at)
                symbol_index, kind = information >> 32, information & 0xffffffff
                require(kind == 4 and addend == -4 and symbol_index < len(table)
                        and 1 <= position <= len(body) - 4 and position not in positions,
                        "Unreviewed genuine HIA allocation relocation")
                symbol = table[symbol_index]
                require(symbol["name"] in ("calloc", "free") and symbol["section"] == 0
                        and body[position - 1] == 0xe8 and body[position:position + 4] == bytes(4),
                        "Genuine HIA relocation is not an exact allocation call")
                positions.add(position)
                displacement = targets[symbol["name"]] + addend - (entry["value"] + position)
                require(-(1 << 31) <= displacement < (1 << 31), "Allocation call cannot reach its PLT target")
                struct.pack_into("<i", body, position, displacement)
                relocations.append({"offset": position, "symbol": symbol["name"], "addend": addend,
                                    "target": targets[symbol["name"]]})
        at = entry["value"] - linked_section["address"]
        require(0 <= at <= linked_section["bytes"] and len(body) <= linked_section["bytes"] - at
                and linked_section["data"][at:at + len(body)] == body,
                "Linking changed genuine HIA instructions beyond exact allocation fixups: " + name)
        observed[name] = {"bytes": len(body), "original_text_sha256": digest(original[".text"]["data"]),
                          "linked_text_sha256": digest(body), "allocation_relocations": relocations,
                          "all_code_bytes_compared": True}
    return observed


def inspect_product(library, objects, file_image):
    raw = Path(library).read_bytes()
    profile = inspect_owned_shared_elf(raw, PUBLIC)
    require(tuple(profile["unresolved_imports"]) == IMPORTS, "Combined automatic owner platform imports changed")
    header, sections, symbols, _ = elf(raw)
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * header[9])
                for i in range(header[10])]
    require(len([row for row in segments if row[0] == 0x6474e552]) == 1, "Combined owner requires GNU RELRO")
    rx, rw = sections[".wpm_file_rx"], sections[".wpm_file_rw"]
    require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (8192, 4096, 6, 3)
            and rw["address"] == rx["address"] + 8192
            and rx["data"] + rw["data"] == file_image,
            "Combined owner changed the one immutable manual File image/cache")
    table = symbols(".symtab")
    shared = {}
    for name in ("wpm_context", "wpm_context_acquire", "wpm_context_release", "wpm_statx_state"):
        rows = [s for s in table if s["name"] == name and s["section"]]
        require(len(rows) == 1, "Combined owner does not contain exactly one shared symbol: " + name)
        shared[name] = rows[0]["value"]
    require(shared["wpm_statx_state"] == rw["address"], "Adapters do not share the qualified metadata cache")
    return {"profile": profile, "shared_symbols": shared,
            "immutable_file_sha256": digest(file_image),
            "genuine_hia_text": verify_hia_text(library, objects),
            "exactly_one_manual_owner_image": True,
            "emitted_object_literals_are_business_hia": False}
