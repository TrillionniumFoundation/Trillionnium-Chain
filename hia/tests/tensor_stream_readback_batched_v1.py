"""Exact standalone tensor-stream byte batching successor; original retained."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from hia.tests import tensor_stream_readback_composed_v2 as previous

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hia/src/data_availability/cell_tensor_stream_readback_batched_v1.hepta"
TAIL = Path(__file__).with_name("fixtures") / "cell_tensor_stream_readback_batched_v1_tail.hepta.txt"
MARKER = b"block b16(v111:readbuf,v112:u64,v113:u64,v114:mutbuf,b16_limit:u64)\n"
PRIOR_TAIL_SHA = "83c9235269b8d887942ee9e537f8c1998b04ced5b995e69f15ed886bc6b1242d"
TAIL_SHA = "4ef5489c33259a93d376ab725c79d840f521fde24245fda428c489c58853c5ef"
SOURCE_SHA = "aaa61590b4a2265c89b17a641c1c2816cdeddb8b722518eed99a5453c5c9c5c7"

def derive():
    old = previous.derive()
    if previous.bound(previous.SOURCE, previous.COMPOSED_SHA) != old:
        raise ValueError("Historical exact standalone source mismatch")
    at = old.rfind(MARKER)
    if at < 0 or previous.identity(old[at:])["sha256"] != PRIOR_TAIL_SHA:
        raise ValueError("Exact original staging-loop boundary changed")
    tail = previous.bound(TAIL, TAIL_SHA)
    prior_header = b"trnm_cell_tensor_stream_readback_v1\n"
    new_header = b"trnm_cell_tensor_stream_readback_batched_v1\n"
    prefix = old[:at]
    if prefix.count(prior_header) != 1:
        raise ValueError("Original header boundary ambiguous")
    candidate = prefix.replace(prior_header,new_header,1) + tail
    if previous.identity(candidate)["sha256"] != SOURCE_SHA:
        raise ValueError("Exact new batched staging source mismatch")
    return candidate

def verify_batched():
    historic = previous.verify_composed()
    expected = derive()
    if previous.bound(SOURCE,SOURCE_SHA) != expected:
        raise ValueError("Batched standalone source is not exact derived candidate")
    from hia.tools.toolchain import checked_source
    checked, raw, _, _, inputs = checked_source(SOURCE)
    if raw != expected or [path for path,_ in inputs] != [SOURCE,previous.MANIFEST]:
        raise ValueError("Batched standalone Core or include scope differs")
    return {"schema":"trnm.m09.tensor-stream-batched-staging-isolated.v1",
            "previous":historic,"candidate":previous.identity(raw),
            "batched_core_sha256":checked.sha256,"previous_staging_tail_sha256":PRIOR_TAIL_SHA,
            "current_staging_tail_sha256":TAIL_SHA,
            "compression_rounds_init_final_and_preflight_byte_identical":True,
            "global_registry_changed":False,"shared_sha_source_changed":False,
            "ordinary_caller_added":False,"production_activation":False}
