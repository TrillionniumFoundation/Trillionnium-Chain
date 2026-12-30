"""Exact current-source and leaf ABI contract for Worker task-directory I/O."""
from __future__ import annotations
import ast,copy,hashlib,importlib.util,json,os,re,stat,struct,subprocess,sys
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[3]
PREFIX="hia/platform/worker_task_directory_main_v1/"
RETAINED_PREFIX="hia/platform/worker_task_directory_consumer_v1/"
CRATE="trillionnium/crates/trnm-worker-agent/"
BASE="b54245c5628b9dca54714c88c8e605d94c494ccc"
RETAINED_SOURCES=('.github/workflows/hia-worker-proc-children-v1.yml', 'AGENTS.md', 'config/portability-inventory-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/components.json', 'hia/platform/node_directory_names_v1/CONTRACT.md', 'hia/platform/node_directory_names_v1/linux_x64.S', 'hia/platform/node_directory_names_v1/step.hepta', 'hia/platform/worker_proc_children_callable_v1/CONTRACT.md', 'hia/platform/worker_proc_children_callable_v1/binding.rs', 'hia/platform/worker_proc_children_callable_v1/static_build.py', 'hia/platform/worker_proc_children_callable_v1/worker_proc_children.h', 'hia/platform/worker_proc_children_consumer_v1/CONTRACT.md', 'hia/platform/worker_proc_children_consumer_v1/binding.rs', 'hia/platform/worker_proc_children_consumer_v1/coexist.py', 'hia/platform/worker_proc_children_consumer_v1/publish.py', 'hia/platform/worker_proc_children_consumer_v1/qualify.py', 'hia/platform/worker_task_directory_consumer_v1/CONTRACT.md', 'hia/platform/worker_task_directory_consumer_v1/__init__.py', 'hia/platform/worker_task_directory_consumer_v1/coexist.py', 'hia/platform/worker_task_directory_consumer_v1/contract.py', 'hia/platform/worker_task_directory_consumer_v1/directory.rs', 'hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs', 'hia/platform/worker_task_directory_consumer_v1/native_build.py', 'hia/platform/worker_task_directory_consumer_v1/publish.py', 'hia/platform/worker_task_directory_consumer_v1/qualify.py', 'hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_consumer_v1/source-transition.json', 'hia/src/codec/json_primitives.hepta', 'hia/src/worker_agent/audit_metadata_normalize.hepta', 'hia/src/worker_agent/proc_children.hepta', 'hia/src/worker_agent/proc_identity.hepta', 'hia/tests/__init__.py', 'hia/tests/c_worker_proc_children_callable.c', 'hia/tests/native_support.py', 'hia/tests/node_directory_names_native.rs', 'hia/tests/node_directory_names_step.c', 'hia/tests/node_directory_names_transport.c', 'hia/tests/node_directory_names_wrapper.rs', 'hia/tests/rust_worker_proc_children.rs', 'hia/tests/rust_worker_proc_children_callable.rs', 'hia/tests/test_worker_proc_children.py', 'hia/tests/test_worker_proc_children_callable.py', 'hia/tests/test_worker_proc_children_coexist.py', 'hia/tests/test_worker_proc_children_consumer.py', 'hia/tests/test_worker_task_directory_consumer.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'rust-toolchain.toml', 'scripts/project-preflight.sh', 'trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs')
NATIVE=CRATE+"native/"
HEX=NATIVE+"worker_task_directory_selfhost.hex"
MANIFEST=NATIVE+"worker_task_directory_selfhost.manifest"
BINDING=NATIVE+"worker_task_directory_binding.rs"
OUTPUTS=(HEX,MANIFEST,BINDING)
SYMBOL="trnm_worker_task_directory_hia_v1"
STEP_SYMBOL="trnm_worker_task_directory_step_hia_v1"
MEMBERS=("td_step.o","td_syscalls.o")
COMPILER={"bytes":673903,"sha256":"87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
LEAF="hia/platform/node_directory_names_v1/"
LEAF_PINS={
 LEAF+"step.hepta":{"bytes":47478,"sha256":"3018cf12a716702f43ae4188c26f77666af1d4bd8e33c2274700b77ea924f67a"},
 LEAF+"linux_x64.S":{"bytes":10341,"sha256":"a3bdea7b0dbfdcfc367952f1b41de19d4846b637d786fa9a33c5ad54fa246d62"}}
ORIGINAL_OBJECT={"bytes":40472,"sha256":"5b2d951067165991c5fb253389a1d588af35aab3f261732d4af58b47fc6e2a3f"}
ORIGINAL_TRANSPORT={"bytes":3144,"sha256":"563f74b52a1c9bf6cf418fc0cbf581d1884ab4b73a2bea2eb9e9ff98e1c1a973"}
TEXT_PINS=({"bytes":39893,"sha256":"a4c26672220964b605cb4ed6eb525978e842fe0f36dbbbda28d8c916d9157c0d"},
 {"bytes":2258,"sha256":"9a8e3bdfa6ca06b50e7cc7406d404025c4314e122859927ef04cfa0b91b4058e"})
PHYSICAL=("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns")

OWN=('hia/platform/worker_task_directory_main_v1/CONTRACT.md', 'hia/platform/worker_task_directory_main_v1/__init__.py', 'hia/platform/worker_task_directory_main_v1/coexist.py', 'hia/platform/worker_task_directory_main_v1/contract.py', 'hia/platform/worker_task_directory_main_v1/native_build.py', 'hia/platform/worker_task_directory_main_v1/publish.py', 'hia/platform/worker_task_directory_main_v1/qualify.py', 'hia/platform/worker_task_directory_main_v1/qualify_ordinary.py', 'hia/platform/worker_task_directory_main_v1/source_roster.py', 'hia/tests/test_worker_task_directory_main.py', 'trillionnium/crates/trnm-worker-agent/build_worker_task_directory_main.rs')


def require(value,message):
 if not value:raise ValueError("Worker task-directory: "+message)


def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def encoded(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def state(s):return [getattr(s,k) for k in PHYSICAL]


def read(path,maximum=32<<20):
 path=Path(path);require(path.is_absolute() and path.resolve(strict=True)==path,"unaliased canonical file")
 before=path.lstat();held=state(before)
 require(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=maximum,"bounded single file")
 with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC),"rb") as stream:
  require(state(os.fstat(stream.fileno()))==held,"file changed before read")
  raw=stream.read(maximum+1)
  require(len(raw)==before.st_size and state(os.fstat(stream.fileno()))==held,"file changed during read")
 require(state(path.lstat())==held and path.resolve(strict=True)==path,"file path changed during read")
 return raw,{**identity(raw),"mode":stat.S_IMODE(before.st_mode),"physical":held}


def git(root,*args):
 env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
 env.update(GIT_NO_LAZY_FETCH="1",GIT_NO_REPLACE_OBJECTS="1",GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0")
 p=subprocess.run(["git","--no-replace-objects","--no-lazy-fetch","-C",str(root),*args],env=env,capture_output=True,timeout=120)
 require(p.returncode==0 and not p.stderr,"actual Git command failed: "+repr(args))
 return p.stdout


def apply_edits(raw,edits):
 value=raw.decode()
 for row in edits:
  require(type(row) is dict and set(row)=={"old","new"} and type(row["old"]) is str and type(row["new"]) is str,"typed finite edit")
  require(value.count(row["old"])==1,"one exact finite owner span")
  value=value.replace(row["old"],row["new"],1)
 return value.encode()


def inverse_edits(raw,edits):
 value=raw.decode()
 for row in reversed(edits):
  require(value.count(row["new"])==1,"one exact inverse owner span")
  value=value.replace(row["new"],row["old"],1)
 return value.encode()


def sections(raw):
 require(len(raw)>=64 and raw[:7]==b"\x7fELF\x02\x01\x01","ELF64 little endian")
 h=struct.unpack_from("<16sHHIQQQIHHHHHH",raw)
 require(h[1:4]==(1,62,1) and h[8]==64 and h[4]==0 and h[5]==0 and h[7]==0 and h[10]==0 and h[11]==64 and 0<h[12]<64 and h[13]<h[12],"native relocatable ELF shape")
 off,count,idx=h[6],h[12],h[13]
 require(off+count*64<=len(raw),"complete ELF section table")
 entries=[struct.unpack_from("<IIQQQQIIQQ",raw,off+i*64) for i in range(count)]
 sh=entries[idx];require(sh[4]+sh[5]<=len(raw),"bounded names")
 strings=raw[sh[4]:sh[4]+sh[5]];result={}
 for i,row in enumerate(entries):
  require(row[0]<len(strings),"bounded section name");end=strings.find(b"\0",row[0]);require(end>=0,"terminated section")
  name=strings[row[0]:end].decode("ascii")
  require(name not in result and row[4]+(0 if row[1]==8 else row[5])<=len(raw),"unique bounded section")
  require(not (row[2]&2) or (name==".text" and row[1]==1 and row[2]==6) or row[5]==0,"only the pinned text may be allocated")
  result[name]=(i,row,raw[row[4]:row[4]+row[5]] if row[1]!=8 else b"")
 require(".text" in result and ".symtab" in result and ".strtab" in result,"complete object sections")
 return result


def object_inventory(raw,number):
 sec=sections(raw);require(identity(sec[".text"][2])==TEXT_PINS[number],"complete original HIA/transport machine text")
 sy=sec[".symtab"];st=sec[".strtab"]
 require(sy[1][9]==24 and sy[1][5]%24==0 and sy[1][6]==st[0],"symbol table geometry")
 symbols=[]
 for i in range(0,len(sy[2]),24):
  name,info,other,index,value,size=struct.unpack_from("<IBBHQQ",sy[2],i)
  require(name<len(st[2]),"bounded symbol");end=st[2].find(b"\0",name);require(end>=0,"terminated symbol")
  symbols.append((st[2][name:end].decode("ascii"),info,other,index,value,size))
 public=[s for s in symbols if s[1]>>4 in (1,2)]
 defined=[s for s in public if s[3]!=0];undefined=[s for s in public if s[3]==0]
 expected=STEP_SYMBOL if number==0 else SYMBOL
 require(len(defined)==1 and defined[0][0]==expected and defined[0][3]==sec[".text"][0] and defined[0][4]==0,"one exact public entry")
 require([s[0] for s in undefined]==([] if number==0 else [STEP_SYMBOL]),"exact owned import")
 reloc=[v for v in sec.values() if v[1][1] in (4,9) and v[1][5]]
 if number==0:require(not reloc,"pure HIA object has no relocation")
 else:
  require(len(reloc)==1 and reloc[0][1][1]==4 and len(reloc[0][2])==24 and reloc[0][1][7]==sec[".text"][0],"one complete text relocation")
  at,info,addend=struct.unpack("<QQq",reloc[0][2]);si=info>>32
  require(at==192 and info&0xffffffff==4 and addend==-4 and si<len(symbols) and symbols[si][0]==STEP_SYMBOL and symbols[si][3]==0,"only original step call relocation")
 return {"object":identity(raw),"text":identity(sec[".text"][2]),"symbol":expected}


def verify_archive_index(raw,positions):
 require(type(positions)is dict and tuple(positions)==MEMBERS,"exact archive index members")
 names=STEP_SYMBOL.encode()+b"\0"+SYMBOL.encode()+b"\0"
 expected=struct.pack(">III",2,*(positions[name] for name in MEMBERS))+names
 # GNU ar stores an even-sized symbol table member, including its single NUL pad.
 expected+=b"\0"*(len(expected)&1)
 require(raw==expected,"exact archive symbol-index ownership and alignment")
 return {"symbols":[STEP_SYMBOL,SYMBOL],"member_offsets":[positions[name] for name in MEMBERS]}


def inspect_archive(raw):
 require(raw.startswith(b"!<arch>\n"),"archive magic")
 at=8;members={};positions={};symbol_index=None
 while at<len(raw):
  require(at+60<=len(raw),"complete archive header");h=raw[at:at+60]
  require(h[58:]==b"\x60\n","archive header trailer")
  name=h[:16].decode("ascii").rstrip();size=int(h[48:58]);start=at+60;end=start+size
  require(size>=0 and end<=len(raw),"bounded archive member")
  body=raw[start:end]
  if name=="/":require(symbol_index is None and not members,"one leading symbol index");symbol_index=body
  else:
   require(name.endswith("/") and name[:-1] in MEMBERS and name[:-1] not in members,"exact two named members")
   name=name[:-1];members[name]=body;positions[name]=at
   require(int(h[16:28])==0 and int(h[28:34])==0 and int(h[34:40])==0,"deterministic archive ownership")
  at=end+(size&1)
  if size&1:require(raw[end:end+1]==b"\n","canonical archive padding")
 require(at==len(raw) and tuple(members)==MEMBERS and symbol_index is not None,"complete independent two-member archive")
 verify_archive_index(symbol_index,positions)
 return {"archive":identity(raw),"member_order":list(MEMBERS),"members":{n:object_inventory(members[n],i) for i,n in enumerate(MEMBERS)}}



# Explicit current execution context. These helpers never rewrite an old module.
BRANCH_KEYS = ("bounded_root", "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root")
HISTORY_MODULE = "hia/platform/worker_followup_main_profile_source_v1/source_history.py"
SOURCE_EPOCH_PATH = "hia/platform/worker_followup_main_profile_source_v1/source-transition.json"
CALLER = CRATE + "src/command_runtime_exec.rs"
CALLERS = (CRATE + "Cargo.toml", CRATE + "build.rs", CALLER)
LOADER = CRATE + "build_worker_task_directory_main.rs"
PREVIOUS_OWN = ()
CHILD_SCAN_SHA256 = "0d5cb1268dbd2f82bb2f970f78a244b0734cac9ef40133d72c4119f38201b6a1"
OWNERSHIP_SHA256 = "19e624a2ea720fab35ff56942cd9e8202f5dbc82c99474ddc112eb0245a448d3"

def same(left, right):
    return encoded(left) == encoded(right)

def context_arguments(root, head, baseline_root, source_parent_root, incoming_root,
                      publication_parent_root, subreaper_root, *, bounded_root,
                      arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    context = (Path(root), head, *(Path(p) for p in (baseline_root, source_parent_root,
        incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root,
        subreaper_parent_root, node_parent_root, predecessor_root)))
    context_keywords(context)
    require(all(p.resolve(strict=True) == p for p in (context[0], *context[2:])),
            "actual unaliased eleven-root context")
    return context

def context_keywords(context):
    require(type(context) is tuple and len(context) == 12, "current HEAD and eleven roots")
    require(type(context[1]) is str and re.fullmatch("[0-9a-f]{40}", context[1]) is not None,
            "explicit complete current HEAD")
    paths = (context[0], *context[2:])
    require(all(isinstance(p, Path) and p.is_absolute() for p in paths)
            and len(set(paths)) == 11
            and all(not a.is_relative_to(b) and not b.is_relative_to(a)
                    for i, a in enumerate(paths) for b in paths[i+1:]),
            "independent actual source roots")
    return dict(zip(BRANCH_KEYS, context[7:]))

def context_call(function, context, *args, **kwargs):
    selected = context_keywords(context)
    require(not set(selected).intersection(kwargs), "historical roots cannot be overridden")
    return function(*context[:7], *args, **selected, **kwargs)

def source_arguments(args):
    return {key: getattr(args, key) for key in (
        "baseline_root", "source_parent_root", "incoming_root", "publication_parent_root",
        "subreaper_root", *BRANCH_KEYS)}

def add_source_arguments(parser):
    for key in ("root", "baseline-root", "source-parent-root", "incoming-root",
                "publication-parent-root", "subreaper-root", "bounded-root",
                "arm-child-root", "subreaper-parent-root", "node-parent-root", "predecessor-root"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--head", required=True)

def arguments_from_cli(args):
    values = source_arguments(args)
    return context_arguments(args.root, args.head,
        values.pop("baseline_root"), values.pop("source_parent_root"),
        values.pop("incoming_root"), values.pop("publication_parent_root"),
        values.pop("subreaper_root"), **values)

def fresh_output(path, context):
    path = Path(path)
    context_keywords(context)
    require(path.is_absolute() and path.resolve() == path and not path.exists()
            and all(not path.is_relative_to(root) and not root.is_relative_to(path)
                    for root in (context[0], *context[2:])),
            "fresh output outside all actual eleven roots")
    return path

def load_history(root, head, entries):
    require(HISTORY_MODULE in SOURCES, "actual history executable belongs to complete inputs")
    path = root / HISTORY_MODULE
    raw, held = committed(root, entries, HISTORY_MODULE)
    name = "_current_worker_task_directory_main_history"
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.origin == str(path), "actual current history source origin")
    module = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    require(Path(module.__file__).resolve(strict=True) == path
            and committed(root, entries, HISTORY_MODULE) == (raw, held),
            "verified real history source execution interval")
    return module

def record_binding(record, history):
    require(type(record) is dict and set(record) == {"view", "actual_source_contract_observation"},
            "complete actual and stable source record")
    view = record["view"]
    require(type(view) is dict and set(view) == {
        "schema", "source_contract", "historical_root", "file_projection_performed"}
        and view["schema"] == history.VIEW_SCHEMA and view["file_projection_performed"] is False,
        "exact current source view")
    contract = view["source_contract"]
    require(same(history.contract_binding(record["actual_source_contract_observation"]), contract)
            and contract["committed_source_verified"] is True
            and contract["all_four_source_ancestors_verified"] is True
            and contract["genuine_predecessor_verified"] is True
            and contract["actual_main_ancestor_verified"] is True
            and contract["file_projection_performed"] is False
            and same(contract["transition_identity"], SOURCE_EPOCH),
            "complete genuine current source record and fixed epoch")
    return view

def binding_snapshot(snapshot):
    require(type(snapshot) is dict and set(snapshot) == {
        "head", "tree", "index", "flags", "sources", "source_record", "outputs_included"},
        "exact complete task-directory source snapshot")
    root = ROOT
    view, entries = source_view(root, snapshot["head"])
    history = load_history(root, snapshot["head"], entries)
    result = dict(snapshot)
    result["source_record"] = record_binding(snapshot["source_record"], history)
    return result

def same_snapshot(left, right):
    return same(binding_snapshot(left), binding_snapshot(right))

def capture(context, outputs=False):
    context_keywords(context)
    root, head = context[:2]
    require(type(outputs) is bool and root == ROOT
            and Path(__file__).resolve(strict=True) == root / PREFIX / "contract.py",
            "real current module root and exact output flag")
    require(ROSTER["FROZEN"] is True, "main source epoch remains explicitly UNFROZEN")
    view, entries = source_view(root, head)
    names = tuple(sorted((*SOURCES, *(OUTPUTS if outputs else ()))))
    captured = {name: committed(root, entries, name) for name in names}
    require(captured[PREFIX+"contract.py"] == (LOADED_SOURCE_BYTES, LOADED_SOURCE_PHYSICAL)
            and captured[PREFIX+"source_roster.py"] == (ROSTER_BYTES, ROSTER_PHYSICAL),
            "executed source and complete roster physical interval")
    loader_sources(captured[LOADER][0])
    require(identity(captured[SOURCE_EPOCH_PATH][0]) == SOURCE_EPOCH,
            "entire actual source epoch identity")
    require(same({name: identity(captured[name][0]) for name in CALLERS}, CURRENT_CALLERS),
            "exact reviewed current composed callers")
    task_directory_caller_contract(captured[CALLER][0])
    for name, pin in LEAF_PINS.items():
        require(identity(captured[name][0]) == pin, "unchanged independent original HIA leaf")
    history = load_history(root, head, entries)
    record = context_call(history.prepare_record, context)
    value = record_binding(record, history)["source_contract"]
    history_names = tuple(history.source_names(root))
    require(set(SOURCES) == set(history_names) | set(RETAINED_SOURCES) | set(OWN),
            "complete original and main source closure")
    require(value["root"] == str(root) and value["expected_head"] == head
            and set(value["current_sources"]) == set(history_names)
            and same(value["current_sources"], {name: {
                key: captured[name][1][key] for key in ("bytes", "sha256", "mode")
            } for name in history_names}), "actual whole current epoch source map")
    require(same(source_view(root, head)[0], view)
            and all(committed(root, entries, name) == row for name, row in captured.items()),
            "source admission physical and Git interval")
    return {"head": head, "tree": view["tree"], "index": view["logical_index"],
            "flags": view["flags"], "sources": {n: row[1] for n, row in captured.items()},
            "source_record": record, "outputs_included": outputs}

def unchanged(context, before, outputs=False):
    after = capture(context, outputs)
    require(same_snapshot(before, after), "complete source/Git/physical interval changed")
    root, head = context[:2]
    history = load_history(root, head, source_view(root, head)[1])
    context_call(history.verify_record, context, record=before["source_record"])
    return after


def relative(name):
    require(type(name) is str and name and PurePosixPath(name).as_posix() == name
            and not PurePosixPath(name).is_absolute() and ".." not in name.split("/")
            and not any(c in name for c in "\\\r\n\0 \t"), "canonical relative source required")
    return name

def source_view(root, head):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root
            and re.fullmatch(r"[0-9a-f]{40}", head) is not None, "actual canonical root and commit")
    require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
            and git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip() == head
            and git(root, "status", "--porcelain=v1", "--untracked-files=all") == b"",
            "actual clean checkout and expected HEAD")
    entries = {}
    for raw in git(root, "ls-tree", "-rz", "--full-tree", head).split(b"\0"):
        if not raw:
            continue
        header, name = raw.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        name = name.decode()
        require(kind == "blob" and mode in ("100644", "100755") and name not in entries,
                "ordinary complete genuine Git tree")
        entries[name] = (mode, oid)
    return {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "logical_index": identity(git(root, "ls-files", "--stage", "-z")),
            "flags": identity(git(root, "ls-files", "-v", "-z"))}, entries

def held_committed(root, entries, name, mode):
    name = relative(name)
    require(type(mode) is int and mode in (0o600, 0o644, 0o755), "exact declared source mode")
    raw, row = read(Path(root) / name)
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    git_mode = "100755" if mode == 0o755 else "100644"
    require(entries.get(name) == (git_mode, blob) and row["mode"] == mode,
            "actual committed source bytes/mode/executable class: " + name)
    return raw, row

def committed(root, entries, name):
    require(name in SOURCE_MODES or name in OUTPUTS, "undeclared source or publication input")
    return held_committed(root, entries, name, SOURCE_MODES[name] if name in SOURCE_MODES else 0o644)

def loader_sources(raw):
    found = re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(found) == 1, "one literal combined native loader roster")
    body = found[0].decode()
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*', body), "literal native source names")
    names = tuple(relative(n) for n in re.findall(r'"([^"]+)"', body))
    require(names == SOURCES, "complete combined native loader input roster")
    modes = re.findall(rb"\bconst\s+SOURCE_MODES\s*:\s*&\[u32\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(modes) == 1 and re.fullmatch(rb"(?:\s*0o[0-7]{3}\s*,)*\s*", modes[0]),
            "literal exact loader permission roster")
    actual_modes = tuple(int(n, 8) for n in re.findall(rb"0o([0-7]{3})", modes[0]))
    require(actual_modes == tuple(SOURCE_MODES[n] for n in SOURCES), "complete loader source permissions")
    pins = re.findall(rb"\bconst\s+CURRENT_CALLERS\s*:\s*&\[\(&str,\s*usize,\s*&str\)\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(pins) == 1, "one exact finite caller pin set")
    literal = re.compile(rb'\(\s*"([a-zA-Z0-9_./-]+)"\s*,\s*([0-9]+)\s*,\s*"([0-9a-f]{64})"\s*,?\s*\)\s*,')
    rows = literal.findall(pins[0])
    require(literal.sub(b"", pins[0]).strip() == b"" and len(rows) == 3,
            "literal unique current caller identities")
    actual = {name.decode(): {"bytes": int(size), "sha256": sha.decode()} for name, size, sha in rows}
    require(len(actual) == 3 and same(actual, CURRENT_CALLERS), "finite current caller pins differ")
    for constant, expected in (
            ("SOURCE_EPOCH_BYTES", str(SOURCE_EPOCH["bytes"])),
            ("SOURCE_EPOCH_SHA256", '"' + SOURCE_EPOCH["sha256"] + '"')):
        item = re.findall(rb"\bconst\s+" + constant.encode() + rb"\s*:\s*[^=;]+\s*=\s*([^;]+);", raw)
        require(len(item) == 1 and item[0].strip().decode() == expected, "frozen source epoch loader identity")
    frozen = re.findall(rb"\bconst\s+SOURCE_EPOCH_FROZEN\s*:\s*bool\s*=\s*(true|false)\s*;", raw)
    require(frozen == [b"true" if ROSTER["FROZEN"] else b"false"], "loader and Python frozen state differ")
    path = re.findall(rb'\bconst\s+SOURCE_EPOCH_PATH\s*:\s*&str\s*=\s*"([^"]+)"\s*;', raw)
    require(path == [SOURCE_EPOCH_PATH.encode()] and SOURCE_EPOCH_PATH in SOURCES,
            "one fixed actual source epoch file path")
    return names

def caller_contract(raw):
    """Retain exact task-scan, whole-scan retry, deadline and pidfd ownership code."""
    scans = re.findall(rb"(?ms)^        fn child_ids\(deadline: Instant\) -> Result<\(BTreeSet<u32>, bool\)> \{\n.*?^        \}\n", raw)
    require(len(scans) == 1, "one ordinary child-list scan required")
    original_cfg = (b'                #[cfg(not(all(\n'
                    b'                    feature = "worker-proc-children-candidate",\n'
                    b'                    worker_proc_children_hia\n'
                    b'                )))]\n')
    selected = (b'                #[cfg(all(feature = "worker-proc-children-candidate", worker_proc_children_hia))]\n'
                b'                children.extend(super::super::native_proc_children::parse(&bytes)?);\n')
    require(scans[0].count(original_cfg) == scans[0].count(selected) == 1,
            "exact selected native call and original cfg required")
    restored = scans[0].replace(original_cfg, b"").replace(selected, b"")
    require(identity(restored)["sha256"] == CHILD_SCAN_SHA256,
            "original child scan, reader, NotFound or deadline handling changed")
    owners = []
    for name in ("vanished_after_pidfd_srch", "retry_malformed_proc_numbers", "reap", "reap_one_complete_scan"):
        found = re.findall(rb"(?ms)^        (?:pub\(super\) )?fn " + name.encode() + rb"\(.*?^        \}\n", raw)
        require(len(found) == 1, "one original ownership function required: " + name)
        owners.append(found[0])
    require(identity(b"".join(owners))["sha256"] == OWNERSHIP_SHA256,
            "original complete-scan retry, deadline or pidfd ownership changed")
    return {"original_child_scan_sha256": CHILD_SCAN_SHA256, "original_ownership_sha256": OWNERSHIP_SHA256}

def read_roster(path):
    """Parse only literal data; the source list cannot execute Python."""
    raw, physical = read(path)
    tree = ast.parse(raw, filename=str(path))
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            continue
        require(isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name), "literal roster assignments only")
        name = node.targets[0].id
        require(name not in values, "duplicate literal roster field")
        for literal in ast.walk(node.value):
            if isinstance(literal, ast.Dict):
                keys = []
                for key in literal.keys:
                    require(isinstance(key, ast.Constant) and type(key.value) is str,
                            "literal dictionary keys must be explicit strings")
                    keys.append(key.value)
                require(len(keys) == len(set(keys)), "duplicate nested literal dictionary key")
        values[name] = ast.literal_eval(node.value)
    require(set(values) == {"SCHEMA", "FROZEN", "SOURCES", "SOURCE_MODES",
                            "CURRENT_CALLERS", "SOURCE_EPOCH", "OWN"}, "complete explicit roster fields")
    require(values["SCHEMA"] == "trnm.worker-task-directory-main-roster.v1"
            and type(values["FROZEN"]) is bool, "roster version and exact frozen state")
    names = values["SOURCES"]
    require(type(names) is tuple and 65 < len(names) <= 2048
            and names == tuple(sorted(set(names)))
            and all(relative(name) == name for name in names)
            and set(RETAINED_SOURCES) <= set(names) and set(PREVIOUS_OWN) <= set(names)
            and not set(OUTPUTS) & set(names),
            "complete sorted old-plus-current acyclic source roster")
    modes = values["SOURCE_MODES"]
    require(type(modes) is dict and set(modes) == set(names)
            and all(type(v) is int and v in (0o600, 0o644, 0o755) for v in modes.values()),
            "complete exact source permissions")
    require(values["OWN"] == OWN and set(OWN) <= set(names), "all new execution source leaves")
    callers = values["CURRENT_CALLERS"]
    require(type(callers) is dict and set(callers) == set(CALLERS), "all three finite composed callers")
    for row in [*callers.values(), values["SOURCE_EPOCH"]]:
        require(type(row) is dict and set(row) == {"bytes", "sha256"}
                and type(row["bytes"]) is int and 0 <= row["bytes"] <= 16 << 20
                and type(row["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]),
                "typed fixed source identity")
    return values, raw, physical

# Exact true K -> true J -> true b542 byte inverse for the new S consumer only.
# This is a source-only candidate. Existing S guard and all historical files stay unchanged.
K_TASK_DIRECTORY_CALLER = {'bytes': 39136, 'sha256': '71a192787e51786443e028d733899de7873fdd1c5e2bfe4f057a96024a499976'}
TASK_DIRECTORY_INVERSE = ({'edits': [{'count': 1, 'new': '#[cfg(all(\n    feature = "worker-task-directory-candidate",\n    worker_task_directory_hia,\n    not(worker_task_directory_aarch64_hia)\n))]\n#[path = "command_runtime_task_directory_hia.rs"]\nmod native_task_directory;\n\n#[cfg(all(\n    feature = "worker-task-directory-candidate",\n    worker_task_directory_aarch64_hia\n))]\n#[path = "command_runtime_task_directory_aarch64_hia.rs"]\nmod native_task_directory;\n', 'old': '#[cfg(all(feature = "worker-task-directory-candidate", worker_task_directory_hia))]\n#[path = "command_runtime_task_directory_hia.rs"]\nmod native_task_directory;\n'}], 'prior': {'bytes': 38894, 'sha256': '6df142741a6c157e6f5b1d727d7a04c234fc1d97f366a7c865a153f528f164d0'}, 'prior_path': 'trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs'}, {'edits': [{'new': '        #[cfg(test)]\n        mod children_selection_tests {\n            include!("command_runtime_proc_children_tests.rs");\n        }\n\n        #[cfg(all(\n            test,\n            feature = "worker-task-directory-candidate",\n            worker_task_directory_hia\n        ))]\n        mod task_directory_tests {\n            include!("command_runtime_task_directory_tests.rs");\n        }\n\n        #[cfg(test)]\n', 'old': '        #[cfg(test)]\n        mod children_selection_tests {\n            include!("command_runtime_proc_children_tests.rs");\n        }\n\n        #[cfg(test)]\n'}, {'new': '        use std::os::fd::AsFd;\n\n        fn child_ids(deadline: Instant) -> Result<(BTreeSet<u32>, bool)> {\n            #[cfg(all(\n                feature = "worker-task-directory-candidate",\n                worker_task_directory_hia\n            ))]\n            use super::super::native_task_directory::read_dir as task_directory_entries;\n            #[cfg(not(all(\n                feature = "worker-task-directory-candidate",\n                worker_task_directory_hia\n            )))]\n            use std::fs::read_dir as task_directory_entries;\n            let mut children = BTreeSet::new();\n            let mut changed_tasks = false;\n            for task in task_directory_entries("/proc/self/task")? {\n                anyhow::ensure!(\n                    Instant::now() < deadline,\n                    "worker descendant cleanup deadline"\n', 'old': '        use std::os::fd::AsFd;\n\n        fn child_ids(deadline: Instant) -> Result<(BTreeSet<u32>, bool)> {\n            let mut children = BTreeSet::new();\n            let mut changed_tasks = false;\n            for task in fs::read_dir("/proc/self/task")? {\n                anyhow::ensure!(\n                    Instant::now() < deadline,\n                    "worker descendant cleanup deadline"\n'}, {'new': '//! M10: the one bounded child-process collector used by the real Worker CLI.\nuse anyhow::Result;\nuse std::{process::Output, time::Duration};\n\n#[cfg(all(feature = "worker-task-directory-candidate", worker_task_directory_hia))]\n#[path = "command_runtime_task_directory_hia.rs"]\nmod native_task_directory;\n\n#[cfg(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))]\n#[path = "command_runtime_bounded_read_hia.rs"]\n', 'old': '//! M10: the one bounded child-process collector used by the real Worker CLI.\nuse anyhow::Result;\nuse std::{process::Output, time::Duration};\n\n#[cfg(all(feature = "worker-bounded-read-candidate", worker_bounded_read_hia))]\n#[path = "command_runtime_bounded_read_hia.rs"]\n'}], 'prior': {'bytes': 38028, 'sha256': '81980008046edffeaef8d1a3f97ba5e3dc2a57135a18d98ab3eb8e41581f31d2'}})

def task_directory_caller_contract(raw):
    require(type(raw) is bytes and identity(raw) == K_TASK_DIRECTORY_CALLER,
            "exact genuine K composed caller")
    restored = raw
    for level, relation in enumerate(TASK_DIRECTORY_INVERSE):
        for edit in reversed(relation["edits"]):
            old, new = edit["old"].encode(), edit["new"].encode()
            require(set(edit) == ({"old", "new", "count"} if level == 0 else {"old", "new"}),
                    "exact original TaskDirectory edit schema")
            count = edit["count"] if level == 0 else 1
            require(type(count) is int and count == 1
                    and restored.count(new) == 1, "exact TaskDirectory inverse occurrence")
            restored = restored.replace(new, old, 1)
        require(identity(restored) == relation["prior"], "whole genuine TaskDirectory prior")
    return caller_contract(restored)

LOADED_SOURCE_BYTES, LOADED_SOURCE_PHYSICAL = read(Path(__file__).resolve())
ROSTER, ROSTER_BYTES, ROSTER_PHYSICAL = read_roster(Path(__file__).with_name("source_roster.py"))
SOURCES = ROSTER["SOURCES"]
SOURCE_MODES = ROSTER["SOURCE_MODES"]
CURRENT_CALLERS = ROSTER["CURRENT_CALLERS"]
SOURCE_EPOCH = ROSTER["SOURCE_EPOCH"]
