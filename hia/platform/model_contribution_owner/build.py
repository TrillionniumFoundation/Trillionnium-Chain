"""Build three real native graphs and exact constant tables in one capped ELF."""
from __future__ import annotations
import copy,json,struct,time,traceback
from pathlib import Path
from hia.platform.model_evidence_admission_owner import build as prior
from hia.platform.execution_state.build import regular,identity
from hia.platform.build import inspect_executable
from .authoring.generate import kernel,controller
from .authoring.emitter import generate

REPOSITORY=Path(__file__).resolve().parents[3]
OWNED="hia/platform/model_contribution_owner/"
RUNTIME_SOURCES={"owner":"owner.hepta","compute":"compute.hepta",
                 "controller":"controller.hepta","emitter":"emitter.hepta"}
REQUIRED=frozenset({
 "README.md","build.py","native_io.py","cases.py","rust_oracle.py","rust_reference.rs",
 "qualify.py","test_integrity.py","kernel_controls.py","adapter_controls.py","sha_controls.py","value_controls.py","literal_controls.py",
 "authoring/shared_sha.py","authoring/flat_values.py","authoring/literal_values.py",
 "authoring/layouts.py","authoring/kernel_source.py","authoring/controller_source.py",
 "authoring/generate.py","authoring/emitter.py",*RUNTIME_SOURCES.values()})
EXTRA=(
 "hia/tests/test_model_contribution_owner.py","hia/tests/test_model_contribution_sha.py",
 "hia/tests/test_model_contribution_values.py","hia/tests/test_model_contribution_literals.py",
)

def source_capture():
    root=regular(REPOSITORY,OWNED+"build.py").parent;names=[]
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or path.name=="__pycache__":raise ValueError("Noncanonical contribution source")
        if path.is_file():names.append(path.relative_to(root).as_posix())
        elif not path.is_dir():raise ValueError("Nonregular contribution source")
    if set(names)!=REQUIRED:raise ValueError("Complete contribution inventory differs: "+repr(sorted(set(names)^REQUIRED)))
    return {OWNED+name:identity(regular(REPOSITORY,OWNED+name).read_bytes()) for name in names}

def extra_capture():
    return {name:identity(regular(REPOSITORY,name).read_bytes()) for name in EXTRA}

def check_sources(inputs,original):
    own={**source_capture(),**extra_capture()}
    if {name:inputs.get(name) for name in own}!=own:raise ValueError("Contribution source fence differs")
    prior.check_sources({n:r for n,r in inputs.items() if n not in own},original)

def runtime_source(name,generated):
    path=OWNED+RUNTIME_SOURCES[name];committed=regular(REPOSITORY,path).read_bytes()
    if committed!=generated:raise ValueError("Checked-in contribution HIA differs: "+name)
    return committed

def bind_executable(elf,images,tables,literal):
    inspect_executable(elf)
    sizes=[len(images[n]) for n in ("owner","compute","controller")]+[len(tables[n]) for n in ("values","evidence","freeze")]
    body=b"".join(images[n] for n in ("owner","compute","controller"))+b"".join(tables[n] for n in ("values","evidence","freeze"))
    if len(elf)!=4096+len(body) or len(elf)>1048576:raise ValueError("Original complete ELF cap/extent differs")
    if sizes[3]!=2648 or any(not 0<s<=20000 for s in sizes[4:]):raise ValueError("Exact immutable table extents differ")
    expected=bytearray(literal)
    struct.pack_into("<2Q",expected,96,len(elf),len(elf));struct.pack_into("<6Q",expected,1552,*sizes)
    if elf[:4096]!=expected or elf[4096:]!=body:raise ValueError("Native code/data/header bytes differ")
    return {"status":"PASS","bytes":len(elf),"cap_bytes":1048576,
        "headroom_bytes":1048576-len(elf),"code_graphs":3,"immutable_tables":3,
        "table_order":["values","evidence","freeze"],"table_header_offsets":[1576,1584,1592],
        "values_heap_span":[1024,3672],"allocator_minimum_offset":4096,
        "same_private_heap":True,"all_bytes_counted":True}

class Build:
    def __init__(self,output:Path):
        self.output=output.absolute()
        if self.output.resolve()!=self.output or REPOSITORY in self.output.parents:
            raise ValueError("Real external contribution build directory required")
        self.output.mkdir(mode=0o700)
        self.baseline=prior.Build(self.output/"baseline")
        self.original=self.baseline.original
        self.all_inputs={**self.baseline.all_inputs,**source_capture(),**extra_capture()}
        self.pinned=self.baseline.pinned
        self.images={};self.tables={};self.generations={}
        self.executable=None;self.literal=None;self.adapter=None;self.report=None
    def build(self):
        start=time.monotonic_ns();error=None;checks=[];binding=None;runtime={};baseline=None
        try:
            baseline=copy.deepcopy(self.baseline.build())
            old=regular(REPOSITORY,prior.OWNED+"owner.hepta").read_bytes()
            raw=runtime_source("owner",old)
            self.images["owner"]=self.baseline.images["owner"]
            runtime["owner"]={"path":OWNED+RUNTIME_SOURCES["owner"],"source":identity(raw),
                "generated_equal":True,"actual_compiled_image":identity(self.images["owner"])}
            self.tables["evidence"]=self.baseline.table
            old_root=regular(REPOSITORY,prior.OWNED+"root.hepta").read_bytes()
            old_kernel=regular(REPOSITORY,prior.OWNED+"kernel.hepta").read_bytes()
            old_controller=regular(REPOSITORY,prior.OWNED+"controller.hepta").read_bytes()
            for name,produce in (
                ("compute",lambda:kernel(old_root,old_kernel,REPOSITORY)),
                ("controller",lambda:controller(old_controller,REPOSITORY))):
                raw,details=produce();raw=runtime_source(name,raw)
                (self.output/(name+".hepta")).write_bytes(raw)
                (self.output/(name+"-unprojected.hepta")).write_bytes(details.pop("unprojected"))
                (self.output/(name+"-authoring.py")).write_bytes(details.pop("source"))
                if name=="compute":
                    self.tables["freeze"]=details.pop("compressed_table")
                    (self.output/"freeze-table.raw").write_bytes(details.pop("raw_table"))
                if name=="controller":self.tables["values"]=details.pop("literal_table")
                self.generations[name]=details
                (self.output/(name+"-generation.json")).write_text(json.dumps(details,sort_keys=True,indent=2)+"\n")
                self.images[name]=self.pinned.stage(self.pinned.compiler,raw,"compile-contribution-"+name)
                (self.output/(name+".flat")).write_bytes(self.images[name])
                runtime[name]={"path":OWNED+RUNTIME_SOURCES[name],"source":identity(raw),
                    "generated_equal":True,"actual_compiled_image":identity(self.images[name])}
            for name,table in self.tables.items():(self.output/(name+"-table.bin")).write_bytes(table)
            source,self.literal,self.adapter=generate(self.baseline.sources["old_emitter"],
                len(self.tables["evidence"]),len(self.tables["freeze"]),len(self.tables["values"]))
            source=runtime_source("emitter",source)
            (self.output/"emitter.hepta").write_bytes(source);(self.output/"adapter.bin").write_bytes(self.literal)
            self.images["emitter"]=self.pinned.stage(self.pinned.compiler,source,"compile-contribution-emitter")
            (self.output/"emitter.elf").write_bytes(self.images["emitter"])
            runtime["emitter"]={"path":OWNED+RUNTIME_SOURCES["emitter"],"source":identity(source),
                "generated_equal":True,"actual_compiled_image":identity(self.images["emitter"])}
            sizes=[len(self.images[n]) for n in ("owner","compute","controller")]+[len(self.tables[n]) for n in ("values","evidence","freeze")]
            body=b"".join(self.images[n] for n in ("owner","compute","controller"))+b"".join(self.tables[n] for n in ("values","evidence","freeze"))
            elf=self.pinned.stage(self.images["emitter"],struct.pack("<6Q",*sizes)+body,"emit-complete-contribution")
            binding=bind_executable(elf,self.images,self.tables,self.literal)
            (self.output/"owner.elf").write_bytes(elf);self.executable=elf
        except BaseException as failure:
            error={"error":repr(failure),"traceback":traceback.format_exc()}
        finally:
            for name,check in (("pinned-compiler",self.pinned.check_pin),
                               ("complete-source",lambda:check_sources(self.all_inputs,self.original))):
                try:check()
                except BaseException as failure:checks.append({"name":name,"error":repr(failure)})
            self.report={"schema":"trnm.model-contribution-owner-build.v1",
                "status":"PASS" if error is None and not checks and self.executable else "FAIL",
                "failure":error,"source_inputs":self.all_inputs,"original_sources":self.original,
                "baseline_build":baseline,"generations":self.generations,"adapter":self.adapter,
                "runtime_sources":runtime,"all_runtime_sources_checked_in_and_regenerated":len(runtime)==4,
                "images":{n:identity(v) for n,v in self.images.items()},
                "tables":{n:identity(v) for n,v in self.tables.items()},"binding":binding,
                "executable":None if self.executable is None else identity(self.executable),
                "source_after":{"status":"PASS" if not checks else "FAIL","errors":checks},
                "stages":copy.deepcopy(self.pinned.stages),"original_cap_bytes":1048576,
                "original_function_cap":128,"same_private_heap":True,"stage_qualified":False,
                "runtime_host_proxy":False,"full_tag24_accepted":False,
                "elapsed_ns":time.monotonic_ns()-start}
            (self.output/"build.json").write_text(json.dumps(self.report,sort_keys=True,indent=2)+"\n")
        if self.report["status"]!="PASS":raise RuntimeError("Actual contribution build failed: "+repr(error))
        return self.report
