#!/usr/bin/env python3
"""Exact finite M15 plan native replay; no physical SQLite/production claim."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path,PurePosixPath
import re
import shutil
import struct
import tarfile
HELPER="hia_nds1_m04_native_replay.py"
HELPER_SHA="3ac7a47c43d3206e759f3dc4810b4280f61961b6f49b52ce9bfb88e96992803a"
_helper=Path(__file__).absolute().with_name(HELPER)
if _helper.is_symlink() or hashlib.sha256(_helper.read_bytes()).hexdigest()!=HELPER_SHA:
    raise ValueError("reviewed native replay helper identity differs")
import hia_nds1_m04_native_replay as native
need,digest,ident,ordinary,decode,git,bind_at=native.need,native.digest,native.ident,native.ordinary,native.decode,native.git,native.bind_at
EVIDENCE="hia/qualification/chain-sqlite-reserve-growth-cross-target-20261224/"
SOURCE="hia/platform/sqlite_reserve_growth_v1/"
OBS_SHA="f78eb787375b4c95a509dc8ed3930dbf07787418c605153108bc77cdcc34581b"
ARCHIVE={"bytes":1810752,"sha256":"f3edf421fd2c154255adbfd03e8a08a11895bfb5742ad5b6b80767e211d723e3"}
COMMON={"bytes":762704,"sha256":"c0d12103f0a4d5666fbb06c171dfe2ca2b6e5b77190e04c2cf41b0fbb52d1a69"}
ORIGINAL_INPUT={"bytes":158720,"sha256":"b3283565d5eaefc1d0ba3c0adba2b9c0669bde0cccbdbc1fc8008e384b40b959"}
ORIGINAL_OUTPUT={"bytes":138880,"sha256":"5c4e7d1f2b1c5d36ad5e5dd1adc56d34a349513c8e4c19197d914cae40d9fe87"}
OLD="37a69c71be77a5c253ab2247f7b4fa1f84b97aab"
OLD_TREE="0e3e58b771fbbe1d1f6df3d93277f738403b104e"
LEDGER="trillionnium/crates/trnm-sqlite-io-boundary/src/ledger.rs"
LEDGER_SHA="ccfd0dd5fbc5f18067da5450d94cfca70bfef51be43632856668c4981761afe7"
LOCKS={"hia/toolchain.lock.json":"8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
       "hia/tools/toolchain.py":"c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
       "rust-toolchain.toml":"24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a"}
RUNNERS=("scripts/ci/"+HELPER,"scripts/ci/hia_sqlite_reserve_growth_native_replay.py",
         "scripts/ci/test_hia_sqlite_reserve_growth_native_replay.py",".github/workflows/hia-sqlite-reserve-growth-native-replay.yml")
READONLY=(r"_ZN15external_guards2RO17h[0-9a-f]+E",)
PRIVATE=(b"/home/qian-qi",b"/data/",b"/tmp/dot-",b"desktop-ts",b"rog-ts")

def guarded_records(raw,inputs,outputs):
    need(ident(raw)==COMMON and ident(inputs)==ORIGINAL_INPUT and ident(outputs)==ORIGINAL_OUTPUT,
         "raw exact original/guard stream identity differs")
    need(len(raw)==2612*292,"guard denominator differs")
    actions={str(k):0 for k in range(6)};invalid=0
    mark=b"\xa7"
    for idx in range(2612):
        r=raw[idx*292:(idx+1)*292]
        ni,no,ns,rc=struct.unpack_from("<4Q",r)
        i,o,s=r[32:132],r[132:244],r[244:]
        need(s==mark*48 and i[:17]==mark*17 and o[:17]==mark*17,"protected guard prefix/scratch differs")
        if idx<2480 or idx==2611:
            original=idx if idx<2480 else 0
            want=outputs[original*56:(original+1)*56]
            need((ni,no,ns,rc)==((64,72,16,0) if idx<2480 else (64,56,0,0))
                 and i[17:81]==inputs[original*64:(original+1)*64] and i[81:]==mark*19
                 and o[17:73]==want and o[73:]==mark*39,"original plan or output suffix differs")
            if idx<2480: actions[str(struct.unpack("<7Q",want)[2])]+=1
        else:
            need(rc in (100,102) and o==mark*112 and ns==8,"malformed plan changed output/scratch")
            if ni!=64:need(rc==100,"input geometry must precede capacity")
            elif no<56:need(rc==102,"capacity must precede scalar semantics")
            else:need(rc==100,"malformed scalar must fail atomically")
            invalid+=1
    need(invalid==131 and all(actions.values()),"guard action denominator differs")
    return {"records":2612,"original_rows":2480,"malformed_controls":131,"exact_capacity_rows":1,"actions":actions}

def admit(obs,archive):
    need(digest(obs)==OBS_SHA and ident(archive)==ARCHIVE,"frozen M15 archive/observation differs")
    doc=decode(obs)
    need(doc["archive"]==ARCHIVE and len(doc["members"])==43 and len(doc["original_source_identities"])==5,
         "frozen M15 inventory differs")
    need(doc["original_parent"]["commit"]==OLD and doc["original_parent"]["tree"]==OLD_TREE
         and doc["original_parent"]["ledger"]["sha256"]==LEDGER_SHA
         and doc["upstream_revision"]=="f33d8da316de8fdf27b504371f1a5310997ff548"
         and doc["upstream_tree"]=="378bc0dc613befc7006f1514bd2229357ae0d07c"
         and all(doc[k] is False for k in ("physical_arm_observed","ordinary_consumer_activated","production_changed",
                 "stock_compiler_or_probe_changed","physical_sqlite_owner_migrated","whole_node_qualified","whole_chain_native","retirement_authorized")),
         "frozen M15 authority scope differs")
    files={};total=0
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as tar:
        for m in tar:
            name=m.name
            need(PurePosixPath(name).name==name and name in doc["members"] and name not in files
                 and m.isfile() and m.type in (tarfile.REGTYPE,tarfile.AREGTYPE),"unexpected archived M15 member")
            row=doc["members"][name]
            need(m.size==row["bytes"] and 0<=m.size<=12<<20,"archive extent differs")
            total+=m.size;need(total<=64<<20,"expanded archive bound exceeded")
            f=tar.extractfile(m);need(f is not None,"archive member missing")
            raw=f.read(m.size+1)
            need(ident(raw)==row and not any(x in raw for x in PRIVATE),"M15 member identity/private marker differs")
            files[name]=raw
    need(set(files)==set(doc["members"]),"M15 archive member roster incomplete")
    # Preserve the actual unmodified reviewed compiler rejection and the
    # separate M15-only add-on's explicit private scalar/export distinction.
    refusals = decode(files["compiler-refusals.json"])
    need(refusals == doc["experimental_addon"]["actual_compiler_refusals"]
         and len(refusals) == 7
         and refusals["reviewed_original_refuses_mixed_signature"] ==
             "E_HIA_LLVM_BYTE_PROBE: probe cannot extend a scalar or nominal export contract",
         "original compiler refusal evidence differs")
    need(doc["experimental_addon"]["pure_private_scalar_callee"] == "rg_inc_sat"
         and doc["experimental_addon"]["exported_symbols"] == ["f0"]
         and doc["stock_direct_object_symbols"] == {"defined":["f0","rg_inc_sat"],"undefined":["abort"]},
         "stock/experimental ABI scope differs")
    for arch in ("x86_64","aarch64"):
        obj=decode(files[arch+"-compile.json"])
        need(obj==doc["experimental_addon"]["both_compiler_objects"][arch]
             and obj["exports"]["defined"]==["f0"] and obj["exports"]["undefined"]==[]
             and obj["private_callees"]==["rg_inc_sat"] and obj["stock_abi_changed"] is False
             and obj["reviewed_probe_changed"] is False
             and obj["artifact"]==ident(files[arch+".o"]),
             "exact experimental object/ABI evidence differs")
    records=guarded_records(files["common-guards.bin"],files["original-input.bin"],files["original-output.bin"])
    need(records["actions"]==doc["actual_original"]["actual_original_actions"],"original Rust action roster differs")
    for a in ("x86_64","aarch64","stock-direct"):
        row=doc["actual_targets"][a]
        need(row["raw_guard_stream"]==COMMON,"prior target raw stream differs")
        need(row["guard_records"]==2612 and row["external_abi_controls"]==4,"prior target controls differ")
    return doc,files

def load(root,head):
    obs=ordinary(root/(EVIDENCE+"observation.json"),1<<20);arc=ordinary(root/(EVIDENCE+"artifacts.tar.xz"),8<<20)
    bind_at(root,head,EVIDENCE+"observation.json",obs);bind_at(root,head,EVIDENCE+"artifacts.tar.xz",arc)
    return admit(obs,arc)

def binding(root,head,hosted,doc,files):
    need(re.fullmatch("[0-9a-f]{40}",head) and git(root,"rev-parse","HEAD")==head,"wrong Chain head")
    if hosted:need(not git(root,"status","--porcelain=v1","--untracked-files=no"),"tracked source drift")
    source={}
    for rel,row in doc["original_source_identities"].items():
        raw=ordinary(root/(SOURCE+rel),1<<20)
        need(raw==files[rel] and ident(raw)==row,"exact M15 selected source differs")
        bind_at(root,head,SOURCE+rel,raw)
        source[SOURCE+rel]=ident(raw)|{"blob":native.blob_id(raw)}
    for rel,sha in LOCKS.items():
        raw=ordinary(root/rel,1<<20);need(digest(raw)==sha,"stock toolchain source differs")
        bind_at(root,head,rel,raw);source[rel]=ident(raw)|{"blob":native.blob_id(raw)}
    old=git(root,"show",OLD+":"+LEDGER,raw=True)
    need(git(root,"rev-parse",OLD+"^{tree}")==OLD_TREE and digest(old)==LEDGER_SHA
         and old==files["original-ledger.rs"]==ordinary(root/LEDGER,1<<20),"historical original/current Rust ledger differs")
    bind_at(root,OLD,LEDGER,old);bind_at(root,head,LEDGER,old)
    source[LEDGER]=ident(old)|{"blob":native.blob_id(old)}
    gate=ordinary(root/"config/hia-migration-v1.json",2<<20)
    bind_at(root,head,"config/hia-migration-v1.json",gate)
    need(next(x for x in decode(gate)["blocking_gates"] if x["id"]=="cross-target")["state"]=="OPEN","stock gate must remain open")
    runners={}
    for rel in RUNNERS:
        raw=ordinary(root/rel,1<<20);bind_at(root,head,rel,raw);runners[rel]=ident(raw)|{"blob":native.blob_id(raw)}
    return {"head":head,"tree":git(root,"rev-parse","HEAD^{tree}"),"source":source,"runner":runners,
            "historical":doc["original_parent"],"migration_gate":ident(gate)}

def replay(root,head,mode,out):
    arch=native.native_host(mode,head)
    doc,files=load(root,head)
    before=binding(root,head,mode=="hosted",doc,files)
    need(out.is_absolute() and out==out.resolve(strict=False) and root not in out.parents and not out.exists()
         and not out.is_symlink() and not any(x.is_symlink() for x in out.parents),"fresh external output required")
    out.mkdir(mode=0o700);work=out/"work";work.mkdir(mode=0o700)
    inputs,outputs=files["original-input.bin"],files["original-output.bin"]
    runs={}
    for name in ([arch,"stock-direct"] if arch=="x86_64" else [arch]):
        row={};runtime=None
        for role,readonly in (("cross_replay",()),("external_guards",READONLY)):
            key=name+"-"+role;raw=files[key];e=work/key
            info=native.elf(raw,arch,3,readonly);native.write_exe(e,raw)
            rt=native.native_runtime(e,doc["actual_elf_admission"]["runtimes"][arch])
            need(runtime is None or rt==runtime,"native executable runtime differs");runtime=rt
            if role=="cross_replay":
                stdout,stderr=native.run([e],work,out,key,stdin=inputs+outputs)
                need(stdout==files["common-guards.bin"] and stderr==files[name+"-guards.stderr"],"native guarded plan result differs")
                row["records"]=guarded_records(stdout,inputs,outputs)
            else:
                stdout,stderr=native.run([e],work,out,key)
                need(stdout==files[name+"-external.stdout"] and stderr==files[name+"-external.stderr"],"native external ABI controls differ")
                row["external_abi_controls"]=4
            need(ordinary(e,12<<20)==raw,"executed artifact changed")
            row[role]=info
        row["observed_native_runtime"]=runtime
        row["common_raw"]=COMMON
        runs[name]=row
    need(binding(root,head,mode=="hosted",doc,files)==before,"source interval changed")
    need(digest(ordinary(root/(EVIDENCE+"observation.json"),1<<20))==OBS_SHA
         and ident(ordinary(root/(EVIDENCE+"artifacts.tar.xz"),8<<20))==ARCHIVE,"archive interval changed")
    shutil.rmtree(work)
    report={"schema":"trnm.hia.experimental.sqlite-reserve-growth-native-replay.v1","status":"finite_m15_native_plan_replay_pass",
            "architecture":arch,"mode":mode,"native_direct_execution":True,"github_hosted_native":mode=="hosted",
            "physical_bare_metal_asserted":False,"qemu_used":False,"fresh_hia_recompile":False,"fresh_original_rust_oracle_run":False,
            "physical_sqlite_owner_qualified":False,"ordinary_production_qualified":False,"whole_chain_qualified":False,
            "stock_cross_target_gate_qualified":False,"source_binding":before,"archive":ARCHIVE,"observation_sha256":OBS_SHA,
            "original_input":ORIGINAL_INPUT,"original_output":ORIGINAL_OUTPUT,"runs":runs}
    (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument("--head",required=True);p.add_argument("--mode",required=True,choices=("local","hosted"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=replay(a.root.resolve(strict=True),a.head,a.mode,a.output)
    print("PASS",r["architecture"],"M15 2480/2612")
if __name__=="__main__":main()
