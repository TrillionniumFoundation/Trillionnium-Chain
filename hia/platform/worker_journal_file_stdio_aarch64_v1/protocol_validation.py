"""Run the unchanged full File protocol roster with an explicit ARM syscall view.

Only Linux architecture numbers and the private filter dependency are projected.
The original modules and their globals are never modified. Every selected complete
function is read from its fixed source; all protocol outcomes and budgets remain
those of the original qualifier. These Python functions are qualification tools,
not runtime transport or File ownership implementations.
"""
from pathlib import Path
import array
import ast
import ctypes
import errno
import fcntl
import hashlib
import json
import math
import os
import platform
import select
import socket
import stat
import struct
import subprocess
import time
from types import SimpleNamespace

from hia.platform.worker_journal_file_stdio_aarch64_v1 import contract

ROOT = Path(__file__).resolve().parents[3]
SOURCES = {
    "hia/platform/worker_journal_file/original.py": {
        "bytes": 8583,
        "sha256": "f1fb76999fcd20fa294fd4b5cf12e3efc46e00a4471faade6c00d7c2ba446f5f"
    },
    "hia/platform/worker_journal_file/qualify.py": {
        "bytes": 49040,
        "sha256": "7d2853a1467af65e953ca1562aca4402a0b2b543a69abce82b1556bf40769de5"
    },
    "hia/platform/worker_journal_file/observe.py": {
        "bytes": 27004,
        "sha256": "9096bd096c5cc23f3b8728babd456944755cdfa72a3a1460309c3bb662376406"
    },
    "hia/platform/worker_journal_file/verification.py": {
        "bytes": 23989,
        "sha256": "f96a7a97c6cb3ee2559e4f5c1a4fdb595fb6d50d14f1ef80be09963108f76b2e"
    },
    "hia/platform/worker_subreaper_shared/controls.py": {
        "bytes": 16895,
        "sha256": "fe20ea7e6c63920df67b0c53b6feb5126444967d3173bd0dea79d064743e6231"
    }
}


def _fixed(name):
    path = ROOT / name
    before = path.stat()
    if path.resolve(strict=True) != path or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Noncanonical original protocol source: " + name)
    raw = path.read_bytes()
    after = path.stat()
    if (len(raw) != SOURCES[name]["bytes"] or hashlib.sha256(raw).hexdigest() != SOURCES[name]["sha256"]
            or any(getattr(before, key) != getattr(after, key) for key in
                   ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns"))):
        raise ValueError("Complete original protocol source differs: " + name)
    return raw


def _blocks(raw, names):
    text = raw.decode()
    tree = ast.parse(text)
    answer = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            selected = node.name
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            selected = node.targets[0].id
        else:
            continue
        if selected in names:
            if selected in answer:
                raise ValueError("Duplicate original definition: " + selected)
            answer[selected] = ast.get_source_segment(text, node) + "\n"
    if set(answer) != set(names):
        raise ValueError("Incomplete original function and constant roster")
    return answer


def _replace(text, before, after):
    if text.count(before) != 1 or after in text:
        raise ValueError("Ambiguous architecture projection")
    result = text.replace(before, after)
    if result.replace(after, before) != text:
        raise ValueError("Incomplete architecture inverse")
    return result


def original_protocol_interface():
    if platform.system() != "Linux" or platform.machine() != "aarch64":
        raise ValueError("Actual Linux AArch64 protocol qualification required")
    raw = {name: _fixed(name) for name in SOURCES}
    old = "hia/platform/worker_journal_file/"
    functions = _blocks(raw[old + "original.py"], ("require", "digest", "identity", "save", "execute"))
    qualifier = _blocks(raw[old + "qualify.py"],
        ("CLOSED_STDIO", "PROTOCOLS", "protocol_spec", "protocol_fixture", "protocol_output",
         "verify_notification", "kernel_stdout_sink", "protocol_projection", "run_protocols", "verify_protocols"))
    observer = _blocks(raw[old + "observe.py"], ("TRANSPORT_NOTIFICATIONS", "notify_transport"))
    verifier = _blocks(raw[old + "verification.py"], ("command",))
    filters = _blocks(raw["hia/platform/worker_subreaper_shared/controls.py"],
                      ("Filter", "Program", "install_filter"))
    namespace = {"Path": Path, "array": array, "ctypes": ctypes, "errno": errno, "fcntl": fcntl,
                 "hashlib": hashlib, "json": json, "math": math, "os": os, "select": select,
                 "socket": socket, "stat": stat, "struct": struct, "subprocess": subprocess,
                 "time": time, "ROOT": ROOT, "contract": contract,
                 "__name__": __name__ + "._original_private_scope"}
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    libc.prctl.restype = ctypes.c_int
    namespace["LIBC"] = libc
    for name in ("require", "digest", "identity", "save", "execute"):
        exec(compile(functions[name], old + "original.py::" + name, "exec"), namespace)
    for name in ("Filter", "Program"):
        exec(compile(filters[name], "worker_subreaper_shared/controls.py::" + name, "exec"), namespace)
    projected_filter = _replace(filters["install_filter"], "LIBC.syscall(317,1,flags,ctypes.byref(program))",
                                 "LIBC.syscall(277,1,flags,ctypes.byref(program))")
    exec(compile(projected_filter, "private-aarch64-install-filter", "exec"), namespace)
    notification = observer["notify_transport"]
    dependency = "    from hia.platform.worker_subreaper_shared.controls import install_filter\n"
    if notification.count(dependency) != 1:
        raise ValueError("The original explicit filter import differs")
    notification = notification.replace(dependency, "    install_filter = _private_arm_install_filter\n")
    namespace["_private_arm_install_filter"] = namespace["install_filter"]
    number_before = "(1, 1) if name.startswith('stdout') else (0, 0)"
    number_after = "(64, 1) if name.startswith('stdout') else (63, 0)"
    notification = _replace(notification, number_before, number_after)
    notification = _replace(notification, "arch == 0xc000003e", "arch == 0xc00000b7")
    verification = _replace(qualifier["verify_notification"], number_before, number_after)
    verification = _replace(verification, "arch == 0xc000003e", "arch == 0xc00000b7")
    exec(compile(observer["TRANSPORT_NOTIFICATIONS"], old + "observe.py::TRANSPORT_NOTIFICATIONS", "exec"), namespace)
    exec(compile(notification, "private-aarch64-notify-transport", "exec"), namespace)
    exec(compile(verifier["command"], old + "verification.py::command", "exec"), namespace)
    namespace["verification"] = SimpleNamespace(command=namespace["command"])
    for name in ("CLOSED_STDIO", "PROTOCOLS", "protocol_spec", "protocol_fixture", "protocol_output",
                 "verify_notification", "kernel_stdout_sink", "protocol_projection", "run_protocols", "verify_protocols"):
        block = verification if name == "verify_notification" else qualifier[name]
        exec(compile(block, old + "qualify.py::" + name, "exec"), namespace)
    if len(namespace["PROTOCOLS"]) != 35 or len(namespace["TRANSPORT_NOTIFICATIONS"]) != 6 or len(namespace["CLOSED_STDIO"]) != 8:
        raise ValueError("Complete original 35/6/8 protocol roster differs")
    inverse = {"install_filter": {"before": filters["install_filter"], "after": projected_filter},
               "notify_transport": {"before": observer["notify_transport"], "after": notification},
               "verify_notification": {"before": qualifier["verify_notification"], "after": verification}}
    for name in SOURCES:
        if _fixed(name) != raw[name]:
            raise ValueError("Original input changed while constructing the ARM view")
    return SimpleNamespace(**{key: namespace[key] for key in
        ("PROTOCOLS", "CLOSED_STDIO", "TRANSPORT_NOTIFICATIONS", "run_protocols", "verify_protocols",
         "verify_notification", "protocol_spec", "protocol_fixture", "protocol_output", "command")},
        original_source_pins=dict(SOURCES), complete_architecture_inverses=inverse,
        original_outcomes_and_budgets_unchanged=True, original_module_globals_modified=False)
