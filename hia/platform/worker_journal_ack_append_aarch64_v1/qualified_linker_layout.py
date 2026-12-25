"""Bind the separately qualified near-Reader linker layout.

The six original objects and their native qualification remain unchanged.
This module checks the complete old/new script inverse, the actual 52-command
layout qualification, and the real two-MiB old/new link-and-execute fixture.
"""
from pathlib import Path
import json
import struct

from . import static_binding as binding

SCRIPT_NAME = "hia/platform/worker_journal_ack_append_aarch64_v1/owner_sections.ld"
ORIGINAL_NATIVE = {"bytes":238874,"sha256":"d6e0fbd192fe6008d430c2d2ed25bd746a919ed59b8e24356483f91f677ff57c"}
ORIGINAL_SCRIPT = {"bytes":492,"sha256":"a348de815a7a287a3064edb04be05dbbc91d015af95c338b259357c178e4c4b7"}
CURRENT_SCRIPT = {"bytes":893,"sha256":"eec0ca9548584ab91b14a32f9c170ba42d634fcf7ecb67856ee0b67e7e25a2b9"}
LAYOUT_NATIVE = {"bytes": 242175, "sha256": "4887fcc8d003c5b06e0e5c5f33a1b543ddeb5bf128732f7753a571d62123b87f"}
DISTANCE_NATIVE = {"bytes": 14596, "sha256": "bd63d6858c9e99117060ce74d798b5ff1e066a03338205e2a515a1b354fcb641"}
ORIGINAL_SCRIPT_BYTES = bytes.fromhex(
    "2f2a205072657365727665207175616c6966696564207265616465722f66696c65205249502d72656c617469766520636f646520616e64207368617265642073746174652e202a2f0a53454354494f4e530a7b0a20202e776a615f726561645f727820414c49474e2830783130303029203a207b204b454550282a282e776a615f726561645f72782929207d0a20202e776a615f726561645f727720414c49474e2830783130303029203a207b204b454550282a282e776a615f726561645f72772929207d0a20204153534552542853495a454f46282e776a615f726561645f727829203d3d2035373334342c20227175616c69666965642072656164657220525820657874656e74206368616e67656422290a20204153534552542853495a454f46282e776a615f726561645f727729203d3d20343039362c20227175616c69666965642072656164657220525720657874656e74206368616e67656422290a20204153534552542841444452282e776a615f726561645f727729203d3d2041444452282e776a615f726561645f727829202b2035373334342c0a202020202020202020227175616c6966696564207265616465722072656c6174697665205257206c6f636174696f6e206368616e67656422290a7d0a494e53455254204146544552202e646174613b0a"
)
SCRIPT_EDITS = [
    {
        "before": "  .wja_read_rx ALIGN(0x1000) : { KEEP(*(.wja_read_rx)) }",
        "after": "  .wja_append_rx ALIGN(0x1000) :\n  {\n    KEEP(*:append-shared.o(.text))\n    KEEP(*append-shared.o(.text))\n  }\n  .wja_read_rx ALIGN(0x1000) : { KEEP(*(.wja_read_rx)) }"
    },
    {
        "before": "  ASSERT(SIZEOF(.wja_read_rx) == 57344, \"qualified reader RX extent changed\")",
        "after": "  ASSERT(SIZEOF(.wja_append_rx) == 2936, \"qualified append RX extent changed\")\n  ASSERT(ADDR(.wja_read_rw) >= ADDR(.wja_append_rx) + 0xa88 &&\n         ADDR(.wja_read_rw) - (ADDR(.wja_append_rx) + 0xa88) < 0x100000,\n         \"qualified append ADR state displacement exceeds its exact range\")\n  ASSERT(SIZEOF(.wja_read_rx) == 57344, \"qualified reader RX extent changed\")"
    }
]
need, identity, read, fixed, ref = binding.need, binding.ident, binding.read, binding.fixed, binding.ref
elf, section = binding.elf, binding.section

def qualified_script(raw):
    need(identity(raw) == CURRENT_SCRIPT, "exact qualified near-Reader script")
    restored = raw
    for edit in reversed(SCRIPT_EDITS):
        old, new = edit["before"].encode(), edit["after"].encode()
        need(restored.count(new) == 1, "unique complete linker inverse span")
        restored = restored.replace(new, old, 1)
    need(restored == ORIGINAL_SCRIPT_BYTES and identity(restored) == ORIGINAL_SCRIPT,
         "complete actual original script restored")
    forward = restored
    for edit in SCRIPT_EDITS:
        old, new = edit["before"].encode(), edit["after"].encode()
        need(forward.count(old) == 1, "unique complete linker forward span")
        forward = forward.replace(old, new, 1)
    need(forward == raw, "complete linker forward bytes")
    return restored

def bind_append_reader_layout(path):
 raw=read(path)[0];parts=elf.elf_parts(raw)
 ai,append=section(parts,".wja_append_rx");_,rx=section(parts,".wja_read_rx");_,rw=section(parts,".wja_read_rw")
 entry=elf.unique_symbol(parts,"trnm_worker_journal_append_v1")
 need(append[2]==6 and append[5]==2936 and append[3]%4096==0 and entry["index"]==ai and entry["value"]==append[3],"complete unchanged append text in owned RX section")
 address=append[3]+0xa88;delta=rw[3]-address
 need(0<=delta<(1<<20) and rx[3]>=append[3]+append[5] and rw[3]==rx[3]+57344,"original ADR and unchanged Reader/cache geometry")
 header=parts["header"];loads=[struct.unpack_from("<IIQQQQQQ",raw,header[4]+i*56) for i in range(header[9])]
 owners=[p for p in loads if p[0]==1 and p[3]<=append[3] and append[3]+append[5]<=p[3]+p[6]]
 need(len(owners)==1 and owners[0][1]==5 and append[4]-owners[0][2]==append[3]-owners[0][3],"one exact non-writable executable append LOAD")
 elf.virtual(raw,parts,append[3],append[5],True)
 return {"append_section":".wja_append_rx","append_address":append[3],"append_text_bytes":2936,"original_adr_offset":0xa88,"reader_rw_address":rw[3],"actual_adr_displacement":delta,"one_rx_load":True,"instruction_objects_unchanged":True}

def _commands(report, expected):
    rows = report["commands"]
    need(len(rows) == len(expected)
         and [row["exit_code"] for row in rows] == expected
         and all(row["timed_out"] is False and row.get("launch_error") is None
                 for row in rows), "complete actual layout command outcomes")
    for row in rows:
        fixed(row["stdout"])
        fixed(row["stderr"])

def _inspection(reference, objects, image, layout_key):
    observed = json.loads(fixed(reference))
    raw = fixed(observed["artifact"])
    path = Path(observed["artifact"]["path"])
    layout = bind_append_reader_layout(path)
    need(observed[layout_key] == layout and observed["embedded_reader_exact"]
         and observed["reader_rx_bytes"] == 57344
         and observed["reader_rw_bytes"] == 4096
         and observed["one_embedded_reader_cache"]
         and not observed["rwx"] and not observed["executable_stack"]
         and observed["relro"], "complete actual qualified layout inspection")
    parts = elf.elf_parts(raw)
    ri, rx = section(parts, ".wja_read_rx")
    wi, rw = section(parts, ".wja_read_rw")
    need(parts["section"](ri) + parts["section"](wi) == image
         and (rx[2], rw[2], rx[5], rw[5]) == (6, 3, 57344, 4096),
         "all original Reader bytes and permissions")
    need(binding.dynamic_symbols(parts) == observed["dynamic_symbols"],
         "complete actual dynamic symbols unchanged")
    rebound = {
        role: binding.bind_object(fixed(row), path, role,
                                  observed["platform_import_targets"], static=True)
        for role, row in objects.items()
    }
    need(rebound == observed["complete_six_object_text"],
         "complete actual six objects, functions and all relocation bytes")
    return layout

def qualify(current_script, original_native_raw, native_path, distance_path, current_sources, root):
    original = qualified_script(current_script)
    need(identity(original_native_raw) == ORIGINAL_NATIVE,
         "unchanged complete original native qualification")
    original_report = json.loads(original_native_raw)
    native_raw, unused = read(native_path)
    distance_raw, unused = read(distance_path)
    need(identity(native_raw) == LAYOUT_NATIVE and identity(distance_raw) == DISTANCE_NATIVE,
         "fixed actual layout and distance qualifications required")
    native, distance = json.loads(native_raw), json.loads(distance_raw)
    need(native["status"] == "ACTUAL_ARM_ACK_STATIC_SIX_OBJECTS_AND_COMPLETE_ORIGINAL_C_CPP_MATRIX_PASSED"
         and native["static_elf_count"] == 12
         and native["source_count"] == 10824
         and native["source_interval_unchanged"] and native["index_unchanged"]
         and native["all_original_six_objects_and_archive_unchanged"],
         "original complete native matrix under the explicit new layout")
    _commands(native, [0] * 52)
    need(fixed(native["old_qualification"]) == original_native_raw
         and json.loads(fixed(native["source_before"])) == json.loads(fixed(native["source_after"]))
         == json.loads(fixed(original_report["source_after"])),
         "original native report and complete unchanged producer source")
    need(native["original_linker_layout"]["identity"] == ORIGINAL_SCRIPT
         and fixed(native["original_linker_layout"]) == original
         and fixed(native["separately_qualified_linker_layout"]) == current_script,
         "actual old and new native linker inputs")
    need(distance["status"] == "ACTUAL_TWO_MIB_OLD_LAYOUT_REFUSED_NEW_LAYOUT_COMPLETE_ORIGINAL_CONSUMER_PASSED"
         and distance["source_count"] == 10833
         and distance["source_interval_unchanged"] and distance["index_unchanged"]
         and distance["actual_padding_bytes"] == 2097152
         and distance["old_linker_adr_failure_observed"]
         and distance["all_original_six_objects_and_archive_unchanged"]
         and not distance["instruction_objects_changed"]
         and not distance["cargo_qualified"] and not distance["whole_worker_qualified"],
         "actual original consumer with the old and new large-distance layout")
    _commands(distance, [0, 1, 0, 0, 0])
    need(fixed(distance["native52"]) == native_raw
         and fixed(distance["old_script"]) == original
         and fixed(distance["new_script"]) == current_script,
         "actual distance fixture uses the same native qualification and scripts")
    old_command = distance["commands"][1]
    error = fixed(old_command["stderr"])
    need(old_command["name"] == "old-layout-actual-adr-range-refusal"
         and b"R_AARCH64_ADR_PREL_LO21" in error and b".wja_read_rw" in error
         and b"relocation truncated to fit" in error,
         "retained actual old linker distance refusal")
    distance_sources = json.loads(fixed(distance["source_after"]))
    need(distance_sources == json.loads(fixed(distance["source_before"])),
         "entire actual distance fixture source interval")
    for name in (
        "hia/platform/worker_journal_ack_append_aarch64_v1/static_binding.py",
        "hia/platform/worker_process_aarch64_v1/elf_binding.py",
        "hia/platform/worker_journal_read_aarch64_v1/contract.py",
    ):
        need(current_sources[name] == distance_sources[name],
             "actual unchanged full layout inspector dependency: " + name)
        raw, mode = read(Path(root) / name)
        need({**identity(raw), "mode": mode} == current_sources[name],
             "current physical complete inspector source")
    objects = native["actual_objects"]
    need(set(objects) == set(original_report["actual_objects"]) == set(binding.ROLES),
         "all six original object roles")
    for role, row in objects.items():
        need(fixed(row) == fixed(original_report["actual_objects"][role]),
             "same complete actual object: " + role)
    archive = fixed(native["actual_archive"])
    need(archive == fixed(original_report["actual_archive"]),
         "same complete actual native archive")
    image = fixed(native["embedded_reader"])
    need(image == fixed(original_report["embedded_reader"]), "same complete original Reader")
    rows = native["original_framed_consumers"] + native["original_borrowed_consumers"]
    need(len(rows) == 12, "complete original native consumer roster")
    layouts = [_inspection(row["complete_static_binding"], objects, image, "append_reader_layout")
               for row in rows]
    distance_inspection = json.loads(fixed(distance["complete_static_inspection"]))
    need(distance_inspection["artifact"] == distance["actual_binary"],
         "actual executed distance image and inspected image are identical")
    layouts.append(_inspection(distance["complete_static_inspection"], objects, image,
                               "separately_bound_append_reader_layout"))
    need(layouts[-1] == distance["actual_append_reader_layout"],
         "actual distance geometry matches the executed product")
    need(fixed(distance["actual_padding_object"])
         and distance["actual_padding_symbol"]["size"] == 2097152
         and distance["actual_padding_load"][1] == 4,
         "actual read-only padding object and final LOAD retained")
    need(read(native_path)[0] == native_raw and read(distance_path)[0] == distance_raw,
         "complete qualification report interval")
    record = {
        "manifest": {
            "original_script": ORIGINAL_SCRIPT, "current_script": CURRENT_SCRIPT,
            "original_native_qualification": ORIGINAL_NATIVE,
            "native_layout_qualification": LAYOUT_NATIVE,
            "distance_qualification": DISTANCE_NATIVE,
            "complete_inverse_and_forward_equal": True,
            "all_original_six_objects_and_archive_unchanged": True,
            "actual_static_images_rebound": len(layouts),
            "old_large_distance_link_refused": True,
            "cargo_qualified_by_layout": False, "whole_worker_qualified": False,
        },
        "native_qualification": ref(native_path),
        "distance_qualification": ref(distance_path),
        "original_native_qualification": native["old_qualification"],
        "actual_complete_static_inspections": [row["complete_static_binding"] for row in rows]
            + [distance["complete_static_inspection"]],
        "actual_layouts": layouts,
    }
    return original, record
