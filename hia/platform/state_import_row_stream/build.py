"""Pinned native streamed-row ELF. Python composes and invokes native images."""
from __future__ import annotations
import argparse,json,os,struct,sys
from pathlib import Path
from hia.platform.build import Build as PinnedBuild, INPUTS as PINNED_INPUTS, inspect_executable
from hia.platform.execution_state.build import declarations, digest, identity, regular, unique
HERE=Path(__file__).resolve().parent
REPOSITORY=HERE.parents[2]
PREFIX="hia/platform/state_import_row_stream/"
EXPLICIT=(
 "hia/platform/build.py","hia/platform/execution_state/build.py",
 "hia/platform/execution_state/native_io.py","hia/platform/execution_state/physical.py",
 "hia/platform/execution_state/cases.py","hia/platform/execution_state/rust_oracle.py",
 "hia/tools/toolchain.py","hia/components.json","hia/toolchain.lock.json",
 "hia/platform/state_import_rows/build.py","hia/platform/state_import_rows/qualify.py",
 "hia/platform/state_import_rows/rust_reference.rs",
 "hia/platform/state_import_delta/build.py","hia/platform/state_import_delta/qualify.py",
 "hia/platform/state_import_delta/append_pipeline.py","hia/tests/native_support.py",
 "hia/tests/test_state_import_row_stream_owner.py",
 "hia/tests/test_state_import_snapshot_shadow.py","hia/tests/rust_state_import_snapshot_shadow_reference.rs",
 "hia/platform/state_import_sqlite/qualification_host.py",
 "hia/platform/task_kernel/build_provider.py","hia/platform/task_kernel/readback_provider.py",
 "hia/qualification/compiler-binding.json","hia/qualification/compiler-cold.json","hia/qualification/compiler-cold-full.json.xz")
ORIGINAL=("trillionnium/Cargo.toml","trillionnium/Cargo.lock","trillionnium/crates/trnm-state-import/Cargo.toml","trillionnium/crates/trnm-state-import/src/lib.rs","rust-toolchain.toml")
def owned_paths():
    result=[]
    for path in sorted(HERE.rglob("*")):
        if path.is_symlink():raise ValueError("Symlinked owned source")
        if path.is_dir():
            if path.name=="__pycache__":raise ValueError("Bytecode cache is not admitted")
            continue
        if path.suffix not in {".py",".rs",".hepta",".json",".md"}:raise ValueError("Unexpected owned artifact")
        name=path.relative_to(REPOSITORY).as_posix();regular(REPOSITORY,name);result.append(name)
    return result
def compose():
    from hepta.hia_agent_assembly import assemble_program
    from hia.tools.toolchain import compose_source
    captured={}
    def capture(name):
        raw=regular(REPOSITORY,name).read_bytes();mark=identity(raw)
        if name in captured and captured[name]!=mark:raise ValueError("Source changed during composition")
        captured[name]=mark;return raw
    for name in owned_paths()+list(EXPLICIT)+list(ORIGINAL)+["hia/"+name for name in PINNED_INPUTS]:capture(name)
    manifest=json.loads(capture(PREFIX+"includes.json"),object_pairs_hook=unique)
    source="platform/state_import_row_stream/owner.hepta"
    if set(manifest)!={"schema","includes"} or manifest["schema"]!="trnm.hia.state-import-row-stream-includes.v1":raise ValueError("Unsupported streamed row includes")
    if set(manifest["includes"])!={source}:raise ValueError("Unknown or missing owned component")
    raw=capture("hia/"+source);names=set(declarations(raw));pieces=[raw.rstrip()+b"\n"]
    for row in manifest["includes"][source]:
        if not isinstance(row,dict) or set(row)!={"source","functions"} or not row["functions"]:raise ValueError("Malformed explicit import")
        if not row["source"].startswith(("src/","platform/")) or not row["source"].endswith(".hepta"):raise ValueError("Noncanonical import")
        available=declarations(capture("hia/"+row["source"]))
        for name in row["functions"]:
            if name not in available or name in names:raise ValueError("Unknown or duplicate function")
            names.add(name);pieces.append(available[name].rstrip()+b"\n")
    owner=b"".join(pieces);assemble_program(owner)
    emitter=capture("hia/platform/execution_state/linux_emitter.hepta");assemble_program(emitter)
    root,inputs=compose_source(regular(REPOSITORY,"hia/src/protocol/state_root_compact.hepta"))
    for path,raw in inputs:
        if capture(path.relative_to(REPOSITORY).as_posix())!=raw:raise ValueError("Root source changed")
    assemble_program(root)
    scan,scan_inputs=compose_source(regular(REPOSITORY,"hia/platform/state_import_sqlite/digest_scan.hepta"))
    for path,raw in scan_inputs:
        if capture(path.relative_to(REPOSITORY).as_posix())!=raw:raise ValueError("Native SQLite scan source changed")
    assemble_program(scan)
    # The reused mechanical ELF adapter requires two image slots. The canonical
    # root image is retained verbatim, but this row owner never returns dispatch
    # code 5 and cannot claim an application root or invoke the second image.
    return {"owner":owner,"root":root,"linux_emitter":emitter},dict(sorted(captured.items()))
class Build:
    def __init__(self,output):
        self.output=output.absolute()
        if self.output.resolve()==REPOSITORY or REPOSITORY in self.output.resolve().parents:raise ValueError("Build output must be outside the repository")
        self.output.mkdir(mode=0o700);sys.path.insert(0,os.environ["HIA_TOOLCHAIN_ROOT"])
        self.sources,self.inputs=compose();self.pinned=PinnedBuild(self.output/"pinned-native");self.images={}
    def check(self):
        self.pinned.check_pin();_,current=compose()
        if current!=self.inputs:raise ValueError("Source fence changed")
    def build(self):
        failure=None
        try:
            for name in ("owner","root","linux_emitter"):
                source=self.sources[name];(self.output/(name+".hepta")).write_bytes(source)
                self.images[name]=self.pinned.stage(self.pinned.compiler,source,"compile-"+name)
                (self.output/(name+".image")).write_bytes(self.images[name])
            joined=struct.pack("<QQ",len(self.images["owner"]),len(self.images["root"]))+self.images["owner"]+self.images["root"]
            self.executable=self.pinned.stage(self.images["linux_emitter"],joined,"emit-owner")
            self.profile=inspect_executable(self.executable)
            if not self.executable.endswith(self.images["owner"]+self.images["root"]):raise ValueError("Final ELF does not bind both exact images")
            (self.output/"owner.elf").write_bytes(self.executable)
        except BaseException as error:
            failure=repr(error);raise
        finally:
            errors=[]
            try:self.check()
            except BaseException as error:errors.append(repr(error))
            self.report={"schema":"trnm.state-import-row-stream-build.v1","status":"PASS" if failure is None and not errors else "FAIL",
             "source_inputs":self.inputs,"source_set_sha256":digest(self.inputs),"toolchain":self.pinned.lock,
             "compiler_sha256":identity(self.pinned.compiler)["sha256"],"compiler_qualification_binding":self.pinned.binding,
             "stages":self.pinned.stages,"images":{name:identity(raw) for name,raw in self.images.items()},
             "executable":identity(self.executable) if hasattr(self,"executable") else None,
             "source_after":{"status":"PASS" if not errors else "FAIL","errors":errors},
             "failure":failure,"runtime_host_proxy":False,"application_root_invoked":False,"source_finality_verified":False,"original_rust_executed":False,"sqlite_snapshot_bound":False,"full_100m_capacity_executed":False}
            (self.output/"build.json").write_text(json.dumps(self.report,sort_keys=True,indent=2)+"\n")
        if self.report["status"]!="PASS":raise RuntimeError("Native build source fence failed; evidence retained")
        return self.report
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--output",type=Path,required=True);args=parser.parse_args()
    builder=Build(args.output);report=builder.build();print(json.dumps({key:report[key] for key in ("status","source_set_sha256","executable")},sort_keys=True))
if __name__=="__main__":main()
