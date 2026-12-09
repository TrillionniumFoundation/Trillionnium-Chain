"""Select the exact prior SHA compressor, preserving its complete function.

The old complete function remains in the current production source as the
fallback for short buffers or wide state words. This component deliberately
uses it for every context to fit the unchanged 1 MiB owner image cap. Its
full-memory/trap contract is qualified against both the current production
compressor and the exact previous bytes in Direct and Selfhost.
"""
from __future__ import annotations
import hashlib

CURRENT_SHA256 = "38cbf4f5ea3b4e32515c7164b9a4046a4bc90737bb4ae5369564891f184c20dd"
ORIGINAL_SHA256 = "2a5e99e2bd678db29b5879826fa20ee0214e7a3a48c0f40c7185f8ddff45eeed"


def compact_compressor(current: bytes) -> tuple[bytes, dict]:
    if hashlib.sha256(current).hexdigest() != CURRENT_SHA256:
        raise ValueError("Current production SHA compressor bytes changed")
    marker=b"block b0("
    if current.count(marker)!=1:
        raise ValueError("Exact original SHA function boundary is ambiguous")
    original=(b"fn tr_sha_compress(v0:mutbuf) -> (u64) effects(read,write,trap) entry(b0)\n"
              + current[current.index(marker):])
    if hashlib.sha256(original).hexdigest()!=ORIGINAL_SHA256:
        raise ValueError("Complete prior SHA compressor differs")
    def identity(raw):
        return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    return original,{
        "function":"tr_sha_compress","before":identity(current),"after":identity(original),
        "complete_original_function":True,"original_fallback_blocks_changed":False,
        "selection":"complete prior compressor for every private context",
        "short_buffer_and_wide_state_paths_unchanged":True,
        "complete_scratch_and_trap_equivalence_requires_native_qualification":True,
        "capacity_limit_changed":False}
