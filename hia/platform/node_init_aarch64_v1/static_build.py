#!/usr/bin/env python3
"""Emit three unchanged HIA programs and build the explicit native Linux AArch64 Node initialization archive.

The transport is limited to ABI movement and Linux syscall-number mapping.
This producer does not execute components or declare whole-Node qualification.
"""
import argparse, hashlib, importlib.util, json, os, platform, stat, struct, subprocess, sys, time, traceback
from pathlib import Path

PREFIX="trillionnium/crates/trnm-sqlite-io-boundary/"
PLATFORM="hia/platform/node_init_aarch64_v1/"
TARGET="aarch64-unknown-linux-gnu"
PROFILE="aarch64-direct-io-cleanup"
API_SOURCE_PINS={
    "hia/tools/toolchain.py": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    "hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
    "hia/tools/direct_target.py": "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8",
    "hia/toolchain-targets.lock.json": "91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951",
    "hia/tools/build_direct_target.py": "45883d9e93ce4d8e86af585465c35145812ed8d61ad6545108fd8240e3ffe417"
}
COMPONENTS=[
    {
        "name": "io_step",
        "source": "hia/platform/node_init_io_v1/step.hepta",
        "stem": "io",
        "member": "io-step.o",
        "public": "trnm_node_init_io_step_hia_v1",
        "object": {
            "bytes": 16720,
            "sha256": "ab5ed2eaf4539fc04c09afb86e960b2298e6d3af54b577d72cbe408ad91b5b48"
        },
        "source_pin": {
            "bytes": 10857,
            "sha256": "b46dd51282dc2074309e23cde41fce1d3e795b07870a8a26f106097f62b5b349"
        },
        "objcopy": [
            "--redefine-sym",
            "f0=trnm_node_init_io_step_hia_v1"
        ]
    },
    {
        "name": "marker_encode",
        "source": "hia/platform/sqlite_node_init_marker_encode/encode.hepta",
        "stem": "marker",
        "member": "marker-step.o",
        "public": "trnm_node_init_marker_encode_hia_v1",
        "object": {
            "bytes": 7872,
            "sha256": "b24bbc2eaf08e6be3ca910cfb5bd70a594d1374e61057648ecf05e2155318a15"
        },
        "source_pin": {
            "bytes": 6971,
            "sha256": "e7117be0e175f1de4bb3b6a57b42adf31bf8e32e0e3a8b5cb9ed4970446ee00d"
        },
        "objcopy": [
            "--redefine-sym",
            "f0=trnm_node_init_marker_encode_hia_v1",
            "--localize-symbol",
            "digit"
        ]
    },
    {
        "name": "cleanup_step",
        "source": "hia/platform/node_init_cleanup_v1/step.hepta",
        "stem": "cln",
        "member": "cln-core.o",
        "public": "trnm_node_init_cleanup_core_aarch64_v1",
        "object": {
            "bytes": 30536,
            "sha256": "9c4bb6e4185dd5f31794179ed502bf34658ba4bbce9e934ddc1963a8a3ef4f72"
        },
        "source_pin": {
            "bytes": 29273,
            "sha256": "7e175c2b0aac449fe7a7ddd83f97bf60c4639b3be96ca2ac04e5757c1538990b"
        },
        "objcopy": [
            "--redefine-sym",
            "__hia_aarch64_fn_0=trnm_node_init_cleanup_core_aarch64_v1",
            "--globalize-symbol",
            "trnm_node_init_cleanup_core_aarch64_v1",
            "--localize-symbol",
            "f0",
            "--localize-symbol",
            "nc_errno"
        ]
    }
]
TRANSPORTS=[
    {
        "source": "hia/platform/node_init_io_v1/borrowed_linux_aarch64.S",
        "member": "io-sys.o",
        "exports": [
            "trnm_node_init_read_prefix_hia_v1",
            "trnm_node_init_sync_hia_v1",
            "trnm_node_init_write_sync_hia_v1"
        ],
        "imports": [
            "trnm_node_init_io_step_hia_v1"
        ],
        "calls": 1
    },
    {
        "source": "hia/platform/node_init_cleanup_v1/borrowed_aarch64.S",
        "member": "cln-borrow.o",
        "exports": [
            "trnm_node_init_cleanup_step_hia_v1"
        ],
        "imports": [
            "trnm_node_init_cleanup_core_aarch64_v1"
        ],
        "calls": 1
    },
    {
        "source": "hia/platform/node_init_cleanup_v1/linux_aarch64.S",
        "member": "cln-sys.o",
        "exports": [
            "trnm_node_init_cleanup_hia_v1"
        ],
        "imports": [
            "trnm_node_init_cleanup_step_hia_v1"
        ],
        "calls": 1
    }
]
TARGET_SOURCE_PINS={
    "hia/platform/node_init_aarch64_v1/CONTRACT.md": {
        "bytes": 2406,
        "mode": 420,
        "sha256": "992f7bb5533be89c697cd4b7c04a4fe54de423a306b69b4467b8cbb55560d58f"
    },
    "hia/platform/node_init_aarch64_v1/abi_check.c": {
        "bytes": 1087,
        "mode": 420,
        "sha256": "17059651e28b6993c68c3d659befc5109dd8402321b33ea7125fd1ae5d6e4695"
    },
    "hia/platform/node_init_cleanup_v1/borrowed_aarch64.S": {
        "bytes": 2945,
        "mode": 420,
        "sha256": "7f1e87c748ce4d10c20a24ea08d98a999d3001ef1a752e3dac3799ba896b2dac"
    },
    "hia/platform/node_init_cleanup_v1/linux_aarch64.S": {
        "bytes": 2057,
        "mode": 420,
        "sha256": "8c5113211a9a7b6fa537def77b6475320c1e6997d31ed408a12362f6869fa793"
    },
    "hia/platform/node_init_cleanup_v1/rust_aarch64.rs": {
        "bytes": 7777,
        "mode": 420,
        "sha256": "1fef9012e26fd249b5ea23e9323b77504c577464119f1e5645abcbd8868eec21"
    },
    "hia/platform/node_init_io_v1/borrowed_linux_aarch64.S": {
        "bytes": 2608,
        "mode": 420,
        "sha256": "cc5a2dc3f981dfef117d9af9c8c13b9e888a85c60c9371e8a768b7d1d3d809fd"
    },
    "hia/platform/node_init_io_v1/rust_aarch64.rs": {
        "bytes": 9632,
        "mode": 420,
        "sha256": "17a3ab3f8ca93bcca35e6b53061a34f9b70a053cb969651aa2877e03b893a22d"
    }
}
REQUIRED=[
    "hia/components.json",
    "hia/platform/node_init_aarch64_v1/CARGO_PROFILE.md",
    "hia/platform/node_init_aarch64_v1/CONTRACT.md",
    "hia/platform/node_init_aarch64_v1/abi_check.c",
    "hia/platform/node_init_aarch64_v1/elf_binding.py",
    "hia/platform/node_init_aarch64_v1/static_build.py",
    "hia/platform/node_init_cleanup_v1/CONTRACT.md",
    "hia/platform/node_init_cleanup_v1/borrowed_aarch64.S",
    "hia/platform/node_init_cleanup_v1/linux_aarch64.S",
    "hia/platform/node_init_cleanup_v1/linux_x64.S",
    "hia/platform/node_init_cleanup_v1/node_init_cleanup.h",
    "hia/platform/node_init_cleanup_v1/rust_aarch64.rs",
    "hia/platform/node_init_cleanup_v1/step.hepta",
    "hia/platform/node_init_io_v1/CONTRACT.md",
    "hia/platform/node_init_io_v1/borrowed_linux_aarch64.S",
    "hia/platform/node_init_io_v1/borrowed_linux_x64.S",
    "hia/platform/node_init_io_v1/node_init_io.h",
    "hia/platform/node_init_io_v1/rust_aarch64.rs",
    "hia/platform/node_init_io_v1/step.hepta",
    "hia/platform/sqlite_node_init_marker_encode/encode.hepta",
    "hia/tests/node_init_cleanup_vectors.py",
    "hia/tests/node_init_io_step_vectors.py",
    "hia/tests/rust_node_init_cleanup_boundary.rs",
    "hia/tests/rust_node_init_io_boundary.rs",
    "hia/toolchain-targets.lock.json",
    "hia/toolchain.lock.json",
    "hia/tools/build_direct_target.py",
    "hia/tools/direct_target.py",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/src/store.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_aarch64.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/examples/node_init_roundtrip.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs"
]
MEMBERS=("io-step.o","marker-step.o","io-sys.o","cln-core.o","cln-borrow.o","cln-sys.o")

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
    for name,pin in TARGET_SOURCE_PINS.items():
        need(values[name]==pin,"reviewed target source differs: "+name)
    for component in COMPONENTS:
        need({k:values[component["source"]][k] for k in ("bytes","sha256")}==component["source_pin"],"unchanged original HIA program required")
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
    api=module(root/"hia/tools/direct_target.py","node_init_direct_target")
    values={}
    old_run=subprocess.run;subprocess.run=commands.logged
    try:
        for component in COMPONENTS:
            name=component["name"];here=out/name;here.mkdir();raw_object=here/"program.o"
            receipt,core=api.build_direct_target_object(root/component["source"],raw_object,target=TARGET,byte_exports=("f0",),toolchain_root=compiler)
            body,pin=read(raw_object)
            need(identity(body)==component["object"],"direct original object identity differs")
            raw_object.chmod(0o644)
            need(receipt["artifact_bytes"]==len(body) and receipt["artifact_sha256"]==pin["sha256"],"direct receipt artifact")
            need(receipt["chain_migration"]["source_sha256"]==before[component["source"]]["sha256"],"direct original source receipt")
            for filename,value in (("receipt.json",receipt),("core.json",core)):put(here/filename,jb(value))
            values[name]={key:{"relative":str((here/file).relative_to(out)),**read(here/file)[1]} for key,file in (("object","program.o"),("receipt","receipt.json"),("core","core.json"))}
    finally:subprocess.run=old_run
    need(source_map(root)==before,"source interval changed during direct emission")
    return {"schema":"trnm.node-init-aarch64.direct-emission.v1","status":"THREE_ORIGINAL_OBJECTS_EMITTED_NOT_EXECUTED","target":TARGET,"profile":PROFILE,"sources":before,"components":values,"commands":commands.rows,"self_hosted":False,"target_components_executed":False,"research_targets":[]}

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
        'pub const PROFILE: &str = "aarch64-direct-io-cleanup";\n',
        "pub const OBJECT_COUNT: usize = 6;\n"]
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
    need(emitted["schema"]=="trnm.node-init-aarch64.direct-emission.v1" and emitted["status"]=="THREE_ORIGINAL_OBJECTS_EMITTED_NOT_EXECUTED","completed exact three-component emission required")
    need(emitted["target"]==TARGET and emitted["profile"]==PROFILE and emitted["sources"]==before,"direct source/target binding")
    need(set(emitted["components"])=={c["name"] for c in COMPONENTS},"complete three-component emission roster")
    proof=module(root/(PLATFORM+"elf_binding.py"),"node_init_direct_elf")
    cc="/usr/bin/gcc";objcopy="/usr/bin/objcopy";ar="/usr/bin/ar"
    commands.run([cc,"-std=c11","-Wall","-Wextra","-Werror","-c",str(root/(PLATFORM+"abi_check.c")),"-o",str(out/"abi-check.o")],root)
    components={};objects_by_name={}
    for component in COMPONENTS:
        name=component["name"];item=emitted["components"][name]
        original=read_emitted(emission,item["object"])
        need(identity(original)==component["object"],"direct original program bytes differ")
        receipt_raw=read_emitted(emission,item["receipt"]);core_raw=read_emitted(emission,item["core"])
        receipt=json.loads(receipt_raw);core=json.loads(core_raw)
        need(receipt["ok"] is True and receipt["status"]=="native_emitted_not_executed" and receipt["target"]==TARGET,"original compiler receipt")
        need(receipt["artifact_sha256"]==component["object"]["sha256"] and receipt["artifact_bytes"]==component["object"]["bytes"],"original artifact pin")
        claims=receipt["claims"]
        need(claims["direct_machine_code"] is True and all(claims[k] is False for k in ("fallback_used","self_hosted","external_linker_used","assembler_used","c_codegen_used","rust_codegen_used","llvm_codegen_used","llvm_ir_used","native_execution_qualified")),"direct compiler provenance")
        need(core["schema"]=="hepta.hia.program.v8","verified Core schema")
        raw_path=out/(component["stem"]+"-raw.o");put(raw_path,original)
        adapted=out/component["member"]
        commands.run([objcopy,*component["objcopy"],str(raw_path),str(adapted)],out)
        adapted_raw,_=read(adapted);adaptation=proof.object_symbol_adaptation(original,adapted_raw,name)
        objects_by_name[adapted.name]={"component":name,"role":"unchanged_hia_machine_code","member":adapted.name,"identity":identity(adapted_raw)}
        original_output=receipt["output"];projected=dict(receipt);projected["output"]="emission/"+name+"/program.o"
        inverse=dict(projected);inverse["output"]=original_output
        need(jb(inverse)==receipt_raw,"receipt output projection inverse")
        components[name]={"source":before[component["source"]],"emitted_object":identity(original),"receipt":projected,"original_receipt_identity":identity(receipt_raw),"receipt_output_projection":{"field":"output","published_value":projected["output"],"original_value_identity":identity(original_output.encode()),"inverse_equal":True,"all_other_fields_unchanged":True},"core":identity(core_raw),"symbol_adaptation":adaptation}
    for transport in TRANSPORTS:
        path=out/transport["member"]
        commands.run([cc,"-c","-x","assembler-with-cpp",str(root/transport["source"]),"-o",str(path)],out)
        raw,pin=read(path);ep=proof.elf_parts(raw)
        need(ep["header"][0]==1 and ep["header"][1]==183,"native AArch64 transport object")
        definitions=sorted(s["name"] for s in ep["symbols"] if s["bind"]==1 and s["index"]>0)
        undefined=sorted(s["name"] for s in ep["symbols"] if s["bind"]==1 and s["index"]==0)
        need(definitions==transport["exports"] and undefined==transport["imports"],"exact transport export/import roster")
        need(len(ep["relocations"])==transport["calls"],"complete transport call roster")
        for rel in ep["relocations"]:
            need(rel["type"]==283 and rel["addend"]==0 and rel["symbol"]["name"] in transport["imports"] and rel["symbol"]["index"]==0,"transport calls only exact declared HIA entry")
        objects_by_name[path.name]={"component":transport["source"],"role":"borrowed_abi" if "borrowed_aarch64.S" in transport["source"] else "syscall_transport","member":path.name,"identity":identity(raw),"source":before[transport["source"]]}
    objects=[]
    for name in MEMBERS:
        item=objects_by_name[name];body,pin=read(out/name);ep=proof.elf_parts(body)
        item.update({"mode":pin["mode"],"defined":sorted(s["name"] for s in ep["symbols"] if s["bind"]==1 and s["index"]>0),"undefined":sorted(s["name"] for s in ep["symbols"] if s["bind"]==1 and s["index"]==0)})
        objects.append(item)
    archive=out/"libtrnm_node_init_io_aarch64.a"
    commands.run([ar,"crsD",str(archive),*MEMBERS],out)
    archive_raw,_=read(archive);members=archive_members(archive_raw)
    need(list(members)==list(MEMBERS) and len(members)==6,"exact six-member archive order")
    for item in objects:need(identity(members[item["member"]])==item["identity"] and members[item["member"]]==read(out/item["member"])[0],"complete archive member identity")
    need(source_map(root)==before,"source interval changed during native completion")
    manifest={"schema":"trnm.node-init-aarch64.static-manifest.v1","target":TARGET,"profile":PROFILE,"sources":before,"components":components,"objects":objects,"archive":identity(archive_raw),"archive_members":list(MEMBERS),"native_object_count":6,"self_hosted_compiler":False,"direct_machine_code":True,"business_logic_in_hia":True,"syscall_transport_only":True,"target_component_execution_qualified":False}
    manifest_raw=jb(manifest);hex_raw=archive_raw.hex().encode()+b"\n";binding_raw=binding_text(before,manifest_raw,hex_raw,archive_raw);metadata={}
    for filename,data in (("node_init_io_aarch64_manifest.json",manifest_raw),("node_init_io_aarch64_archive.hex",hex_raw),("node_init_io_aarch64_binding.rs",binding_raw)):
        put(out/filename,data);metadata[PREFIX+"native/"+filename]=read(out/filename)[1]
        if install:put(root/(PREFIX+"native/"+filename),data)
    need(source_map(root)==before,"source changed while installing only three generated files")
    return {"schema":"trnm.node-init-aarch64.static-execution.v1","status":"SIX_NATIVE_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED","target":TARGET,"profile":PROFILE,"native_host":{"system":platform.system(),"machine":platform.machine()},"source_map":before,"emission":reference(emission/"result.json"),"manifest":reference(out/"node_init_io_aarch64_manifest.json"),"archive":reference(archive),"metadata":metadata,"installed":install,"components":components,"objects":objects,"commands":commands.rows,"source_bytes_and_modes_unchanged":True,"self_hosted_compiler":False,"component_tests_executed":False,"research_targets":[]}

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
    result={"schema":"trnm.node-init-aarch64.failed-execution.v1","status":"FAIL","operation":args.operation,"commands":commands.rows,"research_targets":[]}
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
