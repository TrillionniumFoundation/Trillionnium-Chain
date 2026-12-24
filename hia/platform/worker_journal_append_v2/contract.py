"""Fresh append ABI around the unchanged v3 same-read raw owner."""
from pathlib import Path
import struct

from hia.platform.worker_journal_append import contract as previous
from hia.platform.worker_journal_ingress_snapshot_v3 import contract as failed_reader
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
REQUEST = b"WJAPIMG2"
MAGIC = int.from_bytes(b"WJAPP02\0", "little")
CONTEXT_MAGIC = int.from_bytes(b"WJADX02\0", "little")
RESULT_BYTES = 64
CONTEXT_BYTES = 128
PUBLIC = tuple(sorted(("trnm_worker_journal_append_v2", *(
    "trnm_worker_journal_append_diagnostic_" + name + "_v2"
    for name in ("view", "context", "release")))))
GLOBALS = tuple(sorted((*PUBLIC, "wja2_reader_image", "wja2_reader_state", "wja2_policy_hia")))
SECTIONS = (".wja2_read_rx", ".wja2_read_rw")
require, digest = previous.require, previous.digest


def offsets():
    return previous.offsets().replace("wja_reader_image", "wja2_reader_image")


def holes(raw):
    _, sections, _, _ = elf(raw)
    answer = []
    for name, size, start in ((SECTIONS[0], 49152, 0), (SECTIONS[1], 4096, 49152)):
        row = sections[name]
        require(row["bytes"] == size and row["offset"] % 8 == 0,
                "Append v2 embedded reader extent differs")
        answer.append((row["offset"], size, start))
    return answer


def inspect_linked(raw, reader):
    failed_reader.reader(reader)
    header, sections, _, _ = elf(raw)
    require(header[1] in (2, 3), "Append v2 product must be ET_EXEC or ET_DYN")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * header[9])
                for i in range(header[10])]
    require(all(row[1] & 3 != 3 for row in segments if row[0] == 1), "Append v2 has RWX load")
    stacks = [row for row in segments if row[0] == 0x6474e551]
    require(len(stacks) == 1 and stacks[0][1] == 6, "Append v2 stack is not RW")
    rx, rw = (sections[name] for name in SECTIONS)
    require(rx["bytes"] == 49152 and rw["bytes"] == 4096
            and rx["flags"] == 6 and rw["flags"] == 3
            and rw["address"] == rx["address"] + 49152
            and rx["data"] + rw["data"] == reader, "Append v2 reader/File bytes or relative state changed")
    for row, flags in ((rx, 5), (rw, 6)):
        owners = [segment for segment in segments if segment[0] == 1
                  and segment[3] <= row["address"]
                  and row["address"] + row["bytes"] <= segment[3] + segment[6]]
        require(len(owners) == 1 and owners[0][1] == flags
                and row["offset"] == owners[0][2] + row["address"] - owners[0][3]
                and row["offset"] + row["bytes"] <= owners[0][2] + owners[0][5],
                "Append v2 image/cache is not wholly file backed in its required PT_LOAD")
    return {"reader": failed_reader.reader(reader), "owner_sections": {
        name: {key: sections[name][key] for key in ("address", "offset", "bytes", "flags")}
        for name in SECTIONS}, "one_real_file_cache": True, "rwx": False, "stack": "RW"}
