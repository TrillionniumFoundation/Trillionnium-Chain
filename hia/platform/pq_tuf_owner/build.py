"""Build the same-process TUF owner from actual HIA and byte-bound PQ objects."""
from __future__ import annotations
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys, time, traceback
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from hia.platform.pq_auth.build_owned import Build as RecordedBuild, identity
from hia.tools.toolchain import build_native, checked_source
from hia.tools import ml_dsa_original

PRESIGN_SHA256="4fb6e99a6abb95c4cbc150960446a6ea63b7f1d76b30826431f6622bd844d5e1"
PQ_OBJECTS=("auth-private.o","verify-private.o","profile-private.o","owned.o")

def require_pq_receipt(receipt,compiler_sha256):
    def need(value,message):
        if not value:raise ValueError("Invalid inherited PQ build: "+message)
    names={"auth","verify","profile","owned-emitter"}
    need(receipt.get("status")=="PASS","failed build")
    units=receipt.get("builds")
    need(isinstance(units,list) and len(units)==4 and {r["name"] for r in units}==names,"missing/duplicate native unit")
    stages=receipt.get("stages")
    expected=["preflight","rename-auth","rename-verify","rename-profile","emit-owned","inspect-owned","link-owned","public-symbols"]
    need(isinstance(stages,list) and [r["name"] for r in stages]==expected,"missing/changed stage roster")
    need(all(r.get("exit_code")==0 and r.get("timed_out") is False for r in stages),"failed/timed-out stage")
    invocations=receipt.get("native_invocations")
    need(isinstance(invocations,list) and len(invocations)==13,"missing native invocation")
    need(len({r["name"] for r in invocations})==13,"duplicate native invocation")
    need(all(r.get("unit") in names and r.get("exit_code")==0 and r.get("timed_out") is False
             for r in invocations),"failed/timed-out native invocation")
    for unit in units:
        name=unit["name"];proof=unit["receipt"]
        need(proof.get("compiler_sha256")==compiler_sha256,"unit compiler identity")
        need(proof["claims"]["fallback_used"] is False and proof["claims"]["python_emitter_used"] is False,"compiler fallback")
        rows=[r for r in invocations if r["unit"]==name]
        actual=[r for r in rows if "executable_sha256" in r]
        need(len(rows)==(4 if name=="owned-emitter" else 3) and len(actual)==1,"incomplete per-unit compiler graph")
        if name=="owned-emitter":
            need(rows[-1]["argv"][0]=="ld" and proof["kind"]=="shared" and proof["claims"]["external_linker_used"] is True,"missing emitter linker")
        else:need(proof["kind"]=="object" and proof["claims"]["external_linker_used"] is False,"changed object compiler graph")
        call=actual[0]
        need(len(call["argv"])==1 and call["argv"][0].startswith("/proc/self/fd/"),"compiler was not held executable")
        need(call["executable_sha256"]==compiler_sha256,"actual compiler identity")
        need(call["input_sha256"]==proof["compiler_wire_sha256"],"compiler request differs")
        need(call["stdout"]["sha256"]==proof["object_sha256"] and call["stdout"]["bytes"]>0,"compiler output differs")
        if name!="owned-emitter":
            need(call["stdout"]["sha256"]==proof["artifact_sha256"] and call["stdout"]["bytes"]==proof["artifact_bytes"],"unlinked object differs")
        need(call["environment"]=={"PATH":""} and call["pass_fds"]==[int(call["argv"][0].rsplit("/",1)[1])],"compiler holding environment differs")

class Build(RecordedBuild):
    def __init__(self,output,pq_build):
        super().__init__(output)
        self.pq_build=pq_build.absolute()
        self.report.update(schema="trnm.tuf-sameprocess-owner-build.v1",
            same_process_tuf_owner=True, business_runtime_host_proxy=False,
            full_original_public_api_qualified=False, release_qualified=False)

    def bind_pq(self):
        source=self.pq_build
        receipt_path=source/"build.json"
        receipt=json.loads(receipt_path.read_text())
        require_pq_receipt(receipt,os.environ["HIA_NATIVE_COMPILER_SHA256"])
        assert receipt["status"]=="PASS"
        assert receipt["source_before"]==receipt["source_after"]
        assert receipt["exports"]==sorted(json.loads((ROOT/"hia/platform/pq_auth/owned_exports.json").read_text())["exports"])
        target=self.output/"pq-dependency"
        target.mkdir()
        (target/"build.json").write_bytes(receipt_path.read_bytes())
        assert identity(target/"build.json")==identity(receipt_path)
        for name,value in receipt["source_before"].items():
            assert identity(ROOT/name)==value
            assert identity(source/"inputs"/name)==value
            self.capture(ROOT/name)
        copied={}
        for name in PQ_OBJECTS:
            value=identity(source/name)
            assert value==receipt["artifacts"][name]
            path=target/name
            path.write_bytes((source/name).read_bytes())
            assert identity(path)==value
            copied[name]=value
        for row in receipt["builds"]:
            claims=row["receipt"]["claims"]
            assert claims["fallback_used"] is False and claims["python_emitter_used"] is False
        for row in receipt["native_invocations"]:
            for label in ("stdin","stdout","stderr"):
                original=source/(row["name"]+"."+label+".raw")
                if label=="stdin":
                    assert identity(original)=={"bytes":row["input_bytes"],"sha256":row["input_sha256"]}
                else:
                    assert identity(original)=={key:row[label][key] for key in ("bytes","sha256")}
                (target/original.name).write_bytes(original.read_bytes())
                assert identity(target/original.name)==identity(original)
        for name,value in receipt["artifacts"].items():
            assert identity(source/name)==value,("PQ artifact changed",name)
        for unit in receipt["builds"]:
            proof=unit["receipt"];name=unit["name"]
            artifact=source/(name+(".so" if name=="owned-emitter" else ".o"))
            assert identity(artifact)=={"bytes":proof["artifact_bytes"],"sha256":proof["artifact_sha256"]}
        self.report["pq_dependency"]={"directory":str(source),"receipt":identity(receipt_path),
            "copied_objects":copied,"original_final_image":identity(source/"pq-owned.so"),
            "unchanged_source_inputs":len(receipt["source_before"]),
            "copied_actual_compiler_streams":len(receipt["native_invocations"])}
        self.save()

    def native_unit(self,name,source,symbol):
        _,composed,_,_,inputs=checked_source(source)
        for path,raw in inputs:
            self.capture(path)
            assert (self.output/"inputs"/path.relative_to(ROOT)).read_bytes()==raw
        (self.output/(name+".hepta")).write_bytes(composed)
        target=self.output/(name+(".o" if symbol else ".so"))
        actual_run=subprocess.run
        invocations=[]
        def observed_run(argv,**kwargs):
            args=list(map(str,argv))
            label=f"native-{name}-{len(invocations):02d}"
            data=kwargs.get("input",b"")
            assert isinstance(data,bytes)
            row={"name":label,"unit":name,"argv":args,
                "cwd":str(kwargs.get("cwd",Path.cwd())),
                "wall_limit_seconds":kwargs.get("timeout"),"environment":kwargs.get("env"),
                "pass_fds":list(kwargs.get("pass_fds",())),
                "input_bytes":len(data),"input_sha256":hashlib.sha256(data).hexdigest()}
            (self.output/(label+".stdin.raw")).write_bytes(data)
            if args[0].startswith("/proc/self/fd/"):
                row["executable_sha256"]=hashlib.sha256(Path(args[0]).read_bytes()).hexdigest()
            started=time.monotonic();stdout=stderr=b""
            try:
                result=actual_run(argv,**kwargs)
                stdout,stderr=result.stdout or b"",result.stderr or b""
                row.update(exit_code=result.returncode,timed_out=False)
                return result
            except subprocess.TimeoutExpired as error:
                stdout,stderr=error.stdout or b"",error.stderr or b""
                row.update(exit_code=None,timed_out=True);raise
            except subprocess.CalledProcessError as error:
                stdout,stderr=error.stdout or b"",error.stderr or b""
                row.update(exit_code=error.returncode,timed_out=False);raise
            finally:
                for label2,raw in (("stdout",stdout),("stderr",stderr)):
                    if isinstance(raw,str):raw=raw.encode()
                    path=self.output/(label+"."+label2+".raw");path.write_bytes(raw)
                    row[label2]={"path":path.name,**identity(path)}
                row["seconds"]=time.monotonic()-started
                invocations.append(row);self.report["native_invocations"].append(row)
                (self.output/(label+".receipt.json")).write_text(json.dumps(row,sort_keys=True,indent=2)+"\n")
                self.save()
        with patch.object(subprocess,"run",observed_run):
            receipt,document=build_native(source,target,byte_exports=("f0",),
                kind="object" if symbol else "shared",backend="selfhost",
                compiler=os.environ["HIA_NATIVE_COMPILER"],
                compiler_sha256=os.environ["HIA_NATIVE_COMPILER_SHA256"])
        (self.output/(name+".core.json")).write_text(json.dumps(document,sort_keys=True,separators=(",",":"))+"\n")
        assert receipt["claims"]["fallback_used"] is False
        assert receipt["claims"]["python_emitter_used"] is False
        self.report["builds"].append({"name":name,"receipt":receipt,
            "functions":len(document["functions"]),
            "ops":sum(len(b["ops"]) for fn in document["functions"] for b in fn["blocks"])})
        self.save()
        if symbol:
            self.stage("rename-"+name,[self.platform["objcopy"],"--redefine-sym","f0="+symbol,
                target,self.output/(name+"-private.o")])

    def run(self):
        try:
            for name in ("scripts/project-preflight.sh","trillionnium/Cargo.toml",
                         *ml_dsa_original.boundary_inputs(ROOT)):
                self.capture(ROOT/name)
            self.stage("preflight",ml_dsa_original.PREFLIGHT_COMMAND)
            for path in sorted(HERE.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts:
                    self.capture(path)
            for name in ("hia/platform/model_state_owner/authoring/structured_ssa.py",
                         "hia/platform/pq_auth/build_owned.py",
                         "hia/platform/pq_auth/qualification/contract.py",
                         "hia/tools/ml_dsa_original.py","hia/tools/toolchain.py",
                         "hia/toolchain.lock.json","hia/qualification/compiler-binding.json"):
                self.capture(ROOT/name)
            assert identity(ROOT/"hia/platform/pq_tuf/presign.hepta")["sha256"]==PRESIGN_SHA256
            self.platform={}
            for name in ("ld","objcopy","objdump","nm","as","readelf"):
                path=Path("/usr/bin",name).resolve(strict=True)
                self.platform[name]=str(path)
                self.report["platform_tools"][name]={"path":str(path),**identity(path)}
            self.bind_pq()
            self.stage("check-value-authoring",[sys.executable,"-I","-S","-B",
                HERE/"authoring/generate_value.py","--check","--receipt",self.output/"value-authoring.json"])
            self.stage("check-owner-authoring",[sys.executable,"-I","-S","-B",
                HERE/"authoring/generate_owner.py","--check","--receipt",self.output/"owner-authoring.json"])
            for name,source,symbol in (
                ("presign",ROOT/"hia/platform/pq_tuf/presign.hepta","trnm_tuf_presign_private"),
                ("value",HERE/"value.hepta","trnm_tuf_value_private"),
                ("tuf-owned-emitter",HERE/"owned_emitter.hepta",None)):
                self.native_unit(name,source,symbol)
            emitted=self.output/"tuf-owned.o"
            request={"image":str(self.output/"tuf-owned-emitter.so"),
                "sha256":identity(self.output/"tuf-owned-emitter.so")["sha256"],"output":str(emitted)}
            observed=json.loads(self.stage("emit-tuf-owned",[sys.executable,"-I","-S","-B",HERE/"emit_owned.py"],
                json.dumps(request).encode()))
            assert observed["status"]=="PASS" and observed["host_compiler_modules_loaded"]==[]
            assert identity(emitted)=={"bytes":observed["object_bytes"],"sha256":observed["object_sha256"]}
            reference=self.output/"tuf-reference.o"
            self.stage("independent-reference",[self.platform["as"],"--64",HERE/"owner_linux_x64.S","-o",reference])
            assert emitted.read_bytes()==reference.read_bytes()
            assert identity(emitted)["sha256"]==json.loads((self.output/"owner-authoring.json").read_text())["owner_object_sha256"]
            self.stage("inspect-tuf-owned",[self.platform["objdump"],"-dr","-Mintel",emitted])
            self.stage("inspect-tuf-relocations",[self.platform["readelf"],"-rW",emitted])
            final=self.output/"pq-tuf-owned.so"
            self.stage("link-owned",[self.platform["ld"],"-m","elf_x86_64","-shared","-z","defs",
                "-z","noexecstack","-z","relro","-z","now","--build-id=none","--hash-style=both",
                "-Bsymbolic-functions","--version-script="+str(HERE/"owned.map"),
                emitted,self.output/"presign-private.o",self.output/"value-private.o",
                *[self.output/"pq-dependency"/name for name in PQ_OBJECTS],"-lc","-o",final])
            symbols=self.stage("public-symbols",[self.platform["nm"],"-D","--defined-only",final]).decode().splitlines()
            actual=sorted(row.split()[-1] for row in symbols if row.strip())
            expected=sorted(json.loads((HERE/"owned_exports.json").read_text())["exports"])
            assert actual==expected and len(actual)==len(set(actual))==71
            dynamic=self.stage("dynamic-dependencies",[self.platform["readelf"],"-dW",final]).decode()
            needed=[row for row in dynamic.splitlines() if "(NEEDED)" in row]
            assert len(needed)==1 and "[libc.so.6]" in needed[0]
            self.stage("inspect-final",[self.platform["objdump"],"-d","-Mintel",final])
            after={name:identity(ROOT/name) for name in self.sources}
            assert after==self.sources
            for row in self.report["platform_tools"].values():
                assert identity(Path(row["path"]))=={key:row[key] for key in ("bytes","sha256")}
            self.report.update(status="PASS",source_after=after,exports=actual,
                emitted_object=identity(emitted),reference_object=identity(reference),
                final_image=identity(final),needed=needed,
                artifacts={path.relative_to(self.output).as_posix():identity(path)
                    for path in self.output.rglob("*") if path.is_file() and path.suffix in (".o",".so",".hepta")})
            return self.report
        except BaseException:
            self.report["traceback"]=traceback.format_exc();raise
        finally:self.save()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--pq-build",type=Path,required=True)
    a=p.parse_args()
    result=Build(a.output,a.pq_build).run()
    print(json.dumps({"status":result["status"],"final_image":result["final_image"],
        "exports":len(result["exports"]),"seconds":result["seconds"]},sort_keys=True))
