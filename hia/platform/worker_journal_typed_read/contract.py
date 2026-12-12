"""Closed typed journal ownership: exact reader, HIA planning and DTO decoding."""
from pathlib import Path
import hashlib
import struct
from hia.platform.worker_journal_read import contract as reader_contract

HERE = Path(__file__).resolve().parent
REQUEST = b"WJTRIMG1"
READER_SHA256 = "32030a2cd758efcce065662e94135f460c1c8ccfa7ac04f62fe371e29ffb95df"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
PLANNER_SHA256 = "a35b50dc33fa7fbbefa3e59eee216770719e5c51f60cb652c45809df256c033d"
OWNER_OBJECT_SHA256 = "99fd83039763a47909323b65becb3d8637c8e8123c920c684692d69711c92af8"
MAGIC = int.from_bytes(b"WJTRD01\0", "little")
ERROR_MAGIC = int.from_bytes(b"WJTRER1\0", "little")
NORMAL_MAGIC = int.from_bytes(b"WJTRN01\0", "little")
MAX_BYTES = 64 << 20
MAX_RECORDS = 100000
PUBLIC = tuple("trnm_worker_journal_typed_read_"+name+"_v1" for name in
               ("ack", "ingress", "record", "release", "snapshot", "view"))
HEADER = struct.Struct("<4Q")
ERROR_BYTES = 320
BLOB_HEADER_BYTES = 160
INDEX_BYTES = 40

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def reader(raw):
    require(reader_contract.IMAGE_SHA256 == READER_SHA256,
            "Reader changed; typed owner needs fresh independent qualification")
    require(digest(raw) == READER_SHA256, "Actual reader product differs")
    return reader_contract.inspect_image(raw)

def offsets():
    entries = {
        "wjt_reader_read_raw": reader_contract.ENTRIES["read_raw"],
        "wjt_reader_snapshot": reader_contract.ENTRIES["snapshot"],
        "wjt_reader_view": reader_contract.ENTRIES["view"],
        "wjt_reader_release": reader_contract.ENTRIES["release"],
        "wjt_file_init": reader_contract.FILE_COMPOSITION_ENTRIES["ordinary_init"],
        "wjt_file_stdin": reader_contract.FILE_COMPOSITION_ENTRIES["ordinary_stdin_read"],
        "wjt_file_stdout": reader_contract.FILE_COMPOSITION_ENTRIES["ordinary_stdout_write"],
    }
    return "".join(f".set {name},wjt_reader_image+{offset}\n" for name, offset in entries.items())

def sections(raw, require_object=True):
    require(raw[:16] == b"\x7fELF\x02\x01\x01" + bytes(9), "Unexpected native object format")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(header[2:4] == (62, 1) and header[1] in ((1,) if require_object else (2, 3)),
            "Unexpected x86-64 native object/product type")
    shoff, shentsize, shnum, shstr = header[6], header[11], header[12], header[13]
    require(shentsize == 64 and shnum < 128, "Unexpected native object section table")
    rows = [struct.unpack_from("<IIQQQQIIQQ", raw, shoff + index*64) for index in range(shnum)]
    strings = raw[rows[shstr][4]:rows[shstr][4]+rows[shstr][5]]
    answer = {}
    for row in rows:
        name = strings[row[0]:].split(b"\0", 1)[0].decode()
        require(name not in answer, "Duplicate native section")
        answer[name] = {"type": row[1], "flags": row[2], "address": row[3], "offset": row[4],
                        "bytes": row[5], "align": row[8]}
    return answer

def reader_holes(raw):
    rows = sections(raw)
    result = []
    for name, size, start in ((".wjt_read_rx", reader_contract.RX_BYTES, 0),
                              (".wjt_read_rw", 4096, reader_contract.RX_BYTES)):
        section = rows[name]
        require(section["bytes"] == size and section["offset"] % 8 == 0,
                "Embedded reader extent/alignment changed")
        result.append((section["offset"], size, start))
    return result

def inspect_object(raw):
    require(digest(raw) == OWNER_OBJECT_SHA256, "Source-bound HIA-emitted typed owner differs")
    return sections(raw)

def inspect_blob(raw, kind=None):
    """Inert ordinary-observation readback; never substitutes for runtime code."""
    require(len(raw) >= BLOB_HEADER_BYTES, "Short typed blob")
    h = struct.unpack_from("<20Q", raw)
    require(h[0] == MAGIC and h[1] == len(raw) and h[2] in (1,2)
            and (kind is None or h[2] == kind) and h[3] <= MAX_RECORDS
            and h[4] <= MAX_BYTES and h[6:8] == (160,40)
            and h[8] == 160+40*h[3] and h[9:13] == (256,MAX_BYTES,MAX_RECORDS,1)
            and h[13] >= len(raw) and h[13] % 4096 == 0
            and h[16] in (0,1) and h[17:] == (0,0,0),
            "Typed blob ownership/header differs")
    require(h[8] <= len(raw), "Typed index exceeds blob")
    cursor = h[8]
    result = []
    previous_line = 0
    previous_raw_end = 0
    magic = b"WJACKR01" if h[2] == 1 else b"WJINGD01"
    for index in range(h[3]):
        line, offset, length, at, size = struct.unpack_from("<5Q", raw, 160+40*index)
        expected = (cursor+7)&~7
        require(previous_line < line <= h[5] and offset >= previous_raw_end
                and offset+length <= h[4] and at == expected
                and raw[cursor:at] == bytes(at-cursor)
                and 256 <= size <= length+2048 and at+size <= len(raw),
                "Typed immutable record extent/order differs")
        encoded = raw[at:at+size]
        require(encoded[:8] == magic and struct.unpack_from("<Q", encoded, 8)[0] == size
                and struct.unpack_from("<Q", encoded, 40)[0] == 0,
                "Typed result packet differs")
        result.append((line,offset,length,encoded))
        cursor = at+size
        previous_line = line
        previous_raw_end = offset+length
    require(cursor == len(raw), "Typed blob has trailing bytes")
    return h, result
