"""Exact immutable native pipe owner ABI and original helper source fence."""
import hashlib

IMAGE_BYTES = 8192
IMAGE_SHA256 = '7de9e319232bee5e08fff2c22f5c394dc2c3886fdf73165b1b73e8ca0f70fc53'
ASSEMBLY_SHA256 = 'f8fb1ac7426474b41c37ba5beb49476507a8100d6e5ff4c0c84738d1f096331f'
BODY_SHA256 = '41308af9c4f64569c45ae9aeff3aeee8bfc4cecb639a6cc03ce1af89d9bedf86'
BODY_BYTES = 4497
MEMORY_BYTES = 16781312
OUTPUT_LIMIT = 8388608
REQUEST = b"WPIPIMG1"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
EMITTER_OBJECT_SHA256 = '558df24c53ba80e38948ba4cfdb6f3feaa0d6bcc33f14afe1647964e86fef987'
EMITTER_SHARED_SHA256 = '0cf005bd84b0fceae8c5828756d9c6501ca796cd1288b2409edbbce427659d4c'
EMITTER_WIRE_SHA256 = '5d596d7fe25a48693a881321c88f64d6462684bf49d5113ec9990d45cea87d85'
ENTRIES = {"adopt": 176+0x400, "nonblocking": 176+0x600,
           "prepare": 176+0x700, "step": 176+0x900, "both": 176+0xc00,
           "view": 176+0xd00, "snapshot": 176+0xe00, "release": 176+0xf00}
BUILD_INPUTS = tuple("platform/worker_pipe_drain/" + name for name in (
    "adapter_linux_x64.S", "authoring/generate_emitter.py", "emitter.hepta",
    "build.py", "contract.py", "abi.json", "worker_pipe_drain.h", "README.md")) + (
    "platform/worker_proc_identity/authoring/generate_emitter.py",
    "platform/worker_proc_identity/build.py", "platform/build.py",
    "platform/bench/main_build.py", "tests/native_support.py", "tools/toolchain.py",
    "toolchain.lock.json", "qualification/compiler-binding.json",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_image(raw):
    if (len(raw), digest(raw)) != (IMAGE_BYTES, IMAGE_SHA256):
        raise ValueError("Complete native Worker pipe owner differs")

EMITTER_CORE_SHA256 = 'c8d6fbb02891b72f3dc0d90b9dd82953346a76a5f8a529718ff7e9ef2ed8e4dc'
EMITTER_DOCUMENT_SHA256 = 'c857c7aea9a8c8604f3313d4a12b9a6971bcd81bf0a5d1e6e4d266f7e45fb14f'
