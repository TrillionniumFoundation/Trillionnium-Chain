"""Explicit four-loan AArch64 emission using the unchanged pinned compiler.

This namespace admits a segmented frame. It does not widen the original
three-loan helper or its 1 MiB per-loan guard.
"""
from __future__ import annotations
import re, sys
from pathlib import Path
from . import contract as c

TARGET="aarch64-unknown-linux-gnu"
PROFILE="hepta.hia.program.direct-linux-aarch64-borrowed-bytes-main-reference.v1"
MAXIMUM=1048576
PARAMETERS=("readbuf","readbuf","mutbuf","mutbuf")

def build_segmented_object(source,output,*,compiler,direct):
    source,output,compiler=map(Path,(source,output,compiler))
    raw,source_state=c.read(source)
    c.need(output.is_absolute() and output.resolve(strict=False)==output and not output.exists()
           and not output.is_symlink() and output.parent.is_dir(),"fresh canonical direct object")
    pin,lock_raw=direct._direct_target_contract(TARGET)
    c.need(pin["revision"]=="62649f3b05e84ef1309837de52958ca6df8fb923"
           and pin["tree"]=="189b18b3532ac745743e4deed2d560ec10250f27"
           and pin["profile"]==PROFILE,"original exact compiler profile")
    root,state=direct._direct_target_checkout(pin,compiler)
    c.need(root==compiler,"actual configured compiler path")
    compiler_files={}
    for name in c.git(root,"ls-files","-z","hepta").decode().split("\0"):
        if not name:continue
        path=root/name
        if path.is_file():compiler_files[name]=c.read(path)[1]
    c.need(compiler_files,"complete materialized compiler source interval")
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    from hepta.object_symbols import inspect_object_symbols
    attempts=[];context=direct._direct_target_audit_context();token=context.set(attempts)
    try:
        checked=assemble_program(raw);core=checked.as_dict()
        c.need(core["schema"]==pin["language_schema"],"original Core schema")
        entry=[f for f in core["functions"] if f["name"]=="f0"]
        c.need(len(entry)==1 and tuple(x["type"] for x in entry[0]["params"])==PARAMETERS
               and entry[0]["returns"]==["u32"],"explicit segmented four-loan entry")
        receipt=build_core(checked,output,backend="aarch64-direct",target=TARGET,
                           foreign_buffer_exports=(("f0",MAXIMUM),))
    finally:context.reset(token)
    c.need(not attempts,"direct emission attempted external execution")
    object_raw,object_state=c.read(output);claims=receipt.get("claims",{})
    c.need(receipt.get("ok") is True and receipt.get("status")=="native_emitted_not_executed"
           and receipt.get("kind")=="object" and receipt.get("target")==TARGET
           and receipt.get("profile")==PROFILE and receipt.get("artifact_sha256")==c.identity(object_raw)["sha256"]
           and receipt.get("artifact_bytes")==len(object_raw)
           and claims.get("direct_machine_code") is True and claims.get("standalone_core_reverified") is True
           and all(claims.get(n) is False for n in
               ("fallback_used","self_hosted","external_linker_used","assembler_used","c_codegen_used",
                "rust_codegen_used","llvm_codegen_used","llvm_ir_used","native_execution_qualified")),
           "original direct compiler object-only receipt")
    symbols=inspect_object_symbols(object_raw,"ELF64",183)
    c.need("f0" in symbols["defined"] and symbols["undefined"]=={"abort"},
           "exact no-heap direct object import")
    source_identity=receipt.get("source_identity")
    c.need(isinstance(source_identity,dict) and source_identity,"compiler source identities absent")
    for name,digest in source_identity.items():
        rel=Path(name)
        c.need(not rel.is_absolute() and ".." not in rel.parts and rel.as_posix()==name
               and isinstance(digest,str) and re.fullmatch("[0-9a-f]{64}",digest),"compiler source row shape")
        path=root/"hepta"/rel;key=path.relative_to(root).as_posix()
        c.need(key in compiler_files and c.read(path)[1]==compiler_files[key]
               and compiler_files[key]["sha256"]==digest,"exact actual compiler source bytes")
    c.need(c.read(source)==(raw,source_state) and c.read(output)==(object_raw,object_state),
           "segmented source/object physical interval")
    c.need(direct.DIRECT_TARGET_LOCK.read_bytes()==lock_raw,"unchanged original target lock")
    for name,row in compiler_files.items():c.need(c.read(root/name)[1]==row,"compiler physical source interval")
    _,after=direct._direct_target_checkout(pin,root)
    c.need(after==state,"compiler real Git interval")
    receipt["task_directory_segmented_abi"]={
        "schema":"trnm.worker-task-directory.segmented-aarch64-object.v1",
        "source":c.identity(raw),"core_sha256":checked.sha256,"compiler":state,
        "borrowed_parameters":list(PARAMETERS),"per_range_maximum":MAXIMUM,
        "header_bytes":64,"metadata_bytes":96,"directory_payload_maximum":MAXIMUM,
        "path_total_bounded":False,"original_target_lock":c.identity(lock_raw),
        "original_target_helper":c.identity(Path(direct.__file__).read_bytes()),
        "emission_source":c.identity(Path(__file__).read_bytes()),
        "compiler_materialized_sources":compiler_files,
        "external_execution_attempts":attempts,"native_execution_qualified":False,
        "stock_three_loan_helper_called":False,"compiler_guard_modified":False}
    return receipt,core
