"""Version 3 explicit source and machine artifact admission (not a native proof)."""
from __future__ import annotations
import hashlib, json, os, posixpath, re, stat, struct
from pathlib import Path, PurePosixPath

NODE_NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
GENERATED = frozenset(NODE_NATIVE+n for n in (
    "node_init_io_selfhost.hex","node_init_io_selfhost.manifest.json","node_init_io_binding.rs",
    "node_directory_sync_selfhost.hex","node_directory_sync_selfhost.manifest.json","node_directory_sync_binding.rs"))
PREFIX="hia/platform/node_initialization_successor_v3/"
SCOPE=PREFIX+"scope.json"
CLI_LOCK="hia/platform/worker_decisions/audit_shell_current_v1_sources.json"
CLI_BINDING="hia/platform/worker_decisions/audit_shell_current_v1_binding.json"
ROLES=("worker","transport","da")
PACKAGE_ROOTS={
 "worker":("trillionnium/crates/trnm-worker-agent","trillionnium/crates/trnm-worker-task-state-boundary"),
 "transport":("trillionnium/crates/trnm-transport","trillionnium/crates/trnm-pon-node"),
 "da":("trillionnium/crates/trnm-data-availability",),
}
# Only these exact active Cargo entry scripts are admissible. New helper
# build scripts are separately counted by exact file path in the source roster.
BUILD_ENTRIES=frozenset(
 "trillionnium/crates/"+name+"/build.rs" for name in (
  "trnm-generation-prepare-boundary","trnm-w1-tile-bridge","trnm-sqlite-io-boundary",
  "trnm-worker-agent","trnm-worker-task-state-boundary","trnm-transport","trnm-data-availability"))
W="trillionnium/crates/trnm-worker-task-state-boundary/native/"
WORKER_LABELS=("ack_append","ingress_flush_update","log_append","task_lock","worker_clock","worker_decisions")
ARTIFACTS={
 **{"worker:"+n:W+"current_profiles_v2/"+n+"_selfhost.hex" for n in WORKER_LABELS},
 "worker:shell":W+"shell_program_archive.hex",
 "transport:tcp":"trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.hex",
 "da:manifest":"trillionnium/crates/trnm-data-availability/native/manifest_hash32_selfhost.hex",
}
WORKER_AGENT_BUILD="trillionnium/crates/trnm-worker-agent/build.rs"
WORKER_LINKER_SOURCE={
 "task_lock":W+"current_profiles_v2/task_lock_sections.ld",
 "ack_append":W+"current_profiles_v2/ack_append_sections.ld",
}
RECEIPTS={
 **{"worker:"+n:W+"current_profiles_v2/"+n+"_source.json" for n in WORKER_LABELS},
 "worker:shell":W+"shell_program_manifest.json",
 "transport:tcp":"trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.manifest",
 "da:manifest":"hia/platform/fixed_hash32_text_caller_v1/observation.json",
}
FROZEN=("hia/platform/node_initialization_current_v1/","hia/platform/node_initialization_successor_v1/",
        "hia/platform/node_initialization_successor_v2/","hia/platform/node_init_",
        "hia/platform/node_directory_sync_v1/","hia/qualification/node-init-successor-rebind-")
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v3"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v3"

def require(ok,msg):
    if not ok:raise ValueError(msg)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def git_blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def safe_path(name):
    require(type(name) is str and name and not any(c in name for c in "\r\n\0\\")
            and not PurePosixPath(name).is_absolute() and PurePosixPath(name).as_posix()==name
            and all(p not in ("",".","..") for p in name.split("/")), "unsafe scope path")
    return name

def read_regular(root,name):
    root=Path(root).absolute();name=safe_path(name)
    require(root.is_dir() and root.resolve()==root,"root alias")
    p=root/name
    for path in (p,*p.parents):
        require(not path.is_symlink(),"linked source path: "+name)
    before=p.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"nonregular or linked source: "+name)
    def frame(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    raw=p.read_bytes()
    require(frame(before)==frame(p.lstat()),"source interval changed: "+name)
    return raw,frame(before)

def json_exact(raw):
    def pairs(entries):
        d={}
        for k,v in entries:
            require(k not in d,"duplicate JSON key")
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,
                      parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))

def pin(v):
    require(type(v) is dict and set(v)=={"bytes","sha256"} and type(v["bytes"]) is int
            and v["bytes"]>=0 and type(v["sha256"]) is str and
            re.fullmatch("[0-9a-f]{64}",v["sha256"]) is not None,"bad source identity")
    return v

def role_path(role,name):
    safe_path(name)
    require(name not in GENERATED and not name.startswith(FROZEN),"historical/generated Node path")
    # A path is accepted only if individually named in scope and in its
    # independently reviewed component namespace. Merely matching a prefix
    # never adds a path to the admission set.
    if role=="worker":
        return (any(name.startswith(p+"/") for p in PACKAGE_ROOTS[role])
                or name.startswith(("hia/platform/worker_","hia/tests/worker_","hia/tests/test_worker_",
                                    "hia/qualification/worker-","hia/src/worker_agent/")))
    if role=="transport":
        return (name=="trillionnium/Cargo.lock" or name.startswith(("trillionnium/crates/trnm-transport/",
                   "trillionnium/crates/trnm-pon-node/src/ingress/","hia/platform/tcp_frame_io_v1/",
                   "hia/qualification/tcp-frame-","hia/qualification/tcp-consumer-")) or name in ("trillionnium/crates/trnm-pon-node/Cargo.toml","trillionnium/crates/trnm-pon-node/src/ingress.rs"))
    if role=="da":
        return name.startswith(("trillionnium/crates/trnm-data-availability/",
                    "hia/platform/fixed_hash32_text_caller_v1/","hia/src/crypto/",
                    "hia/qualification/fixed-hash32-text-"))
    if role=="coordination":
        return (name.startswith(PREFIX) or name=="hia/tests/test_node_initialization_successor_v3.py"
                or name in ("config/hia-migration-additions-v2.json","config/pon/pq-cross-branch-corpus-v1.json",
                            "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md")
                or name.startswith(("scripts/ci/",".github/workflows/","hia/qualification/")))
    return False

def scope_paths(scope):
    require(type(scope) is dict and set(scope)=={"schema","parent","tree","paths","build_scripts","artifacts",
                "packages","dynamic_inputs","machine_evidence","worker_cli"} and scope["schema"]==SCOPE_SCHEMA,"scope shape")
    for k in ("parent","tree"):require(type(scope[k]) is str and re.fullmatch("[0-9a-f]{40}",scope[k]),"scope Git identity")
    require(set(scope["paths"])==set(ROLES)|{"coordination"},"scope role roster")
    merged={k:set() for k in ("modified","added","admitted")}
    for role,paths in scope["paths"].items():
        require(type(paths) is dict and set(paths)==set(merged),"scope path modes")
        for mode,items in paths.items():
            require(type(items) is list and len(items)==len(set(items)) and items==sorted(items),"noncanonical exact path list")
            for name in items:
                # Admissions (unchanged preexisting local dependencies) may be
                # anywhere in the actual package closure, never generated or
                # historical-record bytes. They remain exact old Git identities.
                if mode=="admitted":
                    safe_path(name)
                    require(name not in GENERATED and not name.startswith(FROZEN),"protected path admission")
                else:
                    require(role_path(role,name),"path outside explicit machine role: "+name)
                require(not any(name in a for a in merged.values()),"path assigned more than once")
                merged[mode].add(name)
    require(SCOPE in merged["added"],"scope self path is not explicitly bound")
    require(type(scope["build_scripts"]) is dict and set(scope["build_scripts"])<=BUILD_ENTRIES,"unknown Cargo build entry")
    for name,v in scope["build_scripts"].items():pin(v)
    require(type(scope["packages"]) is list and scope["packages"]==sorted(set(scope["packages"])),"exact package roster")
    required_dynamic={p+"/build.rs" for p in (*PACKAGE_ROOTS["worker"],*PACKAGE_ROOTS["da"],PACKAGE_ROOTS["transport"][0])}
    require(type(scope["dynamic_inputs"]) is dict and set(scope["dynamic_inputs"])==required_dynamic
            and required_dynamic<=set(scope["build_scripts"]),"dynamic build roster")
    for name,row in scope["dynamic_inputs"].items():
        require(type(row) is dict and set(row)=={"paths","env","raw","generated"},"dynamic proof shape")
        paths=row["paths"];env=row["env"]
        require(type(paths) is list and paths==sorted(set(paths)) and (paths or name==WORKER_AGENT_BUILD),"exact dynamic input list")
        require(type(env) is list and env==sorted(set(env)) and all(re.fullmatch("[A-Za-z_][A-Za-z0-9_]*",x) for x in env),"exact dynamic env roster")
        for p in paths:safe_path(p)
        pin(row["raw"])
        generated=row["generated"]
        require(type(generated) is dict,"generated artifact dependency shape")
        if name==WORKER_AGENT_BUILD:
            require(len(generated)==2 and {r["source"] for r in generated.values()}==set(WORKER_LINKER_SOURCE.values()),
                    "exact two Worker generated linker scripts required")
            for path,record in generated.items():
                require(type(record) is dict and set(record)=={"source","identity"},"generated dependency record")
                source=record["source"];safe_path(source);pin(record["identity"]);safe_path(path)
                label=next(k for k,v in WORKER_LINKER_SOURCE.items() if v==source)
                suffix=label+"_"+record["identity"]["sha256"][:16]+".ld"
                require(re.fullmatch(r"debug/build/trnm-worker-task-state-boundary-[0-9a-f]{16}/out/"+re.escape(suffix),path),
                        "unknown generated Worker target artifact")
        else:
            require(not generated,"external generated dependency forbidden for this package")

    require(type(scope["machine_evidence"]) is dict and set(scope["machine_evidence"])==set(ROLES),"independent evidence role roster")
    for role,row in scope["machine_evidence"].items():
        require(type(row) is dict and set(row)=={"path","identity","fields","artifacts"},"independent evidence shape")
        require(role_path(role,row["path"]),"independent evidence path outside role")
        safe_path(row["path"]);pin(row["identity"])
        require(type(row["fields"]) is dict and row["fields"] and "schema" in row["fields"],"independent evidence selected fields")
        require(row["artifacts"]==sorted(k for k in ARTIFACTS if k.startswith(role+":")),"independent evidence artifact scope")
    cli=scope["worker_cli"]
    require(type(cli) is dict and set(cli)=={"lock","binding","report","source_count","build_source_count","frozen_helper_count","native_symbol_count","import_free_object_count"}
            and cli["source_count"]==924 and cli["build_source_count"]==498
            and cli["frozen_helper_count"]==9 and cli["native_symbol_count"]==41 and cli["import_free_object_count"]==2,
            "exact current Worker CLI lock scope differs")
    for key,path in (("lock",CLI_LOCK),("binding",CLI_BINDING)):
        require(type(cli[key]) is dict and set(cli[key])=={"path","identity"} and cli[key]["path"]==path,
                "Worker CLI lock path differs")
        pin(cli[key]["identity"])
    cr=cli["report"]
    require(type(cr) is dict and set(cr)=={"path","identity","fields"} and role_path("worker",cr["path"])
            and type(cr["fields"]) is dict and "schema" in cr["fields"],"Worker CLI report scope differs")
    pin(cr["identity"])
    require(set(scope["artifacts"])==set(ARTIFACTS),"complete machine artifact roster")
    for key,value in scope["artifacts"].items():
        require(type(value) is dict and set(value)=={"path","encoded","archive","members","receipt"}
                and value["path"]==ARTIFACTS[key],"artifact role path differs")
        pin(value["encoded"]);pin(value["archive"])
        require(type(value["members"]) is dict and value["members"],"no exact archive member roster")
        for name,p in value["members"].items():safe_path(name);pin(p)
        receipt=value["receipt"];require(type(receipt) is dict and set(receipt)=={"path","identity"},"receipt shape")
        require(receipt["path"]==RECEIPTS[key],"independent artifact receipt path differs")
        safe_path(receipt["path"]);pin(receipt["identity"])
    return merged

def validate_review(scope_raw,scope_digest,review_raw,review_digest):
    require(identity(scope_raw)["sha256"]==scope_digest and identity(review_raw)["sha256"]==review_digest,
            "external scope/review identity differs")
    scope=json_exact(scope_raw);expected=scope_paths(scope);review=json_exact(review_raw)
    require(type(review) is dict and set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted"}
        and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==scope["parent"]
        and review["scope_sha256"]==scope_digest,"review scope or predecessor differs")
    for mode,names in expected.items():
        require(type(review[mode]) is dict and set(review[mode])==names,"unreviewed or missing "+mode+" path")
        for name,row in review[mode].items():
            if mode=="modified":
                require(type(row) is dict and set(row)=={"before","after"} and row["before"]!=row["after"],"modified identity shape")
                pin(row["before"]);pin(row["after"])
            else:pin(row)
    require(review["added"][SCOPE]==identity(scope_raw),"scope not source-bound")
    return scope,review

def resolve_rerun(producer_root,package,path):
    """Strict lexical rebase of the observed Cargo producer path, never a wildcard."""
    require(type(path) is str and path and not any(c in path for c in "\r\n\0\\*?[]"),"invalid dynamic dependency")
    require(producer_root.startswith("/") and posixpath.normpath(producer_root)==producer_root,"noncanonical producer root")
    safe_path(package)
    full=posixpath.normpath(path if path.startswith("/") else posixpath.join(producer_root,package,path))
    require(full.startswith(producer_root+"/"),"dynamic build dependency leaves actual source root")
    return safe_path(full[len(producer_root)+1:])

def dynamic_paths(raw,producer_root,package):
    names=set();env=set()
    for line in raw.decode("utf-8").splitlines():
        match=re.fullmatch(r"cargo::?rerun-if-changed=(.*)",line)
        if match:names.add(resolve_rerun(producer_root,package,match[1]))
        match=re.fullmatch(r"cargo::?rerun-if-env-changed=(.*)",line)
        if match:
            require(re.fullmatch("[A-Za-z_][A-Za-z0-9_]*",match[1]) is not None,"bad env dependency")
            env.add(match[1])
    return tuple(sorted(names)),tuple(sorted(env))

def archive_members(raw):
    """Bounded ordinary GNU ar parser; reject links/thin archives and duplicates."""
    require(raw.startswith(b"!<arch>\n") and len(raw)<=16*1024*1024,"unexpected archive envelope")
    at=8;longnames=b"";members={}
    while at<len(raw):
        require(at+60<=len(raw),"truncated ar header")
        header=raw[at:at+60]
        require(header[58:]==b"\x60\n","invalid ar header")
        name=header[:16].rstrip(b" ").decode("ascii")
        size=header[48:58].strip()
        require(size.isdigit() and len(size)<=10,"bad ar member length")
        size=int(size);start=at+60;end=start+size
        require(end<=len(raw),"truncated ar member")
        body=raw[start:end]
        if name=="//":
            require(not longnames,"duplicate GNU long names")
            longnames=body
        elif name not in ("/","/SYM64/"):
            if name.startswith("/") and name[1:].isdigit():
                offset=int(name[1:]);require(offset<len(longnames),"bad GNU name offset")
                require(offset==0 or longnames[offset-2:offset]==b"/\n","bad GNU name boundary")
                stop=longnames.find(b"/\n",offset);require(stop>=0,"unterminated GNU name")
                name=longnames[offset:stop].decode("utf-8")
            else:
                require(not name.startswith(("/", "#1/")),"unsupported archive member name")
                name=name.rstrip("/")
            safe_path(name)
            require("/" not in name and name not in members,"duplicate or external archive member")
            require(len(body)>=64 and body[:4]==b"\x7fELF" and body[4:6]==b"\x02\x01"
                    and int.from_bytes(body[16:18],"little")==1
                    and int.from_bytes(body[18:20],"little")==62,"not x86_64 ELF relocatable")
            members[name]=identity(body)
        if size%2:
            require(end<len(raw) and raw[end:end+1]==b"\n","bad ar alignment")
            end+=1
        at=end
    require(at==len(raw) and members,"empty or trailing archive")
    return members

def verify_artifact(root,record):
    raw,_=read_regular(root,record["path"])
    require(identity(raw)==record["encoded"],"machine encoded identity differs")
    require(re.fullmatch(rb"[0-9a-f\n]+",raw) is not None,"invalid encoded archive")
    decoded=bytes.fromhex(raw.decode("ascii"))
    require(identity(decoded)==record["archive"],"machine archive digest differs")
    require(archive_members(decoded)==record["members"],"machine archive member map differs")
    receipt,_=read_regular(root,record["receipt"]["path"])
    require(identity(receipt)==record["receipt"]["identity"],"independent producer receipt differs")
    return identity(decoded)

def source_manifest(root,manifest,archive):
    """Actual independent producer source map readback, not execution qualification."""
    raw,_=read_regular(root,manifest);j=json_exact(raw)
    require(j["archive"]==archive and type(j["sources"]) is dict and j["sources"],"manifest archive/source map differs")
    for name,expected in j["sources"].items():
        pin(expected);actual,_=read_regular(root,name)
        require(identity(actual)==expected,"independent producer source drift: "+name)
    return j["sources"]


def dynamic_with_generated(root,raw,producer_root,package,generated,target_root=None):
    """Keep actual generated linker artifacts separate from the source union.
    Only two exact reviewed Worker source-linker-script byte copies may live
    in the distinct actual Cargo target root. All other external paths refuse."""
    if not generated:
        require(target_root is None,"unexpected target receipt root")
        paths,env=dynamic_paths(raw,producer_root,package)
        return paths,env,()
    require(package==WORKER_AGENT_BUILD.rsplit("/",1)[0] and type(target_root) is str,
            "external generated artifact only belongs to Worker-agent selected build")
    producer=Path(producer_root);target=Path(target_root)
    require(producer.is_absolute() and target.is_absolute() and target.resolve()==target and target.is_dir()
            and producer.resolve()==producer and target!=producer and not target.is_relative_to(producer)
            and not producer.is_relative_to(target),"generated target root must be distinct canonical directory")
    records={}
    for relative,row in generated.items():
        safe_path(relative)
        require(set(row)=={"source","identity"} and row["source"] in WORKER_LINKER_SOURCE.values(),
                "generated source owner differs")
        label=next(k for k,v in WORKER_LINKER_SOURCE.items() if v==row["source"])
        suffix=label+"_"+row["identity"]["sha256"][:16]+".ld"
        require(re.fullmatch(r"debug/build/trnm-worker-task-state-boundary-[0-9a-f]{16}/out/"+re.escape(suffix),relative),
                "unknown generated artifact path")
        records[str(target/relative)]=(relative,row)
    names=set();env=set();observed=set()
    for line in raw.decode("utf-8").splitlines():
        match=re.fullmatch(r"cargo::?rerun-if-changed=(.*)",line)
        if match:
            path=match[1]
            if path in records:
                relative,row=records[path]
                actual,_=read_regular(target,relative)
                source,_=read_regular(root,row["source"])
                require(identity(actual)==row["identity"] and actual==source,
                        "generated Worker linker script differs from exact bound source bytes")
                observed.add(relative)
            else:
                names.add(resolve_rerun(producer_root,package,path))
        match=re.fullmatch(r"cargo::?rerun-if-env-changed=(.*)",line)
        if match:
            require(re.fullmatch("[A-Za-z_][A-Za-z0-9_]*",match[1]) is not None,"bad env dependency")
            env.add(match[1])
    require(observed==set(generated),"missing reviewed generated linker artifact")
    return tuple(sorted(names)),tuple(sorted(env)),tuple(sorted(observed))


def verify_dynamic(root,scope,evidence):
    """Verify raw actual Cargo output against exact reviewed source and artifact paths."""
    require(set(evidence)==set(scope["dynamic_inputs"]),"missing or unknown dynamic output")
    observed=set()
    for name,row in scope["dynamic_inputs"].items():
        item=evidence[name];generated=row["generated"]
        fields={"producer_root","output"}|({"target_root"} if generated else set())
        require(type(item) is dict and set(item)==fields,"bad dynamic evidence locator")
        p=Path(item["output"]).absolute()
        raw,_=read_regular(p.parent,p.name)
        require(identity(raw)==row["raw"],"dynamic Cargo output identity differs")
        package=name.rsplit("/",1)[0]
        paths,env,artifacts=dynamic_with_generated(root,raw,item["producer_root"],package,generated,item.get("target_root"))
        require(list(paths)==row["paths"] and list(env)==row["env"] and set(artifacts)==set(generated),
                "actual dynamic dependency roster differs")
        for path in paths:
            read_regular(root,path);observed.add(path)
        for item in generated.values():
            observed.add(item["source"])
    return observed


def tcp_manifest(root,path,archive):
    raw,_=read_regular(root,path)
    rows=raw.decode("utf-8").splitlines()
    require(rows and rows[0]=="trnm-tcp-frame-selfhost-v1" and len(rows)>3,"TCP manifest schema")
    require(rows[1]=="compiler 87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54",
            "TCP compiler identity differs")
    require(rows[2]=="archive "+str(archive["bytes"])+" "+archive["sha256"],"TCP archive manifest differs")
    sources={}
    for row in rows[3:]:
        match=re.fullmatch(r"source ([0-9]+) ([0-9a-f]{64}) (.+)",row)
        require(match is not None,"bad TCP source row")
        name=safe_path(match[3]);require(name not in sources,"duplicate TCP source")
        sources[name]={"bytes":int(match[1]),"sha256":match[2]}
        source,_=read_regular(root,name)
        require(identity(source)==sources[name],"TCP independent source drift: "+name)
    require(list(sources)==sorted(sources),"noncanonical TCP source order")
    return sources


def verify_machine_sources(root,scope,expected_map):
    """Artifact bytes and producer manifest sources must match the current union.
    This does not claim runtime execution; actual independent producer/build
    and test evidence is supplied and bound as a separate reviewed path."""
    sources=set()
    for role,record in scope["machine_evidence"].items():
        raw,_=read_regular(root,record["path"])
        a=json_exact(raw)
        require(identity(raw)==record["identity"] and all(k in a and a[k]==v for k,v in record["fields"].items()),
                "independent machine evidence identity/selected fields differ: "+role)
        sources.add(record["path"])
    for key,item in scope["artifacts"].items():
        archive=verify_artifact(root,item)
        sources.add(item["path"]);sources.add(item["receipt"]["path"])
        if key.startswith("worker:"):
            m=source_manifest(root,item["receipt"]["path"],archive)
            sources.update(m)
        elif key=="transport:tcp":
            sources.update(tcp_manifest(root,item["receipt"]["path"],archive))
        elif key=="da:manifest":
            m=da_build_pins(root,scope["dynamic_inputs"]["trillionnium/crates/trnm-data-availability/build.rs"]["paths"])
            sources.update(m)
        # The separately reviewed receipt is not substituted for the DA
        # actual selected build-script dynamic source admission.
    sources.update(verify_cli_lock(root,scope["worker_cli"],scope["parent"]))
    require(sources<=set(expected_map),"independent machine source absent from explicit current union")
    return sources


REGISTRY_IDS=frozenset(("worker-agent/shell-program-classification","platform/tcp-frame-io-v1","crypto/fixed-hash32-text-v1"))
def validate_registry(root,old_raw,new_raw,expected_names):
    old=json_exact(old_raw);new=json_exact(new_raw)
    require(set(old)==set(new) and all(old[k]==new[k] for k in old if k!="native_foundations"),
            "registry non-foundation fields differ")
    before=old["native_foundations"];after=new["native_foundations"]
    require(type(before) is list and type(after) is list and len(before)==len(after)
            and [x["id"] for x in before]==[x["id"] for x in after],"registry foundation order or roster changed")
    require(len(set(x["id"] for x in after))==len(after),"duplicate registry id")
    modified=set()
    for arow,brow in zip(before,after):
        name=arow["id"]
        if name not in REGISTRY_IDS:
            require(arow==brow,"unrelated registry foundation changed: "+name);continue
        if arow!=brow:
            modified.add(name)
        require(set(arow)==set(brow) and all(arow[k]==brow[k] for k in arow if k not in ("scope","tests"))
                and brow["node_integration_complete"] is False and brow["retirement_accepted"] is False,
                "registry old source or closure changed: "+name)
        require(type(arow["scope"]) is str and type(brow["scope"]) is str
                and brow["scope"].startswith(arow["scope"]) and len(brow["scope"])>len(arow["scope"]),
                "registry scope must preserve exact old prefix and append observation")
        old_tests,new_tests=arow["tests"],brow["tests"]
        require(type(old_tests) is list and type(new_tests) is list and new_tests[:len(old_tests)]==old_tests
                and len(new_tests)>len(old_tests) and len(new_tests)==len(set(new_tests)),
                "registry witness list must strictly append")
        for path in new_tests[len(old_tests):]:
            safe_path(path)
            require(path.startswith("hia/") and path in expected_names,"registry witness outside reviewed HIA source union")
            read_regular(root,path)
    require(modified==REGISTRY_IDS,"registry exact three-foundation transition absent")


def da_build_pins(root,dynamic_names):
    """The independently reviewed DA build.rs emits every actual pinned path.
    Read the literal PINS block as data, never infer sources from a glob."""
    build="trillionnium/crates/trnm-data-availability/build.rs"
    code,_=read_regular(root,build);text=code.decode("utf-8")
    opening="const PINS: &[(&str, usize, &str)] = &["
    require(text.count(opening)==1,"DA exact literal pin block absent")
    block=text.split(opening,1)[1].split("];",1)[0]
    pattern=r'\(\s*"([^"]+)",\s*([0-9]+),\s*"([0-9a-f]{64})",\s*\),'
    result={}
    for match in re.finditer(pattern,block):
        path=safe_path(match[1]);require(path not in result,"duplicate DA pin")
        expected={"bytes":int(match[2]),"sha256":match[3]}
        actual,_=read_regular(root,path);require(identity(actual)==expected,"DA source pin differs: "+path)
        result[path]=expected
    require(not re.sub(pattern,"",block).strip() and set(result)==set(dynamic_names),
            "DA actual dynamic output does not match exact literal pin roster")
    return result


def cli_source_readback(root,record,parent):
    # Exact final actual source lock and its binding independently checked.
    lock_raw,_=read_regular(root,record["lock"]["path"])
    bind_raw,_=read_regular(root,record["binding"]["path"])
    require(identity(lock_raw)==record["lock"]["identity"] and identity(bind_raw)==record["binding"]["identity"],
            "Worker CLI exact lock/binding bytes differ")
    lock=json_exact(lock_raw);binding=json_exact(bind_raw)
    require(binding=={"schema":"trnm.worker-audit-shell-current-source-binding.v1","lock":identity(lock_raw)},
            "Worker CLI binding does not name actual lock")
    expected={"schema","parent_commit","sources","build_sources","producer_manifests","frozen_helpers",
              "ordinary_native_symbols","import_free_objects","predecessor_lock","reviewed_delta"}
    require(set(lock)==expected and lock["schema"]=="trnm.worker-audit-shell-current-source-lock.v1"
            and lock["parent_commit"]==parent,"Worker CLI lock namespace or predecessor differs")
    pin(lock["predecessor_lock"]);pin(lock["reviewed_delta"])
    sources=lock["sources"]
    require(type(sources) is dict and len(sources)==record["source_count"]
           and len(lock["build_sources"])==record["build_source_count"]
           and len(lock["frozen_helpers"])==record["frozen_helper_count"]
           and len(lock["ordinary_native_symbols"])==record["native_symbol_count"]
           and len(lock["import_free_objects"])==record["import_free_object_count"],
           "Worker CLI exact source/build/helper/native roster differs")
    require(set(lock["producer_manifests"])=={v for k,v in RECEIPTS.items() if k.startswith("worker:")}
            and len(lock["producer_manifests"])==7,"Worker CLI producer manifest roster differs")
    forbidden={record["lock"]["path"],record["binding"]["path"],record["report"]["path"],
               "config/pon/pq-cross-branch-corpus-v1.json","config/hia-migration-additions-v2.json",
               "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"}
    require(not set(sources)&(GENERATED|forbidden) and not any(n.startswith(PREFIX) for n in sources),
            "Worker CLI source lock contains current self-generated authority cycle")
    for name,expected in sources.items():
        pin(expected);actual,_=read_regular(root,name)
        require(identity(actual)==expected,"Worker CLI actual pinned source differs: "+name)
    for group in ("build_sources","frozen_helpers"):
        require(all(name in sources and sources[name]==value for name,value in lock[group].items()),
                "Worker CLI source subgroup differs")
    require(set(lock["producer_manifests"])<=set(sources),"Worker CLI producer manifests unbound")
    return set(sources)|{record["lock"]["path"],record["binding"]["path"]}


def verify_cli_lock(root,record,parent):
    result=cli_source_readback(root,record,parent)
    report,_=read_regular(root,record["report"]["path"]);j=json_exact(report)
    require(identity(report)==record["report"]["identity"] and all(k in j and j[k]==v for k,v in record["report"]["fields"].items()),
            "Worker actual CLI independent report differs")
    result.add(record["report"]["path"])
    return result


PQ_TRANSITION="current_source_transition_20261224_v3"
PQ_NEW_REQUIRED=("scripts/ci/native_all_features_profiles.sh","scripts/ci/test_native_all_features_profiles.py")

def full_identity(raw):
    return {**identity(raw),"git_blob":git_blob(raw)}

def validate_pq_transition(old_raw,new_raw,review,capture,parent):
    old=json_exact(old_raw);new=json_exact(new_raw)
    require(PQ_TRANSITION not in old and set(new)==set(old)|{PQ_TRANSITION}
            and all(old[k]==new[k] for k in old if k not in ("pinned_blobs","required_paths")),
            "earlier PQ authority changed")
    before,after=old["pinned_blobs"],new["pinned_blobs"]
    allowed=set(PQ_NEW_REQUIRED)
    require(len(before)==3756 and len(old["required_paths"])==3660 and len(set(old["required_paths"]))==3660
            and not allowed.intersection(before) and not allowed.intersection(old["required_paths"])
            and set(after)==set(before)|allowed and len(after)==3758,
            "PQ exact two new current pin additions differ")
    require(new["required_paths"]==old["required_paths"]+list(PQ_NEW_REQUIRED),
            "PQ required roster must preserve all prior paths/order, append exact two")
    changed={name for name in before if before[name]!=after[name]}
    require(changed==set(before)&set(review["modified"]) and changed,
            "PQ existing changed pin roster differs")
    require(allowed<=set(review["added"]),"new CI pin absent from explicit added source review")
    rec=new[PQ_TRANSITION]
    require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v1"
            and rec["previous_source_commit"]==parent and rec["previous_corpus"]==full_identity(old_raw)
            and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)
            and rec["previous_required_path_count"]==3660 and rec["required_path_count"]==3662
            and rec["required_path_additions"]==list(PQ_NEW_REQUIRED)
            and set(rec["current_pinned_blob_changes"])==changed
            and set(rec["added_pinned_blobs"])==allowed
            and all(rec[k] is False for k in ("prior_source_records_are_current_acceptance","cryptographic_acceptance",
                  "production_activation","whole_chain_native_qualification")),
            "PQ exact reviewed v3 transition record differs")
    for name in changed:
        row=rec["current_pinned_blob_changes"][name]
        require(set(row)=={"previous","current"} and row["previous"]=={
          **review["modified"][name]["before"],"git_blob":before[name]}
          and row["current"]==full_identity(capture[name][0]) and row["current"]["git_blob"]==after[name],
          "PQ existing exact reviewed current identity differs: "+name)
    for name in allowed:
        raw=capture[name][0]
        require(review["added"][name]==identity(raw) and rec["added_pinned_blobs"][name]==full_identity(raw)
                and after[name]==git_blob(raw),"PQ new exact CI dependency identity differs: "+name)
    return len(changed)
