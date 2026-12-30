"""Independent AArch64 task-directory candidate source and complete ELF evidence."""
from __future__ import annotations
import ast, hashlib, importlib.util, json, os, re, stat, struct, subprocess, sys, types
from pathlib import Path

PREFIX = "hia/platform/worker_task_directory_aarch64_v1"
OLD = "hia/platform/worker_task_directory_consumer_v1"
LEAF = "hia/platform/node_directory_names_v1/step.hepta"
CHILD = "hia/platform/worker_proc_children_aarch64_v1/static_build.py"
PROOF = "hia/platform/worker_process_aarch64_v1/elf_binding.py"
ARCHIVES = "hia/platform/worker_process_aarch64_v1/static_build.py"
DIRECT = "hia/tools/direct_target.py"
COMPOSITION = "hia/tools/toolchain.py"
PUBLIC = "trnm_worker_task_directory_aarch64_hia_v1"
STEP = "trnm_worker_task_directory_aarch64_step_v1"
BORROWED = "trnm_worker_task_directory_aarch64_borrowed_v1"
ARCHIVE = "libtrnm_worker_task_directory_aarch64.a"
MEMBERS = ("td-arm-step.o", "td-arm-abi.o", "td-arm-sys.o")
OWN = ("__init__.py", "contract.py", "static_build.py", "qualify.py",
       "linux_aarch64.S", "step_abi_aarch64.S", "abi_probe.c", "extent_probe.c",
       "abi_protocol.c", "elf_controls.py", "compiler_entry.py", "generate_segmented.py",
       "segmented_step.hepta", "source-transition.json", "test_source.py", "CONTRACT.md")
SOURCE_HEAD = "196c6d24f0e1ff1520eb36b8b65d4f0fb9a37e6a"
SOURCE_TREE = "33a22a002571b5fe72554c18e383d6ae03aabcf0"
FIXED = {
 CHILD: "69c9ba3ff8a4de92c3683b73a11cba6c561c2a655f45252917bb565fdc6fec38",
 PROOF: "9e7dc4e1150a50a722823d4ce2dee4bf0f4cb47e1a24a1eb1da9e7f3e0ad552e",
 ARCHIVES: "2b6fefaffeee00125bc9a3101341624805ee56b4b8bea2bbb80593db2f5f31ba",
 DIRECT: "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8",
 COMPOSITION: "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
 OLD + "/contract.py": "711b07d4ea938558e00d71bebe14c9983845bd1c976608095c9298510dfb7c52",
 LEAF: "3018cf12a716702f43ae4188c26f77666af1d4bd8e33c2274700b77ea924f67a",
}
PHYSICAL = ("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns")
KERNEL_ABI = {"stat_bytes":128,"mode_offset":16,"mode_width":4,"blksize_offset":56,"blksize_width":4,
              "syscalls":[56,80,61,57],"directory_flags":542720,"at_fdcwd":-100}
CAPACITY = {"header_bytes":64,"minimum_directory_bytes":32768,"maximum_directory_bytes":1048576,
            "required_frame_bytes":1048640,"compiler_borrowed_maximum":1048576,
            "original_path_has_this_bound":False,"segmented_loans":4,"metadata_bytes":96,
            "path_total_bounded":False,"complete_semantics_qualified":False}

REFERENCE = {
 "report":{"bytes":5910,"sha256":"e28549c3cc369ac735910a2c83a3cdd47d0da847744cf96acc4956a3b5539d43"},
 "elf_readback":{"bytes":1915,"sha256":"39a0cf0c8d28cc5e3b63d3dcd29ba2165806d6ebe6f9626f1300fb6d38c5481f"},
 "stdout":{"bytes":38844,"sha256":"f466ce2071cd2e13c552b170b568a0acb7854bff49f6309771fe55b47490629e"},
 "probe":{"bytes":6975,"sha256":"a7a14e52d324d50de7f78d2cc51f50c10fe351ef28d72bd4b9fcb69f53a05afc"},
 "cases":159,"head":"196c6d24f0e1ff1520eb36b8b65d4f0fb9a37e6a"}

def need(ok, message):
    if not ok: raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()

def read(path):
    path=Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path,"canonical regular source required")
    a=path.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink==1,"one regular source inode required")
    raw=path.read_bytes();b=path.lstat()
    before={k:getattr(a,k) for k in PHYSICAL}
    need(before=={k:getattr(b,k) for k in PHYSICAL},"source changed while reading")
    return raw,{**identity(raw),"mode":stat.S_IMODE(a.st_mode),"physical":before}

def put(path,raw):
    path=Path(path)
    with path.open("xb") as f: f.write(raw);f.flush();os.fsync(f.fileno())
    path.chmod(0o644)
    need(read(path)[0]==raw,"external file readback differs")
    return {"path":str(path),**identity(raw)}

def clean_env():
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0",GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",
               GIT_TERMINAL_PROMPT="0",PYTHONDONTWRITEBYTECODE="1")
    return env

def git(root,*args):
    p=subprocess.run(["git","--no-replace-objects","--no-lazy-fetch","-C",str(root),*args],
                     env=clean_env(),capture_output=True,timeout=60)
    need(p.returncode==0 and not p.stderr,"real Git observation failed")
    return p.stdout

def load(root,entries,name,relative):
    need(name not in sys.modules,"fresh retained helper name required")
    path=Path(root)/relative;raw,state=read(path)
    need(relative in entries,"actual committed helper missing")
    mode,oid=entries[relative]
    need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid
         and bool(state["mode"]&0o111)==(mode=="100755"),"helper differs from real commit")
    if relative in FIXED: need(identity(raw)["sha256"]==FIXED[relative],"fixed retained helper changed")
    mod=types.ModuleType(name);mod.__file__=str(path);mod.__package__=""
    sys.modules[name]=mod
    try: exec(compile(raw,str(path),"exec",dont_inherit=True),mod.__dict__)
    except BaseException: sys.modules.pop(name,None);raise
    return mod


def own_module(name,path,*,contract=None):
    path=Path(path);here=Path(__file__).absolute().parent
    need(path.parent==here and path.name in OWN,"exact candidate source module")
    raw,before=read(path)
    need(name not in sys.modules,"fresh private candidate module")
    mod=types.ModuleType(name);mod.__file__=str(path);mod.__package__=""
    if contract is not None:
        package=name+"_package"
        need(package not in sys.modules,"fresh candidate package")
        pkg=types.ModuleType(package);pkg.__path__=[str(here)];pkg.contract=contract
        sys.modules[package]=pkg;sys.modules[package+".contract"]=contract
        mod.__package__=package
    sys.modules[name]=mod
    try:
        exec(compile(raw,str(path),"exec",dont_inherit=True),mod.__dict__)
        need(read(path)==(raw,before),"candidate import physical interval")
    except BaseException:
        sys.modules.pop(name,None)
        if contract is not None:
            sys.modules.pop(package+".contract",None);sys.modules.pop(package,None)
        raise
    return mod

def source_snapshot(root,head):
    root=Path(root)
    need(root.is_absolute() and root.resolve(strict=True)==root,"actual canonical source root")
    need(git(root,"rev-parse","--show-toplevel").decode().strip()==str(root)
         and git(root,"rev-parse","HEAD").decode().strip()==head,"actual source HEAD")
    need(git(root,"status","--porcelain=v1","--untracked-files=all")==b"","actual source must be clean")
    entries={}
    for row in git(root,"ls-tree","-rz","--full-tree",head).split(b"\0"):
        if not row:continue
        h,n=row.split(b"\t",1);mode,kind,oid=h.decode().split()
        need(kind=="blob" and mode in ("100644","100755"),"complete ordinary Git tree")
        entries[n.decode()]=(mode,oid)
    old=load(root,entries,"task_directory_arm_retained_contract",OLD+"/contract.py")
    retained=old.capture(root,head)
    names=set(retained["sources"]) if "sources" in retained else set(old.SOURCES)
    names|=set(FIXED)|{"hia/toolchain-targets.lock.json"}
    current={}
    for name in sorted(names):
        raw,state=read(root/name);mode,oid=entries[name]
        need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid
             and bool(state["mode"]&0o111)==(mode=="100755"),"source differs from actual Git")
        if name in FIXED:need(state["sha256"]==FIXED[name],"retained source pin differs")
        current[name]={"git_blob":oid,**state}
    here=Path(__file__).absolute().parent
    need(here.resolve(strict=True)==here,"canonical candidate directory")
    inside=here.is_relative_to(root)
    need(not inside or here==root/PREFIX,"actual installed namespace only")
    own={}
    for name in OWN:
        path=here/name;raw,state=read(path)
        need(state["mode"]==0o644,"candidate mode must be 0644")
        relative=str(path.relative_to(root)) if inside else str(path)
        oid=None
        if inside:
            mode,oid=entries[relative]
            need(mode=="100644" and hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==oid,
                 "installed own source must be committed")
        own[relative]={"git_blob":oid,**state}
    view={"root":str(root),"head":head,"tree":git(root,"rev-parse","HEAD^{tree}").decode().strip(),
          "logical_index":identity(git(root,"ls-files","--stage","-z")),"flags":identity(git(root,"ls-files","-v","-z")),
          "sources":current,"candidate_sources":own,"candidate_source_committed":inside,
          "scope":"actual-current-commit" if inside else "external-candidate","retained_snapshot":retained}
    return view,entries,old

def unchanged(root,head,before,old):
    old.unchanged(Path(root),head,before["retained_snapshot"])
    need(git(root,"rev-parse","HEAD").decode().strip()==head
         and git(root,"rev-parse","HEAD^{tree}").decode().strip()==before["tree"]
         and git(root,"status","--porcelain=v1","--untracked-files=all")==b""
         and identity(git(root,"ls-files","--stage","-z"))==before["logical_index"]
         and identity(git(root,"ls-files","-v","-z"))==before["flags"],"source Git interval")
    for key in ("sources","candidate_sources"):
        for name,row in before[key].items():
            path=Path(root)/name if not Path(name).is_absolute() else Path(name)
            need(read(path)[1]=={k:v for k,v in row.items() if k!="git_blob"},"complete source physical interval")

def object_contract(proof,raw,export,imports,call_count=None):
    image=proof.elf_parts(raw)
    need(image["header"][0]==1,"actual AArch64 relocatable object")
    allocated=[(i,s) for i,s in enumerate(image["sections"]) if s[2]&2 and s[5]]
    need(len(allocated)==1 and image["names"][allocated[0][0]]==".text"
         and allocated[0][1][2]==6,"one non-writable executable object text")
    idx,sec=allocated[0]
    exported=[s for s in image["symbols"] if s["bind"]==1 and s["index"]>0]
    need(len(exported)==1 and exported[0]["name"]==export and exported[0]["type"]==2
         and exported[0]["index"]==idx and exported[0]["size"]>0,"exact object public function")
    undefined=[s for s in image["symbols"] if s["bind"]==1 and s["index"]==0]
    need({s["name"] for s in undefined}==set(imports) and len(undefined)==len(imports),
         "exact object imports")
    for rel in image["relocations"]:
        need(rel["target_section"]==idx and rel["type"]==283 and rel["addend"]==0
             and rel["offset"]%4==0 and rel["offset"]+4<=sec[5],"exact AArch64 CALL26")
        need(rel["symbol"]["index"]==idx or
             (rel["symbol"]["index"]==0 and rel["symbol"]["name"] in imports),"undeclared object target")
        word=struct.unpack_from("<I",image["section"](idx),rel["offset"])[0]
        need(word&0xfc000000==0x94000000,"original CALL26 opcode")
    if call_count is not None:need(len(image["relocations"])==call_count,"exact adapter call count")
    return {"object":identity(raw),"export":export,"imports":sorted(imports),
            "text":identity(image["section"](idx)),"relocations":len(image["relocations"])}

def bind_object(proof,object_raw,executable,export,imports,private=(),*,link_profile="gnu-aarch64"):
    need(link_profile=="gnu-aarch64","exact observed AArch64 linker profile")
    object_contract(proof,object_raw,export,imports)
    raw=proof.regular(executable);ob=proof.elf_parts(object_raw);ep=proof.elf_parts(raw)
    policy=proof.executable_policy(executable)
    source=proof.unique_symbol(ob,export);actual=proof.unique_symbol(ep,export)
    wanted=(0,0) if export in private else (1,0)
    need((actual["bind"],actual["other"])==wanted and actual["type"]==2
         and actual["size"]==source["size"],"exact linked entry binding/type/visibility/extent")
    idx=source["index"];code=ob["section"](idx);base=actual["value"]-source["value"]
    linked=proof.virtual(raw,ep,base,len(code),True);symbols=[]
    for s in ob["symbols"]:
        if s["index"]!=idx or s["type"]!=2:continue
        matches=[q for q in ep["symbols"] if q["name"]==s["name"] and q["index"]>0
                 and q["value"]==base+s["value"] and q["size"]==s["size"] and q["type"]==2]
        need(len(matches)==1,"complete object-relative function identity")
        q=matches[0];expected=(0,0) if s["name"] in private else (s["bind"],s["other"])
        need((q["bind"],q["other"])==expected,"exact linked function binding and visibility")
        sec=ep["sections"][q["index"]]
        need(sec[2]&6==6 and not sec[2]&1 and sec[3]<=q["value"]<=q["value"]+q["size"]<=sec[3]+sec[5],
             "function belongs to its complete executable section")
        symbols.append({"name":s["name"],"object_offset":s["value"],"linked_address":q["value"],
                        "bytes":q["size"],"binding":q["bind"],"visibility":q["other"]})
    targets={}
    for name in imports:
        found=[q for q in ep["symbols"] if q["name"]==name and q["index"]>0]
        if found:
            need(len(found)==1 and found[0]["type"]==2,"unique defined relocation target")
            targets[name]=found[0]["value"]
        else:
            need(name=="abort","only original abort may resolve through PLT")
            p=subprocess.run(["/usr/bin/objdump","-d","-j",".plt",str(executable)],
                             capture_output=True,timeout=60,env=clean_env())
            need(p.returncode==0 and not p.stderr,"actual abort PLT observation")
            matches=re.findall(rb"(?m)^([0-9a-f]+) <abort@plt>:$",p.stdout)
            need(len(matches)==1,"unique original abort PLT")
            targets[name]=int(matches[0],16)
        proof.virtual(raw,ep,targets[name],4,True)
    expected=bytearray(code);rels=[]
    for rel in ob["relocations"]:
        pos=rel["offset"];s=rel["symbol"]
        target=base+s["value"] if s["index"]==idx else targets[s["name"]]
        delta=target-(base+pos)
        need(delta%4==0 and -(1<<27)<=delta<(1<<27),"relocation displacement")
        word=0x94000000|((delta>>2)&0x03ffffff)
        struct.pack_into("<I",expected,pos,word)
        rels.append({"offset":pos,"symbol":s["name"],"address":target,"instruction":word})
    need(bytes(expected)==linked,"entire linked object text differs after exact relocations")
    return {"policy":policy,"export":export,"text_bytes":len(code),"text":identity(linked),
            "functions":symbols,"relocations":rels,"all_other_bytes_equal":True}

def original_scan_requirements(root):
    raw=read(Path(root)/"hia/platform/worker_proc_children_consumer_v1/qualify.py")[0]
    values={}
    def constant(node,bindings):
        if isinstance(node,ast.Constant) and isinstance(node.value,str):return node.value
        if isinstance(node,ast.Name) and node.id in bindings:return bindings[node.id]
        if isinstance(node,ast.Tuple):return tuple(constant(x,bindings) for x in node.elts)
        if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Add):
            left,right=constant(node.left,bindings),constant(node.right,bindings)
            need(isinstance(left,str) and isinstance(right,str),"retained name concatenation")
            return left+right
        if (isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=="tuple"
                and len(node.args)==1 and not node.keywords and isinstance(node.args[0],ast.GeneratorExp)):
            generator=node.args[0]
            need(len(generator.generators)==1,"one retained scan comprehension")
            loop=generator.generators[0]
            need(isinstance(loop.target,ast.Name) and not loop.ifs and not loop.is_async,
                 "literal retained scan comprehension")
            return tuple(constant(generator.elt,{**bindings,loop.target.id:value})
                         for value in constant(loop.iter,bindings))
        raise ValueError("unsupported retained test-name expression")
    for node in ast.parse(raw).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            if node.targets[0].id in ("TEST_PREFIX","ADAPTER_TESTS","CONVERSION_TEST","CONVERSION_TESTS"):
                values[node.targets[0].id]=constant(node.value,values)
    scans=values.get("ADAPTER_TESTS",());conversions=values.get("CONVERSION_TESTS",())
    need(len(scans)==len(set(scans))==16 and len(conversions)==len(set(conversions))==2
         and all(isinstance(x,str) and x.startswith("command_runtime_exec::") for x in (*scans,*conversions)),
         "complete original scan/conversion roster")
    return {"retained_scans":list(scans),"retained_conversions":list(conversions),
            "source":identity(raw),"original_command_timeout_seconds":2400,
            "original_artifact_timeout_seconds":900,"actual_cargo_selection_implemented":False,
            "ordinary_executed":False}
