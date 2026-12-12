"""Construct only the unchanged ordinary append transaction for shared linking.

The normal executable entry/transport is omitted at authoring time. Every retained
instruction, embedded reader byte and resolved relocation is checked against the
fixed complete object emitted by the original append HIA constructor.
"""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import subprocess
import tempfile

from hia.platform.elf_object_storage import canonicalize
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN, unique_values
from hia.platform.worker_journal_read.authoring.generate_emitter import reference as reader_reference
from hia.platform.worker_journal_append import contract
from hia.platform.worker_journal_append.authoring.generate_emitter import reference as original_reference
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parents[1]
APPEND = HERE.parent / "worker_journal_append"
REQUEST = b"WJASIMG1"
ORIGINAL_OBJECT_SHA256 = "b6d60c3d6e13d9e2a65a5a5d28a7bd44369b08fad0e44e8481544996568ed540"
PROJECTED_OBJECT_SHA256 = "b583156f1e25ad4f1a34d2027d784cc64934cd4dc60d24ea0910a45c52015101"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def verify_projection(original, projected):
    contract.require(identity(original)["sha256"] == ORIGINAL_OBJECT_SHA256,
                     "The original append object changed")
    contract.require(identity(projected) == {"bytes": 61264, "sha256": PROJECTED_OBJECT_SHA256},
                     "The shared append fixed object differs")
    old_header, old_sections, old_symbols, _ = elf(original)
    new_header, new_sections, new_symbols, _ = elf(projected)
    contract.require(old_header[1] == new_header[1] == 1,
                     "Shared projection requires relocatable objects")
    old_table, new_table = old_symbols(".symtab"), new_symbols(".symtab")
    entries = [x for x in old_table if x["name"] == "_start"]
    contract.require(len(entries) == 1 and entries[0]["section"] == old_sections[".text"]["index"],
                     "Original ordinary entry is not unique")
    cutoff = entries[0]["value"]
    contract.require(0 < cutoff < old_sections[".text"]["bytes"] and
                     new_sections[".text"]["data"] == old_sections[".text"]["data"][:cutoff],
                     "Shared projection changed retained append instructions")
    contract.require(set(old_sections) == set(new_sections), "Projection section set differs")
    metadata = {".symtab", ".strtab", ".shstrtab", ".rela.text", ".text"}
    for name in old_sections:
        old, new = old_sections[name], new_sections[name]
        contract.require(all(old[key] == new[key] for key in
                             ("type", "flags", "alignment", "entry_bytes")),
                         "Projection changed section semantics: " + name)
        if name not in metadata:
            contract.require(old["data"] == new["data"],
                             "Projection changed retained section bytes: " + name)

    def named_section(section, table):
        matches = [name for name, row in table.items() if row["index"] == section]
        return matches[0] if matches else "reserved:" + str(section)

    def resolved(symbol, sections):
        return {**symbol, "section": named_section(symbol["section"], sections)}

    retained = [resolved(x, old_sections) for x in old_table
                if not (x["section"] == old_sections[".text"]["index"] and x["value"] >= cutoff)
                and x["name"] != "__libc_start_main"]
    contract.require(retained == [resolved(x, new_sections) for x in new_table],
                     "Projection changed retained symbols or retained an ordinary-only symbol")
    imports = sorted(x["name"] for x in new_table if x["name"] and not x["section"])
    contract.require(imports == ["f0"], "Shared append has an unexpected import")

    def relocations(sections, table, limit):
        raw = sections[".rela.text"]["data"]
        contract.require(len(raw) % 24 == 0, "Projection relocation extent differs")
        result = []
        for at in range(0, len(raw), 24):
            offset, info, addend = struct.unpack_from("<QQq", raw, at)
            symbol = table[info >> 32]
            if offset < limit:
                contract.require(not (symbol["section"] == sections[".text"]["index"] and
                                      symbol["value"] >= limit),
                                 "Retained transaction refers to ordinary-only text")
                result.append({"offset": offset, "type": info & 0xffffffff,
                               "addend": addend, "symbol": resolved(symbol, sections)})
        return result

    before = relocations(old_sections, old_table, cutoff)
    after = relocations(new_sections, new_table, cutoff)
    contract.require(before == after and len(after) * 24 == new_sections[".rela.text"]["bytes"],
                     "Projection changed a retained relocation")
    contract.reader(old_sections[".wja_read_rx"]["data"] + old_sections[".wja_read_rw"]["data"])
    contract.reader(new_sections[".wja_read_rx"]["data"] + new_sections[".wja_read_rw"]["data"])
    return {"status": "PASS", "original": identity(original), "projected": identity(projected),
            "retained_text": identity(new_sections[".text"]["data"]),
            "removed_ordinary_text_bytes": old_sections[".text"]["bytes"] - cutoff,
            "retained_relocations": before, "imports": imports,
            "retained_symbols_equal": True, "embedded_reader_equal": True,
            "instruction_semantics_by_this_projection": False}


def reference(reader_image=None, retained=None):
    if reader_image is None:
        reader_image, _ = reader_reference()
    contract.reader(reader_image)
    temporary = tempfile.TemporaryDirectory(prefix="trnm-shared-append-reference-") if retained is None else None
    directory = Path(temporary.name) if temporary else Path(retained)
    if not temporary:
        directory.mkdir(parents=True, exist_ok=False)
    try:
        source = (APPEND / "adapter_linux_x64.S").read_bytes()
        excluded = b'.include "normal_linux_x64.inc"\n'
        contract.require(source.count(excluded) == 1, "Ordinary include is not unique")
        projected = source.replace(excluded, b"")
        (directory / "adapter_shared.S").write_bytes(projected)
        (directory / "reader-image.rx").write_bytes(reader_image[:49152])
        (directory / "reader-image.rw").write_bytes(reader_image[49152:])
        (directory / "reader_offsets.inc").write_text(contract.offsets())
        (directory / "directory_helpers.inc").write_text(contract.directory_helpers())
        argv = ["/usr/bin/as", "--64", "-I", str(directory), "-I", str(APPEND),
                str(directory / "adapter_shared.S"), "-o", str(directory / "assembled.o")]
        observed = subprocess.run(argv, capture_output=True, timeout=30)
        (directory / "assemble.stdout.raw").write_bytes(observed.stdout)
        (directory / "assemble.stderr.raw").write_bytes(observed.stderr)
        contract.require(observed.returncode == 0 and not observed.stdout and not observed.stderr,
                         "Shared append assembly failed: " + observed.stderr.decode(errors="replace"))
        raw = canonicalize((directory / "assembled.o").read_bytes(), retained=directory / "object-storage")
        contract.require(len(raw) % 8 == 0 and len(raw) < 1 << 20,
                         "Shared append object exceeds the original fixture profile")
        original = original_reference(reader_image, directory / "original-reference")
        proof = verify_projection(original, raw)
        proof["assembly_source"] = {"original": identity(source), "projected": identity(projected),
                                     "only_removed_include": "normal_linux_x64.inc"}
        proof["assembly_argv"] = argv
        (directory / "projection.json").write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
        for offset, length, start in contract.reader_holes(raw):
            contract.require(raw[offset:offset + length] == reader_image[start:start + length],
                             "Shared projection changed embedded reader bytes")
        return raw
    finally:
        if temporary:
            temporary.cleanup()


def verify_linked_projection(product, projected):
    """Read back every retained byte after resolving the exact 16 relocations."""
    contract.require(identity(projected) == {"bytes": 61264, "sha256": PROJECTED_OBJECT_SHA256},
                     "Linked shared append input differs")
    header, linked_sections, linked_symbols, _ = elf(product)
    _, sections, symbols, _ = elf(projected)
    contract.require(header[1] == 3, "Ack append product must be a shared object")
    linked_table, table = linked_symbols(".symtab"), symbols(".symtab")

    def defined(rows, name):
        found = [x for x in rows if x["name"] == name and x["section"]]
        contract.require(len(found) == 1, "Linked append symbol is not unique: " + name)
        return found[0]

    entry = "trnm_worker_journal_append_v1"
    base = defined(linked_table, entry)["value"] - defined(table, entry)["value"]
    expected = bytearray(sections[".text"]["data"])
    relocations = sections[".rela.text"]["data"]
    contract.require(len(relocations) == 16 * 24, "Linked append relocation count differs")
    resolved = []
    for at in range(0, len(relocations), 24):
        offset, info, addend = struct.unpack_from("<QQq", relocations, at)
        kind, symbol = info & 0xffffffff, table[info >> 32]
        contract.require(kind in (2, 4) and symbol["name"] in ("f0", "wja_reader_image")
                         and offset + 4 <= len(expected), "Unexpected linked append relocation")
        target = defined(linked_table, symbol["name"])["value"]
        relative = target + addend - (base + offset)
        contract.require(-(1 << 31) <= relative < 1 << 31, "Append relocation exceeds signed rel32")
        struct.pack_into("<i", expected, offset, relative)
        resolved.append({"offset": offset, "type": kind, "symbol": symbol["name"],
                         "addend": addend, "target_address": target, "relative": relative})
    text = linked_sections[".text"]
    position = base - text["address"]
    contract.require(0 <= position and position + len(expected) <= text["bytes"] and
                     text["data"][position:position + len(expected)] == expected,
                     "Linked product changed retained append instructions or relocations")
    return {"status": "PASS", "linked_text": identity(expected), "address": base,
            "resolved_relocations": resolved, "all_retained_bytes_read_back": True}



def generate(reader_image=None):
    raw = reference(reader_image)
    holes = contract.reader_holes(raw)
    required = 8 + 53248
    size = len(raw)
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_append_shared_constructor_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  expected:usize = const() {{"value":{required}}}
  valid:bool = compare.eq(n,expected)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(REQUEST, "little")}}}
  valid:bool = compare.eq(value,expected)
  branch valid capacity(request,image) refuse()
block capacity(request:readbuf,image:mutbuf)
  n:usize = buffer.len(image)
  required:usize = const() {{"value":{size}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(request,image) refuse()
block construct(request:readbuf,image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
'''
    for index in range(len(holes)):
        source += f'  copied_{index}:u64 = call(request,image) {{"function":"wja_copy_{index}"}}\n'
    source += f'''  size:u32 = const() {{"value":{size}}}
  ret(size)
block refuse()
  code:u32 = const() {{"value":4294967294}}
  ret(code)
end

'''
    source += MAIN[MAIN.index("fn wpio_read64"):MAIN.index("fn wpio_prefix")]
    source += MAIN[MAIN.index("fn wpio_prefix"):].replace('"value":4096', '"value":'+str(size))
    words = [(at, int.from_bytes(raw[at:at+8], "little")) for at in range(0, size, 8)
             if any(raw[at:at+8]) and not any(begin <= at < begin+length for begin, length, _ in holes)]
    groups = [words[start:start+128] for start in range(0, len(words), 128)]
    for index in range(len(groups)):
        source += f'  part_{index}:u64 = call(out) {{"function":"wja_literals_{index}"}}\n'
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, group in enumerate(groups):
        source += (f'fn wja_literals_{index}(out:mutbuf) -> (u64) effects(read,write,trap) entry(entry)\n'
                   'block entry(out:mutbuf)\n')
        for at, value in group:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) {{"function":"wpio_put64"}}\n')
        source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, (target, length, start) in enumerate(holes):
        source += f'''fn wja_copy_{index}(request:readbuf,image:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  jump loop(request,image,zero)
block loop(request:readbuf,image:mutbuf,index:u64)
  size:u64 = const() {{"value":{length}}}
  complete:bool = compare.eq(index,size)
  branch complete done() copy(request,image,index)
block copy(request:readbuf,image:mutbuf,index:u64)
  prefix:u64 = const() {{"value":{8+start}}}
  input_offset:u64 = int.add.wrap(index,prefix)
  input_index:usize = int.cast(input_offset) {{"mode":"wrap"}}
  byte:u8 = buffer.load(request,input_index)
  target:u64 = const() {{"value":{target}}}
  output_offset:u64 = int.add.wrap(index,target)
  output_index:usize = int.cast(output_offset) {{"mode":"wrap"}}
  _ = buffer.store(image,output_index,byte)
  one:u64 = const() {{"value":1}}
  next:u64 = int.add.wrap(index,one)
  jump loop(request,image,next)
block done()
  zero:u64 = const() {{"value":0}}
  ret(zero)
end

'''
    return (unique_values(source).rstrip('\n') + '\n').encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    Path(args.output).write_bytes(generate())
