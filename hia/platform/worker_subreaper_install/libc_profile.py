"""Exact libc identities for the reviewed Linux directory-construction ABI.

These static syscall owners reproduce two separately reviewed libc contracts.
The selected contract is fixed before construction; an unknown libc is refused.
No result comparison accepts two alternative errno values.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
from pathlib import Path
import platform

PROFILES = {
    "cleanup-errno": {"mode": 0, "failed_construction_detail": 5},
    "construction-errno": {"mode": 4, "failed_construction_detail": 13},
}
REVIEWED_LIBCS = {
    "097407f53c91508039447fce0de01efeb60360abaa6508a47ec9023ff1d63514":
        ("2.39", "cleanup-errno"),
    "c66a84daaeb6dc9e981282f22685037ba36914860f749c45dff6ab4273f4ffde":
        ("2.41", "cleanup-errno"),
    "84039e504775f21108120293af37094656c586ae974c9b9b13aae26463e4a476":
        ("2.43", "construction-errno"),
}


def select_identity(identity):
    """Select an exact reviewed library, never a version range or errno set."""
    selected = REVIEWED_LIBCS.get(identity["libc_sha256"])
    if selected is None or selected[0] != identity["libc_version"]:
        raise ValueError("Unreviewed libc directory-construction profile: "
                         + identity["libc_version"] + "/" + identity["libc_sha256"])
    return {**identity, "profile": selected[1], **PROFILES[selected[1]]}


def current_profile():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("Directory-construction profile requires Linux x86-64")
    libc = ctypes.CDLL(None)

    class DlInfo(ctypes.Structure):
        _fields_ = [("name", ctypes.c_char_p), ("base", ctypes.c_void_p),
                    ("symbol", ctypes.c_char_p), ("address", ctypes.c_void_p)]

    info = DlInfo()
    libc.dladdr.argtypes = [ctypes.c_void_p, ctypes.POINTER(DlInfo)]
    libc.dladdr.restype = ctypes.c_int
    if libc.dladdr(ctypes.cast(libc.opendir, ctypes.c_void_p), ctypes.byref(info)) != 1:
        raise ValueError("Cannot identify actual libc directory constructor")
    libc.gnu_get_libc_version.restype = ctypes.c_char_p
    path = Path(os.fsdecode(info.name)).resolve(strict=True)
    raw = path.read_bytes()
    identity = {"libc_path": str(path), "libc_bytes": len(raw),
                "libc_sha256": hashlib.sha256(raw).hexdigest(),
                "libc_version": libc.gnu_get_libc_version().decode("ascii")}
    return select_identity(identity)


def require_current(expected):
    if current_profile() != expected:
        raise ValueError("Directory-construction libc identity changed")


def require_process(pid, expected):
    """Bind the complete original's actual loaded libc to the selected image."""
    require_current(expected)
    maps = Path(f"/proc/{pid}/maps").read_text().splitlines()
    selected = [row.split(maxsplit=5) for row in maps
                if row.split(maxsplit=5)[-1].endswith("/libc.so.6")]
    path = Path(expected["libc_path"])
    if not selected or any(len(row) != 6 or row[5] != str(path)
                           or int(row[4]) != path.stat().st_ino for row in selected):
        raise ValueError("Complete original loaded a different libc")
    return dict(expected)
