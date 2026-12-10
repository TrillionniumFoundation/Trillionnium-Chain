"""Fresh source-bound native TUF/PQ owner and original public API qualification."""
from pathlib import Path
import argparse,concurrent.futures,copy,hashlib,json,os,shutil,subprocess,sys,time,traceback
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from hia.platform.pq_tuf_owner import contract
from hia.platform.pq_tuf_owner.build import Build,require_pq_receipt
from hia.platform.pq_tuf_owner.qualification import cases,original,emitter_controls
from hia.platform.pq_auth.build_owned import Build as PqBuild
from hia.platform.pq_tuf import cases as message_cases,original as message_original
from hia.tools import ml_dsa_original,qualify_ml_dsa

def integrity_controls(out,original_rows,native_rows,inputs,native_build):
    out.mkdir()
    controls=[]
    def rejected(name,action):
        try:action()
        except (ValueError,AssertionError):controls.append(name)
        else:raise ValueError("Changed evidence was accepted: "+name)
    temporary=out/"changed-source"
    for name in contract.PINS:
        target=temporary/name;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((contract.ROOT/name).read_bytes())
    for name in contract.PINS:
        target=temporary/name;raw=target.read_bytes();target.write_bytes(raw+b"\n")
        rejected("source:"+name,lambda:contract.require_source_pins(temporary))
        target.write_bytes(raw)
    image=native_build/"pq-tuf-owned.so"
    changed=out/"changed-image.bin";raw=image.read_bytes()
    changed.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    rejected("image",lambda:contract.require_identity(changed,contract.IMAGE))
    object_file=native_build/"tuf-owned.o";raw=object_file.read_bytes()
    changed_object=out/"changed-object.bin";changed_object.write_bytes(raw+b"\0")
    rejected("object",lambda:contract.require_identity(changed_object,contract.OWNER_OBJECT))
    rejected("missing-row",lambda:contract.compare(original_rows,native_rows[:-1],inputs))
    rejected("reordered-rows",lambda:contract.compare(original_rows,list(reversed(native_rows)),inputs))
    modified=list(native_rows);modified[0]=copy.deepcopy(modified[0]);modified[0]["normalized_hex"]+="00"
    rejected("changed-normalized-value",lambda:contract.compare(original_rows,modified,inputs))
    modified=list(native_rows);modified[0]=copy.deepcopy(modified[0]);modified[0]["sign"]["signature_hex"]="00"
    rejected("changed-signature",lambda:contract.compare(original_rows,modified,inputs))
    inherited=json.loads((native_build/"pq-dependency/build.json").read_text())
    compiler="87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
    for name in ("native-exit","native-timeout","compiler-identity","missing-native","stage-exit","missing-stage"):
        modified=copy.deepcopy(inherited)
        compiler_row=next(r for r in modified["native_invocations"] if "executable_sha256" in r)
        if name=="native-exit":compiler_row["exit_code"]=2
        elif name=="native-timeout":compiler_row["timed_out"]=True
        elif name=="compiler-identity":compiler_row["executable_sha256"]="0"*64
        elif name=="missing-native":modified["native_invocations"].remove(compiler_row)
        elif name=="stage-exit":modified["stages"][0]["exit_code"]=1
        else:modified["stages"].pop()
        (out/("pq-"+name+".json")).write_text(json.dumps(modified,indent=2,sort_keys=True)+"\n")
        rejected("pq-"+name,lambda:require_pq_receipt(modified,compiler))
    assert len(controls)==16
    report={"status":"PASS","controls":16,"names":controls,"runtime_fault_injection":False}
    (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return {"status":"PASS","controls":16}

def qualify(output,*,rust_bin,provider_environment,original_base=None,full_original_base=None):
    ml_dsa_original.check_environment(ROOT,os.environ)
    contract.require_source_pins()
    out=Path(output).absolute()
    if out.exists() or out.is_symlink() or out!=out.resolve():raise ValueError("Use a fresh absolute nonsymbolic qualification directory")
    out.mkdir(mode=0o700)
    before=contract.sources();started=time.monotonic()
    report={"schema":"trnm.pq-tuf-sameprocess-owner-qualification.v1","status":"FAIL",
        "limits":contract.LIMITS,"open_scope":contract.OPEN,"source_inputs":before,
        "actual_public_original_and_native":False,"runtime_host_business_proxy":False}
    def save():
        report["seconds"]=time.monotonic()-started
        (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    def command(label,args,timeout):
        directory=out/label;directory.mkdir()
        receipt={"label":label,"argv":list(map(str,args)),"cwd":str(ROOT),"timeout_seconds":timeout}
        start=time.monotonic()
        with (directory/"stdout.raw").open("xb") as stdout,(directory/"stderr.raw").open("xb") as stderr:
            try:
                p=subprocess.run(receipt["argv"],cwd=ROOT,stdout=stdout,stderr=stderr,timeout=timeout,check=False)
                receipt.update(exit_code=p.returncode,timed_out=False)
            except subprocess.TimeoutExpired:
                receipt.update(exit_code=None,timed_out=True)
        receipt.update(seconds=time.monotonic()-start,stdout=contract.file_identity(directory/"stdout.raw"),
                       stderr=contract.file_identity(directory/"stderr.raw"))
        (directory/"receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
        if receipt["exit_code"]!=0 or receipt["timed_out"]:raise ValueError("Qualification command failed: "+label)
        return receipt
    save()
    try:
        command("preflight",["bash","scripts/project-preflight.sh","--audit"],30)
        for name,value in before.items():
            target=out/"source"/name;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/name).read_bytes());contract.require_identity(target,value)
        (out/"source-before.json").write_text(json.dumps(before,indent=2,sort_keys=True)+"\n")
        full_target=out/"full-original"
        if full_original_base is None:
            command("full-original-command",[sys.executable,"-B","-m","hia.tools.ml_dsa_original",
                "--repository",ROOT,"--output",full_target,"--rust-bin",rust_bin,
                "--provider-environment",provider_environment],1200)
            reused=False
        else:
            source=Path(full_original_base).absolute()
            value=json.loads((source/"report.json").read_text())
            qualify_ml_dsa.validate_original(value,source,qualify_ml_dsa.sources())
            shutil.copytree(source,full_target,ignore=shutil.ignore_patterns("target"),symlinks=False)
            reused=True
        full=json.loads((full_target/"report.json").read_text())
        qualify_ml_dsa.validate_original(full,full_target,qualify_ml_dsa.sources())
        report["full_original"]={"tests":343,"doctests":2,"source_bound_reused":reused,
            "report":contract.file_identity(full_target/"report.json")}
        PqBuild(out/"pq-native").run()
        build=Build(out/"native",out/"pq-native").run()
        if build["final_image"]!=contract.IMAGE:raise ValueError("Combined native image differs")
        emitter_controls.run(out/"native",out/"emitter-controls")
        corpus=out/"corpus.jsonl";corpus.write_bytes(cases.canonical_bytes())
        inputs=[json.loads(row) for row in corpus.read_bytes().splitlines()]
        if original_base is None:
            typed=out/"presign-corpus.jsonl";typed.write_bytes(message_cases.canonical_bytes())
            message_original.run(out/"original-tuf",typed,Path(rust_bin),Path(provider_environment))
            original_base=out/"original-tuf"
            reused_tuf=False
        else:
            original_base=Path(original_base).absolute();reused_tuf=True
        original_dependency=json.loads((original_base/"report.json").read_text())
        rust_expected=contract.file_identity(Path(rust_bin)/"rustc")
        actual_rust=original_dependency["actual_rust_tools"]["rustc"]
        if rust_expected!={k:actual_rust[k] for k in ("bytes","sha256")}:
            raise ValueError("Explicit original Rust family differs")
        if contract.file_identity(Path(provider_environment))!=original_dependency["provider_environment"]:
            raise ValueError("Explicit original provider environment differs")
        report["original_dependency_reused"]=reused_tuf
        report["original_dependency_report"]=contract.file_identity(original_base/"report.json")
        save()
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            jobs={
                "original-public":pool.submit(original.run,original_base,out/"original-public",corpus),
                "native-public":pool.submit(command,"native-public-command",[
                    sys.executable,"-I","-S","-B",HERE/"qualification/native_cases.py",
                    "--image",out/"native/pq-tuf-owned.so","--image-sha256",contract.IMAGE["sha256"],
                    "--corpus",corpus,"--output",out/"native-public"],240),
                "normal-controls":pool.submit(command,"normal-controls-command",[
                    sys.executable,"-I","-S","-B",HERE/"qualification/controls.py",
                    "--image",out/"native/pq-tuf-owned.so","--image-sha256",contract.IMAGE["sha256"],
                    "--output",out/"normal-controls"],240),
            }
            outcomes={};failures={}
            for name,future in jobs.items():
                try:outcomes[name]=future.result()
                except BaseException as e:failures[name]=repr(e)
            report["parallel_outcomes"]={name:{"status":"PASS"} for name in outcomes}
            if failures:report["parallel_failures"]=failures;save();raise ValueError("Public qualification stage failed: "+repr(failures))
        a=[json.loads(x) for x in (out/"original-public/observations.jsonl").read_text().splitlines()]
        b=[json.loads(x) for x in (out/"native-public/observations.jsonl").read_text().splitlines()]
        comparison=contract.compare(a,b,inputs)
        (out/"comparison.json").write_text(json.dumps(comparison,indent=2,sort_keys=True)+"\n")
        integrity=integrity_controls(out/"source-integrity-controls",a,b,inputs,out/"native")
        after=contract.sources()
        if after!=before:raise ValueError("Source changed during qualification")
        (out/"source-after.json").write_text(json.dumps(after,indent=2,sort_keys=True)+"\n")
        # Full original's immutable retained test executables and exact streams
        # remain part of this evidence tree. No metadata-only reuse is accepted.
        retained={p.relative_to(out).as_posix():contract.file_identity(p) for p in sorted(out.rglob("*"))
                  if p.is_file() and p!=out/"report.json" and "target" not in p.relative_to(out).parts}
        report.update(status="PASS",source_after=after,source_integrity_controls=integrity,
            actual_public_original_and_native=True,comparison=comparison,retained_files=retained,
            image=contract.IMAGE,original_observations=contract.file_identity(out/"original-public/observations.jsonl"),
            native_observations=contract.file_identity(out/"native-public/observations.jsonl"))
        save()
        contract.validate(out)
        return report
    except BaseException:
        report.update(status="FAIL",traceback=traceback.format_exc());save();raise

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--rust-bin",type=Path,required=True)
    p.add_argument("--provider-environment",type=Path,required=True)
    p.add_argument("--original-base",type=Path);p.add_argument("--full-original-base",type=Path)
    a=p.parse_args()
    result=qualify(a.output,rust_bin=a.rust_bin,provider_environment=a.provider_environment,
        original_base=a.original_base,full_original_base=a.full_original_base)
    print(json.dumps({"status":result["status"],"comparison":result["comparison"],"seconds":result["seconds"]},sort_keys=True))
