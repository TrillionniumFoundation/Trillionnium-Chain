"""Private manual submission ABI and source-bound platform composition."""
from pathlib import Path
import hashlib
import struct
from hia.platform.worker_journal_file import contract as file_contract
from hia.platform.worker_journal_lock import contract as lock_contract
from hia.platform.worker_journal_write.contract import elf

HERE = Path(__file__).resolve().parent
REQUEST = b"WPMOBJ01"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
FILE_SHA256 = "505a9683d21385e8f5a58e051e6c4c7fb91dee8bc0a2c0e365533116c3d93df6"
DIRECTORY_SHA256 = "42b5744ee378c626e8d8da92dacafc3b306ad7b0b0e75691e4bd50f6a5546a09"
ORIGINAL_SHA256 = "843b1139818ba54085c8fb8b775f05ba3a74722344f36d93b877a1f342b75b08"
PUBLIC = ("trnm_worker_private_manual_append_v1", "trnm_worker_private_owner_context_v1")
MAGIC = 0x31304d5052574e54
RESULT = struct.Struct("<16Q")
MAX_BYTES = 64 << 20


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def file_image(raw):
    require(file_contract.IMAGE_SHA256 == FILE_SHA256 and digest(raw) == FILE_SHA256,
            "Immutable journal file dependency changed")
    return file_contract.inspect_image(raw)


def offsets():
    offsets = {"wpm_file_metadata": file_contract.COMPOSITION_ENTRIES["metadata"],
               "wpm_file_close": file_contract.COMPOSITION_ENTRIES["checked_close"],
               "shared_statx_state": file_contract.RX_BYTES}
    return "".join(f".set {name},wpm_file_image+{offset}\n" for name, offset in offsets.items())


def directory_helpers():
    source = (HERE.parent / "worker_journal_lock/adapter_linux_x64.S").read_bytes()
    require(digest(source) == DIRECTORY_SHA256 == lock_contract.ASSEMBLY_SHA256,
            "Qualified raw Path/DirBuilder implementation changed")
    text = source.decode()
    begin = text.index("/* Raw Path::parent:")
    end = text.index(".org 0x1c00", begin)
    # Layout directives alone are removed. Every instruction and branch remains
    # from the immutable owner, including Some(empty) and NUL/error precedence.
    return "\n".join(line for line in text[begin:end].splitlines()
                     if not line.startswith(".org ")) + "\n"


def image_holes(raw):
    header, sections, _, _ = elf(raw)
    require(header[1] == 1, "Expected a native platform relocatable object")
    holes = []
    for name, size, start in ((".wpm_file_rx", 8192, 0), (".wpm_file_rw", 4096, 8192)):
        section = sections[name]
        require(section["bytes"] == size and section["offset"] % 8 == 0,
                "Immutable file image object extent changed")
        holes.append((section["offset"], size, start))
    return holes


DOMAIN_MESSAGES = {
    1: "manual submission requires one complete JSON line",
    2: "private manual submission journal required",
    3: "manual submission length overflow",
    4: "manual submission journal capacity",
    5: "incomplete manual submission log",
    6: "manual submission journal replaced during append",
}
STD_MESSAGES = {65536: "failed to write whole buffer", 65537: "failed to fill whole buffer",
                65538: "file name contained an unexpected NUL byte"}
