#!/usr/bin/env python3
"""Direct native host replay of published NDS1/M04 frozen artifacts; no QEMU."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import resource
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tarfile

BASE = "231b894dd400b9af36d91995f0051f07fb228567"
INGRESS_BASE = "4e6de45cde63be5df266388683c2470d046eb5bd"
INGRESS_PATH = "trillionnium/crates/trnm-pon-node/src/ingress.rs"
INGRESS_BLOB = "54c9187ccaef2582a924f3e862a98a9586f5235d"
INGRESS_SHA = "e8a0c96ac18c53f04143559f8ce93a44e6a1b55b5642a76060b6788ff9e5b964"
PREFIX = "hia/qualification/chain-"
NDS = "nds1-directory-sync-cross-target-20261224"
M04 = "m04-tcp-cross-target-20261224"
EVIDENCE = {
    NDS: ("f5209e0617a39e744e38d580026d855053af43151ecfbc3a015ad050a701b3eb",
          "6df83976cabe21a524cd57cab68f224a41090c888d182379d2e06075faaeacf6", 111268, 30),
    M04: ("73477ad548770303c8df139b0eb3caf2c1c59ecd01bcaa477f6458aa09026be2",
          "9d2bcbf445b4b93d07eb1a4fa228cf693fcd068d0bf604c87267baa6dc46a96d", 4400952, 31),
}
SOURCE_PINS = {
  "hia/components.json": "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b",
  "hia/platform/node_directory_sync_v1/step.hepta": "ebe18e37e12aa396cb22ec0a437adab9b6dd0791991c9cb0b6dd921b2969b518",
  "hia/platform/node_init_cleanup_v1/step.hepta": "7e175c2b0aac449fe7a7ddd83f97bf60c4639b3be96ca2ac04e5757c1538990b",
  "hia/platform/node_directory_sync_v1/CONTRACT.md": "8bce58e97f59eeda9648905a9603137568e64dbfce7d4275221203464e9c8293",
  "hia/tests/node_directory_sync_vectors.py": "cf3e7f37ab0b2385b9cb18e7d0cce27e1a0eaf8d4abe8460c98e41668e1dd133",
  "hia/tests/rust_node_directory_sync_boundary.rs": "db0c8d3881136bb5fa5e36adf070a04d3cee6ff96f61e7eb7a92f26485e756da",
  "hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
  "hia/tools/toolchain.py": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
  "rust-toolchain.toml": "24ef3b9d3edbd850aa386cb0a98e10450b0030991a4537cb359f54d49dbbb33a",
}
TCP_PREFIX = "hia/platform/tcp_frame_io_v1/"
TCP_PINS = {
  "CONTRACT.md": "da52eb5568b723ede8a5e2f2c859e38fdd3e70df09012c5287101eb1c6d739aa",
  "frame_io.rs": "f04cae6df28a952c12b8bba993334669b6280d4556e2916ca79933fb599e5947",
  "ingress-original-exact.rs": "f8086a181a335b4c1b76ae9738d88b396367601a165150ed1378cfa3d6cc1275",
  "ingress-slow-original-exact.rs": "23a6ed3b2fcd7f1f8e96f4db6fdb9b435cbe60f7c07e2f878f92648108ae1f5d",
  "linux_x64.S": "fa6b60fafef17dd21b587b07906d5fae1b47b2e6deff43b4963b4336557044c0",
  "qualify.py": "cc30b3bd912e53d221ddc1142b00b2a33a7f9f41e3694bcb0ed7ac2586ce66ad",
  "step.hepta": "4473adf01143b4bbb620631bad8db669369e5821e4a74b8b26ea8976d134510a",
}
SOURCE_PINS.update({TCP_PREFIX+k:v for k,v in TCP_PINS.items()})
RUNNER_PATHS = (
  "scripts/ci/hia_nds1_m04_native_replay.py",
  "scripts/ci/test_hia_nds1_m04_native_replay.py",
  ".github/workflows/hia-nds1-m04-native-replay.yml",
)
ARCH = {"x86_64": (62, "X64", b"/lib64/ld-linux-x86-64.so.2\0"),
        "aarch64": (183, "ARM64", b"/lib/ld-linux-aarch64.so.1\0")}
NDS_RAW = "8e4d874e86ac97f22913dc908c5847ecb61e7fbd8787dcd01d6f16f28059de6f"
M04_RAW = "aa33f7a104dbfec84f6206aec8582d588f0d068a4465c455bd1f0c2462b6a8c2"
NDS_COUNT = 8949
M04_COUNT = 16552
TESTS = {
 "native_slow::unchanged_fixture", "reference::slow::unchanged_fixture",
 "tests::actual_eintr_retries_under_original_absolute_deadline",
 "tests::blocking_timeouts_remain_raw_os_errors",
 "tests::broken_peer_is_os_error_not_sigpipe", "tests::limit_eof_and_expired_order",
 "tests::loopback_partial_read_and_borrowed_socket_reuse",
 "tests::max_frame_roundtrip_and_nonblocking_partial_write",
 "tests::slow_partial_frame_absolute_deadline", "tests::state_machine_geometry_and_edges",
}
RUST_VERSION = "rustc 1.95.0 (59807616e 2026-04-14)"
MARKERS = (b"/home/qian-qi", b"/tmp/dot-", b"desktop-ts")
PATHS = (b".", b"directory", b"regular", b"directory-link", b"regular-link",
         b"\xff\x80\n", b"", b"missing", b"regular/child", b"cycle", b"dangling",
         b"a\0tail", b"\0", b"\xff\0\x80", b"./directory/", b"directory/../regular")
HELPERS = ("nc_decide", "nc_after_unlink", "nc_after_open", "nc_after_sync",
 "nc_open", "nc_sync", "nc_done", "nc_errno", "nc_has_nul", "nc_publish",
 "nc_read", "nc_state_read", "nc_write")

def need(ok, why):
    if not ok:
        raise ValueError(why)

def digest(b):
    return hashlib.sha256(b).hexdigest()

def ident(b):
    return {"bytes": len(b), "sha256": digest(b)}

def blob_id(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()

def ordinary(path, limit):
    path = Path(path)
    need(not any(x.is_symlink() for x in (path,*path.parents)), "linked input path")
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_size <= limit, "bounded regular input required")
    key = lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    with os.fdopen(os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC),"rb") as f:
        need(key(os.fstat(f.fileno()))==key(info),"input replaced")
        raw=f.read(limit+1)
        need(len(raw)==info.st_size and key(os.fstat(f.fileno()))==key(info),"input changed")
    need(key(path.lstat())==key(info),"input replaced after read")
    return raw

def decode(raw):
    def pairs(rows):
        result={}
        for k,v in rows:
            need(k not in result,"duplicate JSON key")
            result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs)

def git(root,*args,raw=False):
    result=subprocess.check_output(["git","-C",str(root),*args],timeout=30,
      env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_NO_REPLACE_OBJECTS":"1","GIT_OPTIONAL_LOCKS":"0"})
    return result if raw else result.decode().strip()

def bind_at(root,head,name,data):
    row=git(root,"ls-tree",head,name)
    need(row and row.split()[1:3]==["blob",blob_id(data)],"source differs from named commit: "+name)

def admission(root,head,hosted):
    need(re.fullmatch("[0-9a-f]{40}",head) and git(root,"rev-parse","HEAD")==head,"wrong Chain head")
    if hosted:
        need(not git(root,"status","--porcelain=v1","--untracked-files=no"),"tracked source drift")
    sources={}
    for name,expected in SOURCE_PINS.items():
        b=ordinary(root/name,2<<20)
        need(digest(b)==expected,"frozen source changed: "+name)
        bind_at(root,head,name,b)
        sources[name]=ident(b)|{"blob":blob_id(b)}
    gate_path="config/hia-migration-v1.json"
    gate=ordinary(root/gate_path,2<<20)
    bind_at(root,head,gate_path,gate)
    need(next(x for x in decode(gate)["blocking_gates"] if x["id"]=="cross-target")["state"]=="OPEN",
         "experimental replay cannot change stock cross-target gate")
    old=git(root,"show",INGRESS_BASE+":"+INGRESS_PATH,raw=True)
    need(blob_id(old)==INGRESS_BLOB and digest(old)==INGRESS_SHA,"original historical ingress differs")
    bind_at(root,INGRESS_BASE,INGRESS_PATH,old)
    text=old.decode()
    i=text.index("fn read_exact_deadline("); j=text.index("\nfn ",text.index("fn write_frame_deadline(")+3)
    k=text.index("fn test_slow_partial_frame_cannot_extend_the_absolute_deadline()")
    l=text.index("\n    fn pending_packet",k)
    for name,value in (("ingress-original-exact.rs",text[i:j]),("ingress-slow-original-exact.rs",text[k:l])):
        need(value.rstrip().encode()+b"\n"==ordinary(root/TCP_PREFIX/name,1<<20),"historical Rust extraction drift")
    runner={}
    for name in RUNNER_PATHS:
        p=root/name
        b=ordinary(p,1<<20)
        if hosted:
            bind_at(root,head,name,b)
        runner[name]=ident(b)|{"blob":blob_id(b)}
    return {"head":head,"tree":git(root,"rev-parse","HEAD^{tree}"),"sources":sources,
      "historical_ingress":{"commit":INGRESS_BASE,"blob":INGRESS_BLOB,"sha256":INGRESS_SHA},
      "migration_gate":ident(gate),"runner_sources":runner}

def admitted_archive(name,obs,archive):
    oh,ah,nb,count=EVIDENCE[name]
    need(digest(obs)==oh,"frozen observation identity differs")
    need(len(archive)==nb and digest(archive)==ah,"frozen archive identity differs")
    doc=decode(obs); manifest=doc["members"]
    need(len(manifest)==count and doc["archive"]==ident(archive),"exact archive inventory differs")
    need(doc["upstream_revision"]=="f33d8da316de8fdf27b504371f1a5310997ff548"
         and doc["upstream_tree"]=="378bc0dc613befc7006f1514bd2229357ae0d07c","upstream identity differs")
    files={};total=0
    with tarfile.open(fileobj=io.BytesIO(archive),mode="r:xz") as tf:
        for item in tf:
            k=item.name
            need(PurePosixPath(k).name==k and k in manifest and k not in files and item.isfile()
                 and item.type in (tarfile.REGTYPE,tarfile.AREGTYPE),"unexpected archive member")
            need(0<=item.size<=12<<20 and item.size==manifest[k]["bytes"],"member size differs")
            total+=item.size
            need(total<=64<<20,"archive expanded budget exceeded")
            f=tf.extractfile(item)
            need(f is not None,"unreadable archive member")
            b=f.read(item.size+1)
            need(ident(b)==manifest[k] and not any(x in b for x in MARKERS),"member identity/private marker differs: "+k)
            files[k]=b
    need(set(files)==set(manifest),"incomplete archive")
    return doc,files

def load_pair(root,head):
    result={}
    for name in EVIDENCE:
        location=PREFIX+name
        o=ordinary(root/location/"observation.json",1<<20)
        a=ordinary(root/location/"artifacts.tar.xz",8<<20)
        bind_at(root,head,location+"/observation.json",o)
        bind_at(root,head,location+"/artifacts.tar.xz",a)
        result[name]=admitted_archive(name,o,a)
    return result

def native_host(mode,head):
    host=platform.machine()
    need(platform.system()=="Linux" and host in ARCH and struct.calcsize("P")==8,"unsupported native host")
    machine,runner,interp=ARCH[host]
    py=Path("/proc/self/exe").resolve().read_bytes()
    need(py[:7]==b"\x7fELF\x02\x01\x01" and struct.unpack_from("<H",py,18)[0]==machine,
         "Python executable architecture differs")
    if mode=="hosted":
        e=os.environ
        need(e.get("GITHUB_ACTIONS")=="true" and e.get("RUNNER_ENVIRONMENT")=="github-hosted"
          and e.get("RUNNER_OS")=="Linux" and e.get("RUNNER_ARCH")==runner
          and e.get("EXPECTED_RUNNER_ARCH")==runner
          and e.get("GITHUB_REPOSITORY")=="TrillionniumFoundation/Trillionnium-Chain"
          and e.get("GITHUB_EVENT_NAME")=="pull_request","not expected GitHub-hosted native job")
        # Runner event path is a GitHub-supplied input, not an execution path.
        event=decode(ordinary(Path(e["GITHUB_EVENT_PATH"]),4<<20))
        pr=event["pull_request"]
        need(event["number"]==949 and pr["draft"] is True and pr["base"]["ref"]=="main"
             and pr["head"]["repo"]["full_name"]==e["GITHUB_REPOSITORY"]
             and pr["head"]["ref"]=="feature/chain-hia-native" and pr["head"]["sha"]==head,
             "unexpected hosted draft PR identity")
    return host

def elf(raw,host,kind,readonly=()):
    machine,_,interp=ARCH[host]
    need(64<=len(raw)<=12<<20 and raw[:7]==b"\x7fELF\x02\x01\x01","invalid ELF64")
    typ,m,ver,entry,phoff,shoff,_,eh,phs,phn,shs,shn,shstr=struct.unpack_from("<HHIQQQIHHHHHH",raw,16)
    need(typ==kind and m==machine and ver==1 and eh==64 and phs==56 and shs==64
         and 0<phn<=32 and 0<shn<=1024 and phoff+phs*phn<=len(raw) and shoff+shs*shn<=len(raw),
         "ELF target/geometry differs")
    loads=[]; interpreters=[]; stacks=[]
    for i in range(phn):
        t,flags,off,v,_,fs,ms,align=struct.unpack_from("<IIQQQQQQ",raw,phoff+i*phs)
        if t==1:
            need(fs<=ms and off+fs<=len(raw) and not(flags&2 and flags&1),"unsafe ELF load")
            loads.append((v,v+ms,flags))
        if t==3:
            need(off+fs<=len(raw),"invalid interpreter");interpreters.append(raw[off:off+fs])
        if t==0x6474e551:stacks.append(flags)
    need(interpreters==([] if kind==2 else [interp]) and len(stacks)==1 and not stacks[0]&1,
         "ELF interpreter/stack differs")
    need(any(lo<=entry<hi and flag&1 for lo,hi,flag in loads),"ELF entry not executable")
    secs=[struct.unpack_from("<IIQQQQIIQQ",raw,shoff+i*shs) for i in range(shn)]
    def section(i):
        need(0<=i<len(secs),"invalid section link")
        s=secs[i];off,size=s[4:6]
        need(off+size<=len(raw),"invalid section extent")
        return raw[off:off+size]
    syms={}
    for j,s in enumerate(secs):
        if s[1]!=2:continue
        data=section(j); strings=section(s[6])
        need(s[9]==24 and len(data)%24==0,"invalid symbol table")
        for n,info,other,idx,value,size in struct.iter_unpack("<IBBHQQ",data):
            if n>=len(strings) or idx==0:continue
            end=strings.find(b"\0",n)
            need(end>=n,"unterminated symbol")
            name=strings[n:end].decode("ascii",errors="replace")
            syms.setdefault(name,[]).append((value,size))
    def mapped(names,required,forbidden):
        for pattern in names:
            matched=[x for key,rows in syms.items() if re.fullmatch(pattern,key) for x in rows]
            need(len(matched)==1,"missing/ambiguous ELF symbol "+pattern)
            value,size=matched[0]
            need(size>0 and any(lo<=value and value+size<=hi and flags&required==required
                                and not flags&forbidden for lo,hi,flags in loads),"ELF symbol mapping invalid")
    mapped(("f0",),5,2)
    if readonly:mapped(readonly,4,2 if kind==3 else 3)
    return ident(raw)|{"machine":machine,"elf_type":kind,"read_only_symbols":list(readonly),"direct_exec":True}

def nds_expected(root,files):
    # Independently reconstruct the exact composition from pinned declared helpers.
    p="platform/node_directory_sync_v1/step.hepta"; q="platform/node_init_cleanup_v1/step.hepta"
    a=ordinary(root/"hia"/p,1<<20); b=ordinary(root/"hia"/q,1<<20)
    d=decode(ordinary(root/"hia/components.json",2<<20))
    need(d["includes"][p]==[{"source":q,"functions":list(HELPERS)}] and d["includes"][q]==[],
         "NDS1 include authority differs")
    fn={m.group(1).decode():m.group(0) for m in re.finditer(rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)",b)}
    combined=a.rstrip()+b"\n"+b"".join(fn[k].rstrip()+b"\n" for k in HELPERS)
    need(combined==files["composed.hepta"],"NDS1 composed source differs")
    # Execute only exact independently pinned original fixture source.
    src=ordinary(root/"hia/tests/node_directory_sync_vectors.py",1<<20)
    need(digest(src)==SOURCE_PINS["hia/tests/node_directory_sync_vectors.py"],"vector source drift")
    namespace={"__name__":"frozen_nds1_vectors"}
    exec(compile(src,"node_directory_sync_vectors.py","exec"),namespace)
    rows=[c for c in namespace["vectors"]() if len(c["arguments"][0])<=1<<20]
    need(len(rows)==NDS_COUNT,"NDS1 vector denominator differs")
    exp=bytearray()
    for r in rows:
        i,o,s=r["arguments"];ei,eo,es=r["expected_arguments"]
        need(i==ei and len(eo)<=128 and len(es)<=128,"NDS1 original vector shape differs")
        exp.extend(struct.pack("<Q",r["status"])+eo.ljust(128,b"\xa5")+es.ljust(128,b"\xce"))
    need(bytes(exp)==files["expected-vectors.bin"],"NDS1 expected vectors differ")
    path_input=b"".join(struct.pack("<Q",len(x))+x for x in PATHS)
    need(path_input==files["paths.bin"],"NDS1 raw paths differ")
    return bytes(exp),path_input

def fixture(path):
    path.mkdir(mode=0o700)
    (path/"directory").mkdir()
    os.mkdir(os.fsencode(path)+b"/\xff\x80\n")
    (path/"regular").write_bytes(b"original bytes remain intact")
    for name,target in (("directory-link","directory"),("regular-link","regular"),("cycle","cycle"),("dangling","missing")):
        (path/name).symlink_to(target)

def fixture_identity(path):
    entries=[]
    for name in sorted(os.listdir(os.fsencode(path))):
        p=os.fsencode(path)+b"/"+name
        st=os.lstat(p)
        row=[name.hex(),stat.S_IFMT(st.st_mode),st.st_ino,st.st_dev]
        if stat.S_ISREG(st.st_mode):
            with open(p,"rb") as f:row.append(digest(f.read()))
        elif stat.S_ISLNK(st.st_mode):row.append(os.readlink(p).hex())
        entries.append(row)
    return entries

def env_clean():
    return {"PATH":os.environ.get("PATH","/usr/bin:/bin"),"LANG":"C","LC_ALL":"C","HOME":os.environ.get("HOME","/"),
            "TZ":"UTC","RUST_BACKTRACE":"0"}

def limits():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))

def run(argv,cwd,output,tag,*,stdin=None,timeout=60):
    out=output/(tag+".stdout");err=output/(tag+".stderr")
    with out.open("xb") as so,err.open("xb") as se:
        p=subprocess.Popen([str(x) for x in argv],cwd=cwd,env=env_clean(),stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
             stdout=so,stderr=se,close_fds=True,start_new_session=True,preexec_fn=limits)
        try:p.communicate(input=stdin,timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL);p.wait();raise ValueError("native child exceeded deadline: "+tag)
    need(p.returncode==0,"native child failed: "+tag+" rc="+str(p.returncode))
    so=ordinary(out,8<<20);se=ordinary(err,8<<20)
    return so,se

def parse_tests(stdout,stderr,targeted=False):
    need(not stderr,"unexpected original fixture stderr")
    names=re.findall(rb"(?m)^test ([A-Za-z0-9_:]+) \.\.\. ok$",stdout)
    expected={b"tests::actual_eintr_retries_under_original_absolute_deadline"} if targeted else {x.encode() for x in TESTS}
    n=len(expected);filtered=9 if targeted else 0
    need(len(names)==n and set(names)==expected,"original Rust test roster differs")
    need(re.search(rb"(?m)^test result: ok\. "+str(n).encode()+rb" passed; 0 failed; 0 ignored; 0 measured; "+str(filtered).encode()+rb" filtered out;",stdout),
         "original Rust test result differs")
    return sorted(x.decode() for x in names)

def native_runtime(executable, expected):
    # Native loader resolution is observed separately. Hosted Ubuntu patch
    # releases can legitimately differ from the previous cross-host sysroot.
    # Record actual bytes, never substitute the archival runtime identity.
    raw=subprocess.check_output(["/usr/bin/ldd",str(executable)],env=env_clean(),timeout=20).decode()
    files={}
    for line in raw.splitlines():
        words=line.split()
        if not words or words[0].startswith("linux-vdso"):
            continue
        if len(words)>2 and words[1]=="=>":
            name,target=words[0],words[2]
        else:
            target=words[0];name=Path(target).name
        need(target.startswith("/") and name not in files,"unresolved/duplicate native loader dependency")
        path=Path(target).resolve(strict=True)
        need(path.is_file(),"native loader dependency not regular")
        files[name]=ident(ordinary(path,32<<20))
    need(set(files)==set(expected),"native ELF runtime dependency roster differs")
    return {"resolved":files,"matches_previous_sysroot_bytes":files==expected,
            "glibc":os.confstr("CS_GNU_LIBC_VERSION")}

def write_exe(path,data):
    with path.open("xb") as f:f.write(data)
    path.chmod(0o700)
    need(ordinary(path,12<<20)==data,"executable write changed")

def replay(root,head,mode,rustc,out):
    arch=native_host(mode,head);bindings=admission(root,head,mode=="hosted")
    pair=load_pair(root,head); nd, nf=pair[NDS]; md,mf=pair[M04]
    exp,path_input=nds_expected(root,nf)
    for name in ("step.hepta","frame_io.rs","ingress-original-exact.rs","ingress-slow-original-exact.rs","linux_x64.S"):
        need(mf[name]==ordinary(root/TCP_PREFIX/name,1<<20),"M04 archived source changed")
    for files,expected,bytes_,suffix in ((nf,NDS_RAW,2381000,"-actual.bin"),(mf,M04_RAW,4104928,"-guards.bin")):
        need(all(ident(files[a+suffix])=={"bytes":bytes_,"sha256":expected} for a in ARCH),"frozen expected output identity differs")
    need(not out.exists() and not out.is_symlink() and out.is_absolute() and root not in out.parents,
         "fresh external output directory required")
    need(not any(p.is_symlink() for p in out.parents),"linked output parent")
    out.mkdir(mode=0o700)
    work=out/"work";work.mkdir(mode=0o700)
    report={"schema":"trnm.hia.experimental.nds1-m04-native-replay.v1","mode":mode,"architecture":arch,
     "native_direct_execution":True,"github_hosted_native":mode=="hosted","physical_bare_metal_asserted":False,
     "qemu_used":False,"production_gate_qualified":False,"fresh_hia_recompile":False,
     "binding":bindings,"frozen_evidence":{name:{"observation_sha256":x[0],"archive_sha256":x[1]} for name,x in EVIDENCE.items()}}
    rustc=rustc.resolve(strict=True)
    version=run([rustc,"--version"],work,out,"rustc-version")[0].decode().strip()
    verbose=run([rustc,"-vV"],work,out,"rustc-vv")[0].decode()
    need(version==RUST_VERSION and "host: "+arch+"-unknown-linux-gnu" in verbose,"native Rust version/target differs")
    report["rustc"]={"version":version,**ident(ordinary(rustc,8<<20))}
    oracle=work/"oracle.rs";oracle.write_bytes(nf["oracle.rs"])
    run([rustc,"--edition","2024","-O",oracle,"-o","oracle"],work,out,"rust-oracle-build",timeout=90)
    fp=work/"fixture";fixture(fp);before=fixture_identity(fp)
    statuses,e=run([work/"oracle"],fp,out,"nds1-native-rust-oracle",stdin=path_input)
    need(not e and statuses==nf["expected-path-status.bin"],"native original Rust statuses differ")
    ndexe=work/"nds1";raw=nf[arch+".elf"];report["nds1"]={"elf":elf(raw,arch,2,("rows","paths"))}
    write_exe(ndexe,raw)
    actual,err=run([ndexe],fp,out,"nds1-native")
    need(not err and actual[:len(exp)]==exp and actual==nf[arch+"-actual.bin"],"NDS1 exact stream differs")
    need(fixture_identity(fp)==before,"NDS1 fixture mutated")
    report["nds1"].update({"vectors":NDS_COUNT,"filesystem_calls":128,"abi_guards":4,"actual":ident(actual),
       "original_native_rust_statuses":ident(statuses),"fixture_unchanged":True})
    # M04: directly invoke exact archived Rust fixture, not a simulated TCP source.
    mt=work/"m04-tests";mr=mf[arch+"-public-tests"];report["m04"]={"elf":elf(mr,arch,3)}
    write_exe(mt,mr)
    st,se=run([mt,"--test-threads=1","--nocapture"],work,out,"m04-native-tests")
    report["m04"]["tests"]=parse_tests(st,se)
    st,se=run([mt,"--test-threads=1","tests::actual_eintr_retries_under_original_absolute_deadline","--exact"],work,out,"m04-native-eintr")
    report["m04"]["eintr_test"]=parse_tests(st,se,targeted=True)
    # Original test explicitly observes raw -4 on HIA syscall path.
    report["m04"]["actual_eintr_raw_minus4_assertion"]=True
    mg=work/"m04-guards";gr=mf[arch+"-guards"];report["m04"]["guards_elf"]=elf(gr,arch,3,(r"_ZN6guards4main2RO17h[0-9a-f]+E",))
    write_exe(mg,gr)
    prior_runtime=md["targets"][arch]["elf_needed_runtime_files"]
    runtime=native_runtime(mt,prior_runtime)
    need(native_runtime(mg,prior_runtime)==runtime,"M04 fixture/guard runtime identities disagree")
    report["m04"]["native_runtime"]=runtime
    gb,ge=run([mg],work,out,"m04-native-guards")
    need(gb==mf[arch+"-guards.bin"] and ge==mf[arch+"-guards.stderr"],"M04 exact guarded stream differs")
    report["m04"].update({"guard_cases":M04_COUNT,"abi_guards":4,"actual":ident(gb)})
    for exe,raw in ((ndexe,nf[arch+".elf"]),(mt,mr),(mg,gr)):
        need(ordinary(exe,12<<20)==raw,"executed frozen ELF mutated")
    need(admission(root,head,mode=="hosted")==bindings,"source interval changed")
    # Retain selected outputs, not private fixture inodes or binary copies.
    shutil.rmtree(work)
    report["status"]="finite_native_replay_pass"
    (out/"report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    return report

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--mode",choices=("local","hosted"),required=True)
    ap.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
    ap.add_argument("--head",required=True)
    ap.add_argument("--rustc",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    a=ap.parse_args()
    r=replay(a.root.resolve(strict=True),a.head,a.mode,a.rustc,a.output)
    print("PASS",r["architecture"],"NDS1",NDS_COUNT,"M04",len(TESTS),M04_COUNT,"native direct")
if __name__=="__main__":main()
