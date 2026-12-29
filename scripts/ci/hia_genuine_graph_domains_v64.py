"""Genuine historical Cargo domains for the explicit V64 merge successor.

Pinned bundles are data observations. Only run_original() executes a historical
reader, at its original path in its genuine checkout and in a separate process.
No historical result is qualification of the current merged source.
"""
from __future__ import annotations
import gzip,hashlib,io,json,os,re,stat,subprocess,sys,time
from pathlib import Path,PurePosixPath

PHASE2=("56eb81595334cead1980e5efc7a1370cd2175728","1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6")
DOMAINS={
 "baseline":{"head":"bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48","tree":"7dcbaee45bb3e432ceb4c96816874d952a24fba4","version":62,"baseline":"phase2","metadata_commands":8,
 "artifacts":{
 "scripts/ci/hia_exact_ci_graph_v62.py":(35127,"6f9cc9cefb93d66a488ab0b85ec9864e5b7e46c925270c71b176542c5ef47ba4"),
 "config/pon/hia-current-cargo-graph-v62.json":(540210,"2e07e0f1a2dc3d903864706d768afe8d11b84bc3009f1a2d8919776fac97e046"),
 "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz":(522754,"43094c624f023b1cefc2fefa3b6e55946aea1c02b00e8d3d38dd6c72877a58da")}},
 "source_parent":{"head":"b2db49104fc746e3af1fffae045edd2bee45eb9d","tree":"64163625ddc886cb2c3fd95b36838887ec7174d2","version":63,"baseline":"baseline","metadata_commands":12,
 "artifacts":{
 "scripts/ci/hia_exact_ci_graph_v63.py":(97295,"479b24f560272b34e30750ae775189749d2f1c823ec7cea0eb1f0ca307588d8b"),
 "config/pon/hia-current-cargo-graph-v63.json":(984865,"29ea4c4250d9341ce691d5067c05c79775224f345a8cdf5b68452d2125774320"),
 "hia/qualification/current-cargo-graph-v63/normalized-graphs.json.gz":(801186,"cc0ba600c8fc0cae8e7bb6951e7fd0dd834799d83e0061ee560b363e16dea7e6")}},
 "incoming":{"head":"ef8b3d4c758e222b0cc156601f94078e5a90ef65","tree":"bf32eda9cc5a185c8bc6ba7a595b228594a102cf","version":62,"baseline":"phase2","metadata_commands":8,
 "artifacts":{
 "scripts/ci/hia_exact_ci_graph_v62.py":(41643,"e310ce9bf21517408499ee5a11968fed29b095368ef5162cbc1c457bea11937e"),
 "config/pon/hia-current-cargo-graph-v62.json":(516672,"7aeec1842999f5ae32d2836e423884dbdf2b181536a77bdd55b7df676843a467"),
 "hia/qualification/current-cargo-graph-v62/normalized-graphs.json.gz":(522749,"610729f4bd162bbef68fff3e802d3b3699daa1d41e850a6cf50c0516af92e107")}},
}
FIELDS=("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns")

def require(ok,message):
 if not ok:raise ValueError("V64 historical domain: "+message)

def canonical(value):
 return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()

def same(left,right):
 return canonical(left)==canonical(right)

def strict_json(raw):
 def pairs(rows):
  value={}
  for key,item in rows:
   require(key not in value,"duplicate JSON key");value[key]=item
  return value
 def constant(value):raise ValueError("nonfinite JSON "+value)
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=constant)

def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def source_identity(raw):
 return identity(raw)|{"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw,usedforsecurity=False).hexdigest()}

def relative(name):
 require(type(name)is str and name and "\x00"not in name and not name.startswith("/")
         and str(PurePosixPath(name))==name and all(p not in("","..",".")for p in PurePosixPath(name).parts),"noncanonical source path")
 return name

def read(path,limit=64<<20):
 path=Path(path);require(path.is_absolute()and path.resolve(strict=True)==path,"linked or relative file")
 before=path.lstat();require(stat.S_ISREG(before.st_mode)and before.st_nlink==1 and before.st_size<=limit,"bounded ordinary file required")
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  held=os.fstat(fd);stamp=lambda s:tuple(getattr(s,k)for k in FIELDS)
  require(stamp(held)==stamp(before),"file opening interval")
  with os.fdopen(fd,"rb",closefd=False)as stream:raw=stream.read(limit+1)
  require(len(raw)==held.st_size and stamp(held)==stamp(os.fstat(fd))==stamp(path.lstat()),"file reading interval")
 finally:os.close(fd)
 require(stat.S_IMODE(held.st_mode)in(0o600,0o644,0o700,0o755),"unsafe actual mode")
 return raw,{k:getattr(held,k)for k in FIELDS}

def git(root,*args):
 env={"PATH":"/usr/bin:/bin","LC_ALL":"C","LANG":"C","GIT_OPTIONAL_LOCKS":"0",
      "GIT_NO_REPLACE_OBJECTS":"1","GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0",
      "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null"}
 q=subprocess.run(["/usr/bin/git","--no-replace-objects",*args],cwd=root,env=env,capture_output=True,timeout=120)
 require(q.returncode==0,"real Git read failed: "+repr(args)+": "+q.stderr.decode(errors="replace"))
 return q.stdout

def root_identity(root,head,tree):
 root=Path(root);require(root.is_absolute()and root.resolve(strict=True)==root and root.is_dir(),"canonical genuine checkout")
 require(git(root,"rev-parse","--show-toplevel").decode().strip()==str(root),"actual top-level differs")
 require(git(root,"rev-parse","HEAD").decode().strip()==head and git(root,"rev-parse","HEAD^{tree}").decode().strip()==tree,"actual commit/tree differs")
 require(not git(root,"status","--porcelain=v1","--untracked-files=all").strip(),"historical checkout is dirty")
 return {"root":str(root),"head":head,"tree":tree,"logical_index":identity(git(root,"ls-files","--stage","-t","-v","-z"))}

def roots(baseline_root,source_parent_root,incoming_root,phase2_root):
 paths=dict(zip(("baseline","source_parent","incoming","phase2"),map(Path,(baseline_root,source_parent_root,incoming_root,phase2_root))))
 for name,a in paths.items():
  require(a.is_absolute()and a.resolve(strict=True)==a,"canonical root: "+name)
  for other,b in paths.items():
   if name!=other:require(a!=b and not a.is_relative_to(b)and not b.is_relative_to(a),"historical roots must be independent")
 return {name:root_identity(path,*(PHASE2 if name=="phase2"else(DOMAINS[name]["head"],DOMAINS[name]["tree"])))for name,path in paths.items()}

def tree_entries(root,head):
 result={}
 for row in git(root,"ls-tree","-r","-z",head).split(b"\0"):
  if not row:continue
  lhs,name=row.split(b"\t",1);mode,kind,oid=lhs.decode().split()
  result[name.decode()]={"mode":mode,"kind":kind,"git_blob":oid}
 return result

def bound_file(root,head,name,tree=None):
 raw,physical=read(Path(root)/relative(name));tree=tree if tree is not None else tree_entries(root,head)
 entry=tree.get(name);require(type(entry)is dict and entry["kind"]=="blob"and entry["mode"]in("100644","100755"),"missing ordinary Git blob: "+name)
 require(source_identity(raw)["git_blob"]==entry["git_blob"]and bool(physical["st_mode"]&0o111)==(entry["mode"]=="100755"),"actual Git body/executable class: "+name)
 return raw,source_identity(raw),physical

def flattened(maps):
 require(type(maps)is dict,"source map groups")
 result={}
 for group,rows in maps.items():
  require(type(group)is str and type(rows)is dict,"source map group")
  for name,value in rows.items():
   relative(name)
   require(value is None or(type(value)is dict and set(value)=={"bytes","sha256","git_blob"}and type(value["bytes"])is int and value["bytes"]>=0
          and type(value["sha256"])is str and re.fullmatch(r"[0-9a-f]{64}",value["sha256"])
          and type(value["git_blob"])is str and re.fullmatch(r"[0-9a-f]{40}",value["git_blob"])),"malformed source record")
   if name in result:require(same(result[name],value),"conflicting source record")
   result[name]=value
 return dict(sorted(result.items()))

def inspect(role,root,historical_root):
 require(role in DOMAINS,"unknown historical domain")
 spec=DOMAINS[role];root=Path(root);historical_root=Path(historical_root)
 before=root_identity(root,spec["head"],spec["tree"]);tree=tree_entries(root,spec["head"])
 version=str(spec["version"]);authority_name="config/pon/hia-current-cargo-graph-v"+version+".json"
 archive_name="hia/qualification/current-cargo-graph-v"+version+"/normalized-graphs.json.gz"
 artifacts={};raws={};physical={}
 for name,pin in spec["artifacts"].items():
  raw,record,stamp=bound_file(root,spec["head"],name,tree);require((len(raw),identity(raw)["sha256"])==pin,"frozen historical artifact differs: "+name)
  artifacts[name]=record;raws[name]=raw;physical[name]=stamp
 doc=strict_json(raws[authority_name]);require(doc["schema"]=="trnm.current-cargo-graph-authority.v"+version,"historical authority schema")
 expected_old=PHASE2[0]if spec["baseline"]=="phase2"else DOMAINS["baseline"]["head"]
 expected_tree=PHASE2[1]if spec["baseline"]=="phase2"else DOMAINS["baseline"]["tree"]
 require(type(doc.get("historical_commit"))is str and doc["historical_commit"]==expected_old and doc.get("historical_tree")==expected_tree,"historical baseline identity")
 historical_before=root_identity(historical_root,expected_old,expected_tree)
 history_tree=tree_entries(historical_root,expected_old)
 sources={}
 for period,base,head,entries in(("current",root,spec["head"],tree),("old",historical_root,expected_old,history_tree)):
  rows=flattened(doc["source_maps"][period]);observed={}
  for name,wanted in rows.items():
   if wanted is None:
    require(name not in entries and not (base/name).exists()and not (base/name).is_symlink(),"absent historical input appeared")
    observed[name]=None;continue
   raw,record,stamp=bound_file(base,head,name,entries);require(same(record,wanted),"historical declared source differs: "+period+"/"+name)
   observed[name]={"identity":record,"physical":stamp}
  sources[period]=observed
 with gzip.GzipFile(fileobj=io.BytesIO(raws[archive_name]),mode="rb")as stream:payload=stream.read((128<<20)+1)
 require(len(payload)<=128<<20,"historical graph archive bound")
 graphs=strict_json(payload)
 require(type(graphs)is dict,"historical graph data")
 require(root_identity(root,spec["head"],spec["tree"])==before and root_identity(historical_root,expected_old,expected_tree)==historical_before,"historical Git interval changed")
 return {"role":role,"root":before,"historical_root":historical_before,"artifacts":artifacts,"sources":sources,
         "archive_payload":identity(payload),"graph_archive_data":graphs,"authority_document":doc,
         "original_reader_executed":False,"historical_metadata_executed":False,"current_merged_qualified":False,
         "native_execution_qualified":False}

def write_new(path,raw):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb")as stream:stream.write(raw)
 return {"path":str(path),**identity(raw)}

def run_original(role,root,historical_root,cargo_home,output,*,python=sys.executable):
 """Execute the unchanged original CLI at its real path; preserve all raw output."""
 require(role in DOMAINS,"unknown domain")
 root=Path(root);historical_root=Path(historical_root);output=Path(output)
 require(output.is_absolute()and not output.exists(),"fresh external evidence directory")
 for base in(root,historical_root):
  require(not output.is_relative_to(base)and not base.is_relative_to(output),"evidence overlaps genuine checkout")
 before=inspect(role,root,historical_root);output.mkdir(parents=True,mode=0o700)
 spec=DOMAINS[role];version=str(spec["version"]);reader="scripts/ci/hia_exact_ci_graph_v"+version+".py"
 env={k:os.environ[k]for k in("PATH","HOME","RUSTUP_HOME","RUSTUP_TOOLCHAIN","LANG","LC_ALL")if k in os.environ}
 env.update(CARGO_HOME=str(Path(cargo_home).resolve(strict=True)),CARGO_NET_OFFLINE="true",PYTHONDONTWRITEBYTECODE="1",
            PYTHONPYCACHEPREFIX=str(output/"unused-pyc"),GIT_OPTIONAL_LOCKS="0",GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0")
 argv=[str(Path(python).resolve(strict=True)),"-B","-S",str(root/reader),"--root",str(root),"--historical-root",str(historical_root),
       "--cargo-home",env["CARGO_HOME"],"--head",spec["head"],"--mode","local","--output",str(output/"original/report.json")]
 started=time.monotonic();q=subprocess.run(argv,cwd=root,env=env,capture_output=True,timeout=1200)
 command={"argv":argv,"cwd":str(root),"exit_code":q.returncode,"elapsed_seconds":time.monotonic()-started,
          "stdout":write_new(output/"stdout.raw",q.stdout),"stderr":write_new(output/"stderr.raw",q.stderr)}
 write_new(output/"command.json",canonical(command)+b"\n")
 require(q.returncode==0,"original "+role+" reader failed; raw evidence preserved")
 original_raw,_=read(output/"original/report.json");original=strict_json(original_raw)
 expected_status=("CURRENT_V62_WORKSPACE_AND_FUZZ_LOCKED_METADATA_PASS_NOT_NATIVE_QUALIFICATION"if spec["version"]==62
                  else"CURRENT_V63_TWELVE_LOCKED_METADATA_GRAPHS_PASS_NOT_NATIVE_QUALIFICATION")
 require(original.get("status")==expected_status and original.get("native_execution_qualified")is False
         and original.get("whole_chain_native")is False,"original result namespace/scope")
 binding=original["source_binding"]
 require(binding["head"]==spec["head"]and binding["tree"]==spec["tree"],"original source commit/tree")
 capture_path=Path(original["capture"]["path"])
 require(capture_path==output/"original/report.json.commands/capture.json","original capture location")
 capture_raw,_=read(capture_path);require(same(identity(capture_raw),{k:original["capture"][k]for k in("bytes","sha256")}),"original capture bytes")
 capture=strict_json(capture_raw)
 require(type(capture.get("metadata_command_count"))is int and capture["metadata_command_count"]==spec["metadata_commands"]
         and capture.get("exact_committed_current_qualified")is True,"original complete metadata capture")
 after=inspect(role,root,historical_root);require(same(before,after),"historical full source interval changed")
 receipt={"schema":"trnm.genuine-historical-cargo-execution.v64","role":role,"root":before["root"],
          "historical_root":before["historical_root"],"artifacts":before["artifacts"],"source_interval":identity(canonical(before["sources"])),
          "original_report":{"path":str(output/"original/report.json"),**identity(original_raw)},"capture":original["capture"],"command":command,
          "metadata_commands":spec["metadata_commands"],"original_reader_executed":True,"historical_metadata_executed":True,
          "current_merged_qualified":False,"native_execution_qualified":False}
 write_new(output/"receipt.json",canonical(receipt)+b"\n")
 return receipt
