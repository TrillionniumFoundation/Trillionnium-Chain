"""Source-bound append owner: real HIA admission and complete native I/O."""
from pathlib import Path
import hashlib
import struct
from hia.platform.worker_journal_read import contract as reader_contract
from hia.platform.worker_journal_lock import contract as lock_contract

HERE = Path(__file__).resolve().parent
REQUEST = b"WJAPIMG1"
READER_SHA256 = "32030a2cd758efcce065662e94135f460c1c8ccfa7ac04f62fe371e29ffb95df"
DIRECTORY_SOURCE_SHA256 = "42b5744ee378c626e8d8da92dacafc3b306ad7b0b0e75691e4bd50f6a5546a09"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
MAGIC = int.from_bytes(b"WJAPP01\0", "little")
NORMAL_MAGIC = int.from_bytes(b"WJAPN01\0", "little")
RESULT_BYTES = 64
HEADER = struct.Struct("<4Q")
RESPONSE = struct.Struct("<10Q")
MAX_BYTES = 64 << 20
MAX_RECORDS = 100000

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def reader(raw):
    require(reader_contract.IMAGE_SHA256 == READER_SHA256,
            "Reader changed; append needs fresh independent qualification")
    require(digest(raw) == READER_SHA256, "Actual reader product differs")
    return reader_contract.inspect_image(raw)

def offsets():
    entries = {
        "wja_file_open": reader_contract.FILE_ENTRIES["open"],
        "wja_file_lock": reader_contract.FILE_ENTRIES["lock_for_io"],
        "wja_file_check": reader_contract.FILE_ENTRIES["check_named"],
        "wja_file_release": reader_contract.FILE_ENTRIES["release"],
        "wja_read_locked": reader_contract.ENTRIES["read_locked"],
        "wja_reader_view": reader_contract.ENTRIES["view"],
        "wja_reader_release": reader_contract.ENTRIES["release"],
        "wja_file_close": reader_contract.FILE_COMPOSITION_ENTRIES["checked_close"],
        "wja_file_init": reader_contract.FILE_COMPOSITION_ENTRIES["ordinary_init"],
        "wja_file_stdin": reader_contract.FILE_COMPOSITION_ENTRIES["ordinary_stdin_read"],
        "wja_file_stdout": reader_contract.FILE_COMPOSITION_ENTRIES["ordinary_stdout_write"],
        "shared_statx_state": reader_contract.RX_BYTES,
    }
    return "".join(f".set {name},wja_reader_image+{offset}\n" for name, offset in entries.items())

def directory_helpers():
    source = (HERE.parent / "worker_journal_lock/adapter_linux_x64.S").read_bytes()
    require(digest(source) == DIRECTORY_SOURCE_SHA256 == lock_contract.ASSEMBLY_SHA256,
            "Qualified directory implementation changed")
    text = source.decode()
    begin = text.index("/* Raw Path::parent:")
    end = text.index(".org 0x1c00", begin)
    block = text[begin:end]
    # Only authoring layout directives are removed; instructions, labels,
    # constants and control flow are copied verbatim from the qualified owner.
    return "\n".join(line for line in block.splitlines()
                     if not line.startswith(".org ")) + "\n"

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
        answer[name] = {"type": row[1], "flags": row[2], "address": row[3], "offset": row[4],
                        "bytes": row[5], "align": row[8]}
    return answer

def reader_holes(raw):
    rows = sections(raw)
    result = []
    for name, size, start in ((".wja_read_rx", reader_contract.RX_BYTES, 0),
                              (".wja_read_rw", 4096, reader_contract.RX_BYTES)):
        section = rows[name]
        require(section["bytes"] == size and section["offset"] % 8 == 0,
                "Embedded reader extent/alignment changed")
        result.append((section["offset"], size, start))
    return result
