#!/usr/bin/env python3
"""Build the existing four Worker I/O HIA leaves for explicit Linux AArch64.

Emission uses the independent pinned direct-target API. Native completion only
assembles the four syscall adapters, renames one export in each direct object,
and archives the eight original object bodies. It does not execute a component.
"""
import argparse, hashlib, importlib.util, json, os, platform, stat, struct, subprocess, sys, time, traceback
from pathlib import Path

PREFIX="trillionnium/crates/trnm-worker-agent/"
PLATFORM="hia/platform/worker_process_aarch64_v1/"
TARGET="aarch64-unknown-linux-gnu"
COMPONENTS=(
    ("pipe","worker_pipe_borrowed_v1","trnm_worker_pipe_step_hia_v1",("trnm_worker_pipe_read_once_v1","trnm_worker_pipe_fcntl_once_v1"),22200,"f148668dbf5c0146fb1f385da3cfca1f439bcc7b44a88ef066d033e4146606b4"),
    ("waitid","worker_waitid_v1","trnm_worker_waitid_step_hia_v1",("trnm_worker_waitid_once_v1",),13016,"b09fe3584effcd1acbcf874dba481f3c3bb448e17fdc7acafbcc181d42da6cb2"),
    ("pidfd","worker_pidfd_v1","trnm_worker_pidfd_step_hia_v1",("trnm_worker_pidfd_open_once_v1",),10400,"691c4f01eedca65172370d28cac4af6fbc8218c1d457047325c1f5dc7173c1f0"),
    ("group_signal","worker_group_signal_v1","trnm_worker_group_signal_step_hia_v1",("trnm_worker_group_kill_once_v1",),10960,"637bcdc16b3128d7aaf7ed1931627f55c70bf5208ea629112c9a6bb34f5dd0db"),
)
API_SOURCE_PINS={
    "hia/tools/toolchain.py":"c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    "hia/toolchain.lock.json":"8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
    "hia/tools/direct_target.py":"944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8",
    "hia/toolchain-targets.lock.json":"91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951",
    "hia/tools/build_direct_target.py":"45883d9e93ce4d8e86af585465c35145812ed8d61ad6545108fd8240e3ffe417",
}
REQUIRED=tuple(sorted(set(API_SOURCE_PINS)|{
    "hia/components.json","trillionnium/Cargo.toml","trillionnium/Cargo.lock",
    PLATFORM+"static_build.py",PLATFORM+"elf_binding.py",PLATFORM+"abi_check.c",PLATFORM+"CONTRACT.md",
    PREFIX+"Cargo.toml",PREFIX+"build.rs",PREFIX+"build_worker_process_aarch64.rs",
    PREFIX+"src/command_runtime.rs",PREFIX+"src/command_runtime_exec.rs",
    *[PREFIX+"build_worker_"+name+".rs" for name in ("pipe","waitid","pidfd","group_signal")],
    *[PREFIX+"src/command_runtime_"+name+"_hia"+tail for name in ("pipe","waitid","pidfd","group_signal") for tail in (".rs","_tests.rs")],
    *["hia/platform/"+directory+"/"+name for _,directory,*_ in COMPONENTS for name in ("step.hepta","linux_aarch64.S","linux_x64.S","static_build.py","CONTRACT.md")],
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

def source_map(root):
    values={name:read(root/name)[1] for name in REQUIRED}
    for name,pin in API_SOURCE_PINS.items():
        need(values[name]["sha256"]==pin,"exact direct/stock toolchain input differs: "+name)
    return values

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

def emit(root,out,compiler,commands):
    before=source_map(root)
    sys.path.insert(0,str(root/"hia/tools"))
    api=module(root/"hia/tools/direct_target.py","worker_direct_target")
    values={}
    old_run=subprocess.run;subprocess.run=commands.logged
    try:
        for name,directory,public,transport,expected_bytes,expected_sha in COMPONENTS:
            here=out/name;here.mkdir();raw_object=here/"program.o"
            receipt,core=api.build_direct_target_object(root/("hia/platform/"+directory+"/step.hepta"),raw_object,target=TARGET,byte_exports=("f0",),toolchain_root=compiler)
            body,pin=read(raw_object)
            need(identity(body)=={"bytes":expected_bytes,"sha256":expected_sha},"direct object differs from the already executed original leaf")
            raw_object.chmod(0o644)
            need(receipt["artifact_bytes"]==len(body) and receipt["artifact_sha256"]==pin["sha256"],"direct receipt artifact")
            need(receipt["chain_migration"]["source_sha256"]==before["hia/platform/"+directory+"/step.hepta"]["sha256"],"direct source receipt")
            for filename,value in (("receipt.json",receipt),("core.json",core)):
                put(here/filename,jb(value))
            values[name]={key:{"relative":str((here/file).relative_to(out)),**read(here/file)[1]} for key,file in (("object","program.o"),("receipt","receipt.json"),("core","core.json"))}
    finally:subprocess.run=old_run
    need(source_map(root)==before,"source interval changed during direct emission")
    return {"schema":"trnm.worker-process-aarch64.direct-emission.v1","status":"FOUR_DIRECT_OBJECTS_EMITTED_NOT_EXECUTED","target":TARGET,"profile":"aarch64-direct","sources":before,"components":values,"commands":commands.rows,"self_hosted":False,"target_components_executed":False,"research_targets":[]}

def read_emitted(emission,item):
    relative=item["relative"];p=Path(relative)
    need(not p.is_absolute() and ".." not in p.parts and p.as_posix()==relative,"emission relative path")
    raw,pin=read(emission/p);need(pin=={key:item[key] for key in ("bytes","sha256","mode")},"emission original identity");return raw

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

def binding_text(sources,manifest_raw,hex_raw,archive_raw):
    parts=["// Generated by the explicit direct AArch64 producer.\n",
        'pub const TARGET: &str = "aarch64-unknown-linux-gnu";\n',
        'pub const PROFILE: &str = "aarch64-direct";\n',
        "pub const OBJECT_COUNT: usize = 8;\n"]
    for label,raw in (("MANIFEST",manifest_raw),("HEX",hex_raw),("ARCHIVE",archive_raw)):
        parts.append("pub const %s_BYTES: u64 = %d;\n"%(label,len(raw)))
        parts.append('pub const %s_SHA256: &str = "%s";\n'%(label,identity(raw)["sha256"]))
    parts.append("pub const SOURCES: &[(&str, u64, u32, &str)] = &[\n")
    for path,pin in sorted(sources.items()):
        parts.append('    ("%s", %d, 0o%o, "%s"),\n'%(path,pin["bytes"],pin["mode"],pin["sha256"]))
    parts.append("];\n");return "".join(parts).encode()

def finish(root,out,emission,emission_sha,commands,install):
    need(platform.system()=="Linux" and platform.machine()=="aarch64","native Linux AArch64 completion required")
    before=source_map(root);raw,_=read(emission/"result.json")
    need(identity(raw)["sha256"]==emission_sha,"explicit emission result pin")
    emitted=json.loads(raw)
    need(emitted["schema"]=="trnm.worker-process-aarch64.direct-emission.v1" and emitted["status"]=="FOUR_DIRECT_OBJECTS_EMITTED_NOT_EXECUTED","completed direct emission required")
    need(emitted["target"]==TARGET and emitted["profile"]=="aarch64-direct" and emitted["sources"]==before,"direct source/target binding")
    need(set(emitted["components"])=={c[0] for c in COMPONENTS},"four component emission roster")
    proof=module(root/(PLATFORM+"elf_binding.py"),"worker_direct_elf")
    cc="/usr/bin/gcc";objcopy="/usr/bin/objcopy";ar="/usr/bin/ar"
    commands.run([cc,"-std=c11","-D_GNU_SOURCE","-Wall","-Wextra","-Werror","-c",str(root/(PLATFORM+"abi_check.c")),"-o",str(out/"abi-check.o")],root)
    objects=[];components={};names=[];receipt_output_projections={}
    for name,directory,public,transport,expected_bytes,expected_sha in COMPONENTS:
        item=emitted["components"][name]
        original=read_emitted(emission,item["object"])
        need(identity(original)=={"bytes":expected_bytes,"sha256":expected_sha},"direct leaf bytes differ")
        receipt_raw=read_emitted(emission,item["receipt"]);core_raw=read_emitted(emission,item["core"])
        receipt=json.loads(receipt_raw);core=json.loads(core_raw)
        need(receipt["ok"] is True and receipt["status"]=="native_emitted_not_executed" and receipt["target"]==TARGET,"original compiler receipt")
        need(receipt["artifact_sha256"]==expected_sha and receipt["artifact_bytes"]==expected_bytes,"original artifact pin")
        claims=receipt["claims"]
        need(claims["direct_machine_code"] is True and all(claims[k] is False for k in ("fallback_used","self_hosted","external_linker_used","assembler_used","c_codegen_used","rust_codegen_used","llvm_codegen_used","llvm_ir_used","native_execution_qualified")),"direct compiler provenance")
        need(core["schema"]=="hepta.hia.program.v8","verified core schema")
        stem="group" if name=="group_signal" else name
        raw_path=out/(stem+"-raw.o");put(raw_path,original)
        step=out/(stem+"-step.o");adapter=out/(stem+"-sys.o")
        commands.run([objcopy,"--redefine-sym","f0="+public,str(raw_path),str(step)],out)
        step_raw,_=read(step);adaptation=proof.public_symbol_adaptation(original,step_raw,public)
        commands.run([cc,"-c","-x","assembler-with-cpp",str(root/("hia/platform/"+directory+"/linux_aarch64.S")),"-o",str(adapter)],out)
        transport_raw,_=read(adapter);transport_elf=proof.elf_parts(transport_raw)
        need(transport_elf["header"][0]==1 and not transport_elf["relocations"],"target transport must be relocation-free")
        need(sorted(s["name"] for s in transport_elf["symbols"] if s["bind"]==1 and s["index"]>0)==sorted(transport),"transport exact export roster")
        for role,path in (("step",step),("syscall_transport",adapter)):
            body,pin=read(path);p=proof.elf_parts(body)
            need(p["header"][1]==183,"all archive members target AArch64")
            row={"component":name,"role":role,"member":path.name,"identity":identity(body),"mode":pin["mode"],"defined":sorted(s["name"] for s in p["symbols"] if s["bind"]==1 and s["index"]>0),"undefined":sorted(s["name"] for s in p["symbols"] if s["bind"]==1 and s["index"]==0)}
            objects.append(row);names.append(path.name)
        need(receipt["output"]==str(emission/item["object"]["relative"]),"raw receipt output must identify the actual emitted original")
        archival_receipt=dict(receipt);archival_receipt["output"]="direct-emission/"+item["object"]["relative"]
        need({k:v for k,v in archival_receipt.items() if k!="output"}=={k:v for k,v in receipt.items() if k!="output"},"only receipt output coordinate may be projected")
        receipt_output_projections[name]={"field":"output","before":receipt["output"],"after":archival_receipt["output"],"original_receipt":identity(receipt_raw),"original_receipt_relative":item["receipt"]["relative"],"original_receipt_hex":receipt_raw.hex(),"archival_receipt":identity(jb(archival_receipt))}
        components[name]={"source":before["hia/platform/"+directory+"/step.hepta"],"transport_source":before["hia/platform/"+directory+"/linux_aarch64.S"],"emitted_object":identity(original),"receipt":archival_receipt,"original_receipt_identity":identity(receipt_raw),"core":identity(core_raw),"symbol_adaptation":adaptation}
    archive=out/"libtrnm_worker_process_aarch64.a"
    commands.run([ar,"crsD",str(archive),*names],out)
    archive_raw,_=read(archive);members=archive_members(archive_raw)
    need(list(members)==names and len(members)==8,"exact eight-member archive order")
    for item in objects:
        need(identity(members[item["member"]])==item["identity"] and members[item["member"]]==read(out/item["member"])[0],"complete archive member identity")
    need(source_map(root)==before,"source interval changed during native completion")
    manifest={"schema":"trnm.worker-process-aarch64.static-manifest.v1","target":TARGET,"profile":"aarch64-direct","sources":before,"components":components,"objects":objects,"archive":identity(archive_raw),"archive_members":names,"native_object_count":8,"self_hosted_compiler":False,"direct_machine_code":True,"business_logic_in_hia":True,"syscall_transport_only":True,"target_component_execution_qualified":False}
    manifest_raw=jb(manifest);hex_raw=archive_raw.hex().encode()+b"\n"
    binding_raw=binding_text(before,manifest_raw,hex_raw,archive_raw)
    metadata={}
    for filename,data in (("worker_process_aarch64_manifest.json",manifest_raw),("worker_process_aarch64_archive.hex",hex_raw),("worker_process_aarch64_binding.rs",binding_raw)):
        put(out/filename,data)
        metadata[PREFIX+"native/"+filename]=read(out/filename)[1]
        if install:put(root/(PREFIX+"native/"+filename),data)
    need(source_map(root)==before,"source changed while installing only three generated files")
    return {"schema":"trnm.worker-process-aarch64.static-execution.v1","status":"EIGHT_NATIVE_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED","target":TARGET,"native_host":{"system":platform.system(),"machine":platform.machine()},"source_map":before,"emission":reference(emission/"result.json"),"manifest":reference(out/"worker_process_aarch64_manifest.json"),"archive":reference(archive),"metadata":metadata,"installed":install,"components":components,"receipt_output_projections":receipt_output_projections,"objects":objects,"commands":commands.rows,"source_bytes_and_modes_unchanged":True,"self_hosted_compiler":False,"component_tests_executed":False,"research_targets":[]}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("operation",choices=("emit","finish"))
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--toolchain-root",type=Path)
    parser.add_argument("--emission",type=Path)
    parser.add_argument("--emission-sha256")
    parser.add_argument("--install",action="store_true")
    args=parser.parse_args();root=args.root.resolve(strict=True);out=args.output.absolute()
    need(not out.exists() and not out.is_symlink(),"new output directory required")
    need(out!=root and root not in out.parents,"output must be outside source root")
    source_map(root);out.mkdir(parents=True);commands=Commands(out)
    result={"schema":"trnm.worker-process-aarch64.failed-execution.v1","status":"FAIL","operation":args.operation,"commands":commands.rows,"research_targets":[]}
    try:
        if args.operation=="emit":
            need(args.toolchain_root is not None and args.emission is None and not args.install,"explicit emission arguments")
            result=emit(root,out,args.toolchain_root,commands)
        else:
            need(args.emission is not None and isinstance(args.emission_sha256,str),"explicit immutable emission input")
            result=finish(root,out,args.emission.resolve(strict=True),args.emission_sha256,commands,args.install)
    except BaseException:
        result["error"]=traceback.format_exc();raise
    finally:
        put(out/"result.json",jb(result),0o600)
    print(json.dumps({"status":result["status"],"result":reference(out/"result.json")},sort_keys=True))
if __name__=="__main__":main()
