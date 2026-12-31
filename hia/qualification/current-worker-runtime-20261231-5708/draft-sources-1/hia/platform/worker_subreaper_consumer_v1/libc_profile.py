"""Exact reviewed-identity candidate boundary for the new ordinary consumer.

Only complete current libc and loader bytes are admitted for this namespace's
own ABI qualification. An identity check alone is never a qualification PASS.
The old shared selector and its original allowlist remain unchanged.
"""
import ctypes
import os
from pathlib import Path
import platform
from hia.platform.worker_subreaper_consumer_v1 import provenance

EXPECTED = {
    "libc_bytes":2190608,
    "libc_sha256":"74e5624e4c170ab0583b76f7dd2ccbb84a97abdfbb3aeccd8b20780d2fcbfbfa",
    "libc_version":"2.43",
}
LOADER = {
    "bytes":254864,
    "sha256":"762c680e5d2f5c391602b431e5b6c5ee79ee360bf98b86fdc72863da6e98e0dc",
}
PROFILE = "construction-errno"


def current():
    if (platform.system(),platform.machine()) != ("Linux","x86_64"):
        raise ValueError("Ordinary subreaper requires actual Linux x86-64")
    library = ctypes.CDLL(None)
    class Info(ctypes.Structure):
        _fields_ = [("name",ctypes.c_char_p),("base",ctypes.c_void_p),
                    ("symbol",ctypes.c_char_p),("address",ctypes.c_void_p)]
    info = Info()
    library.dladdr.argtypes = [ctypes.c_void_p,ctypes.POINTER(Info)]
    library.dladdr.restype = ctypes.c_int
    address = ctypes.cast(library.opendir,ctypes.c_void_p).value
    if library.dladdr(address,ctypes.byref(info)) != 1 or not info.name:
        raise ValueError("Cannot identify actual directory-construction library")
    library.gnu_get_libc_version.restype = ctypes.c_char_p
    path = Path(os.fsdecode(info.name)).resolve(strict=True)
    observed = provenance.pin(path)
    identity = {"libc_bytes":observed["bytes"],"libc_sha256":observed["sha256"],
                "libc_version":library.gnu_get_libc_version().decode("ascii")}
    if identity != EXPECTED:
        raise ValueError("Unreviewed ordinary-consumer libc identity: "+repr(identity))
    maps = Path("/proc/self/maps").read_text().splitlines()
    matched = []
    loaders = set()
    for line in maps:
        fields = line.split(maxsplit=5)
        start,end = (int(value,16) for value in fields[0].split("-"))
        if start <= address < end:
            device = tuple(int(value,16) for value in fields[3].split(":"))
            state = observed["state"]
            if (device,int(fields[4])) != ((os.major(state["st_dev"]),os.minor(state["st_dev"])),state["st_ino"]):
                raise ValueError("Loaded libc mapping inode differs from held file")
            matched.append(line)
        if len(fields) == 6 and fields[5].endswith("/ld-linux-x86-64.so.2"):
            loaders.add(fields[5])
    if len(matched) != 1 or len(loaders) != 1:
        raise ValueError("Ambiguous actual libc/loader mappings")
    loader_path = Path(next(iter(loaders))).resolve(strict=True)
    loader = provenance.pin(loader_path)
    if {key:loader[key] for key in LOADER} != LOADER:
        raise ValueError("Unreviewed ordinary-consumer loader bytes")
    if provenance.pin(path) != observed:
        raise ValueError("Loaded libc physical identity changed")
    return {**identity,"libc_path":str(path),"profile":PROFILE,
            "libc_identity":observed,"loaded_symbol_map":matched[0],
            "loader_path":str(loader_path),"loader_identity":loader}


def require_current(expected):
    if current() != expected:
        raise ValueError("Ordinary-consumer actual libc physical interval changed")

