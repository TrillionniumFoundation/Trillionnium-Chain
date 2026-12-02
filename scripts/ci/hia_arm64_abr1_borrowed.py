#!/usr/bin/env python3
"""Bounded experimental LLVM AArch64 ABR1, not the Direct or Selfhost backend."""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]
PIN="f33d8da316de8fdf27b504371f1a5310997ff548"
SOURCE="hia/src/node/sqlite_auth_borrowed_rows_structure.hepta"
SOURCE_PIN="a3fed2b83d684702c4a3a6478d4b2dde1870a0c181aa5ab15022001c5c296bef"
IR_PIN="bb61f8d6974b1938e16352ac080b87b2fded94c11d044c16b48226b12066740f"
RUST_PIN="59807616e1fa2540724bfbac14d7976d7e4a3860"
TARGET="aarch64-unknown-linux-gnu"
DRIVER=Path(__file__).with_name("hia_arm64_abr1_driver.rs")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return sha256(b).hexdigest()


def run(cmd, *, data=None, timeout=30):
    p=subprocess.run(cmd,input=data,capture_output=True,check=False,timeout=timeout)
    need(not p.returncode and not p.stderr and len(p.stdout)<=400000,
         f"fixed diagnostic invocation failed: {cmd[0]} rc={p.returncode} {p.stderr[:1500]!r}")
    return p.stdout


def git(at, *args):
    return run(["git","-C",at,*args]).decode("ascii").strip()


def object_identity(raw, kinds):
    need(len(raw)>=64 and raw[:7]==b"\x7fELF\x02\x01\x01", "expected little-endian ELF64")
    kind,machine,version=struct.unpack_from("<HHI",raw,16)
    need(kind in kinds and machine==183 and version==1, "expected fixed AArch64 object or executable")
    return {"bytes":len(raw),"sha256":digest(raw),"machine":machine,"elf_type":kind}


def generate(checked, emitter, verify, target):
    doc=verify(checked).as_dict()
    fn=doc["functions"][0]

    need("exports" not in doc and not checked.scalar_entrypoints and tuple(f["name"] for f in doc["functions"]) == ("f0", "abr_read_le", "abr_write64"),
         "the experimental profile requires one verified resource export and two private helpers")
    need((fn["name"],[p["type"] for p in fn["params"]],fn["returns"])==
         ("f0",["readbuf","mutbuf","mutbuf"],["u32"]), "wrong fixed borrowed ABI profile")
    class New(emitter):
        def wrapper(self,fn,j):
            if fn["name"]!="f0": return ""
            need(j==0 and not self.exports, "ambiguous borrowed export")
            self.exports.append("f0")
            out=["define i64 @f0(ptr %p0, i64 %n0, ptr %p1, i64 %n1, ptr %p2, i64 %n2) {",
                 "entry:","  br label %range0"]
            for i in range(3):
                out+= [f"range{i}:",f"  %extent{i} = icmp ugt i64 %n{i}, 1048576",
                       f"  br i1 %extent{i}, label %bad1, label %check{i}",
                       f"check{i}:",f"  %base{i} = ptrtoint ptr %p{i} to i64",
                       f"  %end{i} = add i64 %base{i}, %n{i}",
                       f"  %nonempty{i} = icmp ne i64 %n{i}, 0",
                       f"  %null{i} = icmp eq ptr %p{i}, null",
                       f"  %nulbad{i} = and i1 %nonempty{i}, %null{i}",
                       f"  br i1 %nulbad{i}, label %bad2, label %wrap{i}",
                       f"wrap{i}:",f"  %wraps{i} = icmp ult i64 %end{i}, %base{i}",
                       f"  br i1 %wraps{i}, label %bad3, label %"+(f"range{i+1}" if i<2 else "overlap")]
            out+=["overlap:"]
            for i,j in [(0,1),(0,2),(1,2)]:
                out+=[f"  %live{i}{j} = and i1 %nonempty{i}, %nonempty{j}",
                      f"  %left{i}{j} = icmp ult i64 %base{i}, %end{j}",f"  %right{i}{j} = icmp ult i64 %base{j}, %end{i}",
                      f"  %ranges{i}{j} = and i1 %left{i}{j}, %right{i}{j}",
                      f"  %alias{i}{j} = and i1 %ranges{i}{j}, %live{i}{j}"]
            out+=["  %tmp = or i1 %alias01, %alias02","  %aliased = or i1 %tmp, %alias12",
                  "  br i1 %aliased, label %bad4, label %invoke","invoke:"]
            for i in range(3):
                out+=[f"  %l{i} = insertvalue %hia.buffer zeroinitializer, ptr %p{i}, 0",
                      f"  %b{i} = insertvalue %hia.buffer %l{i}, i64 %n{i}, 1"]
            out+=["  %status = call i32 @__hia_fn_0(%hia.buffer %b0, %hia.buffer %b1, %hia.buffer %b2)",
                  "  %result = zext i32 %status to i64","  ret i64 %result"]
            for i in range(1,5):out += [f"bad{i}:",f"  ret i64 {i<<32}"]
            return "\n".join(out+["}"])
    e=New(doc,target,())
    out=e.render()
    need(e.exports==["f0"], "wrong emitted export")
    return out.encode()

GUARDS=(
    ("adjacent_success",0),("null_empty_scratch_success",0),("extent_exact_success",0),
    ("extent_input",1),("extent_output",1),("extent_scratch",1),
    ("null_input",2),("null_output",2),("null_scratch",2),
    ("alias_input_output",4),("alias_input_scratch",4),("alias_output_scratch",4),
    ("priority_same_loan_extent_before_null",1),("priority_input_null_before_output_extent",2),
    ("priority_output_null_before_scratch_extent",2),("priority_scratch_null_before_alias",2),
)


def source_binding(root,hepta,head):
    need(re.fullmatch(r"[0-9a-f]{40}",head) and git(root,"rev-parse","HEAD")==head,"wrong Chain source commit")
    need(git(hepta,"rev-parse","HEAD")==PIN,"wrong verified compiler source commit")
    for repo in (root,hepta):
        need(not git(repo,"status","--porcelain","--untracked-files=no"),"tracked qualification source drift")
    return git(root,"rev-parse","HEAD^{tree}")


def assemble(hepta):
    sys.path.insert(0,str(hepta))
    from hepta import hia_agent_assembly, hia_program_llvm, object_symbols
    for mod in (hia_agent_assembly,hia_program_llvm,object_symbols):
        path=Path(mod.__file__).resolve(strict=True)
        need(path.parent==hepta/"hepta","wrong compiler implementation path")
    raw=(ROOT/SOURCE).read_bytes()
    need(digest(raw)==SOURCE_PIN,"wrong exact ABR1 HIA source")
    checked=hia_agent_assembly.assemble_program(raw)
    core_digest=digest(json.dumps(checked.as_dict(),sort_keys=True,separators=(",",":")).encode())
    ir=generate(checked,hia_program_llvm._Emitter,hia_program_llvm._verified,hia_program_llvm.TARGET_AARCH64)
    need(digest(ir)==IR_PIN, "wrapper or resource lowering changed")
    return ir,core_digest,object_symbols.inspect_object_symbols


def tooling(name):
    path=shutil.which(name)
    need(path is not None and Path(path).is_absolute(), f"missing fixed tool {name}")
    original=Path(path)
    resolved=original.resolve(strict=True)
    return original,{"path":str(original),"target":str(resolved),"sha256":digest(resolved.read_bytes())}


def hex_field(raw):
    return raw.hex() if raw else "-"


def qualify(hepta,head,work):
    need((platform.system(),platform.machine(),sys.byteorder,struct.calcsize("P"))==("Linux","aarch64","little",8)
        and os.environ.get("GITHUB_ACTIONS")=="true"
        and os.environ.get("RUNNER_ARCH")=="ARM64"
        and os.environ.get("RUNNER_OS")=="Linux","actual GitHub AArch64 Linux LP64 runner required")
    gha_run=os.environ.get("GITHUB_RUN_ID","")
    attempt=os.environ.get("GITHUB_RUN_ATTEMPT","")
    need(gha_run.isdecimal() and attempt.isdecimal(),"missing hosted run and attempt")
    need(not any(os.environ.get(k) for k in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH")),"unexpected loader overrides")
    before_tree=source_binding(ROOT,hepta,head)
    ir,core,object_symbols=assemble(hepta)
    rust_source=DRIVER.read_bytes()
    clang,clang_binding=tooling("clang-20")
    rust,rust_binding=tooling("rustc")
    linker,linker_binding=tooling("gcc")
    cv=run([clang,"--version"])
    rv=run([rust,"-Vv"])
    need(re.search(rb"clang version 20\.",cv) and f"commit-hash: {RUST_PIN}\n".encode() in rv,
        "wrong LLVM major or pinned original Rust")
    need(b"host: aarch64-unknown-linux-gnu\n" in rv and
        run([linker,"-dumpmachine"]).strip().startswith(b"aarch64"), "cross linking is not a hosted qualification")
    work.mkdir(mode=0o700)
    (work/"abi.ll").write_bytes(ir)
    (work/"driver.rs").write_bytes(rust_source)
    obj=work/"abi.o"
    driver=work/"driver"
    run([clang,f"--target={TARGET}","-O2","-x","ir","-c",work/"abi.ll","-o",obj])
    raw=obj.read_bytes()
    obj_id=object_identity(raw,{1})
    symbols=object_symbols(raw,"ELF64",183)
    need(symbols["defined"]=={"f0"} and symbols["undefined"]<={"abort"}, "non-allowlisted ABR1 object symbols")
    run([rust,"--edition=2024","-C",f"linker={linker}","-C",f"link-arg={obj}",work/"driver.rs","-o",driver],timeout=60)
    elf=object_identity(driver.read_bytes(),{2,3})
    sys.path.insert(0,str(ROOT))
    from hia.tests.sqlite_auth_borrowed_rows_structure_probe import cases
    control=list(cases())
    need(len(control)==24,"wrong ABR1 case count")
    request="".join(f"{hex_field(raw)} {len(out)}\n" for raw,out,_,_ in control).encode()
    scratch="7d7d7d7d"
    expected="".join(f"{i} 0 {code} {hex_field(data)} {out.hex()} {scratch} {hex_field(data)} {want.hex()} {scratch}\n"
                    for i,(data,out,code,want) in enumerate(control)).encode()
    guards="".join(f"{label} {code} 0 exact_backing\n" for label,code in GUARDS).encode()
    results={"cases.in":request,"cases.out":run([driver,"--cases"],data=request),
             "guards.out":run([driver,"--guards"])}
    need(results["cases.out"]==expected and results["guards.out"]==guards, "unexpected literal cases or ABI guards")
    for name,content in results.items():
        (work/name).write_bytes(content)
    need(source_binding(ROOT,hepta,head)==before_tree and digest(DRIVER.read_bytes())==digest(rust_source)
         and digest(obj.read_bytes())==obj_id["sha256"] and digest(driver.read_bytes())==elf["sha256"],
        "qualification inputs drifted")
    report={"result":"PASS_EXPERIMENTAL_DIAGNOSTIC","experimental_backend":"LLVM-AArch64-borrowed-ABR1",
            "source":head,"tree":before_tree,"hepta":PIN,"run":gha_run,"attempt":attempt,"target":TARGET,
            "verified_core_sha256":core,"hia_sha256":SOURCE_PIN,"ir_sha256":IR_PIN,"driver_source_sha256":digest(rust_source),
            "object":obj_id,"driver":elf,"clang":clang_binding,"rust":rust_binding,"gcc":linker_binding,
            "artifact_sha256":{n:digest(data) for n,data in results.items()},
            "structural_cases":len(control),"abi_guards":len(GUARDS),"abi_f0_wrap_covered":False,
            "direct":False,"selfhost":False,"actual_sqlite":False,"production":False,"whole_chain_gate":False}
    (work/"report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True),flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--hepta",required=True,type=Path)
    parser.add_argument("--head",required=True)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--emit-only",type=Path)
    mode.add_argument("--qualify",type=Path)
    a=parser.parse_args()
    hepta=a.hepta.resolve(strict=True)
    if a.emit_only:
        source_binding(ROOT,hepta,a.head)
        ir,core,_=assemble(hepta)
        with a.emit_only.open("xb") as out:
            out.write(ir)
        print(f"AArch64 cross-IR only; no native run: IR={digest(ir)} Core={core}",flush=True)
    else:
        qualify(hepta,a.head,a.qualify.resolve())


if __name__=="__main__":
    main()
