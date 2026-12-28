#!/usr/bin/env python3
"""Inspect actual linked HIA instructions; execution is never inferred."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

SYMBOL = "trnm_worker_collector_step_hia_v1"


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class Elf:
    def __init__(self, path):
        self.path = Path(path).resolve(strict=True)
        self.raw = self.path.read_bytes()
        need(len(self.raw) >= 64 and self.raw[:7] == b"\x7fELF\x02\x01\x01", "ELF64 LE required")
        self.h = h = struct.unpack_from("<16sHHIQQQIHHHHHH", self.raw)
        need(h[2] == 62 and h[3] == 1 and h[8] == 64 and h[11] == 64,
             "native x86_64 ELF layout required")
        need(0 < h[13] < h[12], "explicit ELF section names required")
        self.take(h[6], h[12] * 64)
        rows = [struct.unpack_from("<IIQQQQIIQQ", self.raw, h[6] + i * 64)
                for i in range(h[12])]
        strings = self.take(rows[h[13]][4], rows[h[13]][5])
        self.sections = []
        for index, row in enumerate(rows):
            self.sections.append({
                "index": index, "name": self.string(strings, row[0]), "type": row[1],
                "flags": row[2], "address": row[3], "offset": row[4], "size": row[5],
                "link": row[6], "entry_size": row[9],
                "data": b"" if row[1] == 8 else self.take(row[4], row[5])})
        text = [s for s in self.sections if s["name"] == ".text"]
        need(len(text) == 1 and text[0]["size"] and text[0]["flags"] & 7 == 6,
             "one allocated executable nonwritable .text required")
        self.text = text[0]
        self.symbols = []
        for section in self.sections:
            if section["type"] != 2:
                continue
            need(section["entry_size"] == 24 and section["size"] % 24 == 0
                 and section["link"] < len(self.sections), "ELF symbol table layout")
            strings = self.sections[section["link"]]["data"]
            for at in range(0, section["size"], 24):
                name, info, other, shndx, value, size = struct.unpack_from("<IBBHQQ", section["data"], at)
                self.symbols.append({"name": self.string(strings, name), "info": info,
                                     "section": shndx, "value": value, "size": size})
        need(self.symbols, "unstripped symbol evidence required")
        self.programs = []
        if h[10]:
            need(h[9] == 56, "ELF64 program headers required")
            self.take(h[5], h[10] * 56)
            self.programs = [struct.unpack_from("<IIQQQQQQ", self.raw, h[5] + i * 56)
                             for i in range(h[10])]

    def take(self, offset, size):
        need(0 <= offset <= len(self.raw) and 0 <= size <= len(self.raw) - offset,
             "ELF extent exceeds actual bytes")
        return self.raw[offset:offset + size]

    @staticmethod
    def string(raw, start):
        need(0 <= start < len(raw), "ELF string index")
        end = raw.find(b"\0", start)
        need(end >= start, "unterminated ELF string")
        return raw[start:end].decode("utf-8")

    def entry(self):
        rows = [s for s in self.symbols if s["name"] == SYMBOL and s["section"]]
        need(len(rows) == 1, "exact defined HIA entry required")
        row = rows[0]
        need(row["section"] == self.text["index"] and row["info"] >> 4 == 1
             and row["info"] & 15 in (0, 2), "global HIA .text entry required")
        return row


def verify(object_path, executable_path, kind="rust-worker", expected=None):
    obj, exe = Elf(object_path), Elf(executable_path)
    need(obj.h[1] == 1 and exe.h[1] in (2, 3), "object and linked ELF types required")
    need(not any(s["type"] in (4, 9) and s["size"] for s in obj.sections),
         "collector relocations refused")
    need(not any(s["name"] and s["section"] == 0 for s in obj.symbols),
         "collector undefined imports refused")
    original, linked = obj.entry(), exe.entry()
    code = obj.text["data"]
    if expected:
        need(identity(code)["sha256"] == expected, "expected HIA text digest differs")
    need(exe.text["data"].count(code) == 1,
         "complete original HIA .text must occur exactly once in executable .text")
    offset = exe.text["data"].find(code)
    address, file_offset = exe.text["address"] + offset, exe.text["offset"] + offset
    need(linked["value"] == address + original["value"] and linked["size"] == original["size"],
         "entry does not point to the exact original HIA instructions")
    loads = [p for p in exe.programs if p[0] == 1 and p[1] & 7 == 5
             and p[3] <= address and address + len(code) <= p[3] + p[5]
             and p[2] <= file_offset and file_offset + len(code) <= p[2] + p[5]
             and address - p[3] == file_offset - p[2]]
    need(len(loads) == 1, "whole HIA text must map once in a read-execute PT_LOAD")
    need(not any(p[0] == 1 and p[1] & 7 == 7 for p in exe.programs), "RWX segment refused")
    rust = [s["name"] for s in exe.symbols if s["section"]
            and (s["name"] in ("rust_eh_personality", "rust_begin_unwind")
                 or s["name"].startswith("_RN"))]
    bridge = sorted(s["name"] for s in exe.symbols if s["section"]
                    and "trnm_worker_agent" in s["name"] and "native_collector" in s["name"])
    if kind == "rust-worker":
        need(rust, "actual Rust executable symbols required")
        need(bridge, "defined trnm_worker_agent native_collector bridge symbols required")
    need(obj.path.read_bytes() == obj.raw and exe.path.read_bytes() == exe.raw,
         "native artifacts changed during inspection")
    return {"schema": "trnm.collector-linked-text-review.v1", "status": "PASS",
            "consumer_kind": kind, "object": {"path": str(obj.path), **identity(obj.raw)},
            "executable": {"path": str(exe.path), **identity(exe.raw)},
            "complete_hia_text": identity(code), "exact_occurrences": 1, "entry": linked,
            "linked_file_offset": file_offset, "linked_virtual_address": address,
            "rx_segment": list(loads[0]), "rust_symbol_count": len(rust),
            "worker_bridge_symbol_count": len(bridge), "worker_bridge_symbols": bridge,
            "native_execution_inferred": False, "whole_worker_qualified": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--object", type=Path, required=True)
    p.add_argument("--executable", type=Path, required=True)
    p.add_argument("--consumer-kind", choices=("rust-worker", "c-fixture"), default="rust-worker")
    p.add_argument("--expected-text-sha256")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    result = verify(a.object, a.executable, a.consumer_kind, a.expected_text_sha256)
    with a.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
