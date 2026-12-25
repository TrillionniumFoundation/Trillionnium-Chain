#!/usr/bin/env python3
"""Build the existing full Worker clock for explicit native Linux AArch64.

The original clock_millis.hepta owns all epoch/u128 conversion. The target owner
calls libc clock_gettime once, publishes the unchanged frame, and delegates
conversion. The original x86 selfhost producer and historical profiles are
separate immutable inputs.
"""
import argparse, hashlib, importlib.util, json, os, platform, stat, struct, subprocess, sys, time, traceback
from pathlib import Path
PREFIX="trillionnium/crates/trnm-worker-task-state-boundary/"
WORKER="trillionnium/crates/trnm-worker-agent/"
PLATFORM="hia/platform/worker_clock_aarch64_v1/"
TARGET="aarch64-unknown-linux-gnu"
SOURCE="hia/src/worker_agent/clock_millis.hepta"
SOURCE_PIN={"bytes":9449,"sha256":"a5204defbf9afb01103e3f2912d177d3895a6ef0ac6b8e5f4f4f168a3396e168"}
PUBLIC="wnow_millis_hia"
OWNER="trnm_worker_now_ms_v1"
TOOLCHAIN="62649f3b05e84ef1309837de52958ca6df8fb923"
API_SOURCE_PINS={
    "hia/tools/toolchain.py":"c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    "hia/toolchain.lock.json":"8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
    "hia/tools/direct_target.py":"944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8",
    "hia/toolchain-targets.lock.json":"91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951",
    "hia/tools/build_direct_target.py":"45883d9e93ce4d8e86af585465c35145812ed8d61ad6545108fd8240e3ffe417",
}
REQUIRED=tuple(sorted(set(API_SOURCE_PINS)|{
    SOURCE,"hia/components.json","trillionnium/Cargo.toml","trillionnium/Cargo.lock",
    PLATFORM+"static_build.py",PLATFORM+"elf_binding.py",PLATFORM+"abi_check.c",
    PLATFORM+"adapter_linux_aarch64.S",PLATFORM+"CONTRACT.md",
    PREFIX+"Cargo.toml",PREFIX+"build.rs",PREFIX+"clock_build.rs",PREFIX+"clock_direct_build.rs",
    PREFIX+"src/lib.rs",PREFIX+"src/clock.rs",WORKER+"Cargo.toml",WORKER+"build.rs",
    WORKER+"src/main.rs",WORKER+"src/tests_clock.rs",WORKER+"src/tests_numeric_config.rs",
    "hia/platform/worker_process_aarch64_v1/elf_binding.py",
    "hia/platform/worker_clock/worker_clock.h","hia/platform/worker_clock/adapter_linux_x64.S",
    "hia/platform/worker_clock/ordinary_qualify.py",
    "hia/platform/worker_clock/qualification/ordinary_clock_fixture.c",
    "hia/platform/worker_clock/qualification/clock_fixture.c",
    "hia/platform/worker_clock/qualification/caller.c","hia/platform/worker_clock/qualification/original.rs",
    "hia/tests/test_worker_clock.py",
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
    need({k:before[SOURCE][k] for k in ("bytes","sha256")}==SOURCE_PIN,"unchanged original clock HIA required")
    sys.path.insert(0,str(root/"hia/tools"))
    api=module(root/"hia/tools/direct_target.py","worker_clock_direct_target")
    old_run=subprocess.run;subprocess.run=commands.logged
    try:
        receipt,core=api.build_direct_target_object(root/SOURCE,out/"program.o",target=TARGET,byte_exports=("f0",),toolchain_root=compiler)
    finally:subprocess.run=old_run
    raw,pin=read(out/"program.o");(out/"program.o").chmod(0o644)
    need(receipt["artifact_bytes"]==len(raw) and receipt["artifact_sha256"]==pin["sha256"],"actual direct receipt artifact")
    need(receipt["chain_migration"]["source_sha256"]==SOURCE_PIN["sha256"],"original program receipt")
    for name,value in (("receipt.json",receipt),("core.json",core)):put(out/name,jb(value))
    need(source_map(root)==before,"source interval changed during emission")
    return {"schema":"trnm.worker-clock-aarch64.direct-emission.v1","status":"DIRECT_CLOCK_EMITTED_NOT_EXECUTED",
            "target":TARGET,"profile":"aarch64-direct","sources":before,
            "object":read(out/"program.o")[1],"receipt":read(out/"receipt.json")[1],"core":read(out/"core.json")[1],
            "commands":commands.rows,"self_hosted":False,"target_components_executed":False,"research_targets":[]}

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

def binding_text(sources,manifest,encoded,archive):
    lines=['// Generated by the explicit direct AArch64 full-clock producer.',
           'pub const TARGET: &str = "aarch64-unknown-linux-gnu";',
           'pub const PROFILE: &str = "aarch64-direct";',
           'pub const TOOLCHAIN_COMMIT: &str = "'+TOOLCHAIN+'";',
           'pub const OBJECT_COUNT: usize = 2;']
    for label,raw in (("MANIFEST",manifest),("ARCHIVE_HEX",encoded),("ARCHIVE",archive)):
        lines += ["pub const "+label+"_BYTES: usize = "+str(len(raw))+";",
                  'pub const '+label+'_SHA256: &str = "'+identity(raw)["sha256"]+'";']
    lines += ["pub const SOURCES: &[(&str, usize, u32, &str)] = &["]
    for name,row in sorted(sources.items()):
        lines += ['    ('+json.dumps(name)+', '+str(row["bytes"])+', 0o'+format(row["mode"],"o")+', "'+row["sha256"]+'"),']
    lines += ["];"]
    return ("\n".join(lines)+"\n").encode()

def finish(root,out,emission,emission_sha,commands,install):
    need(platform.system()=="Linux" and platform.machine()=="aarch64","native Linux AArch64 completion required")
    before=source_map(root);raw,_=read(emission/"result.json")
    need(identity(raw)["sha256"]==emission_sha,"exact emission result pin")
    emitted=json.loads(raw)
    need(emitted["schema"]=="trnm.worker-clock-aarch64.direct-emission.v1" and emitted["status"]=="DIRECT_CLOCK_EMITTED_NOT_EXECUTED","completed direct emission")
    need(emitted["target"]==TARGET and emitted["profile"]=="aarch64-direct" and emitted["sources"]==before,"source/target interval")
    for key,name in (("object","program.o"),("receipt","receipt.json"),("core","core.json")):
        need(read(emission/name)[1]==emitted[key],"exact emitted "+key)
    original=read(emission/"program.o")[0];receipt_raw=read(emission/"receipt.json")[0];core_raw=read(emission/"core.json")[0]
    receipt=json.loads(receipt_raw);core=json.loads(core_raw)
    need(receipt["ok"] is True and receipt["status"]=="native_emitted_not_executed" and receipt["target"]==TARGET,"actual direct receipt")
    need(receipt["artifact_sha256"]==identity(original)["sha256"] and receipt["artifact_bytes"]==len(original),"original direct object")
    claims=receipt["claims"]
    need(claims["direct_machine_code"] is True and all(claims[k] is False for k in ("fallback_used","self_hosted","external_linker_used","assembler_used","c_codegen_used","rust_codegen_used","llvm_codegen_used","llvm_ir_used","native_execution_qualified")),"direct compiler provenance")
    need(core["schema"]=="hepta.hia.program.v8","verified Core schema")
    proof=module(root/(PLATFORM+"elf_binding.py"),"clock_direct_elf")
    commands.run(["/usr/bin/gcc","-std=c11","-D_GNU_SOURCE","-Wall","-Wextra","-Werror","-c",str(root/(PLATFORM+"abi_check.c")),"-o",str(out/"abi-check.o")],root)
    put(out/"program-raw.o",original)
    commands.run(["/usr/bin/objcopy","--redefine-sym","f0="+PUBLIC,str(out/"program-raw.o"),str(out/"clock-millis.o")],out)
    step=read(out/"clock-millis.o")[0];adaptation=proof.base.public_symbol_adaptation(original,step,PUBLIC)
    commands.run(["/usr/bin/gcc","-c","-x","assembler-with-cpp",str(root/(PLATFORM+"adapter_linux_aarch64.S")),"-o",str(out/"clock-owner.o")],out)
    owner=read(out/"clock-owner.o")[0];owner_contract=proof.owner_object(owner)
    names=["clock-owner.o","clock-millis.o"];archive=out/"libtrnm_worker_clock_aarch64.a"
    commands.run(["/usr/bin/ar","crsD",str(archive),*names],out)
    archive_raw=read(archive)[0];members=archive_members(archive_raw)
    need(list(members)==names and all(members[n]==read(out/n)[0] for n in names),"complete ordered two-member archive")
    # The original receipt is retained separately. Only its output coordinate is
    # projected in the public source-bound manifest; all provenance stays equal.
    original_output=receipt["output"]
    need(Path(original_output).name=="program.o","original emitted object coordinate")
    archival=dict(receipt);archival["output"]="direct-emission/program.o"
    need({k:v for k,v in archival.items() if k!="output"}=={k:v for k,v in receipt.items() if k!="output"},"receipt output-only projection")
    projection={"field":"output","before":original_output,"after":archival["output"],"original_receipt":identity(receipt_raw),"archival_receipt":identity(jb(archival)),"original_receipt_hex":receipt_raw.hex()}
    records=[{"member":"clock-owner.o","role":"libc_acquisition_owner","identity":identity(owner),"contract":owner_contract},
             {"member":"clock-millis.o","role":"unchanged_hia_millisecond_conversion","identity":identity(step),"symbol_adaptation":adaptation}]
    need(source_map(root)==before,"source interval changed during native completion")
    manifest={"schema":"trnm.worker-clock-aarch64.static-manifest.v1","target":TARGET,"profile":"aarch64-direct",
              "sources":before,"objects":records,"archive":identity(archive_raw),"archive_members":names,"native_object_count":2,
              "conversion_source":SOURCE_PIN,"receipt":archival,"original_receipt_identity":identity(receipt_raw),
              "core":identity(core_raw),"self_hosted_compiler":False,"direct_machine_code":True,"business_conversion_in_hia":True,
              "single_libc_clock_gettime":True,"target_component_execution_qualified":False}
    manifest_raw=jb(manifest);compact=archive_raw.hex()
    encoded=("\n".join(compact[n:n+96] for n in range(0,len(compact),96))+"\n").encode()
    binding=binding_text(before,manifest_raw,encoded,archive_raw)
    metadata={}
    for name,data in (("worker_clock_aarch64_manifest.json",manifest_raw),("worker_clock_aarch64_archive.hex",encoded),("worker_clock_aarch64_binding.rs",binding)):
        put(out/name,data);metadata[PREFIX+"native/"+name]=read(out/name)[1]
        if install:put(root/(PREFIX+"native/"+name),data)
    need(source_map(root)==before,"source changed while installing only three new generated files")
    return {"schema":"trnm.worker-clock-aarch64.static-execution.v1","status":"TWO_NATIVE_CLOCK_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED",
            "target":TARGET,"native_host":{"system":platform.system(),"machine":platform.machine()},"source_map":before,
            "emission":reference(emission/"result.json"),"manifest":reference(out/"worker_clock_aarch64_manifest.json"),
            "archive":reference(archive),"metadata":metadata,"installed":install,"receipt_output_projection":projection,
            "objects":records,"commands":commands.rows,"source_bytes_and_modes_unchanged":True,"self_hosted_compiler":False,
            "component_tests_executed":False,"research_targets":[]}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("operation",choices=("emit","finish"))
    parser.add_argument("--root",type=Path,required=True);parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--toolchain-root",type=Path);parser.add_argument("--emission",type=Path);parser.add_argument("--emission-sha256")
    parser.add_argument("--install",action="store_true");args=parser.parse_args()
    root=args.root.resolve(strict=True);out=args.output.absolute()
    need(not out.exists() and not out.is_symlink() and root not in out.parents,"new output outside source")
    source_map(root);out.mkdir(parents=True);commands=Commands(out)
    result={"schema":"trnm.worker-clock-aarch64.failed-execution.v1","status":"FAIL","operation":args.operation,"commands":commands.rows,"research_targets":[]}
    try:
        if args.operation=="emit":
            need(args.toolchain_root is not None and args.emission is None and not args.install,"explicit emission arguments")
            result=emit(root,out,args.toolchain_root,commands)
        else:
            need(args.emission is not None and isinstance(args.emission_sha256,str),"explicit original emission")
            result=finish(root,out,args.emission.resolve(strict=True),args.emission_sha256,commands,args.install)
    except BaseException:
        result["error"]=traceback.format_exc();raise
    finally:put(out/"result.json",jb(result),0o600)
    print(json.dumps({"status":result["status"],"result":reference(out/"result.json")},sort_keys=True))
if __name__=="__main__":main()
