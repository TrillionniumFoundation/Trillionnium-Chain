"""Canonical file storage for source-owned x86-64 ET_REL reference objects.

GNU as 2.42 aligns section file offsets to the declared address alignment.
GNU as 2.46 caps that file-storage padding at an ELF word. Runtime alignment
is still expressed by the unchanged sh_addralign field. This helper removes
only zero file padding; it never changes payloads, section order/indices,
symbols, relocations, address alignment, flags or links. Callers must still
apply their unchanged complete-object hash and semantic-profile guards.
"""
from pathlib import Path
import hashlib
import json
import struct

ELF_HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
SECTION_HEADER = struct.Struct("<IIQQQQIIQQ")
SCHEMA = "trnm.elf-reference-storage.v1"

def require(value, message):
    if not value:
        raise ValueError("ELF reference storage: "+message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def layout(raw):
    require(len(raw) >= ELF_HEADER.size, "short ELF header")
    header = list(ELF_HEADER.unpack_from(raw))
    require(header[0] == b"\x7fELF\x02\x01\x01"+bytes(9)
            and header[1:6] == [1, 62, 1, 0, 0]
            and header[7:12] == [0, 64, 0, 0, 64],
            "only the declared ordinary x86-64 ET_REL header is admitted")
    shoff, count, names_at = header[6], header[12], header[13]
    require(1 < count < 256 and 0 < names_at < count
            and shoff >= 64 and shoff % 8 == 0
            and shoff+count*64 == len(raw), "section table extent differs")
    rows = [list(SECTION_HEADER.unpack_from(raw, shoff+number*64)) for number in range(count)]
    require(rows[0] == [0]*10, "null section differs")
    extents = [(0, 64), (shoff, len(raw))]
    for row in rows[1:]:
        name, kind, flags, address, offset, size, link, info, alignment, entry_bytes = row
        require(kind in (1, 2, 3, 4, 8) and address == 0 and link < count,
                "unsupported section semantics")
        require(alignment > 0 and alignment & (alignment-1) == 0,
                "section address alignment is not a positive power of two")
        require(64 <= offset <= shoff and offset % min(alignment, 8) == 0,
                "section file position is outside the declared storage profile")
        if kind != 8:
            require(size <= shoff-offset, "section payload leaves file-data region")
            if size:
                extents.append((offset, offset+size))
    strings = rows[names_at]
    require(strings[1] == 3 and strings[5] > 0, "section-name table differs")
    names = raw[strings[4]:strings[4]+strings[5]]
    seen = set()
    for row in rows:
        require(row[0] < len(names), "section name leaves its string table")
        end = names.find(b"\0", row[0])
        require(end >= row[0], "unterminated section name")
        name = names[row[0]:end]
        require(name not in seen, "duplicate section name")
        seen.add(name)
    extents.sort()
    previous = 0
    for start, end in extents:
        require(start >= previous, "overlapping stored payload/header regions")
        require(not any(raw[previous:start]), "nonzero bytes outside declared payloads")
        previous = end
    require(previous == len(raw), "unaccounted trailing file bytes")
    for row in rows[1:]:
        if row[1] == 8 or row[5] == 0:
            require(not any(start < row[4] < end for start, end in extents),
                    "empty/NOBITS file marker intersects stored payload")
    return header, rows

def _canonical(raw):
    header, rows = layout(raw)
    output = bytearray(raw[:64])
    changed = []
    for index in sorted(range(1, len(rows)), key=lambda number: (rows[number][4], number)):
        row = rows[index]
        old_offset = row[4]
        alignment = min(row[8], 8)
        output.extend(bytes((-len(output)) % alignment))
        new_offset = len(output)
        if row[1] != 8:
            output.extend(raw[old_offset:old_offset+row[5]])
        row[4] = new_offset
        if new_offset != old_offset:
            changed.append({"section_index": index, "old_file_offset": old_offset,
                            "new_file_offset": new_offset})
    output.extend(bytes((-len(output)) % 8))
    old_table = header[6]
    header[6] = len(output)
    for row in rows:
        output.extend(SECTION_HEADER.pack(*row))
    ELF_HEADER.pack_into(output, 0, *header)
    output = bytes(output)
    require(len(output) <= len(raw), "reference storage unexpectedly grew")
    layout(output)
    receipt = {
        "schema": SCHEMA, "status": "CANONICALIZED",
        "input": identity(raw), "output": identity(output),
        "removed_zero_padding_bytes": len(raw)-len(output),
        "section_file_offsets": changed,
        "section_table_file_offset": {"before": old_table, "after": header[6]},
        "section_payloads_and_semantics_preserved": True,
        "emitted_object_pin_checked": False, "instruction_semantics_checked": False,
    }
    return output, receipt

def canonicalize(raw, *, retained=None):
    raw = bytes(raw)
    directory = None
    if retained is not None:
        directory = Path(retained)
        directory.mkdir(parents=True, exist_ok=False)
        (directory / "assembled.o").write_bytes(raw)
    try:
        output, receipt = _canonical(raw)
    except ValueError as error:
        if directory is not None:
            (directory / "receipt.json").write_text(json.dumps({
                "schema": SCHEMA, "status": "REFUSED", "input": identity(raw),
                "reason": str(error), "emitted_object_pin_checked": False,
            }, sort_keys=True, indent=2)+"\n")
        raise
    if directory is not None:
        (directory / "canonical.o").write_bytes(output)
        (directory / "receipt.json").write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")
    return output

def verify_retained(directory):
    directory = Path(directory)
    raw = (directory / "assembled.o").read_bytes()
    output, expected = _canonical(raw)
    require((directory / "canonical.o").read_bytes() == output
            and json.loads((directory / "receipt.json").read_text()) == expected,
            "retained assembled bytes, canonical bytes or receipt differ")
    return output
