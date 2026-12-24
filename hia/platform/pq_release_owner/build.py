"""Build a native HIA root/preparation owner with unchanged actual PQ objects."""
from __future__ import annotations
from pathlib import Path
import argparse,hashlib,json,os,re,sys,traceback
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from hia.platform.pq_tuf_owner.build import Build as BoundBuild,PQ_OBJECTS
from hia.platform.pq_auth.build_owned import identity
from hia.tools import ml_dsa_original
def require_owner_addressing(disassembly):
    if re.search(r"\b(?:BYTE|WORD|DWORD|QWORD) PTR (?:[a-z]{2}:)?0x[0-9a-f]+",disassembly):
        raise ValueError("Unexpected absolute memory address in release owner object")
class Build(BoundBuild):
    def __init__(self,output,pq_build):
        super().__init__(output,pq_build)
        self.report.update(schema="trnm.pq-release-initial-owner-build.v1",
            same_process_tuf_owner=False,same_process_pq_release_initial_owner=True,
            complete_release_authority=False)
    def run(self):
        try:
            for name in ("scripts/project-preflight.sh","trillionnium/Cargo.toml",
                         *ml_dsa_original.boundary_inputs(ROOT)):
                self.capture(ROOT/name)
            self.stage("preflight",ml_dsa_original.PREFLIGHT_COMMAND)
            for path in sorted(HERE.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts:self.capture(path)
            for name in ("hia/platform/pq_tuf_owner/build.py",
                         "hia/platform/model_state_owner/authoring/structured_ssa.py",
                         "hia/platform/pq_auth/build_owned.py",
                         "hia/platform/pq_auth/qualification/contract.py",
                         "hia/tools/ml_dsa_original.py","hia/tools/toolchain.py",
                         "hia/toolchain.lock.json","hia/qualification/compiler-binding.json",
                         "trillionnium/crates/trnm-release-bundle/src/pq_release.rs",
                         "trillionnium/crates/trnm-release-bundle/src/pq_release/initial_root_material.rs"):
                self.capture(ROOT/name)
            self.platform={}
            for name in ("ld","objcopy","objdump","nm","as","readelf"):
                p=Path("/usr/bin",name).resolve(strict=True)
                self.platform[name]=str(p)
                self.report["platform_tools"][name]={"path":str(p),**identity(p)}
            self.bind_pq()
            self.stage("check-owner-authoring",[sys.executable,"-I","-S","-B",
                HERE/"authoring/generate_owner.py","--check","--receipt",self.output/"owner-authoring.json"])
            for name,path,symbol in (
                ("sha256",ROOT/"hia/src/crypto/sha256.hepta","trnm_pq_release_sha256_private"),
                ("sha512",ROOT/"hia/src/crypto/sha512_stream.hepta","trnm_pq_release_sha512_private"),
                ("release-owned-emitter",HERE/"owned_emitter.hepta",None)):
                self.native_unit(name,path,symbol)
            emitted=self.output/"release-owned.o"
            request={"image":str(self.output/"release-owned-emitter.so"),
                "sha256":identity(self.output/"release-owned-emitter.so")["sha256"],"output":str(emitted)}
            observed=json.loads(self.stage("emit-release-owned",[sys.executable,"-I","-S","-B",HERE/"emit_owned.py"],json.dumps(request).encode()))
            assert observed["status"]=="PASS" and observed["host_compiler_modules_loaded"]==[]
            assert identity(emitted)=={"bytes":observed["object_bytes"],"sha256":observed["object_sha256"]}
            reference=self.output/"release-reference.o"
            self.stage("independent-reference",[self.platform["as"],"--64",HERE/"owner_linux_x64.S","-o",reference])
            assert emitted.read_bytes()==reference.read_bytes()
            assert identity(emitted)["sha256"]==json.loads((self.output/"owner-authoring.json").read_text())["owner_object_sha256"]
            disassembly=self.stage("inspect-release-owned",[self.platform["objdump"],"-dr","-Mintel",emitted]).decode()
            require_owner_addressing(disassembly)
            self.stage("inspect-release-relocations",[self.platform["readelf"],"-rW",emitted])
            final=self.output/"pq-release-owned.so"
            self.stage("link-owned",[self.platform["ld"],"-m","elf_x86_64","-shared","-z","defs",
                "-z","noexecstack","-z","relro","-z","now","--build-id=none","--hash-style=both",
                "-Bsymbolic-functions","--version-script="+str(HERE/"owned.map"),emitted,
                self.output/"sha256-private.o",self.output/"sha512-private.o",
                *[self.output/"pq-dependency"/n for n in PQ_OBJECTS],"-lc","-o",final])
            symbols=self.stage("public-symbols",[self.platform["nm"],"-D","--defined-only",final]).decode().splitlines()
            actual=sorted(r.split()[-1] for r in symbols if r.strip())
            expected=sorted(json.loads((HERE/"owned_exports.json").read_text())["exports"])
            assert actual==expected and len(actual)==len(set(actual))
            dynamic=self.stage("dynamic-dependencies",[self.platform["readelf"],"-dW",final]).decode()
            needed=[r for r in dynamic.splitlines() if "(NEEDED)" in r]
            assert len(needed)==1 and "[libc.so.6]" in needed[0]
            self.stage("inspect-final",[self.platform["objdump"],"-d","-Mintel",final])
            after={n:identity(ROOT/n) for n in self.sources};assert after==self.sources
            for r in self.report["platform_tools"].values():
                assert identity(Path(r["path"]))=={k:r[k] for k in ("bytes","sha256")}
            self.report.update(status="PASS",source_after=after,exports=actual,
                emitted_object=identity(emitted),reference_object=identity(reference),
                final_image=identity(final),needed=needed,
                artifacts={p.relative_to(self.output).as_posix():identity(p) for p in self.output.rglob("*")
                           if p.is_file() and p.suffix in (".o",".so",".hepta")})
            return self.report
        except BaseException:
            self.report["traceback"]=traceback.format_exc();raise
        finally:self.save()
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True);p.add_argument("--pq-build",type=Path,required=True)
    a=p.parse_args();r=Build(a.output,a.pq_build).run()
    print(json.dumps({"status":r["status"],"final_image":r["final_image"],"exports":len(r["exports"]),"seconds":r["seconds"]}))
