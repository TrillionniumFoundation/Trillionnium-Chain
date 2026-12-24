"""Exact staging-copy-only successor using admitted Core buffer.copy_range."""
from __future__ import annotations
from pathlib import Path
from hia.tests import tensor_stream_readback_batched_v1 as previous
from hia.tests.tensor_stream_readback_composed_v2 import bound, identity

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/"hia/src/data_availability/cell_tensor_stream_readback_bulk_v2.hepta"
FRAGMENT=Path(__file__).with_name("fixtures")/"cell_tensor_stream_readback_bulk_v2_copy.hepta.txt"
START=b'  ext_zero:u64 = const() {"value":0}\n'
END=b"block batch_publish("
OLD_FRAGMENT_SHA="ee16a51972eff48c93a69aefd21802da894bc14dd77e7d59df80bc2217e7e88b"
COPY_FRAGMENT_SHA="ed62dd9962d6b8c9ccaafb31b73f06a7aa6d3aa65fdf80c33f0d92136112940e"
SOURCE_SHA="0fcaaf2d97238178d86fa9e37cae18a4ef8857c6eefc20793598a618e4461c52"

def derive():
    old=previous.derive()
    if bound(previous.SOURCE,previous.SOURCE_SHA)!=old:
        raise ValueError("Retained batched source mismatch")
    at=old.index(START,old.index(b"block batch_extent("))
    end=old.index(END,at)
    if identity(old[at:end])["sha256"]!=OLD_FRAGMENT_SHA:
        raise ValueError("Retained byte copy loop boundary changed")
    frag=bound(FRAGMENT,COPY_FRAGMENT_SHA)
    prior_header=b"trnm_cell_tensor_stream_readback_batched_v1\n"
    next_header=b"trnm_cell_tensor_stream_readback_bulk_v2\n"
    prefix=old[:at]
    if prefix.count(prior_header)!=1:
        raise ValueError("Retained source name differs")
    raw=prefix.replace(prior_header,next_header,1)+frag+old[end:]
    if identity(raw)["sha256"]!=SOURCE_SHA:
        raise ValueError("Bulk staging source differs")
    return raw

def verify_bulk():
    prior=previous.verify_batched()
    expected=derive()
    if bound(SOURCE,SOURCE_SHA)!=expected:
        raise ValueError("Bulk staging source differs from exact derivation")
    from hia.tools.toolchain import checked_source
    from hia.tests.tensor_stream_readback_composed_v2 import MANIFEST
    checked,raw,_,_,inputs=checked_source(SOURCE)
    if raw!=expected or [path for path,_ in inputs]!=[SOURCE,MANIFEST]:
        raise ValueError("Bulk standalone Core or include scope differs")
    return {"schema":"trnm.m09.tensor-stream-bulk-staging-copy.v2",
            "previous_batched":prior,"candidate":identity(raw),
            "bulk_core_sha256":checked.sha256,"previous_copy_loop_sha256":OLD_FRAGMENT_SHA,
            "current_bulk_copy_fragment_sha256":COPY_FRAGMENT_SHA,
            "only_reviewed_copy_range_substitution":True,
            "entry_preflight_compression_rounds_init_final_counters_byte_identical":True,
            "global_registry_changed":False,"shared_sha_source_changed":False,
            "ordinary_caller_added":False,"production_activation":False}
