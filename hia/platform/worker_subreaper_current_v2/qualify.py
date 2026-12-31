"""Current-source native construction, thread/fork and typed ordinary boundary.

Historical observation code and native construction remain unchanged. This
entry point binds those executions to the independent current source relation.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import tomllib
import traceback
from hia.platform.worker_subreaper_consumer_v1 import constructor,libc_profile,provenance,verification
from . import oracle,source_contract,pidfd

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
HISTORICAL=HERE.parent/"worker_subreaper_consumer_v1"
SCENARIOS=("success","set-denied","get-denied","open-denied","read-eio","fstat-denied",
           "fstat-close-precedence","pidfd-denied","wait-eintr","wait-eperm","wait-enosys",
           "close-eio","close-eintr","invalid-utf8","property","fork-completed",
           "fork-cached-failure","wait-debug")

def save(path,value):
    Path(path).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")

def clean_env():
    env=dict(os.environ)
    for key in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","LD_LIBRARY_PATH",
                "RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER"):
        env.pop(key,None)
    env.update(PYTHONDONTWRITEBYTECODE="1",RUST_BACKTRACE="0",CARGO_NET_OFFLINE="true",
               CARGO_BUILD_JOBS="2",CARGO_INCREMENTAL="0")
    return env

def execute(argv,directory,name,timeout=60,env=None,cwd=ROOT,required=True):
    directory=Path(directory);started=time.monotonic();timed=False
    p=subprocess.Popen(list(map(str,argv)),cwd=cwd,env=env or clean_env(),
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:out,err=p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed=True
        try:os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        out,err=p.communicate(timeout=5)
    (directory/(name+".stdout.raw")).write_bytes(out)
    (directory/(name+".stderr.raw")).write_bytes(err)
    row={"argv":list(map(str,argv)),"cwd":str(cwd),"exit_code":p.returncode,
         "timed_out":timed,"timeout_seconds":timeout,"seconds":time.monotonic()-started,
         "stdout_sha256":hashlib.sha256(out).hexdigest(),"stderr_sha256":hashlib.sha256(err).hexdigest()}
    save(directory/(name+".command.json"),row)
    if required and (p.returncode!=0 or timed):raise ValueError("Actual command failed: "+name)
    return row,out,err

def prepare_dependencies(directory):
    B=Path(directory);B.mkdir();R=ROOT
    def run(argv,name,timeout=120,env=None,cwd=ROOT):
        return execute(argv,B,name,timeout,env,cwd)[1]
    full=(R/"trillionnium/Cargo.lock").read_bytes();packages=tomllib.loads(full.decode())["package"]
    def find(spec):
     f=spec.split();found=[row for row in packages if row["name"]==f[0] and (len(f)==1 or row["version"]==f[1])]
     assert len(found)==1,spec
     return found[0]
    sha=[row for row in packages if row["name"]=="sha2" and row["version"].startswith("0.10.")];assert len(sha)==1
    remaining=["anyhow 1.0.103","rustix 1.1.6","sha2 "+sha[0]["version"]];wanted={}
    while remaining:
     row=find(remaining.pop());key=(row["name"],row["version"])
     if key not in wanted:wanted[key]=row;remaining+=row.get("dependencies",[])
    source=B/"dependencies";(source/"src").mkdir(parents=True)
    manifest='[package]\nname="trnm-subreaper-consumer-qualification-deps"\nversion="0.0.0"\nedition="2021"\npublish=false\n[dependencies]\nanyhow="=1.0.103"\nrustix={version="=1.1.6",features=["fs","process"]}\nsha2="='+sha[0]["version"]+'"\n'
    (source/"Cargo.toml").write_text(manifest);(source/"src/lib.rs").write_text("#![forbid(unsafe_code)]\n")
    sections=[]
    for section in re.split(r"(?m)(?=^\[\[package\]\])",full.decode())[1:]:
     row=tomllib.loads(section)["package"][0]
     if (row["name"],row["version"]) in wanted:sections.append(section.rstrip()+"\n")
    root='[[package]]\nname="trnm-subreaper-consumer-qualification-deps"\nversion="0.0.0"\ndependencies=["anyhow","rustix","sha2"]\n'
    lock=("version = 4\n\n"+"\n".join([*sections,root])).encode();(source/"Cargo.lock").write_bytes(lock)
    rustc=pathlib.Path(os.environ["RUSTC"]).resolve(strict=True);cargo=rustc.with_name("cargo");env=clean_env();env.update(CARGO_NET_OFFLINE="true",CARGO_INCREMENTAL="0",CARGO_BUILD_JOBS="2")
    for key in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","LD_LIBRARY_PATH"):env.pop(key,None)
    v=run([rustc,"--version","--verbose"],"rustc-version",10,env);assert v.startswith(b"rustc 1.95.0 ") and b"host: x86_64-unknown-linux-gnu\n" in v
    seed_lock=lock
    run([cargo,"metadata","--offline","--format-version=1","--filter-platform","x86_64-unknown-linux-gnu","--manifest-path",source/"Cargo.toml"],"private-lock-resolution",60,env)
    lock=(source/"Cargo.lock").read_bytes()
    resolved=tomllib.loads(lock.decode())["package"];registry={(v["name"],v["version"]):v for v in resolved if v.get("source") is not None}
    assert set(registry)<=set(wanted)
    def dependency_ids(row,inventory):
     found=[]
     for spec in row.get("dependencies",[]):
      fields=spec.split();items=[v for v in inventory.values() if v["name"]==fields[0] and (len(fields)==1 or v["version"]==fields[1])]
      assert len(items)==1,(spec,items)
      found.append((items[0]["name"],items[0]["version"],items[0]["source"],items[0]["checksum"]))
     return set(found)
    for key,row in registry.items():
     original=wanted[key]
     assert {k:v for k,v in row.items() if k!="dependencies"}=={k:v for k,v in original.items() if k!="dependencies"}
     actual_deps=dependency_ids(row,registry);prior_deps=dependency_ids(original,{(v["name"],v["version"]):v for v in packages if v.get("source") is not None})
     assert actual_deps<=prior_deps,(key,actual_deps-prior_deps)
     if key in (("anyhow","1.0.103"),("rustix","1.1.6")):assert actual_deps==prior_deps
    roots=[v for v in resolved if v.get("source") is None];assert len(roots)==1 and roots[0]["name"]=="trnm-subreaper-consumer-qualification-deps" and roots[0]["dependencies"]==["anyhow","rustix","sha2"]
    (B/"dependency-lock-resolution.json").write_text(json.dumps({"workspace_lock_sha256":hashlib.sha256(full).hexdigest(),"seed_lock_sha256":hashlib.sha256(seed_lock).hexdigest(),"resolved_lock_sha256":hashlib.sha256(lock).hexdigest(),"registry_versions_and_checksums_exact_from_workspace":True,"original_anyhow_rustix_dependency_edges_exact":True,"unused_seed_packages":sorted(set(wanted)-set(registry))},sort_keys=True,indent=2)+"\n")
    metadata=json.loads(run([cargo,"metadata","--offline","--locked","--format-version=1","--filter-platform","x86_64-unknown-linux-gnu","--manifest-path",source/"Cargo.toml"],"metadata",60,env))
    for name,version,features in [("rustix","1.1.6",{"alloc","default","fs","process","std"}),("anyhow","1.0.103",{"default","std"})]:
     selected=[n for n in metadata["resolve"]["nodes"] if n["id"].endswith("#"+name+"@"+version)];assert len(selected)==1 and set(selected[0]["features"])==features
    paths={R/"trillionnium/Cargo.lock",source/"Cargo.toml",source/"Cargo.lock",source/"src/lib.rs",rustc,cargo,pathlib.Path(sys.executable).resolve(),HERE/"qualify.py"}
    for name in ("cc","ld"):paths.add(pathlib.Path(shutil.which(name)).resolve(strict=True))
    for row in metadata["packages"]:
     folder=pathlib.Path(row["manifest_path"]).parent
     paths|={p for p in folder.rglob("*") if p.is_file() and "target" not in p.parts and ".git" not in p.parts}
    targetlib=pathlib.Path(run([rustc,"--print","target-libdir"],"target-libdir",10,env).decode().strip())
    paths|={p for p in targetlib.iterdir() if p.is_file()}
    before=provenance.capture(paths);(B/"dependency-source-before.json").write_text(json.dumps(before,sort_keys=True,indent=2)+"\n")
    run([cargo,"build","--offline","--locked","--lib","--manifest-path",source/"Cargo.toml","--target-dir",B/"dependency-target","--message-format=json"],"dependencies",120,env)
    assert (source/"Cargo.lock").read_bytes()==lock and (R/"trillionnium/Cargo.lock").read_bytes()==full
    deps=B/"dependency-target/debug/deps";externs=[]
    for name in ("anyhow","rustix","sha2"):
     candidates=list(deps.glob("lib"+name+"-*.rlib"));assert len(candidates)==1,(name,candidates)
     externs+=["--extern",name+"="+str(candidates[0])]

    after=provenance.verify(before)
    save(B/"dependency-source-after.json",after)
    proof={"status":"PASS","inputs":before,"inputs_after":after,
           "workspace_lock_sha256":hashlib.sha256(full).hexdigest(),
           "resolved_lock_sha256":hashlib.sha256(lock).hexdigest()}
    save(B/"dependency-report.json",proof)
    return deps,proof

ORIGINAL_ACCESSORS="\npub fn consumer_install() -> anyhow::Result<()> {\n    TRACE.with(|cell|cell.set(EMPTY));REQUESTS.fetch_add(1,SeqCst);\n    original::install()\n}\npub fn consumer_state() -> (u32,u64,u64) {\n    (original::cached_state(),SET_ATTEMPTS.load(SeqCst),REQUESTS.load(SeqCst))\n}\n"
WAIT_ACCESSOR="\n#[cfg(worker_subreaper_probe)]\npub fn fixture_wait_debug(info:&[u8;128]) -> String {\n    let value=if i32_at(info,16)==0 {None} else {\n        Some(WaitDebug{code:i32_at(info,8),status:i32_at(info,24)})\n    };\n    let other:std::result::Result<Option<WaitDebug>,rustix::io::Errno>=Ok(value);\n    format!(\"{other:?}\")\n}\n"


def compile_pidfd_fixture(out,deps,image):
    """Use the unchanged actual pidfd carrier and the exact ordinary callback."""
    root_out=Path(out);directory=root_out/"pidfd-selected";directory.mkdir()
    before=pidfd.verify(ROOT)
    output_names=pidfd.OUTPUTS
    archive=bytes.fromhex((ROOT/output_names[1]).read_text())
    archive_path=directory/"libtrnm_worker_pidfd.a";archive_path.write_bytes(archive)
    adapter=ROOT/"trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs"
    source=adapter.read_bytes()
    pattern=rb'(?ms)^pub\(super\) unsafe extern "C" fn ordinary_pidfd_open\(pid: u32\) -> i64 \{\n.*?^\}\n'
    selected=re.findall(pattern,source)
    if len(selected)!=1:raise ValueError("one complete fixed ordinary pidfd callback required")
    callback=selected[0]
    pidfd_source=ROOT/"trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs"
    appendix=("\n#[path="+json.dumps(str(pidfd_source))+"] mod native_pidfd;\nmod ordinary_adapter {\n").encode()+callback+b"\n}\nuse ordinary_adapter::ordinary_pidfd_open;\n"
    for name in ("original.rs","binding.rs"):
        (directory/name).write_bytes((root_out/name).read_bytes())
    (directory/"main.rs").write_bytes((HISTORICAL/"rust_boundary.rs").read_bytes()+appendix)
    rustc=Path(os.environ["RUSTC"]).resolve(strict=True);externs=[];dependencies=set()
    for name in ("anyhow","rustix","sha2"):
        found=list(deps.glob("lib"+name+"-*.rlib"))
        if len(found)!=1:raise ValueError("ambiguous actual callback dependency "+name)
        dependencies.add(found[0]);externs+=["--extern",name+"="+str(found[0])]
    metadata=json.loads((deps.parents[2]/"metadata.stdout.raw").read_bytes())
    root_id=metadata["resolve"]["root"]
    for line in (deps.parents[2]/"dependencies.stdout.raw").read_bytes().splitlines():
        row=json.loads(line)
        if row.get("reason")=="compiler-artifact" and row.get("package_id")!=root_id:
            if not row["package_id"].startswith("registry+"):raise ValueError("unexpected callback dependency")
            dependencies|={Path(name) for name in row["filenames"] if name.endswith(".rlib")}
    inputs=dependencies|{rustc,archive_path,directory/"main.rs",directory/"binding.rs",
                         directory/"original.rs",adapter,pidfd_source,image,HERE/"qualify.py"}
    observed=provenance.capture(inputs);save(directory/"compiler-inputs-before.json",observed)
    env=clean_env();env["TRNM_WORKER_SUBREAPER_IMAGE"]=str(image)
    execute([rustc,"--edition=2021","-Dwarnings","-Cpanic=unwind",*oracle.CHECK_CFG,
             "--check-cfg=cfg(worker_subreaper_pidfd_probe)","--cfg","worker_subreaper_probe",
             "--cfg","worker_subreaper_pidfd_probe","-L","dependency="+str(deps),*externs,
             "-L","native="+str(directory),"-l","static=trnm_worker_pidfd",
             directory/"main.rs","-o",directory/"typed-boundary"],
            directory,"compile-selected-pidfd",60,env)
    after=pidfd.verify(ROOT)
    if after!=before:raise ValueError("actual original pidfd carrier changed during callback build")
    result={"status":"COMPILED_ACTUAL_PIDFD_CALLBACK","original_carrier":before,
            "callback_source":{"path":str(adapter),"bytes":len(callback),
                               "sha256":hashlib.sha256(callback).hexdigest()},
            "callback_declaration_copied_literally":True,
            "original_pidfd_module_unchanged":True,"original_default_oracle_unchanged":True,
            "inputs_before":observed,"inputs_after":provenance.verify(observed),
            "archive":provenance.pin(archive_path),"executable":provenance.pin(directory/"typed-boundary")}
    save(directory/"compiler-inputs-after.json",result["inputs_after"])
    save(directory/"build-report.json",result)
    return result

def compile_fixtures(out,deps,image):
    driver,original=oracle.fixture_source()
    (out/"complete-current-default-source.rs").write_bytes(original.pop("source_body"))
    (out/"original-default.rs").write_bytes(driver)
    (out/"original.rs").write_bytes(driver+ORIGINAL_ACCESSORS.encode())
    binding=(HISTORICAL/"binding.rs").read_bytes()
    (out/"binding.rs").write_bytes(binding+WAIT_ACCESSOR.encode())
    (out/"main.rs").write_bytes((HISTORICAL/"rust_boundary.rs").read_bytes())
    save(out/"oracle-source.json",original)
    rustc=Path(os.environ["RUSTC"]).resolve(strict=True)
    externs=[]
    for name in ("anyhow","rustix","sha2"):
        candidates=list(deps.glob("lib"+name+"-*.rlib"))
        if len(candidates)!=1:raise ValueError("Ambiguous actual dependency "+name)
        externs+=["--extern",name+"="+str(candidates[0])]
    metadata=json.loads((deps.parents[2]/"metadata.stdout.raw").read_bytes())
    root_id=metadata["resolve"]["root"];used=set()
    for line in (deps.parents[2]/"dependencies.stdout.raw").read_bytes().splitlines():
        row=json.loads(line)
        if row.get("reason")=="compiler-artifact" and row.get("package_id")!=root_id:
            if not row["package_id"].startswith("registry+"):raise ValueError("Unexpected compiled package")
            used|={Path(name) for name in row["filenames"] if name.endswith(".rlib")}
    source_paths=used|{rustc,out/"original-default.rs",out/"original.rs",out/"binding.rs",
                       out/"main.rs",out/"complete-current-default-source.rs",image,HERE/"qualify.py"}
    initial=provenance.capture(source_paths);save(out/"compiler-inputs-before.json",initial)
    env=clean_env();env["TRNM_WORKER_SUBREAPER_IMAGE"]=str(image)
    common=[rustc,"--edition=2021","-Dwarnings","-Cpanic=unwind",*oracle.CHECK_CFG,
            "--check-cfg=cfg(worker_subreaper_pidfd_probe)",
            "-L","dependency="+str(deps),*externs]
    artifacts={}
    for kind,name in (("bin","original-default"),("cdylib","original-default.so")):
        execute([*common,"--crate-type="+kind,out/"original-default.rs","-o",out/name],
                out,"compile-"+kind,60,env)
        artifacts[name]=provenance.pin(out/name)
    execute([*common,"--cfg","worker_subreaper_probe",out/"main.rs","-o",out/"typed-boundary"],
            out,"compile-typed",60,env)
    artifacts["typed-boundary"]=provenance.pin(out/"typed-boundary")
    save(out/"compiler-inputs-after.json",provenance.verify(initial))
    return original,artifacts

def run_concurrency(out,image,original_sha):
    def one(name):
        for backend,artifact in (("original",out/"original-default.so"),("native",image)):
            execute([sys.executable,"-B","-m","hia.platform.worker_subreaper_consumer_v1.controls",
                     "--backend",backend,"--artifact",artifact,"--original-sha256",original_sha,
                     "--scenario",name,"--output",out/"concurrency"/name/backend],
                    out,"concurrency-"+name+"-"+backend,25)
        return verification.compare(out/"concurrency"/name,name)
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(one,verification.SCENARIOS))

PIDFD_SCENARIOS=(*SCENARIOS,"pidfd-threads","pidfd-zero")

def run_typed(out,scenarios=SCENARIOS):
    def one(name):
        command,raw,_=execute([out/"typed-boundary",name],out,"typed-"+name,25,required=False)
        records=[json.loads(line) for line in raw.splitlines()]
        okay=command["exit_code"]==0 and not command["timed_out"] and records and \
             records[-1]=={"status":"PASS","scenario":name}
        return {"name":name,"status":"PASS" if okay else "FAIL","command":command,"records":records}
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(one,scenarios))

def complete_cases(concurrency,typed,pidfd_typed):
    """Require every named retained scenario exactly once, in its declared order."""
    for rows,names,key in ((concurrency,verification.SCENARIOS,"name"),
                           (typed,SCENARIOS,"name"),(pidfd_typed,PIDFD_SCENARIOS,"name")):
        if not isinstance(rows,list) or len(rows)!=len(names):return False
        if [row.get(key) for row in rows]!=list(names):return False
        if any(row.get("status")!="PASS" for row in rows):return False
    return True

def run(output):
    out=Path(output).absolute()
    if out.resolve()!=out or out.exists() or out.is_relative_to(ROOT):
        raise ValueError("Fresh canonical external qualification output required")
    out.mkdir(parents=True)
    report={"schema":"trnm.worker-subreaper-current-qualification.v2","status":"FAIL",
            "ordinary_dispatch_qualified":False,"whole_worker_native":False,
            "old_shared_qualification_claimed":False,
            "historical_guard_executed_as_current":False,
            "whole_chain_native":False,"committed_source_verified":False}
    try:
        execute(["bash","scripts/project-preflight.sh","--dev"],out,"preflight",60)
        relationship=source_contract.verify()
        before={name:provenance.pin(ROOT/name) for name in source_contract.SOURCES}
        save(out/"source-before.json",before)
        libc=libc_profile.current()
        head=source_contract.git(ROOT,"rev-parse","HEAD").decode().strip()
        status=source_contract.git(ROOT,"status","--porcelain=v1","--untracked-files=all","--",*source_contract.SOURCES)
        deps,dependency=prepare_dependencies(out/"dependency-build")
        construction=constructor.build(out/"construction")
        image=Path(construction["selected_image"]["path"])
        if construction["selected_image"]["sha256"]!=verification.IMAGE_SHA256:
            raise ValueError("The ordinary selected libc/image differs")
        if not set(construction["initial_sources"])<=set(before):
            raise ValueError("Native production read an undeclared source")
        original,artifacts=compile_fixtures(out,deps,image)
        original_sha=artifacts["original-default.so"]["sha256"]
        concurrency=run_concurrency(out,image,original_sha)
        typed=run_typed(out)
        pidfd_build=compile_pidfd_fixture(out,deps,image)
        pidfd_typed=run_typed(out/"pidfd-selected",PIDFD_SCENARIOS)
        after={name:provenance.pin(ROOT/name) for name in source_contract.SOURCES}
        if before!=after:raise ValueError("Complete qualification source interval changed")
        provenance.verify(dependency["inputs"])
        for name,pin in artifacts.items():
            if provenance.pin(out/name)!=pin:raise ValueError("Executed compiler output changed")
        provenance.verify(pidfd_build["inputs_before"])
        if provenance.pin(out/"pidfd-selected/typed-boundary")!=pidfd_build["executable"]:
            raise ValueError("executed actual pidfd callback binary changed")
        libc_profile.require_current(libc)
        if source_contract.git(ROOT,"rev-parse","HEAD").decode().strip()!=head or \
           source_contract.git(ROOT,"status","--porcelain=v1","--untracked-files=all","--",*source_contract.SOURCES)!=status:
            raise ValueError("Git context changed during actual qualification")
        save(out/"source-after.json",after)
        passed=complete_cases(concurrency,typed,pidfd_typed)
        report.update(status="PASS" if passed else "FAIL",head=head,source_contract=relationship,
                      source_before=before,source_after=after,libc=libc,original=original,
                      artifacts=artifacts,concurrency=concurrency,typed=typed,
                      pidfd_typed=pidfd_typed,pidfd_callback_build=pidfd_build,
                      actual_existing_pidfd_adapter_qualified=passed,
                      construction_report=provenance.pin(out/"construction/report.json"),
                      dependency_report=provenance.pin(out/"dependency-build/dependency-report.json"),
                      selected_image=provenance.pin(image),selected_image_path=str(image),
                      native_panic_payload_type_and_message_qualified=passed,
                      native_result_released_before_panic_hook=passed,
                      original_and_native_same_process_typed_comparison=True)
    except BaseException as error:
        report.update(error={"type":type(error).__name__,"message":str(error)},
                      traceback=traceback.format_exc())
    save(out/"report.json",report)
    return report

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    result=run(parser.parse_args().output)
    print(json.dumps({"status":result["status"],"ordinary_dispatch_qualified":False}))
    raise SystemExit(0 if result["status"]=="PASS" else 1)
