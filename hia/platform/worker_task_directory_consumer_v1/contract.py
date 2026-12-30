"""Exact current-source and leaf ABI contract for Worker task-directory I/O."""
from __future__ import annotations
import hashlib,json,os,re,stat,struct,subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
PREFIX="hia/platform/worker_task_directory_consumer_v1/"
CRATE="trillionnium/crates/trnm-worker-agent/"
BASE="b54245c5628b9dca54714c88c8e605d94c494ccc"
SOURCES=(".github/workflows/hia-worker-proc-children-v1.yml","AGENTS.md","config/portability-inventory-v1.json","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","hia/components.json","hia/platform/node_directory_names_v1/CONTRACT.md","hia/platform/node_directory_names_v1/linux_x64.S","hia/platform/node_directory_names_v1/step.hepta","hia/platform/worker_proc_children_callable_v1/CONTRACT.md","hia/platform/worker_proc_children_callable_v1/binding.rs","hia/platform/worker_proc_children_callable_v1/static_build.py","hia/platform/worker_proc_children_callable_v1/worker_proc_children.h","hia/platform/worker_proc_children_consumer_v1/CONTRACT.md","hia/platform/worker_proc_children_consumer_v1/binding.rs","hia/platform/worker_proc_children_consumer_v1/coexist.py","hia/platform/worker_proc_children_consumer_v1/publish.py","hia/platform/worker_proc_children_consumer_v1/qualify.py","hia/platform/worker_task_directory_consumer_v1/CONTRACT.md","hia/platform/worker_task_directory_consumer_v1/__init__.py","hia/platform/worker_task_directory_consumer_v1/coexist.py","hia/platform/worker_task_directory_consumer_v1/contract.py","hia/platform/worker_task_directory_consumer_v1/directory.rs","hia/platform/worker_task_directory_consumer_v1/fixtures/adapter_native.rs","hia/platform/worker_task_directory_consumer_v1/native_build.py","hia/platform/worker_task_directory_consumer_v1/publish.py","hia/platform/worker_task_directory_consumer_v1/qualify.py","hia/platform/worker_task_directory_consumer_v1/qualify_ordinary.py","hia/platform/worker_task_directory_consumer_v1/source-transition.json","hia/src/codec/json_primitives.hepta","hia/src/worker_agent/audit_metadata_normalize.hepta","hia/src/worker_agent/proc_children.hepta","hia/src/worker_agent/proc_identity.hepta","hia/tests/__init__.py","hia/tests/c_worker_proc_children_callable.c","hia/tests/native_support.py","hia/tests/node_directory_names_native.rs","hia/tests/node_directory_names_step.c","hia/tests/node_directory_names_transport.c","hia/tests/node_directory_names_wrapper.rs","hia/tests/rust_worker_proc_children.rs","hia/tests/rust_worker_proc_children_callable.rs","hia/tests/test_worker_proc_children.py","hia/tests/test_worker_proc_children_callable.py","hia/tests/test_worker_proc_children_coexist.py","hia/tests/test_worker_proc_children_consumer.py","hia/tests/test_worker_task_directory_consumer.py","hia/toolchain.lock.json","hia/tools/toolchain.py","rust-toolchain.toml","scripts/project-preflight.sh","trillionnium/Cargo.lock","trillionnium/Cargo.toml","trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_names.rs","trillionnium/crates/trnm-worker-agent/Cargo.toml","trillionnium/crates/trnm-worker-agent/build.rs","trillionnium/crates/trnm-worker-agent/build_worker_proc_children.rs","trillionnium/crates/trnm-worker-agent/build_worker_task_directory.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_hia.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_children_tests.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_hia.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_proc_identity_tests.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_hia.rs","trillionnium/crates/trnm-worker-agent/src/command_runtime_task_directory_tests.rs","trillionnium/crates/trnm-worker-agent/src/main.rs",)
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
def literal_roster(raw):
 m=re.findall(rb"const SOURCES: &\[&str\] = &\[(.*?)\];",raw,re.S)
 require(len(m)==1,"one complete literal loader roster")
 text=m[0].decode()
 require(re.fullmatch(r'(?:\s*"[A-Za-z0-9_./-]+"\s*,)*\s*',text) is not None,"literal loader roster")
 names=tuple(re.findall(r'"([^"]+)"',text))
 require(names==SOURCES and len(names)==len(set(names)) and not set(names)&set(OUTPUTS),"complete source-only loader roster")
 return names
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
def verify_relation(root):
 raw=read(Path(root)/PREFIX/"source-transition.json")[0];relation=json.loads(raw)
 require(relation["schema"]=="trnm.worker-task-directory.finite-owner-source.v1" and relation["parent"]==BASE,"real fixed source parent")
 for name,row in relation["files"].items():
  prior=git(root,"show",BASE+":"+row.get("prior_path",name));current=read(Path(root)/name)[0]
  require(identity(prior)==row["prior"] and apply_edits(prior,row["edits"])==current and inverse_edits(current,row["edits"])==prior,"complete finite owner relation: "+name)
 for name,pin in relation["retained"].items():
  require(identity(read(Path(root)/name)[0])==pin and read(Path(root)/name)[0]==git(root,"show",BASE+":"+name),"retained original methods/source: "+name)
 return relation
def capture(root,head,outputs=False):
 root=Path(root)
 require(root==ROOT and root.is_absolute() and root.resolve(strict=True)==root,"real current module root")
 require(Path(__file__).resolve(strict=True)==root/PREFIX/"contract.py" and re.fullmatch("[0-9a-f]{40}",head) is not None,"real module path and full commit")
 require(git(root,"rev-parse","--show-toplevel").decode().strip()==str(root) and git(root,"rev-parse","HEAD").decode().strip()==head,"actual current Git identity")
 require(git(root,"status","--porcelain=v1","-z","--untracked-files=all")==b"","clean committed source")
 git(root,"merge-base","--is-ancestor",BASE,head)
 names=tuple(sorted(SOURCES+(OUTPUTS if outputs else ())))
 entries={}
 for item in git(root,"ls-tree","-z","--full-tree",head,"--",*names).split(b"\0"):
  if item:
   meta,name=item.split(b"\t",1);entries[name.decode()]=meta.decode().split()
 require(set(entries)==set(names),"complete current Git roster")
 rows={}
 for name in names:
  raw,row=read(root/name);mode=0o755 if name=="scripts/project-preflight.sh" else 0o644
  oid=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
  require(entries[name]==["100755" if mode==0o755 else "100644","blob",oid] and row["mode"]==mode,"current bytes/modes: "+name)
  rows[name]=row
 for name,pin in LEAF_PINS.items():require(identity(read(root/name)[0])==pin,"original independent HIA leaf")
 literal_roster(read(root/CRATE/"build_worker_task_directory.rs")[0]);verify_relation(root)
 return {"head":head,"tree":git(root,"rev-parse","HEAD^{tree}").decode().strip(),
 "index":identity(git(root,"ls-files","--stage","-z")),"flags":identity(git(root,"ls-files","-v","-z")),"sources":rows}
def unchanged(root,head,before,outputs=False):require(capture(root,head,outputs)==before,"complete source/Git physical interval changed")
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
