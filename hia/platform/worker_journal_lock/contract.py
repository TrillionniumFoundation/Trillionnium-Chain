"""Source-owned complete Worker journal path-lock construction boundary."""
import hashlib
import struct
from hia.platform.worker_journal_file import contract as file_contract

IMAGE_BYTES = 20480
RX_BYTES = 16384
ENTRY = 232
REQUEST = b"WJLIMAGE"
MAGIC = 0x314b434f4c4a5754
SNAPSHOT_BYTES = 96
FILE_IMAGE_AT = 8192
STATX_STATE_OFFSET = 16384
FILE_IMAGE_SHA256 = "505a9683d21385e8f5a58e051e6c4c7fb91dee8bc0a2c0e365533116c3d93df6"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
IMAGE_SHA256 = "9b203eaccfdbbd4e60bca40043b0bbf5eeca68b523819c46dd5bdcd07ede79c1"
ASSEMBLY_SHA256 = "42b5744ee378c626e8d8da92dacafc3b306ad7b0b0e75691e4bd50f6a5546a09"
BODY_SHA256 = "73f9a4075ec8dbbe08cffca008e45007a537bb016098e9de6e771e951bc52115"
BODY_BYTES = 7960
ENTRIES = {"try_lock_path": ENTRY+0x800, "lock_snapshot": ENTRY+0xb00,
           "snapshot": ENTRY+0x1000, "release": ENTRY+0x1100}
FILE_ENTRIES = {name: FILE_IMAGE_AT + value for name, value in file_contract.ENTRIES.items()}
FILE_COMPOSITION_ENTRIES = {name: FILE_IMAGE_AT + value
                            for name, value in file_contract.COMPOSITION_ENTRIES.items()}
NATIVE_FILES = (
    "adapter_linux_x64.S", "authoring/generate_emitter.py",
    "authoring/path_parts_source.json", "emitter.hepta", "build.py",
    "contract.py", "abi.json", "worker_journal_lock.h", "README.md",
)
OWN_FILES = NATIVE_FILES + ("original.py", "rust_reference.rs", "observe.py",
                          "qualify.py", "verification.py")
BUILD_INPUTS = tuple("platform/worker_journal_lock/"+name for name in NATIVE_FILES) + tuple(
    "platform/worker_journal_file/"+name for name in file_contract.NATIVE_FILES
) + (
    "platform/worker_proc_identity/authoring/generate_emitter.py",
    "platform/worker_proc_identity/build.py", "platform/build.py",
    "platform/qualification_preflight.py", "platform/bench/main_build.py",
    "tests/native_support.py", "tools/toolchain.py", "toolchain.lock.json",
    "qualification/compiler-binding.json",
)
ROOT_INPUTS = file_contract.ROOT_INPUTS


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def inspect_image(raw):
    if (len(raw), digest(raw)) != (IMAGE_BYTES, IMAGE_SHA256):
        raise ValueError("Complete reviewed journal lock image differs")
    expected = (b"\x7fELF\x02\x01\x01"+bytes(9), 2, 62, 1, 0x400000+ENTRY,
                64, 0, 0, 64, 56, 3, 0, 0, 0)
    if struct.unpack_from("<16sHHIQQQIHHHHHH", raw) != expected:
        raise ValueError("Journal lock ELF header differs")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, 64+56*i) for i in range(3)]
    if segments != [
        (1, 5, 0, 0x400000, 0x400000, RX_BYTES, RX_BYTES, 4096),
        (1, 6, RX_BYTES, 0x400000+RX_BYTES, 0x400000+RX_BYTES, 4096, 4096, 4096),
        (0x6474E551, 6, 0, 0, 0, 0, 0, 16),
    ] or any(raw[RX_BYTES:]):
        raise ValueError("Journal lock image must retain distinct RX/RW pages")
    embedded = file_contract.inspect_image(raw[FILE_IMAGE_AT:])
    if digest(raw[FILE_IMAGE_AT:]) != FILE_IMAGE_SHA256:
        raise ValueError("Qualified embedded file image changed")
    if FILE_IMAGE_AT + embedded["statx_state_offset"] != STATX_STATE_OFFSET:
        raise ValueError("Following directory queries must share the file statx state")
    return {"format": "ELF64LE", "machine": "x86_64", "type": "ET_EXEC",
            "entry": 0x400000+ENTRY, "rx_bytes": RX_BYTES, "rw_bytes": 4096,
            "stack_flags": "RW", "interpreter": None, "dynamic_linker": False,
            "rwx": False, "statx_state_offset": STATX_STATE_OFFSET,
            "file_image_offset": FILE_IMAGE_AT, "file_image_sha256": FILE_IMAGE_SHA256,
            "directory_metadata_follows_symlinks": True,
            "instruction_semantics_verified_by_this_check": False}


validate_image = inspect_image
