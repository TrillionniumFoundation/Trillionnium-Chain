#!/usr/bin/env python3
"""Build the explicit NDS1 Linux AArch64 borrowed Rust-slice component.

The unchanged direct compiler emits the retained raw object and bounded wrapper.
A separate, source-bound adapter calls its verified fixed Core entry. This
builder emits no target-execution or whole-Node qualification claim.
"""
import argparse,hashlib,importlib.util,json,os,platform,stat,struct,subprocess,sys,time,traceback
from pathlib import Path
TARGET="aarch64-unknown-linux-gnu"
PROFILE="trnm.node-directory-sync.direct-aarch64-borrowed-rust-slices.v1"
PREFIX="hia/platform/node_directory_sync_v1/"
CORE_PIN={"bytes":32832,"sha256":"9c7a8b39be98451ba9bcfbd2e8a2c49c1b1063dab8f58adf54b14a25a547e0f2"}
CORE_ENTRY="trnm_node_directory_sync_core_aarch64_v1"
STEP="trnm_node_directory_sync_step_hia_v1"
PUBLIC="trnm_node_directory_sync_hia_v1"
API_SOURCE_PINS={
 "hia/tools/toolchain.py":"c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
 "hia/toolchain.lock.json":"8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
 "hia/tools/direct_target.py":"944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8",
 "hia/toolchain-targets.lock.json":"91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951",
 "hia/tools/build_direct_target.py":"45883d9e93ce4d8e86af585465c35145812ed8d61ad6545108fd8240e3ffe417",
}
NEW_SOURCES=("linux_aarch64.S","borrowed_aarch64.S","aarch64_elf.py","aarch64_static_build.py","AARCH64_PROFILE.md","rust_aarch64.rs")
REQUIRED=tuple(sorted(set(API_SOURCE_PINS)|{
 "hia/components.json","hia/platform/node_init_cleanup_v1/step.hepta",
 "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_sync.rs",
 *[PREFIX+x for x in ("step.hepta","linux_x64.S","node_directory_sync.h","CONTRACT.md","static_build.py")],
 *["hia/tests/"+x for x in ("node_directory_sync_vectors.py","test_node_directory_sync_step.py","test_node_directory_sync_original.py","rust_node_directory_sync_boundary.rs")],
}))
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


def source_map(root,platform_root):
    values={name:read(root/name)[1] for name in REQUIRED}
    for name,pin in API_SOURCE_PINS.items():
        need(values[name]["sha256"]==pin,"exact retained toolchain source differs: "+name)
    for name in NEW_SOURCES:
        values[PREFIX+name]=read(platform_root/name)[1]
    old=read(root/"trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_sync.rs")[0]
    expected=old.replace(b'target_arch = "x86_64"',b'target_arch = "aarch64"').replace(b'requires native Linux x86_64',b'requires native Linux AArch64')
    need(old.count(b'target_arch = "x86_64"')==1 and old.count(b'requires native Linux x86_64')==1
         and read(platform_root/"rust_aarch64.rs")[0]==expected,
         "Rust adapter must preserve every original function and only adapt its target guard")
    need(read(Path(__file__).resolve())[1]==values[PREFIX+"aarch64_static_build.py"],"executing producer differs")
    return dict(sorted(values.items()))

def emit(root,platform_root,out,compiler,commands):
    before=source_map(root,platform_root);sys.path.insert(0,str(root/"hia/tools"))
    api=module(root/"hia/tools/direct_target.py","nds1_direct_target")
    old_run=subprocess.run;subprocess.run=commands.logged
    try:
        receipt,core=api.build_direct_target_object(root/(PREFIX+"step.hepta"),out/"program.o",
            target=TARGET,byte_exports=("f0",),toolchain_root=compiler)
    finally:subprocess.run=old_run
    body,pin=read(out/"program.o");need(identity(body)==CORE_PIN,"fixed complete original Core object changed")
    (out/"program.o").chmod(0o644)
    need(receipt["artifact_bytes"]==len(body) and receipt["artifact_sha256"]==pin["sha256"],"receipt/object mismatch")
    need(receipt["chain_migration"]["source_sha256"]==before[PREFIX+"step.hepta"]["sha256"],"direct source receipt differs")
    put(out/"receipt-original.json",jb(receipt));put(out/"core.json",jb(core))
    need(source_map(root,platform_root)==before,"source interval changed during emission")
    originals={key:{"relative":filename,**read(out/filename)[1]} for key,filename in
        (("object","program.o"),("receipt","receipt-original.json"),("core","core.json"))}
    return {"schema":"trnm.node-directory-sync.aarch64-borrowed-emission.v1",
        "status":"ORIGINAL_DIRECT_OBJECT_EMITTED_NOT_EXECUTED","profile":PROFILE,"target":TARGET,
        "sources":before,"originals":originals,"commands":commands.rows,
        "retained_bounded_wrapper_changed":False,"self_hosted":False,"target_executed":False,"research_targets":[]}


def emitted_original(emission,item):
    name=item["relative"];p=Path(name)
    need(not p.is_absolute() and ".." not in p.parts and p.as_posix()==name,"canonical emission coordinate")
    raw,pin=read(emission/p);need(pin=={k:item[k] for k in ("bytes","sha256","mode")},"complete emission original differs")
    return raw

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


def finish(root,platform_root,out,emission,emission_sha,commands):
    need(platform.system()=="Linux" and platform.machine()=="aarch64","native Linux AArch64 required")
    before=source_map(root,platform_root)
    emitted_raw,_=read(emission/"result.json");need(identity(emitted_raw)["sha256"]==emission_sha,"exact emission result required")
    emitted=json.loads(emitted_raw)
    need(emitted["schema"]=="trnm.node-directory-sync.aarch64-borrowed-emission.v1"
         and emitted["status"]=="ORIGINAL_DIRECT_OBJECT_EMITTED_NOT_EXECUTED"
         and emitted["profile"]==PROFILE and emitted["target"]==TARGET and emitted["sources"]==before,
         "complete direct emission authority differs")
    originals={k:emitted_original(emission,v) for k,v in emitted["originals"].items()}
    need(set(originals)=={"object","receipt","core"} and identity(originals["object"])==CORE_PIN,"complete raw object")
    core=json.loads(originals["core"]);entry=core["functions"][0]
    need(len(core["functions"])==16 and entry["name"]=="f0"
         and entry["params"]==[{"name":"i","type":"readbuf"},{"name":"o","type":"mutbuf"},{"name":"s","type":"mutbuf"}]
         and entry["returns"]==["u32"] and entry["effects"]==["read","write","trap"],"fixed Core six-word/one-result contract")
    receipt=json.loads(originals["receipt"])
    need(receipt["artifact_sha256"]==CORE_PIN["sha256"] and receipt["artifact_bytes"]==CORE_PIN["bytes"]
         and receipt["chain_migration"]["source_sha256"]==before[PREFIX+"step.hepta"]["sha256"],
         "retained upstream receipt/object/source binding")
    # Retain the raw receipt exactly; only its archive-facing output coordinate is projected.
    projected=dict(receipt);original_output=projected["output"];projected["output"]="original/program.o"
    need({k:v for k,v in projected.items() if k!="output"}=={k:v for k,v in receipt.items() if k!="output"},
         "receipt projection changed a compiler claim")
    for name,raw in originals.items():
        filename={"object":"program.o","receipt":"receipt-original.json","core":"core.json"}[name]
        put(out/"original"/filename,raw)
    receipt_inverse={"schema":"trnm.node-directory-sync.receipt-output-projection.v1",
        "original":identity(originals["receipt"]),"archive_facing":identity(jb(projected)),
        "original_output":original_output,"archive_output":projected["output"],
        "before_hex":originals["receipt"].hex(),"after_hex":jb(projected).hex(),"only_output_coordinate_changed":True}
    put(out/"receipt-output-inverse.json",jb(receipt_inverse))
    helper=module(platform_root/"aarch64_elf.py","nds1_aarch64_exact_elf")
    commands.run(["/usr/bin/objcopy","--globalize-symbol=__hia_aarch64_fn_0",
        str(out/"original/program.o"),str(out/"promoted.o")],out)
    commands.run(["/usr/bin/objcopy",
        "--redefine-sym=__hia_aarch64_fn_0="+CORE_ENTRY,"--localize-symbol=f0","--localize-symbol=nc_errno",
        str(out/"promoted.o"),str(out/"nds1_core.o")],out)
    core_raw,_=read(out/"nds1_core.o")
    adaptation=helper.core_symbol_adaptation(originals["object"],core_raw)
    put(out/"core-adaptation.json",jb(adaptation))
    for source,member in (("borrowed_aarch64.S","nds1_abi.o"),("linux_aarch64.S","nds1_sys.o")):
        commands.run(["/usr/bin/gcc","-c","-Wa,--noexecstack",str(platform_root/source),"-o",str(out/member)],out)
    names=("nds1_core.o","nds1_abi.o","nds1_sys.o")
    objects=[];symbols={}
    for name,anchor,imports in (("nds1_core.o",CORE_ENTRY,{"abort"}),("nds1_abi.o",STEP,{CORE_ENTRY}),("nds1_sys.o",PUBLIC,{STEP})):
        raw,_=read(out/name);ep=helper.elf_parts(raw)
        need(ep["header"][0]==1,"native relocatable object")
        helper.unique_symbol(ep,anchor)
        defined={s["name"] for s in ep["symbols"] if s["bind"]==1 and s["index"]>0}
        undefined={s["name"] for s in ep["symbols"] if s["bind"]==1 and s["index"]==0 and s["name"]}
        need(defined=={anchor} and undefined==imports,"exact native symbol route")
        need(all(r["type"]==283 and r["addend"]==0 for r in ep["relocations"]),"only exact CALL26 references")
        alloc=[(i,s) for i,s in enumerate(ep["sections"]) if s[2]&2 and s[5]]
        need(len(alloc)==1 and ep["names"][alloc[0][0]]==".text" and alloc[0][1][2]==6,"single complete RX text")
        objects.append({"member":name,"identity":identity(raw),"anchor":anchor,"defined":sorted(defined),
            "undefined":sorted(undefined),"text":identity(ep["section"](alloc[0][0])),"relocations":ep["relocations"]})
    archive=out/"libtrnm_node_directory_sync_aarch64_borrowed.a"
    commands.run(["/usr/bin/ar","crsD",str(archive),*[str(out/n) for n in names]],out)
    raw,_=read(archive);members=archive_members(raw)
    need(tuple(members)==names and all(members[n]==read(out/n)[0] for n in names),"all three complete native archive members")
    need(source_map(root,platform_root)==before,"complete source interval changed during native completion")
    manifest={"schema":"trnm.node-directory-sync.aarch64-borrowed-static-manifest.v1","profile":PROFILE,"target":TARGET,
        "sources":before,"direct_receipt":projected,"core_adaptation":adaptation,"objects":objects,
        "archive":identity(raw),"archive_members":list(names),"object_count":3,
        "original_direct_object_machine_code_unchanged":True,"retained_bounded_wrapper_unchanged":True,
        "separate_borrowed_abi":True,"business_logic_in_unchanged_hia":True,
        "self_hosted_compiler":False,"target_component_executed":False,"whole_node_qualified":False}
    manifest_raw=jb(manifest);hex_raw=raw.hex().encode()+b"\n"
    binding=['// Explicit NDS1 borrowed Rust-slice AArch64 component.\n',
        'pub const PROFILE: &str = '+json.dumps(PROFILE)+';\n',
        'pub const TARGET: &str = '+json.dumps(TARGET)+';\n','pub const OBJECT_COUNT: usize = 3;\n']
    for label,body in (("MANIFEST",manifest_raw),("ARCHIVE_HEX",hex_raw),("ARCHIVE",raw)):
        pin=identity(body);binding.extend(["pub const "+label+"_BYTES: usize = "+str(pin["bytes"])+";\n",
            "pub const "+label+"_SHA256: &str = "+json.dumps(pin["sha256"])+";\n"])
    binding.append("pub const SOURCES: &[(&str, usize, &str, u32)] = &[\n")
    for name,pin in before.items():
        binding.append("    ("+json.dumps(name)+", "+str(pin["bytes"])+", "+json.dumps(pin["sha256"])+", "+str(pin["mode"])+"),\n")
    binding.append("];\n")
    metadata={}
    for name,body in (("node_directory_sync_aarch64_manifest.json",manifest_raw),
                      ("node_directory_sync_aarch64_archive.hex",hex_raw),
                      ("node_directory_sync_aarch64_binding.rs","".join(binding).encode())):
        put(out/name,body);metadata[name]=reference(out/name)
    need(source_map(root,platform_root)==before,"source changed while producing metadata")
    return {"schema":"trnm.node-directory-sync.aarch64-borrowed-static-execution.v1",
        "status":"THREE_NATIVE_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED","profile":PROFILE,"target":TARGET,
        "native_host":{"system":platform.system(),"machine":platform.machine()},"source_map":before,
        "emission":reference(emission/"result.json"),"archive":reference(archive),"metadata":metadata,
        "core_adaptation":reference(out/"core-adaptation.json"),"receipt_output_inverse":reference(out/"receipt-output-inverse.json"),
        "objects":objects,"commands":commands.rows,"source_bytes_and_modes_unchanged":True,
        "self_hosted_compiler":False,"component_tests_executed":False,"whole_node_qualified":False,"research_targets":[]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation",choices=("emit","finish"))
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--platform-root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--toolchain-root",type=Path)
    parser.add_argument("--emission",type=Path)
    parser.add_argument("--emission-sha256")
    args=parser.parse_args();root=args.root.resolve(strict=True);platform_root=args.platform_root.resolve(strict=True)
    out=args.output.absolute();need(not out.exists() and not out.is_symlink(),"new external output")
    need(not out.is_relative_to(root) and not out.is_relative_to(platform_root),"output may not alter sources")
    source_map(root,platform_root);out.mkdir(parents=True);commands=Commands(out)
    result={"schema":"trnm.node-directory-sync.aarch64-borrowed-execution-failure.v1","status":"FAIL",
        "operation":args.operation,"profile":PROFILE,"commands":commands.rows,"research_targets":[]}
    try:
        if args.operation=="emit":
            need(args.toolchain_root is not None and args.emission is None,"explicit fixed emission inputs")
            result=emit(root,platform_root,out,args.toolchain_root,commands)
        else:
            need(args.emission is not None and args.emission_sha256 is not None,"explicit sealed emission")
            result=finish(root,platform_root,out,args.emission.resolve(strict=True),args.emission_sha256,commands)
    except BaseException:
        result["error"]=traceback.format_exc();raise
    finally:put(out/"result.json",jb(result),0o600)
    print(json.dumps({"status":result["status"],"result":reference(out/"result.json")},sort_keys=True))
if __name__=="__main__":main()
