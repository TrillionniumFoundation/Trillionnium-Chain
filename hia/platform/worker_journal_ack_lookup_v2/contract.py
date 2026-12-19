"""Fresh ownership ABI; the complete successful typed and set wires stay v1."""
from pathlib import Path
import hashlib
import struct
from hia.platform.worker_journal_typed_read import contract as previous
from hia.platform.worker_journal_ingress_snapshot_v3 import contract as failed_reader
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
REQUEST = b"WJALKOB2"
TYPED_REQUEST = b"WJALTYP2"
ERROR_MAGIC = int.from_bytes(b"WJTRER2\0", "little")
CONTEXT_MAGIC = int.from_bytes(b"WJALD02\0", "little")
SET_OWNER_MAGIC = int.from_bytes(b"TWJALK2\0", "little")
RAW_MAGIC = int.from_bytes(b"WJRAW003", "little")
RAW_ALLOCATION = 67117056
MAX_BYTES, MAX_RECORDS = previous.MAX_BYTES, previous.MAX_RECORDS
PUBLIC = tuple(sorted("trnm_worker_journal_ack_lookup_" + name + "_v2" for name in (
    "load", "view", "contains", "is_task_acked", "release",
    "diagnostic_view", "diagnostic_context", "diagnostic_release")))
TYPED = tuple("wjlk2_typed_read_" + name + "_v2" for name in (
    "ack", "ingress", "record", "release", "snapshot", "view"))
KERNELS = ("wjlk2_plan", "wjlk2_ack", "wjlk2_ingress", "wjals2_set_hia", "wjals2_contains_hia")
GLOBALS = tuple(sorted((*PUBLIC, *TYPED, *KERNELS)))
SECTIONS = (".wjlk2_read_rx", ".wjlk2_read_rw")
MEMBERS = ("lookup.o", "typed.o", "plan.o", "ack.o", "ingress.o", "set.o", "contains.o")
RUNTIME_IMPORTS = ("abort",)
require, digest = previous.require, previous.digest


def offsets():
    return previous.offsets().replace("wjt_", "wjlk2_")


def holes(raw):
    _, sections, _, _ = elf(raw)
    result = []
    for name, size, start in ((SECTIONS[0], 49152, 0), (SECTIONS[1], 4096, 49152)):
        row = sections[name]
        require(row["bytes"] == size and row["offset"] % 8 == 0,
                "Ack lookup reader extent differs")
        result.append((row["offset"], size, start))
    return result


def inspect_linked(raw, reader):
    failed_reader.reader(reader)
    header, sections, _, _ = elf(raw)
    require(header[1] in (2, 3) and header[2] == 62 and header[9] == 56,
            "Ack lookup product format differs")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56) for i in range(header[10])]
    require(all(row[1] in (4, 5, 6) and row[5] <= row[6] and row[2] + row[5] <= len(raw)
                for row in segments if row[0] == 1), "Ack lookup LOAD extent/permissions differ")
    stacks = [row for row in segments if row[0] == 0x6474e551]
    require(len(stacks) == 1 and stacks[0][1] == 6, "Ack lookup stack is executable")
    rx, rw = (sections[name] for name in SECTIONS)
    require(rx["bytes"] == 49152 and rw["bytes"] == 4096 and rx["flags"] == 6 and rw["flags"] == 3
            and rw["address"] == rx["address"] + 49152 and rx["data"] + rw["data"] == reader,
            "Ack lookup modified the qualified same-read reader/File bytes")
    for row, flags in ((rx, 5), (rw, 6)):
        owners = [s for s in segments if s[0] == 1 and s[3] <= row["address"]
                  and row["address"] + row["bytes"] <= s[3] + s[6]]
        require(len(owners) == 1 and owners[0][1] == flags
                and row["offset"] == owners[0][2] + row["address"] - owners[0][3]
                and row["offset"] + row["bytes"] <= owners[0][2] + owners[0][5],
                "Ack lookup image/cache is not fully file-backed")
    return {"reader": failed_reader.reader(reader), "one_real_file_cache": True,
            "owner_sections": {name: {key: sections[name][key] for key in ("address", "offset", "bytes", "flags")}
                               for name in SECTIONS}, "stack": "RW", "rwx": False}
