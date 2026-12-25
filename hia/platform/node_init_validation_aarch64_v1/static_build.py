#!/usr/bin/env python3
"""Finish four unchanged HIA validators for an explicit borrowed AArch64 ABI.

This source-bound producer only assembles the reviewed ABI adapters and
performs a complete symbol-table adaptation of pinned direct Core objects.
It does not select a business verdict or claim target test execution.
"""
import argparse,hashlib,importlib.util,json,os,platform,stat,struct,subprocess,sys,time,traceback
from pathlib import Path
TARGET="aarch64-unknown-linux-gnu"
PROFILE="trnm.node-init-validation.direct-aarch64-borrowed-rust-slices.v1"
PREFIX="hia/platform/node_init_validation_aarch64_v1/"
COMPONENTS=("path","guard","marker","schema")
REQUIRED=[
  "hia/components.json",
  "hia/platform/node_init_guard_validation_v1/CONTRACT.md",
  "hia/platform/node_init_guard_validation_v1/static_build.py",
  "hia/platform/node_init_guard_validation_v1/validate.hepta",
  "hia/platform/node_init_marker_validation_v1/CONTRACT.md",
  "hia/platform/node_init_marker_validation_v1/static_build.py",
  "hia/platform/node_init_marker_validation_v1/validate.hepta",
  "hia/platform/node_init_path_validation_v1/CONTRACT.md",
  "hia/platform/node_init_path_validation_v1/static_build.py",
  "hia/platform/node_init_path_validation_v1/validate.hepta",
  "hia/platform/node_init_schema_validation_v1/CONTRACT.md",
  "hia/platform/node_init_schema_validation_v1/static_build.py",
  "hia/platform/node_init_schema_validation_v1/validate.hepta",
  "hia/tests/node_init_guard_source.rs",
  "hia/tests/node_init_path_plain_source.rs",
  "hia/tests/node_init_schema_source.rs",
  "hia/tests/rust_node_init_guard_validation_boundary.rs",
  "hia/tests/rust_node_init_marker_validation_boundary.rs",
  "hia/tests/rust_node_init_path_validation_boundary.rs",
  "hia/tests/rust_node_init_schema_validation_boundary.rs",
  "hia/toolchain-targets.lock.json",
  "hia/toolchain.lock.json",
  "hia/tools/direct_target.py",
  "hia/tools/toolchain.py",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_guard_validation.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c"
]
NEW_SOURCES=tuple(sorted([PREFIX+"aarch64_elf.py",PREFIX+"static_build.py",PREFIX+"AARCH64_PROFILE.md"]+
    ["hia/platform/node_init_"+c+"_validation_v1/"+f for c in COMPONENTS for f in ("borrowed_aarch64.S","rust_aarch64.rs")]))
BOUNDED_WRAPPER={"bytes":736,"sha256":"a4200e91f90fa6a6aab789ffb5e52bfeb7fa1be6973f5258c53c5b10eebae915"}
def need(value,message):
    if not value:raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read(path):
    p=Path(path);need(p.is_absolute() and p.resolve(strict=True)==p,"canonical source path")
    s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,"single regular file: "+str(p))
    raw=p.read_bytes();t=p.lstat()
    need(all(getattr(s,k)==getattr(t,k) for k in ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")),"source changed during read")
    return raw,{**identity(raw),"mode":stat.S_IMODE(s.st_mode)}

def jb(value):
    return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()

def put(path,raw,mode=0o644):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    p.chmod(mode);need(read(p)[0]==raw,"create/readback mismatch");return read(p)[1]

def reference(path):
    p=Path(path);_,pin=read(p)
    return {"path":str(p),"identity":{k:pin[k] for k in ("bytes","sha256")},"mode":pin["mode"]}

def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    need(spec is not None and spec.loader is not None,"module specification")
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

class Commands:
    def __init__(self,out):
        self.out=out;self.rows=[];self.real_run=subprocess.run
    def logged(self,argv,*args,**kwargs):
        index=len(self.rows);row={"index":index,"argv":[os.fsdecode(x) for x in argv],"cwd":str(kwargs.get("cwd") or Path.cwd()),"started_monotonic_ns":time.monotonic_ns(),"returncode":None,"timed_out":False}
        self.rows.append(row);value=None;error=None
        try:
            value=self.real_run(argv,*args,**kwargs);return value
        except BaseException as exc:
            error=exc;row["timed_out"]=isinstance(exc,subprocess.TimeoutExpired);raise
        finally:
            observed=value if value is not None else error
            row["returncode"]=getattr(observed,"returncode",None)
            row["finished_monotonic_ns"]=time.monotonic_ns()
            for key in ("stdout","stderr"):
                raw=getattr(observed,key,b"") or b""
                if isinstance(raw,str):raw=raw.encode()
                path=self.out/"commands"/("%03d.%s.raw"%(index,key))
                put(path,raw,0o600);row[key]=reference(path)
            path=self.out/"commands"/("%03d.command.json"%index);put(path,jb(row),0o600)
    def run(self,argv,cwd,timeout=180):
        value=self.logged(argv,cwd=cwd,capture_output=True,timeout=timeout)
        need(value.returncode==0,"native command failed: "+repr(argv));return value.stdout



def fixed(ref):
    need(isinstance(ref,dict) and set(ref) in ({"path","identity"},{"path","identity","physical_mode"}),"exact reference shape")
    raw,pin=read(ref["path"]);need({k:pin[k] for k in ("bytes","sha256")}==ref["identity"],"reference bytes differ: "+ref["path"])
    if "physical_mode" in ref:need(pin["mode"]==ref["physical_mode"],"reference mode differs: "+ref["path"])
    return raw

def json_fixed(ref):
    return json.loads(fixed(ref))

def authority(definition_ref):
    definition=json_fixed(definition_ref)
    need(definition["schema"]=="trnm.node-init-validation.aarch64-source-definition.v1"
         and definition["status"]=="SOURCE_DEFINED_NOT_BUILT" and definition["profile"]==PROFILE,
         "explicit source definition")
    emitted=json_fixed(definition["emission"])
    need(emitted["schema"]=="trnm.node-init-pure.aarch64-original-source-emission.v1"
         and emitted["status"]=="FOUR_ORIGINAL_DIRECT_OBJECTS_EMITTED_NOT_EXECUTED"
         and emitted["original_sources_and_modes_unchanged"] is True
         and emitted["raw_bounded_wrapper_profile_unchanged"] is True
         and emitted["target_execution_claimed"] is False
         and emitted["source_count"]==30 and set(emitted["components"])==set(COMPONENTS),
         "original direct emission authority")
    need(emitted["actual_parent"]=={"commit":"2c5bb70f5b6f5eeacf8902cd44a0b8482e5689b6",
        "tree":"903962523a1a2e4b8484cde01ecb4731ae4269c8"},"fixed actual source parent")
    need(definition["original_source_map"]==emitted["source_map"],"emission/source map identity")
    originals=json_fixed(definition["original_source_map"])
    need(set(originals)==set(REQUIRED) and set(definition["new_sources"])==set(NEW_SOURCES),
         "complete original and new source rosters")
    return definition,emitted,originals

def source_map(definition,originals):
    values={}
    for name,row in originals.items():
        need(row["original"]["identity"]==row["retained"]["identity"] and
             row["original"]["physical_mode"]==row["retained"]["physical_mode"],"retained source interval")
        raw=fixed(row["retained"]);mode=row["retained"]["physical_mode"]
        blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        need(row["git"]=={"blob":blob,"kind":"blob","mode":"100755" if mode&0o111 else "100644"},"original Git blob/mode")
        values[name]={**identity(raw),"mode":mode}
    for name,ref in definition["new_sources"].items():
        values[name]={**identity(fixed(ref)),"mode":ref["physical_mode"]}
        need(ref["physical_mode"]==0o644,"new product source mode")
    for c in COMPONENTS:
        relative="trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_"+c+"_validation.rs"
        old=fixed(originals[relative]["retained"])
        expected=old.replace(b'target_arch = "x86_64"',b'target_arch = "aarch64"').replace(b'native Linux x86_64',b'native Linux AArch64')
        need(old.count(b'target_arch = "x86_64"')==1 and old.count(b'native Linux x86_64')==1
             and fixed(definition["new_sources"]["hia/platform/node_init_"+c+"_validation_v1/rust_aarch64.rs"])==expected,
             "only original Rust target guard and matching diagnostic may differ")
    need(identity(read(Path(__file__).resolve())[0])==definition["new_sources"][PREFIX+"static_build.py"]["identity"],
         "executing producer identity")
    need(len(values)==41,"complete source domain")
    return dict(sorted(values.items()))

def archive_members(raw):
    need(raw.startswith(b"!<arch>\n"),"archive magic")
    offset=8;members={}
    while offset<len(raw):
        need(offset+60<=len(raw),"archive header extent")
        header=raw[offset:offset+60];need(header[58:60]==b"`\n","archive member header")
        name=header[:16].decode("ascii").strip();size=int(header[48:58]);start=offset+60
        need(start+size<=len(raw),"archive member body extent")
        body=raw[start:start+size]
        if name!="/":
            need(name.endswith("/") and name not in ("//",) and name[:-1] not in members,"canonical short archive member")
            members[name[:-1]]=body
        offset=start+size+(size&1)
        if size&1:need(raw[offset-1:offset]==b"\n","archive padding")
    need(offset==len(raw),"archive terminal extent");return members


def finish(definition_ref,out,commands):
    need(platform.system()=="Linux" and platform.machine()=="aarch64","native Linux AArch64 required")
    definition,emitted,originals=authority(definition_ref)
    before=source_map(definition,originals)
    helper=module(Path(definition["new_sources"][PREFIX+"aarch64_elf.py"]["path"]),"node_init_validation_aarch64_exact_elf")
    need(helper.PROFILE==PROFILE and set(helper.CORE_PINS)==set(COMPONENTS),"reviewed four-component ELF helper")
    adaptations={};receipts={};receipt_inverses={};object_inverses={};names=[];specs=[]
    for c in COMPONENTS:
        pin=helper.CORE_PINS[c];row=emitted["components"][c]
        raw=fixed(row["object"]);receipt_raw=fixed(row["receipt"]);core_raw=fixed(row["core"]);geometry_raw=fixed(row["geometry"])
        need(identity(raw)==pin["raw_object"] and row["text"]==pin["text"]
             and row["entry"]==pin["entry"] and row["call26_count"]==pin["call26_count"],
             "fixed emitted object/complete geometry")
        core=json.loads(core_raw);entries=[f for f in core["functions"] if f["name"]=="f0"]
        need(len(entries)==1 and entries[0]["params"]==[{"name":"i","type":"readbuf"},{"name":"o","type":"mutbuf"},{"name":"s","type":"mutbuf"}]
             and entries[0]["returns"]==["u32"],"fixed Core six-word/one-result contract")
        receipt=json.loads(receipt_raw)
        need(receipt["artifact_bytes"]==pin["raw_object"]["bytes"] and receipt["artifact_sha256"]==pin["raw_object"]["sha256"]
             and receipt["chain_migration"]["source_sha256"]==before["hia/platform/node_init_"+c+"_validation_v1/validate.hepta"]["sha256"],
             "original receipt/source/object binding")
        ep=helper.elf_parts(raw);f0=helper.unique_symbol(ep,"f0")
        text_index=ep["names"].index(".text")
        need(identity(ep["section"](text_index)[f0["value"]:f0["value"]+f0["size"]])==BOUNDED_WRAPPER,
             "complete retained original bounded-wrapper ABI reference")
        for filename,body in (("program.o",raw),("receipt-original.json",receipt_raw),("core-original.json",core_raw),("object-geometry.json",geometry_raw)):
            put(out/"original"/c/filename,body)
        projected=dict(receipt);projected["output"]="original/"+c+"/program.o"
        need({k:v for k,v in projected.items() if k!="output"}=={k:v for k,v in receipt.items() if k!="output"},
             "only receipt output coordinate may be projected")
        receipts[c]=projected
        inv={"schema":"trnm.node-init-validation.receipt-output-inverse.v1","component":c,
             "before":identity(receipt_raw),"after":identity(jb(projected)),
             "before_hex":receipt_raw.hex(),"after_hex":jb(projected).hex(),
             "original_output":receipt["output"],"archive_output":projected["output"],"only_output_coordinate_changed":True}
        put(out/"receipt-inverses"/(c+".json"),jb(inv));receipt_inverses[c]=reference(out/"receipt-inverses"/(c+".json"))
        promoted=out/(c+"-promoted.o");adapted=out/pin["core_member"]
        commands.run(["/usr/bin/objcopy","--globalize-symbol=__hia_aarch64_fn_0",
            str(out/"original"/c/"program.o"),str(promoted)],out)
        commands.run(["/usr/bin/objcopy","--redefine-sym=__hia_aarch64_fn_0="+pin["core_symbol"],
            *["--localize-symbol="+r["name"] for r in pin["wrappers"]],str(promoted),str(adapted)],out)
        adapted_raw=read(adapted)[0]
        proof=helper.core_symbol_adaptation(raw,adapted_raw,c)
        put(out/"core-adaptations"/(c+".json"),jb(proof));adaptations[c]=reference(out/"core-adaptations"/(c+".json"))
        inverse={"schema":"trnm.node-init-validation.complete-object-symbol-inverse.v1","component":c,
            "before":identity(raw),"after":identity(adapted_raw),"before_hex":raw.hex(),"after_hex":adapted_raw.hex(),
            "proof":adaptations[c],"machine_code_changed":False}
        put(out/"object-inverses"/(c+".json"),jb(inverse));object_inverses[c]=reference(out/"object-inverses"/(c+".json"))
        assembly=definition["new_sources"]["hia/platform/node_init_"+c+"_validation_v1/borrowed_aarch64.S"]
        fixed(assembly)
        commands.run(["/usr/bin/gcc","-c","-Wa,--noexecstack",assembly["path"],"-o",str(out/pin["abi_member"])],out)
        names.extend((pin["core_member"],pin["abi_member"]))
        specs.extend(((c,"core",pin["core_member"],pin["core_symbol"],{"abort"}),
                      (c,"borrowed",pin["abi_member"],pin["public_symbol"],{pin["core_symbol"]})))
    objects=[]
    for c,role,name,anchor,imports in specs:
        raw=read(out/name)[0];ep=helper.elf_parts(raw);pin=helper.CORE_PINS[c]
        need(ep["header"][0]==1,"native relocatable object")
        symbol=helper.unique_symbol(ep,anchor)
        defined={s["name"] for s in ep["symbols"] if s["bind"]==1 and s["index"]>0}
        undefined={s["name"] for s in ep["symbols"] if s["bind"]==1 and s["index"]==0 and s["name"]}
        need(defined=={anchor} and undefined==imports,"exact component symbol route")
        need(all(r["type"]==283 and r["addend"]==0 for r in ep["relocations"]),"only exact CALL26 references")
        allocated=[(i,s) for i,s in enumerate(ep["sections"]) if s[2]&2 and s[5]]
        need(len(allocated)==1 and ep["names"][allocated[0][0]]==".text" and allocated[0][1][2]==6,"one complete RX text")
        code=ep["section"](allocated[0][0])
        if role=="core":
            need(identity(code)==pin["text"] and len(ep["relocations"])==pin["call26_count"],"complete original Core text and calls")
        else:
            need(len(code)==284 and symbol["value"]==0 and symbol["size"]==284 and len(ep["relocations"])==1
                 and ep["relocations"][0]["symbol"]["name"]==pin["core_symbol"],"reviewed complete borrowed adapter")
        objects.append({"component":c,"role":role,"member":name,"identity":identity(raw),"anchor":anchor,
            "defined":sorted(defined),"undefined":sorted(undefined),"text":identity(code),"relocations":ep["relocations"]})
    need(len(objects)==8 and sum(x["text"]["bytes"] for x in objects)==55720 and
         sum(len(x["relocations"]) for x in objects)==157,"complete eight-object geometry")
    archive=out/"libtrnm_node_init_validation_aarch64_borrowed.a"
    commands.run(["/usr/bin/ar","crsD",str(archive),*[str(out/name) for name in names]],out)
    archive_raw=read(archive)[0];members=archive_members(archive_raw)
    need(list(members)==names and all(members[name]==read(out/name)[0] for name in names),"complete archive-member bytes")
    need(source_map(definition,originals)==before,"source bytes/modes changed during native completion")
    manifest={"schema":"trnm.node-init-validation.aarch64-borrowed-static-manifest.v1","profile":PROFILE,"target":TARGET,
        "components":list(COMPONENTS),"sources":before,"source_count":41,"direct_receipts":receipts,
        "core_adaptations":{c:json.loads(read(adaptations[c]["path"])[0]) for c in COMPONENTS},
        "objects":objects,"archive":identity(archive_raw),"archive_members":names,"object_count":8,
        "original_direct_machine_code_unchanged":True,"original_bounded_wrappers_machine_code_retained":True,
        "separate_borrowed_abi":True,"business_logic_in_unchanged_hia":True,
        "self_hosted_compiler":False,"target_component_executed":False,"whole_node_qualified":False}
    manifest_raw=jb(manifest);hex_raw=archive_raw.hex().encode()+b"\n"
    binding=["// Four unchanged validators with an explicit borrowed AArch64 ABI.\n",
        "pub const PROFILE: &str = "+json.dumps(PROFILE)+";\n",
        "pub const TARGET: &str = "+json.dumps(TARGET)+";\n","pub const OBJECT_COUNT: usize = 8;\n"]
    for label,body in (("MANIFEST",manifest_raw),("ARCHIVE_HEX",hex_raw),("ARCHIVE",archive_raw)):
        pin=identity(body);binding.extend(["pub const "+label+"_BYTES: usize = "+str(pin["bytes"])+";\n",
            "pub const "+label+"_SHA256: &str = "+json.dumps(pin["sha256"])+";\n"])
    binding.append("pub const SOURCES: &[(&str, usize, &str, u32)] = &[\n")
    for name,pin in before.items():
        binding.append("    ("+json.dumps(name)+", "+str(pin["bytes"])+", "+json.dumps(pin["sha256"])+", "+str(pin["mode"])+"),\n")
    binding.append("];\n");metadata={}
    for name,body in (("node_init_validation_aarch64_manifest.json",manifest_raw),
                      ("node_init_validation_aarch64_archive.hex",hex_raw),
                      ("node_init_validation_aarch64_binding.rs","".join(binding).encode())):
        put(out/name,body);metadata[name]=reference(out/name)
    need(source_map(definition,originals)==before,"source changed while writing metadata")
    return {"schema":"trnm.node-init-validation.aarch64-borrowed-static-execution.v1",
        "status":"EIGHT_NATIVE_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED","profile":PROFILE,"target":TARGET,
        "native_host":{"system":platform.system(),"machine":platform.machine()},"source_map":before,
        "source_definition":definition_ref,"emission":definition["emission"],"archive":reference(archive),
        "metadata":metadata,"core_adaptations":adaptations,"complete_object_inverses":object_inverses,
        "receipt_output_inverses":receipt_inverses,"objects":objects,"commands":commands.rows,
        "source_bytes_and_modes_unchanged":True,"self_hosted_compiler":False,
        "component_tests_executed":False,"whole_node_qualified":False,"research_targets":[]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--definition",required=True,type=Path)
    parser.add_argument("--definition-sha256",required=True)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    raw=read(args.definition)[0]
    need(identity(raw)["sha256"]==args.definition_sha256,"source definition SHA")
    definition_ref={"path":str(args.definition),"identity":identity(raw)}
    definition,emitted,originals=authority(definition_ref)
    source_map(definition,originals)
    out=args.output.absolute()
    need(not out.exists() and not out.is_symlink(),"fresh external output required")
    for ref in [definition_ref,definition["emission"],definition["original_source_map"],*definition["new_sources"].values(),
                *[r["retained"] for r in originals.values()]]:
        need(not Path(ref["path"]).is_relative_to(out),"output may not contain an input")
    out.mkdir(parents=True);commands=Commands(out)
    result={"schema":"trnm.node-init-validation.aarch64-borrowed-static-execution.v1","status":"FAIL",
        "source_definition":definition_ref,"commands":commands.rows,"research_targets":[]}
    try:
        result=finish(definition_ref,out,commands)
    except BaseException:
        result["error"]=traceback.format_exc();raise
    finally:
        put(out/"result.json",jb(result),0o600)
    print(json.dumps({"status":result["status"],"result":reference(out/"result.json")},sort_keys=True))
if __name__=="__main__":main()
