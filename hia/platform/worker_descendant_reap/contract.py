"""Private native reaper observation and exact callable layout."""
import hashlib
from hia.platform.worker_subreaper_install.libc_profile import current_profile

PREFIX = 16384
READER_OFFSET = 16384
SNAPSHOT_OFFSET = 65536
BORROWED_ENTRY = 176 + 0x2000
BORROWED_RELEASE = 176 + 0x2100
FILE_GUARD = 176 + 0x3000
MEMORY_BYTES = 1114112
RECORD_OFFSET = 768
RECORD_BYTES = 128
ASSEMBLY_SHA256 = "3d0dc9d525aa105780541928ec0dbd1d6a60ee35b688a6eb5048080d1f708f8f"
ADAPTER_BYTES = 12449
ADAPTER_SHA256 = "9c58241e6c50cedaa9ea27b23904759c98df3179f4266396cc3469ad682185fb"
READER_BYTES = 24942
READER_SHA256 = "e1fb21ee2ce1a0041e1bbbecd3f5d14a9171509dc16cd5a945d0599fc177da36"
IMAGE_BYTES = 193432
IMAGE_SHA256 = "504dc756947c2d8f282864dd4bd9213dba6aa5fdb7d94f2a1d05462582d57045"
IMAGE_SHA256_BY_PROFILE = {
    "cleanup-errno": IMAGE_SHA256,
    "construction-errno": "37ed457b16551ac9c110caed7514dac6fc3455dbe8714f8e6545994d7a1e48e5",
}

BUILD_INPUTS = (
    "platform/worker_descendant_reap/build.py",
    "platform/worker_descendant_reap/contract.py",
    "platform/worker_descendant_reap/abi.json",
    "platform/worker_descendant_reap/README.md",
    "platform/worker_descendant_reap/adapter_linux_x64.S",
    "platform/worker_descendant_reap/authoring/generate_emitter.py",
    "platform/worker_descendant_reap/emitter.hepta",
    "platform/worker_subreaper_install/libc_profile.py",
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def image_sha256(profile=None):
    selected = current_profile()["profile"] if profile is None else profile
    if selected not in IMAGE_SHA256_BY_PROFILE:
        raise ValueError("Unknown descendant reaper libc profile")
    return IMAGE_SHA256_BY_PROFILE[selected]


def validate_image(raw, *, profile=None):
    if (len(raw), digest(raw)) != (IMAGE_BYTES, image_sha256(profile)):
        raise ValueError("Reviewed complete descendant reaper image differs")
