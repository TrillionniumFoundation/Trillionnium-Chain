#!/usr/bin/env python3
"""Source-bound direct AArch64 build for four existing borrowed socket HIA programs."""
import argparse, hashlib, importlib.util, json, os, platform, stat, struct, subprocess, sys, time, traceback
from pathlib import Path
PREFIX="trillionnium/crates/trnm-transport/"
PLATFORM="hia/platform/socket_setup_aarch64_v1/"
ELF_HELPER="hia/platform/tcp_frame_aarch64_v1/elf_binding.py"
TARGET="aarch64-unknown-linux-gnu"
CONFIGS={
    "socket_nonblocking": {
        "key": "socket_nonblocking",
        "short": "nb",
        "directory": "socket_nonblocking_v1",
        "public": "trnm_socket_nonblocking_step_hia_v1",
        "old_transport": "nb_ioctl_raw",
        "transport": "trnm_socket_nonblocking_ioctl_raw_v1",
        "abi": "abi_check_aarch64.c",
        "raw_bytes": 7792,
        "raw_sha256": "827ec6e0facc3b29459c1e07abd27bda77330efa882ed8fe5b6431f0938ebce7",
        "transport_bytes": 620,
        "transport_sha256": "5f5d1a1660dc90207bfd368afba12aa6fddecd398e5e0d6edcbbb71dd924ae8f",
        "legacy_sources": [
            "hia/components.json",
            "hia/platform/socket_nonblocking_v1/CONSUMER.md",
            "hia/platform/socket_nonblocking_v1/CONTRACT.md",
            "hia/platform/socket_nonblocking_v1/abi_check.c",
            "hia/platform/socket_nonblocking_v1/consumer_publish.py",
            "hia/platform/socket_nonblocking_v1/ingress-callers-original.txt",
            "hia/platform/socket_nonblocking_v1/linux_x64.S",
            "hia/platform/socket_nonblocking_v1/qualify.py",
            "hia/platform/socket_nonblocking_v1/rust-std-set-nonblocking-exact.rs",
            "hia/platform/socket_nonblocking_v1/socket_nonblocking.rs",
            "hia/platform/socket_nonblocking_v1/step.hepta",
            "hia/toolchain.lock.json",
            "hia/tools/toolchain.py",
            "trillionnium/Cargo.lock",
            "trillionnium/crates/trnm-pon-node/Cargo.toml",
            "trillionnium/crates/trnm-pon-node/src/ingress.rs",
            "trillionnium/crates/trnm-transport/Cargo.toml",
            "trillionnium/crates/trnm-transport/build.rs",
            "trillionnium/crates/trnm-transport/build_socket_nonblocking.rs",
            "trillionnium/crates/trnm-transport/src/lib.rs",
            "trillionnium/crates/trnm-transport/src/socket_nonblocking.rs"
        ]
    },
    "socket_nodelay": {
        "key": "socket_nodelay",
        "short": "nd",
        "directory": "socket_nodelay_v1",
        "public": "trnm_socket_nodelay_step_hia_v1",
        "old_transport": "nd_setsockopt_raw",
        "transport": "trnm_socket_nodelay_setsockopt_raw_v1",
        "abi": "abi_check.c",
        "raw_bytes": 8440,
        "raw_sha256": "6958d337728818ba5930c4bcb400755379053160c7ea9a035bd54a79e49cf9a1",
        "transport_bytes": 642,
        "transport_sha256": "2189d06004c4872037405e855532393c9c59cd1ed24240b26a9f00932c72ffb1",
        "legacy_sources": [
            "hia/components.json",
            "hia/platform/socket_nodelay_v1/CONSUMER.md",
            "hia/platform/socket_nodelay_v1/CONTRACT.md",
            "hia/platform/socket_nodelay_v1/abi_check.c",
            "hia/platform/socket_nodelay_v1/consumer_publish.py",
            "hia/platform/socket_nodelay_v1/guards.rs",
            "hia/platform/socket_nodelay_v1/ingress-callers-original.txt",
            "hia/platform/socket_nodelay_v1/linux_x64.S",
            "hia/platform/socket_nodelay_v1/rust-std-cvt-exact.rs",
            "hia/platform/socket_nodelay_v1/rust-std-nodelay-exact.rs",
            "hia/platform/socket_nodelay_v1/rust-std-setsockopt-exact.rs",
            "hia/platform/socket_nodelay_v1/socket_nodelay.rs",
            "hia/platform/socket_nodelay_v1/std-source-identities.json",
            "hia/platform/socket_nodelay_v1/step.hepta",
            "hia/platform/socket_nodelay_v1/verify_original.py",
            "hia/toolchain.lock.json",
            "hia/tools/toolchain.py",
            "trillionnium/Cargo.lock",
            "trillionnium/crates/trnm-pon-node/Cargo.toml",
            "trillionnium/crates/trnm-pon-node/src/ingress.rs",
            "trillionnium/crates/trnm-transport/Cargo.toml",
            "trillionnium/crates/trnm-transport/build.rs",
            "trillionnium/crates/trnm-transport/build_socket_nodelay.rs",
            "trillionnium/crates/trnm-transport/src/lib.rs",
            "trillionnium/crates/trnm-transport/src/socket_nodelay.rs"
        ]
    },
    "socket_peer_addr": {
        "key": "socket_peer_addr",
        "short": "pa",
        "directory": "socket_peer_addr_v1",
        "public": "trnm_socket_peer_addr_step_hia_v1",
        "old_transport": "pa_getpeername_raw",
        "transport": "trnm_socket_peer_addr_getpeername_raw_v1",
        "abi": "abi_check_aarch64.c",
        "raw_bytes": 12360,
        "raw_sha256": "724d6c8171a2addcba64a16944695f3b829d889d1973d14d566d57ae9914125d",
        "transport_bytes": 373,
        "transport_sha256": "42430d849894a1780faa5351486a96da67a102d0a58b83f32fb6c27ba8a63f92",
        "legacy_sources": [
            "hia/components.json",
            "hia/platform/socket_peer_addr_v1/CONSUMER.md",
            "hia/platform/socket_peer_addr_v1/CONTRACT.md",
            "hia/platform/socket_peer_addr_v1/abi_check.c",
            "hia/platform/socket_peer_addr_v1/consumer_publish.py",
            "hia/platform/socket_peer_addr_v1/external_guards.rs",
            "hia/platform/socket_peer_addr_v1/ingress-caller-original.txt",
            "hia/platform/socket_peer_addr_v1/linux_x64.S",
            "hia/platform/socket_peer_addr_v1/original-binding.json",
            "hia/platform/socket_peer_addr_v1/replay.rs",
            "hia/platform/socket_peer_addr_v1/socket_peer_addr.rs",
            "hia/platform/socket_peer_addr_v1/stdlib-conversion-original.rs",
            "hia/platform/socket_peer_addr_v1/stdlib-cvt-original.rs",
            "hia/platform/socket_peer_addr_v1/stdlib-ipv4-original.rs",
            "hia/platform/socket_peer_addr_v1/stdlib-ipv6-original.rs",
            "hia/platform/socket_peer_addr_v1/stdlib-peer-original.rs",
            "hia/platform/socket_peer_addr_v1/stdlib-sockname-original.rs",
            "hia/platform/socket_peer_addr_v1/stdlib-v4-original.rs",
            "hia/platform/socket_peer_addr_v1/stdlib-v6-original.rs",
            "hia/platform/socket_peer_addr_v1/step.hepta",
            "hia/platform/socket_peer_addr_v1/verify_original.py",
            "hia/toolchain.lock.json",
            "hia/tools/toolchain.py",
            "trillionnium/Cargo.lock",
            "trillionnium/crates/trnm-pon-node/Cargo.toml",
            "trillionnium/crates/trnm-pon-node/src/ingress.rs",
            "trillionnium/crates/trnm-transport/Cargo.toml",
            "trillionnium/crates/trnm-transport/build.rs",
            "trillionnium/crates/trnm-transport/build_socket_peer_addr.rs",
            "trillionnium/crates/trnm-transport/src/lib.rs",
            "trillionnium/crates/trnm-transport/src/socket_peer_addr.rs"
        ]
    },
    "socket_timeout": {
        "key": "socket_timeout",
        "short": "st",
        "directory": "socket_timeout_v1",
        "public": "trnm_socket_timeout_step_hia_v1",
        "old_transport": "st_setsockopt_raw",
        "transport": "trnm_socket_timeout_setsockopt_raw_v1",
        "abi": "abi_check_aarch64.c",
        "raw_bytes": 13888,
        "raw_sha256": "f28e351ce616de94c8455c48b8931ac382a004efb829c51e53c91d5e4940e910",
        "transport_bytes": 696,
        "transport_sha256": "413bb6644d9d3bc0cdd9797bdffd5c069ce344ee08b680745a916774c1387266",
        "legacy_sources": [
            "hia/components.json",
            "hia/platform/socket_timeout_v1/CONSUMER.md",
            "hia/platform/socket_timeout_v1/CONTRACT.md",
            "hia/platform/socket_timeout_v1/abi_check.c",
            "hia/platform/socket_timeout_v1/consumer_publish.py",
            "hia/platform/socket_timeout_v1/ingress-callers-original.txt",
            "hia/platform/socket_timeout_v1/linux_x64.S",
            "hia/platform/socket_timeout_v1/qualify.py",
            "hia/platform/socket_timeout_v1/rust-std-cvt-exact.rs",
            "hia/platform/socket_timeout_v1/rust-std-timeout-exact.rs",
            "hia/platform/socket_timeout_v1/rust-std-timeout-forwarding-and-setsockopt-exact.rs",
            "hia/platform/socket_timeout_v1/rust-std-zero-timeout-exact.rs",
            "hia/platform/socket_timeout_v1/socket_timeout.rs",
            "hia/platform/socket_timeout_v1/std-source-identities.json",
            "hia/platform/socket_timeout_v1/step.hepta",
            "hia/toolchain.lock.json",
            "hia/tools/toolchain.py",
            "trillionnium/Cargo.lock",
            "trillionnium/crates/trnm-pon-node/Cargo.toml",
            "trillionnium/crates/trnm-pon-node/src/ingress.rs",
            "trillionnium/crates/trnm-transport/Cargo.toml",
            "trillionnium/crates/trnm-transport/build.rs",
            "trillionnium/crates/trnm-transport/build_socket_timeout.rs",
            "trillionnium/crates/trnm-transport/src/lib.rs",
            "trillionnium/crates/trnm-transport/src/socket_timeout.rs"
        ]
    }
}
API_SOURCE_PINS={
    "hia/tools/toolchain.py":"c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    "hia/toolchain.lock.json":"8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
    "hia/tools/direct_target.py":"944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8",
    "hia/toolchain-targets.lock.json":"91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951",
    "hia/tools/build_direct_target.py":"45883d9e93ce4d8e86af585465c35145812ed8d61ad6545108fd8240e3ffe417",
}
API_SOURCE_PINS[ELF_HELPER]="8a3f7fe030067a536da3cb1e36cd37af83992b366c4a5575087e52b5b56c5842"
COMMON_SOURCES=tuple(sorted(set(API_SOURCE_PINS)|{
    "hia/components.json","trillionnium/Cargo.toml","trillionnium/Cargo.lock",
    PLATFORM+"static_build.py",PLATFORM+"CONTRACT.md",
    PREFIX+"Cargo.toml",PREFIX+"build.rs",PREFIX+"src/lib.rs",
    PREFIX+"examples/socket_setup_profile.rs",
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

def source_map(root,component):
    need(component in CONFIGS,"one declared socket component")
    cfg=CONFIGS[component]
    required=set(COMMON_SOURCES)|set(cfg["legacy_sources"])|{
        PREFIX+"build_"+component+"_aarch64.rs",
        "hia/platform/"+cfg["directory"]+"/linux_aarch64.S",
        "hia/platform/"+cfg["directory"]+"/"+cfg["abi"],
    }
    values={name:read(root/name)[1] for name in sorted(required)}
    for name,pin in API_SOURCE_PINS.items():
        need(values[name]["sha256"]==pin,"exact direct/retained toolchain source differs: "+name)
    need(values["hia/platform/"+cfg["directory"]+"/linux_aarch64.S"]["bytes"]==cfg["transport_bytes"]
         and values["hia/platform/"+cfg["directory"]+"/linux_aarch64.S"]["sha256"]==cfg["transport_sha256"],
         "original ARM transport source differs")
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

def emit(root,out,compiler,commands,component):
    cfg=CONFIGS[component];before=source_map(root,component)
    sys.path.insert(0,str(root/"hia/tools"))
    api=module(root/"hia/tools/direct_target.py","socket_direct_target")
    folder=out/cfg["short"];folder.mkdir();raw_object=folder/"program.o"
    old_run=subprocess.run;subprocess.run=commands.logged
    try:
        receipt,core=api.build_direct_target_object(
            root/("hia/platform/"+cfg["directory"]+"/step.hepta"),raw_object,
            target=TARGET,byte_exports=("f0",),toolchain_root=compiler)
    finally:subprocess.run=old_run
    body,pin=read(raw_object)
    need(identity(body)=={"bytes":cfg["raw_bytes"],"sha256":cfg["raw_sha256"]},"exact original-source direct object")
    raw_object.chmod(0o644)
    need(receipt["artifact_bytes"]==len(body) and receipt["artifact_sha256"]==pin["sha256"],"direct receipt artifact")
    need(receipt["chain_migration"]["source_sha256"]==before["hia/platform/"+cfg["directory"]+"/step.hepta"]["sha256"],"direct source receipt")
    for filename,value in (("receipt.json",receipt),("core.json",core)):put(folder/filename,jb(value))
    values={key:{"relative":str((folder/file).relative_to(out)),**read(folder/file)[1]} for key,file in (("object","program.o"),("receipt","receipt.json"),("core","core.json"))}
    need(source_map(root,component)==before,"source interval changed during direct emission")
    return {"schema":"trnm.socket-setup-aarch64.direct-emission.v1","status":"DIRECT_SOCKET_OBJECT_EMITTED_NOT_EXECUTED",
        "component":component,"target":TARGET,"profile":"aarch64-direct","sources":before,
        "emitted":values,"commands":commands.rows,"self_hosted":False,"target_components_executed":False,"research_targets":[]}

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

def binding_text(component,sources,manifest_raw,hex_raw,archive_raw):
    need(component in CONFIGS,"generated component")
    parts=["// Generated by the explicit direct AArch64 socket producer.\n",
        'pub const COMPONENT: &str = "'+component+'";\n',
        'pub const TARGET: &str = "aarch64-unknown-linux-gnu";\n',
        'pub const PROFILE: &str = "aarch64-direct";\n',
        "pub const OBJECT_COUNT: usize = 2;\n"]
    for label,raw in (("MANIFEST",manifest_raw),("HEX",hex_raw),("ARCHIVE",archive_raw)):
        parts.append("pub const %s_BYTES: u64 = %d;\n"%(label,len(raw)))
        parts.append('pub const %s_SHA256: &str = "%s";\n'%(label,identity(raw)["sha256"]))
    parts.append("pub const SOURCES: &[(&str, u64, u32, &str)] = &[\n")
    for path,pin in sorted(sources.items()):
        parts.append('    ("%s", %d, 0o%o, "%s"),\n'%(path,pin["bytes"],pin["mode"],pin["sha256"]))
    parts.append("];\n");return "".join(parts).encode()

def finish(root,out,emission,emission_sha,commands,install,component):
    need(platform.system()=="Linux" and platform.machine()=="aarch64","native Linux AArch64 completion required")
    cfg=CONFIGS[component];before=source_map(root,component);raw,_=read(emission/"result.json")
    need(identity(raw)["sha256"]==emission_sha,"explicit emission result pin")
    emitted=json.loads(raw)
    need(emitted["schema"]=="trnm.socket-setup-aarch64.direct-emission.v1" and emitted["status"]=="DIRECT_SOCKET_OBJECT_EMITTED_NOT_EXECUTED","completed direct emission required")
    need(emitted["target"]==TARGET and emitted["profile"]=="aarch64-direct" and emitted["sources"]==before,"direct source/target binding")
    need(emitted["component"]==component and set(emitted["emitted"])=={"object","receipt","core"},"exact component emission roster")
    components_to_build=((component,cfg["directory"],cfg["public"],(cfg["transport"],),cfg["raw_bytes"],cfg["raw_sha256"]),)
    proof=module(root/ELF_HELPER,"socket_setup_direct_elf")
    cc="/usr/bin/gcc";objcopy="/usr/bin/objcopy";ar="/usr/bin/ar"
    commands.run([cc,"-std=c11","-D_GNU_SOURCE","-Wall","-Wextra","-Werror","-c",str(root/("hia/platform/"+cfg["directory"]+"/"+cfg["abi"])),"-o",str(out/"abi-check.o")],root)
    objects=[];components={};names=[]
    for name,directory,public,transport,expected_bytes,expected_sha in components_to_build:
        item=emitted["emitted"]
        original=read_emitted(emission,item["object"])
        need(identity(original)=={"bytes":expected_bytes,"sha256":expected_sha},"direct leaf bytes differ")
        receipt_raw=read_emitted(emission,item["receipt"]);core_raw=read_emitted(emission,item["core"])
        receipt=json.loads(receipt_raw);core=json.loads(core_raw)
        need(receipt["ok"] is True and receipt["status"]=="native_emitted_not_executed" and receipt["target"]==TARGET,"original compiler receipt")
        need(receipt["artifact_sha256"]==expected_sha and receipt["artifact_bytes"]==expected_bytes,"original artifact pin")
        claims=receipt["claims"]
        need(claims["direct_machine_code"] is True and all(claims[k] is False for k in ("fallback_used","self_hosted","external_linker_used","assembler_used","c_codegen_used","rust_codegen_used","llvm_codegen_used","llvm_ir_used","native_execution_qualified")),"direct compiler provenance")
        need(core["schema"]=="hepta.hia.program.v8","verified core schema")
        stem=cfg["short"]
        raw_path=out/(stem+"-raw.o");put(raw_path,original)
        step=out/(stem+"-step.o");adapter=out/(stem+"-sys.o")
        commands.run([objcopy,"--redefine-sym","f0="+public,str(raw_path),str(step)],out)
        step_raw,_=read(step);adaptation=proof.public_symbol_adaptation(original,step_raw,public)
        transport_source,_=read(root/("hia/platform/"+directory+"/linux_aarch64.S"))
        need(identity(transport_source)=={"bytes":cfg["transport_bytes"],"sha256":cfg["transport_sha256"]},"original executed ARM transport differs")
        expanded=transport_source
        renames=((cfg["old_transport"],transport[0]),)
        for old_name,new_name in renames:
            need(expanded.count(old_name.encode())==5 and new_name.encode() not in expanded,"exact transport symbol coordinate")
            expanded=expanded.replace(old_name.encode(),new_name.encode())
        inverse=expanded
        for old_name,new_name in renames:inverse=inverse.replace(new_name.encode(),old_name.encode())
        need(inverse==transport_source,"transport symbol adaptation inverse")
        assembly_path=out/(stem+"-transport.S");put(assembly_path,expanded)
        commands.run([cc,"-c","-x","assembler-with-cpp",str(assembly_path),"-o",str(adapter)],out)
        transport_raw,_=read(adapter);transport_elf=proof.elf_parts(transport_raw)
        need(transport_elf["header"][0]==1 and not transport_elf["relocations"],"target transport must be relocation-free")
        need(sorted(s["name"] for s in transport_elf["symbols"] if s["bind"]==1 and s["index"]>0)==sorted(transport),"transport exact export roster")
        for role,path in (("step",step),("syscall_transport",adapter)):
            body,pin=read(path);p=proof.elf_parts(body)
            need(p["header"][1]==183,"all archive members target AArch64")
            row={"component":name,"role":role,"member":path.name,"identity":identity(body),"mode":pin["mode"],"defined":sorted(s["name"] for s in p["symbols"] if s["bind"]==1 and s["index"]>0),"undefined":sorted(s["name"] for s in p["symbols"] if s["bind"]==1 and s["index"]==0)}
            objects.append(row);names.append(path.name)
        original_output=receipt["output"];projected=dict(receipt);projected["output"]="emission/"+name+"/program.o"
        inverse=dict(projected);inverse["output"]=original_output
        need(jb(inverse)==receipt_raw,"receipt output projection inverse")
        components[name]={"source":before["hia/platform/"+directory+"/step.hepta"],"transport_source":before["hia/platform/"+directory+"/linux_aarch64.S"],"expanded_transport_source":identity(expanded),"transport_symbol_adaptation_inverse_equal":True,"emitted_object":identity(original),"receipt":projected,"original_receipt_identity":identity(receipt_raw),"receipt_output_projection":{"field":"output","published_value":projected["output"],"original_value_identity":identity(original_output.encode()),"inverse_equal":True,"all_other_fields_unchanged":True},"core":identity(core_raw),"symbol_adaptation":adaptation}
    archive=out/("libtrnm_"+component+"_aarch64.a")
    commands.run([ar,"crsD",str(archive),*names],out)
    archive_raw,_=read(archive);members=archive_members(archive_raw)
    need(list(members)==names and len(members)==2,"exact two-member archive order")
    for item in objects:
        need(identity(members[item["member"]])==item["identity"] and members[item["member"]]==read(out/item["member"])[0],"complete archive member identity")
    need(source_map(root,component)==before,"source interval changed during native completion")
    manifest={"schema":"trnm.socket-setup-aarch64.static-manifest.v1","component":component,"target":TARGET,"profile":"aarch64-direct","sources":before,"components":components,"objects":objects,"archive":identity(archive_raw),"archive_members":names,"native_object_count":2,"self_hosted_compiler":False,"direct_machine_code":True,"business_logic_in_hia":True,"syscall_transport_only":True,"target_component_execution_qualified":False}
    manifest_raw=jb(manifest);hex_raw=archive_raw.hex().encode()+b"\n"
    binding_raw=binding_text(component,before,manifest_raw,hex_raw,archive_raw)
    metadata={}
    for filename,data in ((component+"_aarch64_manifest.json",manifest_raw),(component+"_aarch64_archive.hex",hex_raw),(component+"_aarch64_binding.rs",binding_raw)):
        put(out/filename,data)
        metadata[PREFIX+"native/"+filename]=read(out/filename)[1]
        if install:put(root/(PREFIX+"native/"+filename),data)
    need(source_map(root,component)==before,"source changed while installing only three generated files")
    return {"schema":"trnm.socket-setup-aarch64.static-execution.v1","status":"TWO_NATIVE_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED","component":component,"target":TARGET,"native_host":{"system":platform.system(),"machine":platform.machine()},"source_map":before,"emission":reference(emission/"result.json"),"manifest":reference(out/(component+"_aarch64_manifest.json")),"archive":reference(archive),"metadata":metadata,"installed":install,"components":components,"objects":objects,"commands":commands.rows,"source_bytes_and_modes_unchanged":True,"self_hosted_compiler":False,"component_tests_executed":False,"research_targets":[]}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("operation",choices=("emit","finish"))
    parser.add_argument("--component",choices=tuple(CONFIGS),required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--toolchain-root",type=Path)
    parser.add_argument("--emission",type=Path)
    parser.add_argument("--emission-sha256")
    parser.add_argument("--install",action="store_true")
    args=parser.parse_args();root=args.root.resolve(strict=True);out=args.output.absolute()
    need(not out.exists() and not out.is_symlink(),"new output directory required")
    need(out!=root and root not in out.parents,"output must be outside source root")
    source_map(root,args.component);out.mkdir(parents=True);commands=Commands(out)
    result={"schema":"trnm.socket-setup-aarch64.failed-execution.v1","status":"FAIL","operation":args.operation,"commands":commands.rows,"research_targets":[]}
    try:
        if args.operation=="emit":
            need(args.toolchain_root is not None and args.emission is None and not args.install,"explicit emission arguments")
            result=emit(root,out,args.toolchain_root,commands,args.component)
        else:
            need(args.emission is not None and isinstance(args.emission_sha256,str),"explicit immutable emission input")
            result=finish(root,out,args.emission.resolve(strict=True),args.emission_sha256,commands,args.install,args.component)
    except BaseException:
        result["error"]=traceback.format_exc();raise
    finally:
        put(out/"result.json",jb(result),0o600)
    print(json.dumps({"status":result["status"],"result":reference(out/"result.json")},sort_keys=True))
if __name__=="__main__":main()
