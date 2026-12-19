"""Pure source generation for the reviewed mechanical driver object.

This module never executes an assembler, HIA compiler, emitted object, runtime
request or control. The build helper supplies an independently assembled object;
the generated HIA emitter must later reproduce that object byte for byte.
"""
from __future__ import annotations

import hashlib
import json
import struct

TAG = b"SNPDRV01"
EXPORTS = {
    "trnm_snapshot_driver_new", "trnm_snapshot_driver_invoke",
    "trnm_snapshot_driver_result_free", "trnm_snapshot_driver_free",
}
IMPORTS = {
    "calloc", "malloc", "free", "memcpy", "mmap", "mremap", "munmap",
    "trnm_task_provider_new", "trnm_task_provider",
    "trnm_task_provider_enter", "trnm_task_provider_leave",
    "trnm_task_provider_reset", "trnm_task_provider_free",
    "trnm_snapshot_coordinator_step", "trnm_snapshot_rows_step",
}


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def require(value, message):
    if not value:
        raise ValueError(message)


def empty_assembly_sections(raw):
    """Permit removal only of the assembler's empty data/bss/comment sections."""
    require(len(raw) >= 64 and raw[:7] == b"\x7fELF\x02\x01\x01", "ELF64LE required")
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(h[1:4] == (1, 62, 1) and h[11] == 64 and
            h[6] + 64 * h[12] == len(raw) and h[13] < h[12],
            "Expected exact x86_64 relocatable object")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, h[6] + 64*i)
                for i in range(h[12])]
    string_section = sections[h[13]]
    require(string_section[4] <= len(raw) and
            string_section[5] <= len(raw)-string_section[4], "Section names exceed object")
    names = raw[string_section[4]:string_section[4]+string_section[5]]
    removed = []
    for section in sections:
        offset = section[0]
        require(offset < len(names) and b"\0" in names[offset:], "Invalid section name")
        name = names[offset:names.index(b"\0", offset)].decode("ascii")
        if name in (".data", ".bss", ".comment"):
            require(section[5] == 0, "Refuse to discard nonempty " + name)
            removed.append(name)
        elif section[2] & 1:
            raise ValueError("Unexpected writable assembly section: " + name)
    return removed


def validate_object(raw):
    """Use the existing source reader, without running provider or driver code."""
    from hia.platform.task_kernel.readback_provider import elf_object
    value = elf_object(raw)
    require(set(value["exports"]) == EXPORTS, "Mechanical export roster changed")
    require(value["imports"] == IMPORTS, "Mechanical import roster changed")
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, h[6] + 64*i)
                for i in range(h[12])]
    symtab = value["sections"][".symtab"]
    strings = sections[symtab[6]]
    names = raw[strings[4]:strings[4]+strings[5]]
    hidden = set()
    for offset in range(symtab[4], symtab[4]+symtab[5], 24):
        name, info, other, section, address, extent = struct.unpack_from("<IBBHQQ", raw, offset)
        require(name < len(names) and b"\0" in names[name:], "Bad symbol name")
        label = names[name:names.index(b"\0", name)].decode("ascii")
        if label in EXPORTS | {"trnm_snapshot_coordinator_step", "trnm_snapshot_rows_step"}:
            require(other & 3 == 2, "Private symbol lacks STV_HIDDEN: " + label)
            hidden.add(label)
    require(hidden == EXPORTS | {"trnm_snapshot_coordinator_step", "trnm_snapshot_rows_step"},
            "Incomplete private symbol roster")
    return {
        "object": identity(raw),
        "exports": sorted(value["exports"]),
        "imports": sorted(value["imports"]),
        "hidden_symbols": sorted(hidden),
        "relocations": [{"offset": at, "target": target}
                        for at, target in value["relocations"]],
    }


def const(name, kind, value):
    return f'  {name}:{kind} = const() {{"value":{value}}}'


def emitter_source(raw):
    """Emit immutable object bytes through ordinary pinned HIA buffer writes."""
    validate_object(raw)
    require(0 < len(raw) <= 65536-8, "Object exceeds the existing emitter output extent")
    chunks = [raw[at:at+2048] for at in range(0, len(raw), 2048)]
    lines = [
        "hia-asm.v1 hepta.hia.program.v8 trnm_snapshot_driver_emitter_v1",
        "fn f0(input:readbuf,out:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(start)",
        "block start(input:readbuf,out:mutbuf,scratch:mutbuf)",
        "  n:usize = buffer.len(input)", const("eight", "usize", 8),
        "  exact:bool = compare.eq(n,eight)",
        "  branch exact tag(input,out) bad()",
        "block tag(raw:readbuf,output:mutbuf)",
        const("zero", "u64", 0),
        '  word:u64 = call(raw,zero) {"function":"driver_read"}',
        const("expected", "u64", int.from_bytes(TAG, "little")),
        "  match:bool = compare.eq(word,expected)",
        "  branch match extent(output) bad()",
        "block extent(buffer:mutbuf)",
        "  capacity:usize = buffer.len(buffer)",
        const("needed", "usize", len(raw)+8),
        "  fits:bool = compare.ge(capacity,needed)",
        "  branch fits write(buffer) short()",
        "block write(destination:mutbuf)",
        const("prefix_at", "u64", 0), const("object_len", "u64", len(raw)),
        '  prefix:u64 = call(destination,prefix_at,object_len) {"function":"driver_put"}',
    ]
    for index in range(len(chunks)):
        lines.append(f'  part_{index}:u64 = call(destination) {{"function":"driver_chunk_{index}"}}')
    lines += [
        const("okay", "u32", 0), "  ret(okay)",
        "block bad()", const("invalid", "u32", 100), "  ret(invalid)",
        "block short()", const("small", "u32", 101), "  ret(small)", "end",
    ]
    for index, chunk in enumerate(chunks):
        lines += [
            f"fn driver_chunk_{index}(out:mutbuf) -> (u64) effects(read,write,trap) entry(start)",
            "block start(out:mutbuf)",
        ]
        base = 8 + 2048*index
        whole = len(chunk)//8
        for word in range(whole):
            lines += [
                const(f"at_{word}", "u64", base+8*word),
                const(f"word_{word}", "u64", int.from_bytes(chunk[8*word:8*word+8], "little")),
                f'  wrote_{word}:u64 = call(out,at_{word},word_{word}) {{"function":"driver_put"}}',
            ]
        for tail in range(whole*8, len(chunk)):
            lines += [
                const(f"tail_at_{tail}", "usize", base+tail),
                const(f"tail_byte_{tail}", "u8", chunk[tail]),
                f"  _ = buffer.store(out,tail_at_{tail},tail_byte_{tail})",
            ]
        lines += [const("done", "u64", 0), "  ret(done)", "end"]
    lines += [
        "fn driver_read(raw:readbuf,at:u64) -> (u64) effects(read,write,trap) entry(start)",
        "block start(raw:readbuf,at:u64)", const("zero", "u64", 0),
        "  jump loop(raw,at,zero,zero)",
        "block loop(bytes:readbuf,begin:u64,index:u64,word:u64)",
        "  position:u64 = int.add.wrap(begin,index)",
        '  pos:usize = int.cast(position) {"mode":"wrap"}',
        "  octet:u8 = buffer.load(bytes,pos)",
        '  numeric:u64 = int.cast(octet) {"mode":"wrap"}',
        const("eight", "u64", 8), "  shift:u64 = int.mul.wrap(index,eight)",
        "  shifted:u64 = int.shl.checked(numeric,shift)",
        "  next_word:u64 = bit.or(word,shifted)",
        const("one", "u64", 1), "  next_index:u64 = int.add.wrap(index,one)",
        "  more:bool = compare.lt(next_index,eight)",
        "  branch more loop(bytes,begin,next_index,next_word) done(next_word)",
        "block done(result:u64)", "  ret(result)", "end",
        "fn driver_put(out:mutbuf,at:u64,word:u64) -> (u64) effects(read,write,trap) entry(start)",
        "block start(out:mutbuf,at:u64,word:u64)", const("zero", "u64", 0),
        "  jump loop(out,at,word,zero)",
        "block loop(bytes:mutbuf,begin:u64,value:u64,index:u64)",
        "  position:u64 = int.add.wrap(begin,index)",
        '  pos:usize = int.cast(position) {"mode":"wrap"}',
        '  octet:u8 = int.cast(value) {"mode":"wrap"}',
        "  _ = buffer.store(bytes,pos,octet)", const("eight", "u64", 8),
        "  remaining:u64 = int.shr.checked(value,eight)",
        const("one", "u64", 1), "  next_index:u64 = int.add.wrap(index,one)",
        "  more:bool = compare.lt(next_index,eight)",
        "  branch more loop(bytes,begin,remaining,next_index) done()",
        "block done()", const("zero_done", "u64", 0), "  ret(zero_done)", "end",
    ]
    return ("\n".join(lines)+"\n").encode()

