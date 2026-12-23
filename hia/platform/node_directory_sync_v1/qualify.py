"""Execute and retain the directory-sync native/std qualification.

This runs pure decision tests and one standalone Rust 1.95 test binary.
It does not execute an entire Node suite or activate a service.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import time
import static_build
import active_read_epoch_original

STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
ORIGINAL_TEST = "hia/tests/test_node_directory_sync_original.py"

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def save(path,value):
    path.write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")
def run(output,name,argv,root,env,timeout=120):
    start=time.monotonic()
    result=subprocess.run([str(x) for x in argv],cwd=root,env=env,capture_output=True,timeout=timeout)
    (output/(name+".stdout")).write_bytes(result.stdout)
    (output/(name+".stderr")).write_bytes(result.stderr)
    row={"argv":[str(x) for x in argv],"returncode":result.returncode,
         "seconds":time.monotonic()-start,"stdout":identity(result.stdout),"stderr":identity(result.stderr)}
    save(output/(name+".json"),row)
    if result.returncode:
        raise ValueError("qualification command failed: "+name)
    return result
def original_source_root(root,output):
    # This private tree is only for the unchanged historical source tests.
    # Native compilation below always uses the actual current root.
    active_read_epoch_original.verify_historical_sources(root)
    pins=active_read_epoch_original.contract()["historical_sources"]
    original=output/"historical-original-source-root"
    original.mkdir(mode=0o700)
    files={}
    for name,expected in pins.items():
        raw=(root/name).read_bytes()
        if identity(raw)!=expected:raise ValueError("historical source changed while copying: "+name)
        path=original/name;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw);files[name]=identity(raw)
    raw=active_read_epoch_original.recover_store((root/STORE).read_bytes())
    path=original/STORE;path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(raw);files[STORE]=identity(raw)
    record={"scope":"exact historical 808 source tests only",
            "reference_commit":"8089632b9307882fdade69e20d951bcdcf6d3d15",
            "root":str(original),"files":files,
            "source_recovery_only":True,"native_executed":False}
    save(output/"historical-original-source.json",record)
    return original,record
def symbol(path,name):
    result=subprocess.run(["nm","--defined-only",str(path)],capture_output=True,check=True,text=True)
    rows=[line.split() for line in result.stdout.splitlines() if line.split()[-1:]==[name]]
    if len(rows)!=1:raise ValueError("missing or repeated symbol: "+name)
    return int(rows[0][0],16)
def verify_elf(root,build,elf):
    base=static_build.utilities(root)
    raw=elf.read_bytes()
    sections=base.section_inventory(raw)
    text_row,text=sections[".text"]
    loaded=[]
    phoff=struct.unpack_from("<Q",raw,32)[0]
    phsize,phnum=struct.unpack_from("<HH",raw,54)
    for index in range(phnum):
        row=struct.unpack_from("<IIQQQQQQ",raw,phoff+index*phsize)
        if row[0]==1:loaded.append(row)
    records={}
    step_address=symbol(elf,static_build.STEP_SYMBOL)
    for name,entry in zip(static_build.MEMBERS,(static_build.STEP_SYMBOL,static_build.PUBLIC_SYMBOL)):
        path=build/name
        obj=path.read_bytes()
        obj_sections=base.section_inventory(obj)
        obj_row,wanted=obj_sections[".text"]
        address=symbol(elf,entry)-symbol(path,entry)+obj_row[3]
        at=address-text_row[3]
        if at<0 or at+len(wanted)>len(text):raise ValueError("native text outside final text section")
        actual=text[at:at+len(wanted)]
        if name==static_build.MEMBERS[0]:
            if actual!=wanted:raise ValueError("complete HIA text differs in final ELF")
        else:
            offset=81
            target=address+offset+4+struct.unpack_from("<i",actual,offset)[0]
            if target!=step_address:raise ValueError("actual transport call does not target HIA step")
            if actual[:offset]!=wanted[:offset] or actual[offset+4:]!=wanted[offset+4:]:
                raise ValueError("complete transport text differs outside its sole relocation")
        matching=[row for row in loaded if row[1]&5 == 5 and not row[1]&2
                  and row[3]<=address and address+len(wanted)<=row[3]+row[5]]
        if len(matching)!=1:
            raise ValueError("native text is not wholly inside one read-only executable load segment")
        file_offset=matching[0][2]+address-matching[0][3]
        if raw[file_offset:file_offset+len(wanted)]!=actual:
            raise ValueError("actual native PT_LOAD bytes differ")
        records[name]={"address":address,"object_text":identity(wanted),"linked_text":identity(actual),
                       "file_offset":file_offset,"rx_without_write":True}
    return {"elf":identity(raw),"members":records,"transport_target":step_address}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root",type=Path,default=static_build.ROOT)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--build-dir",type=Path,required=True)
    parser.add_argument("--rustc",type=Path,required=True)
    args=parser.parse_args()
    root=args.source_root.absolute();output=args.output_dir.absolute();build=args.build_dir.absolute()
    if output.exists() or root in output.parents:raise ValueError("fresh external output required")
    output.mkdir(mode=0o700)
    env=os.environ.copy();env["PYTHONDONTWRITEBYTECODE"]="1"
    source_paths=[
        "hia/platform/node_directory_sync_v1/step.hepta",
        "hia/platform/node_directory_sync_v1/linux_x64.S",
        "hia/platform/node_directory_sync_v1/qualify.py",
        "hia/platform/node_directory_sync_v1/static_build.py",
        "hia/platform/node_init_cleanup_v1/step.hepta",
        "hia/components.json","hia/toolchain.lock.json",
        "hia/tests/node_directory_sync_vectors.py","hia/tests/test_node_directory_sync_step.py",
        "hia/tests/rust_node_directory_sync_boundary.rs",
        "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_sync.rs",
    ]
    source_paths=sorted(set(source_paths)|set(static_build.SOURCES)|set(static_build.REQUIRED_CALLERS)
                        |set(active_read_epoch_original.contract()["historical_sources"]))
    base=static_build.utilities(root);before=base.capture(root,source_paths)
    run(output,"preflight",["bash","scripts/project-preflight.sh"],root,env)
    version=run(output,"rustc-version",[args.rustc,"--version","--verbose"],root,env).stdout.decode()
    if "release: 1.95.0\n" not in version:raise ValueError("original Rust 1.95.0 profile required")
    original,source_record=original_source_root(root,output)
    historical=run(output,"historical-original-tests",[
        sys.executable,"-B",original/ORIGINAL_TEST,"-v"],original,env)
    if not re.search(rb"(?m)^Ran 2 tests in [^\n]+\n\nOK\n\Z",historical.stderr):
        raise ValueError("complete historical source test roster differs")
    pure=run(output,"pure",[
        sys.executable,"-B","-m","unittest","-v","hia.tests.test_node_directory_sync_step"],root,env)
    controls=run(output,"current-source-controls",[
        sys.executable,"-B","-m","unittest","-v","hia.tests.test_active_read_epoch_original",
        "hia.tests.test_node_directory_sync_qualification"],root,env)
    if not re.search(rb"(?m)^Ran 14 tests in [^\n]+\n\nOK\n\Z",controls.stderr):
        raise ValueError("complete current source control roster differs")
    elf=output/"rust-boundary-tests"
    run(output,"rust-build",[
        args.rustc,"--edition","2021","--test","-C","opt-level=0","-C","debuginfo=2",
        "-C","debug-assertions=yes","-C","overflow-checks=yes",
        root/"hia/tests/rust_node_directory_sync_boundary.rs","-L","native="+str(build),
        "-l","static=trnm_node_directory_sync_hia","-o",elf],root,env)
    readback=verify_elf(root,build,elf)
    execution=run(output,"rust-execute",[elf,"--test-threads=1","--nocapture"],root,env,60)
    if b"test result: ok. 8 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;" not in execution.stdout:
        raise ValueError("complete standalone Rust test roster differs")
    after=base.capture(root,source_paths)
    if after!=before:raise ValueError("source changed during qualification")
    if base.capture(original,source_record["files"])!=source_record["files"]:
        raise ValueError("historical source changed during qualification")
    sys.path.insert(0,str(root))
    from hia.tests.node_directory_sync_vectors import vectors
    rows=vectors();wide=sum(len(row["arguments"][0])>(1<<20) for row in rows)
    report={"schema":"trnm.node-directory-sync.qualification.v1","status":"PASS",
            "sources":before,"source_interval_unchanged":True,
            "historical_source_tests":{"tests_passed":2,**source_record},
            "current_source_controls":{"tests_passed":14,"native_executed":False},
            "direct_pure_calls":len(rows)-wide,"selfhost_pure_calls":len(rows),
            "rust_tests_passed":8,"rust_profile":{"release":"1.95.0","opt_level":0,
            "debuginfo":2,"debug_assertions":True,"overflow_checks":True},
            "native_elf_readback":readback,"ordinary_node_executed":False,
            "whole_chain_native":False,"production_activation":False}
    save(output/"report.json",report)
    print(json.dumps({k:report[k] for k in ("status","direct_pure_calls","selfhost_pure_calls","rust_tests_passed")},sort_keys=True))
if __name__=="__main__":
    main()
