"""Exact integer timeval observations from one owned Linux wait4.

This module never launches, signals or discovers processes. It polls only the
positive PID already owned by its caller. Its narrow Linux/glibc LP64 ABI must
be checked before any collection. Host/libc provenance is not authenticated.
"""
from __future__ import annotations

import ctypes
import errno
import os
import re
import sys
import time

ABI = "trnm-linux-glibc-lp64-rusage-v1"
SCHEMA = "trnm-owned-caller-wait4-timeval-v1"
U64_MAX = 2**64 - 1
EXTRA_FIELDS = (
    "ru_maxrss", "ru_ixrss", "ru_idrss", "ru_isrss", "ru_minflt", "ru_majflt",
    "ru_nswap", "ru_inblock", "ru_oublock", "ru_msgsnd", "ru_msgrcv",
    "ru_nsignals", "ru_nvcsw", "ru_nivcsw",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value, low, high):
    return type(value) is int and low <= value <= high


class _Timeval(ctypes.Structure):
    _fields_ = (("tv_sec", ctypes.c_long), ("tv_usec", ctypes.c_long))


class _Rusage(ctypes.Structure):
    _fields_ = (("ru_utime", _Timeval), ("ru_stime", _Timeval)) + tuple(
        (field, ctypes.c_long) for field in EXTRA_FIELDS
    )


def _layout():
    return dict(
        c_int_bytes=ctypes.sizeof(ctypes.c_int),
        c_long_bytes=ctypes.sizeof(ctypes.c_long),
        pointer_bytes=ctypes.sizeof(ctypes.c_void_p),
        timeval_bytes=ctypes.sizeof(_Timeval),
        rusage_bytes=ctypes.sizeof(_Rusage),
        timeval_offsets={field: getattr(_Timeval, field).offset for field in ("tv_sec", "tv_usec")},
        rusage_offsets={field: getattr(_Rusage, field).offset
                        for field in ("ru_utime", "ru_stime", *EXTRA_FIELDS)},
    )


EXPECTED_LAYOUT = dict(
    c_int_bytes=4, c_long_bytes=8, pointer_bytes=8, timeval_bytes=16, rusage_bytes=144,
    timeval_offsets=dict(tv_sec=0, tv_usec=8),
    rusage_offsets={field: offset for field, offset in
                   zip(("ru_utime", "ru_stime", *EXTRA_FIELDS), (0, 16, *range(32, 144, 8)))},
)


def validate_abi(record):
    require(type(record) is dict and set(record) == {
        "schema", "system", "machine", "byteorder", "glibc_version", "layout"},
        "raw wait4 ABI fields differ")
    require(record["schema"] == ABI and record["system"] == "linux"
            and record["machine"] == "x86_64"
            and record["byteorder"] == "little", "unsupported raw wait4 ABI")
    version = record["glibc_version"]
    require(type(version) is str and re.fullmatch(r"[0-9]{1,3}[.][0-9]{1,3}(?:[.][0-9]{1,3})?", version),
            "raw wait4 requires an explicit glibc version")
    require(record["layout"] == EXPECTED_LAYOUT, "raw wait4 layout differs")
    # Equality alone would accept True == 1 in supplied JSON.
    def integers(value):
        if type(value) is dict:
            return all(type(key) is str and integers(item) for key, item in value.items())
        return type(value) is int
    require(integers(record["layout"]), "raw wait4 layout integers differ")
    return record


def runtime_abi():
    require(sys.platform == "linux" and sys.byteorder == "little"
            and os.uname().machine == "x86_64"
            and _layout() == EXPECTED_LAYOUT, "unsupported raw wait4 runtime ABI")
    library = ctypes.CDLL(None, use_errno=True)
    version = library.gnu_get_libc_version
    version.argtypes = []
    version.restype = ctypes.c_char_p
    raw = version()
    require(type(raw) is bytes and 0 < len(raw) <= 16, "glibc version unavailable")
    record = dict(schema=ABI, system=sys.platform, machine=os.uname().machine,
                  byteorder=sys.byteorder, glibc_version=raw.decode("ascii"), layout=_layout())
    return validate_abi(record)


def cpu_ns(record):
    require(type(record) is dict and set(record) == {
        "schema", "abi", "requested_pid", "returned_pid", "options", "status",
        "observed_monotonic_ns", "user", "system", "rusage_wire_hex"}, "raw wait4 record fields differ")
    require(record["schema"] == SCHEMA, "raw wait4 schema differs")
    validate_abi(record["abi"])
    require(integer(record["requested_pid"], 1, 2**31 - 1)
            and type(record["returned_pid"]) is int
            and record["returned_pid"] == record["requested_pid"]
            and type(record["options"]) is int and record["options"] == os.WNOHANG
            and integer(record["status"], 0, 65535)
            and integer(record["observed_monotonic_ns"], 1, 2**64 - 1),
            "raw wait4 ownership/status differs")
    require(os.WIFEXITED(record["status"]) or os.WIFSIGNALED(record["status"]),
            "raw wait4 observation is not terminal")
    wire = record["rusage_wire_hex"]
    require(type(wire) is str and len(wire) == 288
            and all(char in "0123456789abcdef" for char in wire), "raw wait4 wire differs")
    raw = bytes.fromhex(wire)
    total = 0
    for name, offset in (("user", 0), ("system", 16)):
        value = record[name]
        require(type(value) is dict and set(value) == {"seconds", "microseconds"}
                and integer(value["seconds"], 0, U64_MAX // 1_000_000_000)
                and integer(value["microseconds"], 0, 999_999), "raw timeval is not normalized")
        require(value["seconds"] == int.from_bytes(raw[offset:offset + 8], "little", signed=True)
                and value["microseconds"] == int.from_bytes(raw[offset + 8:offset + 16], "little", signed=True),
                "raw wait4 timeval differs from returned wire")
        part = value["seconds"] * 1_000_000_000 + value["microseconds"] * 1_000
        require(part <= U64_MAX - total, "raw timeval CPU overflows uint64")
        total += part
    return total


class OwnedWait4:
    def __init__(self, expected_abi):
        self.abi = runtime_abi()
        require(self.abi == expected_abi, "raw wait4 runtime differs from frozen ABI")
        self.library = ctypes.CDLL(None, use_errno=True)
        self.function = self.library.wait4
        self.function.argtypes = [
            ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.POINTER(_Rusage)]
        self.function.restype = ctypes.c_int

    def poll(self, pid):
        require(integer(pid, 1, 2**31 - 1), "positive owned wait4 PID required")
        status = ctypes.c_int()
        usage = _Rusage()
        ctypes.set_errno(0)
        returned = self.function(pid, ctypes.byref(status), os.WNOHANG, ctypes.byref(usage))
        if returned < 0:
            error = ctypes.get_errno()
            if error == errno.EINTR:
                # Return control to the original caller's deadline/cleanup loop.
                return 0, None, None
            raise OSError(error, os.strerror(error))
        if returned == 0:
            return 0, None, None
        require(returned == pid, "raw wait4 returned an unexpected child")
        record = dict(
            schema=SCHEMA, abi=self.abi, requested_pid=pid, returned_pid=returned,
            options=os.WNOHANG, status=status.value, observed_monotonic_ns=time.monotonic_ns(),
            rusage_wire_hex=ctypes.string_at(ctypes.byref(usage), ctypes.sizeof(usage)).hex(),
            user=dict(seconds=usage.ru_utime.tv_sec, microseconds=usage.ru_utime.tv_usec),
            system=dict(seconds=usage.ru_stime.tv_sec, microseconds=usage.ru_stime.tv_usec))
        cpu_ns(record)
        return returned, status.value, record
