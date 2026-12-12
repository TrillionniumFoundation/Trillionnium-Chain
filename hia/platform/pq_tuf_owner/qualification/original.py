"""Bind a completed complete original build, then compile a fresh public caller."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,sys,time,tomllib,traceback
ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from hia.platform.pq_auth.build_owned import identity
from hia.tools.ml_dsa_original import check_environment
CRATES=("trnm_crypto_primitives","trnm_protocol","serde_json","zeroize","hex")
FEATURES=["default","pq-native-openssl","w1-selfhost-transcript"]
FEATURE_GRAPH={"trnm_crypto_primitives":FEATURES,"trnm_protocol":[],
    "serde_json":["default","std"],"zeroize":["alloc","default"],"hex":["alloc","default","std"]}
LIBRARY_PROFILE={"debug_assertions":True,"debuginfo":2,"opt_level":"0","overflow_checks":True,"test":False}

def run(base,output,corpus):
    check_environment(ROOT,os.environ)
    base=Path(base).absolute();out=Path(output).absolute();corpus=Path(corpus).absolute()
    assert base==base.resolve() and out==out.resolve() and not out.exists()
    out.mkdir(mode=0o700)
    started=time.monotonic()
    report={"schema":"trnm.tuf-owner-original-public-observer.v1","status":"FAIL","stages":[],
        "original_base":str(base),"reused_complete_source_bound_dependency_build":True,
        "fresh_public_observer_compiled":False,"native_executed":False,"whole_ci":False}
    def save():
        report["seconds"]=time.monotonic()-started
        (out/"report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    def command(name,argv,timeout):
        stage=out/name;stage.mkdir()
        start=time.monotonic()
        receipt={"argv":list(map(str,argv)),"cwd":str(ROOT),"timeout_seconds":timeout}
        with (stage/"stdout.raw").open("xb") as stdout,(stage/"stderr.raw").open("xb") as stderr:
            try:
                result=subprocess.run(receipt["argv"],cwd=ROOT,stdout=stdout,stderr=stderr,timeout=timeout,check=False)
                receipt.update(exit_code=result.returncode,timed_out=False)
            except subprocess.TimeoutExpired:
                receipt.update(exit_code=None,timed_out=True)
        receipt.update(seconds=time.monotonic()-start,stdout=identity(stage/"stdout.raw"),stderr=identity(stage/"stderr.raw"))
        (stage/"receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
        report["stages"].append(receipt);save()
        assert receipt["exit_code"]==0 and not receipt["timed_out"],name
        return (stage/"stdout.raw").read_bytes()
    sources={};artifacts={};inputs={}
    try:
        command("preflight",["bash","scripts/project-preflight.sh","--audit"],30)
        proof=json.loads((base/"report.json").read_text())
        assert proof["status"]=="PASS" and proof["source_after"]=="PASS"
        assert proof["original_production_bytes_preserved"] is True
        assert proof["original_cases"]==206 and proof["public_sign_verify_crosschecks"]==3
        assert len(proof["binaries"])==2
        assert {r["target"]["name"] for r in proof["binaries"]}=={"tuf_tap21","trnm_crypto_primitives"}
        assert all(row["profile"]=={**LIBRARY_PROFILE,"opt_level":"3","test":True}
                   and row["features"]==FEATURES for row in proof["binaries"])
        assert len(next(r for r in proof["binaries"] if r["target"]["name"]=="tuf_tap21")["roster"])==8
        isolated=base/"isolated-source"
        sources=proof["isolated_source"]
        for name,value in sources.items():assert identity(isolated/name)==value,("original source",name)
        for name,value in proof["original_source"].items():
            if name.startswith("trillionnium/") or name=="rust-toolchain.toml":
                assert identity(ROOT/name)==value,("local original differs",name)
        declaration=bytes.fromhex(proof["appended_declaration_hex"])
        original="trillionnium/crates/trnm-crypto-primitives/src/pq_auth/tuf.rs"
        assert (isolated/original).read_bytes()==(ROOT/original).read_bytes()+declaration
        inputs={"report.json":identity(base/"report.json")}
        recorded=out/"dependency-proof";recorded.mkdir()
        shutil.copyfile(base/"report.json",recorded/"report.json")
        stage_names=[row["stage"] for row in proof["stages"]]
        assert len(stage_names)==len(set(stage_names))==8
        assert set(stage_names)=={"preflight","rustc-version","metadata","original-build",
            "list-trnm_crypto_primitives","execute-trnm_crypto_primitives","list-tuf_tap21","execute-tuf_tap21"}
        for stage in proof["stages"]:
            name=stage["stage"];assert stage["status"]=="PASS" and stage["exit_code"]==0 and not stage["timed_out"]
            target=recorded/name;target.mkdir()
            for stream in ("stdout","stderr"):
                p=base/name/(stream+".raw");assert identity(p)==stage[stream]
                shutil.copyfile(p,target/p.name);inputs[name+"/"+p.name]=identity(p)
            assert json.loads((base/name/"receipt.json").read_text())==stage,("stage receipt",name)
            shutil.copyfile(base/name/"receipt.json",target/"receipt.json")
            inputs[name+"/receipt.json"]=identity(base/name/"receipt.json")
        for row in proof["binaries"]:
            p=base/row["retained"];assert identity(p)==row["binary"]
            inputs[row["retained"]]=identity(p)
        tools=proof["actual_rust_tools"]
        for value in tools.values():
            assert identity(Path(value["path"]))=={k:value[k] for k in ("bytes","sha256")}
        rustc=Path(tools["rustc"]["path"])
        report["rustc"]={"path":str(rustc),**identity(rustc)}
        command("rustc-version",[rustc,"--version","--verbose"],30)
        stage_map={row["stage"]:row for row in proof["stages"]}
        manifest=str(isolated/"trillionnium/Cargo.toml")
        expected_commands={
            "metadata":[tools["cargo"]["path"],"metadata","--locked","--offline","--all-features",
                        "--format-version=1","--manifest-path",manifest],
            "original-build":[tools["cargo"]["path"],"test","--locked","--offline","-p",
                        "trnm-crypto-primitives","--all-features","--lib","--test","tuf_tap21",
                        "--no-run","--message-format=json","--manifest-path",manifest]}
        for label,argv in expected_commands.items():
            stage=stage_map[label]
            assert stage["argv"]==argv and stage["cwd"]==str(isolated)
            assert stage["wall_limit_seconds"]==(480 if label=="original-build" else 180)
        metadata=json.loads((base/"metadata/stdout.raw").read_text())
        packages={row["id"]:row for row in metadata["packages"]}
        assert len(packages)==len(metadata["packages"])
        assert metadata["target_directory"]==str(base/"target")
        locked=tomllib.loads((isolated/"trillionnium/Cargo.lock").read_text())["package"]
        records=[json.loads(line) for line in (base/"original-build/stdout.raw").read_text().splitlines()]
        finished=[row for row in records if row.get("reason")=="build-finished"]
        assert len(finished)==1 and finished[0].get("success") is True
        chosen={};bindings={}
        native_paths=set()
        for row in records:
            if row.get("reason")=="compiler-artifact":
                for name in row["filenames"]:
                    path=Path(name)
                    if path.suffix in (".rlib",".rmeta",".so"):
                        artifacts[str(path)]=identity(path)
                if row["target"]["name"] in CRATES and row["target"]["kind"]==["lib"] and not row["profile"]["test"]:
                    name=row["target"]["name"];assert name not in chosen
                    chosen[name]=row
            elif row.get("reason")=="build-script-executed":
                for item in row["linked_paths"]:
                    assert item.startswith("native=")
                    p=Path(item[7:]);native_paths.add(p)
                    for path in p.glob("*.a"):artifacts[str(path)]=identity(path)
        assert set(chosen)==set(CRATES)
        deps=base/"target/debug/deps";assert deps.is_dir()
        for name,row in chosen.items():
            expected={**LIBRARY_PROFILE,"opt_level":"3" if name in ("trnm_crypto_primitives","trnm_protocol") else "0"}
            assert row["profile"]==expected,("original library profile",name)
            assert row["features"]==FEATURE_GRAPH[name],("original library features",name)
            package=packages[row["package_id"]]
            assert row["target"] in package["targets"],("original Cargo target",name)
            assert len([item for item in package["targets"] if item==row["target"]])==1
            matching=[item for item in locked if item["name"]==package["name"] and item["version"]==package["version"]
                      and item.get("source")==package.get("source")]
            assert len(matching)==1,("original locked package",name)
            if name in ("trnm_crypto_primitives","trnm_protocol"):
                crate=isolated/"trillionnium/crates"/name.replace("_","-")
                assert package["manifest_path"]==str(crate/"Cargo.toml")
                assert row["target"]["src_path"]==str(crate/"src/lib.rs")
            paths=[Path(p) for p in row["filenames"] if p.endswith(".rlib")]
            assert len(paths)==1 and paths[0].parent==deps and paths[0]==paths[0].resolve()
            bindings[name]={"package_id":row["package_id"],"target":row["target"],
                "features":row["features"],"profile":row["profile"],"locked_package":matching[0],
                "metadata_package":package,"library":str(paths[0]),"identity":artifacts[str(paths[0])]}
        source=HERE/"rust_reference.rs";source_before=identity(source)
        shutil.copyfile(source,out/"rust_reference.rs")
        shutil.copyfile(corpus,out/"corpus.jsonl")
        assert identity(out/"corpus.jsonl")==identity(corpus)
        report.update(source_before=source_before,corpus=identity(corpus),
            dependency_report=inputs["report.json"],dependency_streams=inputs,
            library_inputs=artifacts,original_production_source=proof["original_source"],
            appended_original_source=sources,selected_artifacts=chosen,selected_artifact_bindings=bindings,
            source_bound_binaries=proof["binaries"],serde_graph=proof["serde_graph"])
        save()
        binary=out/"original-public"
        argv=[rustc,"--edition=2021","-D","warnings","-C","opt-level=3","-C","debug-assertions=yes",
            "-C","overflow-checks=yes","-C","debuginfo=2","--crate-name","trnm_tuf_public_observer",
            source,"-L","dependency="+str(deps)]
        for name,row in chosen.items():
            paths=[Path(p) for p in row["filenames"] if p.endswith(".rlib")];assert len(paths)==1
            argv+=["--extern",name+"="+str(paths[0])]
        for path in sorted(native_paths):argv+=["-L","native="+str(path)]
        argv+=["-o",binary]
        command("compile",argv,180)
        report.update(fresh_public_observer_compiled=True,binary=identity(binary));save()
        command("execute",[binary,corpus,out/"observations.jsonl"],240)
        names=[json.loads(line)["name"] for line in corpus.read_text().splitlines()]
        observed=[json.loads(line) for line in (out/"observations.jsonl").read_text().splitlines()]
        assert [r["name"] for r in observed]==names
        assert all(row["input_unchanged"] is True for row in observed)
        for name,value in sources.items():assert identity(isolated/name)==value,("source after",name)
        for name,value in artifacts.items():assert identity(Path(name))==value,("artifact after",name)
        for name,value in inputs.items():assert identity(base/name)==value,("input after",name)
        assert identity(source)==source_before and identity(corpus)==report["corpus"]
        for value in tools.values():
            assert identity(Path(value["path"]))=={k:value[k] for k in ("bytes","sha256")}
        report.update(status="PASS",cases=len(observed),variants=sum(len(r["variants"]) for r in observed),
            observations=identity(out/"observations.jsonl"),source_after="PASS",artifacts_after="PASS")
        return report
    except BaseException:
        report["traceback"]=traceback.format_exc();raise
    finally:save()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--corpus",type=Path,required=True);a=p.parse_args()
    r=run(a.base,a.output,a.corpus)
    print(json.dumps({k:r[k] for k in ("status","cases","variants","seconds")},sort_keys=True))
