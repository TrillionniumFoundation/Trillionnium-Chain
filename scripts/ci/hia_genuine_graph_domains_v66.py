'Genuine main-source Graph V66 history; all original N/C1/F/E functions and budgets are retained.'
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

# The immutable N reader is executed with all its own real historical roots.
NODE_PARENT = {
 "head": "825a83e79108ec509cdd21e20d318c9f91711945",
 "tree": "ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03",
 "artifacts": {
  "scripts/ci/hia_exact_ci_graph_v64.py": (31848,"0280e58f538e8285808039f765bd6fc3c0c613f56754f63931c80d1574d3c22c"),
  "config/pon/hia-current-cargo-graph-v64.json": (1225453,"b592c2f5cd87d3d43d248d69e676860f99f29ce3bcc45820d3427d2004feee51"),
  "hia/qualification/current-cargo-graph-v64/normalized-graphs.json.gz": (801186,"cc0ba600c8fc0cae8e7bb6951e7fd0dd834799d83e0061ee560b363e16dea7e6"),
 },
}
HISTORICAL_GRAPH_ROLES = ("baseline","source_parent","incoming","node_parent")
ROOT_ORDER = ("baseline","source_parent","incoming","publication_parent","subreaper","T","S","D","N","phase2")
ROOT_SPECS = {'baseline': ('bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48', '7dcbaee45bb3e432ceb4c96816874d952a24fba4'), 'incoming': ('ef8b3d4c758e222b0cc156601f94078e5a90ef65', 'bf32eda9cc5a185c8bc6ba7a595b228594a102cf'), 'publication_parent': ('c25420bb252970e1b00b7637c73fe3459746e36a', '612397b7d267e180d8980b560047fbdf7ee34fe2'), 'source_parent': ('b2db49104fc746e3af1fffae045edd2bee45eb9d', '64163625ddc886cb2c3fd95b36838887ec7174d2'), 'subreaper': ('44e57314582ce9f48838fcda498a0435b8bb89e2', '35055da034968d267bc13e8ae982acd47c8640e5'), 'D': ('73dd84052af66917fa35d9e193fc95a748272200', '38c23052dad9aa621c67b777946bfa5b6c8c141f'), 'N': ('825a83e79108ec509cdd21e20d318c9f91711945', 'ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03'), 'S': ('346c5b06f8ed9e6ca99beb10f70a17a974268c18', 'e8d6626edb10940d4a28f12824003cfbc33da4f8'), 'T': ('2f608a091f3bdb7b4354d57871c59dd819b4c89c', '4328e20c9108d8fac38ab3d3b4ba92fcd3f745d8'), 'phase2': ('56eb81595334cead1980e5efc7a1370cd2175728', '1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6')}
NODE_RUNNERS = (
 "scripts/ci/hia_exact_ci_graph_v64.py",
 "scripts/ci/test_hia_exact_ci_graph_v64.py",
 ".github/workflows/hia-current-cargo-graph-v64.yml",
 "hia/qualification/current-cargo-graph-v64/README.md",
)
NODE_READER = NODE_RUNNERS[0]
NODE_AUTHORITY = "config/pon/hia-current-cargo-graph-v64.json"
NODE_ARCHIVE = "hia/qualification/current-cargo-graph-v64/normalized-graphs.json.gz"

def combined_roots(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
                   bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root):
 paths=dict(zip(ROOT_ORDER,map(Path,(baseline_root,source_parent_root,incoming_root,publication_parent_root,
       subreaper_root,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root))))
 require(len(paths)==10 and len(set(paths.values()))==10,"all ten independent historical roots")
 for name,a in paths.items():
  require(a.is_absolute()and a.resolve(strict=True)==a,"canonical genuine root: "+name)
  for other,b in paths.items():
   if name!=other:require(not a.is_relative_to(b)and not b.is_relative_to(a),"overlapping genuine roots")
 return {name:root_identity(path,*ROOT_SPECS[name])for name,path in paths.items()}

def node_parent_rows(document):
 require(type(document)is dict and document.get("schema")=="trnm.current-cargo-graph-authority.v64",
         "genuine N V64 authority schema")
 require(document.get("native_execution_qualified")is False
         and document.get("historical_execution_qualifies_current")is False
         and document.get("whole_chain_native")is False,"historical graph scope")
 require(type(document.get("source_maps"))is dict and set(document["source_maps"])=={"current"},
         "complete original N source periods")
 require(set(document["source_maps"]["current"])=={"documents","targets","readmes","extra"},"original N source groups")
 require(type(document.get("reader_sources"))is dict,"complete original N executed readers")
 groups=dict(document["source_maps"]["current"])
 groups["executed_readers"]=document["reader_sources"]
 return flattened(groups)

def inspect_node_parent(bindings):
 require(type(bindings)is dict and set(bindings)==set(ROOT_ORDER),"complete historical roots")
 root=Path(bindings["N"]["root"]);spec=NODE_PARENT
 before=root_identity(root,spec["head"],spec["tree"]);entries=tree_entries(root,spec["head"])
 artifacts={};raws={};physical={}
 for name,wanted in spec["artifacts"].items():
  raw,pin,stamp=bound_file(root,spec["head"],name,entries)
  require((len(raw),identity(raw)["sha256"])==wanted,"frozen N artifact changed: "+name)
  artifacts[name]=pin;raws[name]=raw;physical[name]=stamp
 document=strict_json(raws[NODE_AUTHORITY]);rows=node_parent_rows(document);sources={}
 for name,wanted in rows.items():
  if wanted is None:
   require(name not in entries and not os.path.lexists(root/name),"absent N source appeared")
   sources[name]=None;continue
  _,pin,stamp=bound_file(root,spec["head"],name,entries)
  require(same(pin,wanted),"complete N source differs: "+name)
  sources[name]={"identity":pin,"physical":stamp}
 for name in NODE_RUNNERS:
  _,pin,stamp=bound_file(root,spec["head"],name,entries)
  if name in sources:require(same(sources[name],{"identity":pin,"physical":stamp}),"N runner/source conflict")
  sources[name]={"identity":pin,"physical":stamp}
 with gzip.GzipFile(fileobj=io.BytesIO(raws[NODE_ARCHIVE]),mode="rb")as stream:payload=stream.read((128<<20)+1)
 require(len(payload)<=128<<20 and same(identity(payload),document["normalized_graph_payload"]),
         "complete N normalized payload")
 require(same(identity(raws[NODE_ARCHIVE]),document["normalized_graph_archive"]),"N graph archive reference")
 graphs=strict_json(payload)
 require(type(graphs)is dict and set(graphs)==set(document["command_roles"])and len(graphs)==12,
         "complete original N graph denominator")
 require(set(document["historical_domains"])=={"baseline","source_parent","incoming"},
         "N retains all three original historical graph domains")
 require(same(root_identity(root,spec["head"],spec["tree"]),before),"N real Git interval")
 return {"role":"node_parent","root":before,"artifacts":artifacts,"artifact_physical":physical,
         "sources":sources,"archive_payload":identity(payload),"graph_archive_data":graphs,
         "authority_document":document,"original_reader_executed":False,
         "historical_metadata_executed":False,"current_combined_qualified":False,"native_execution_qualified":False}

def node_parent_argv(bindings,cargo_home,output,python):
 root=bindings["N"]["root"]
 argv=[str(Path(python).resolve(strict=True)),"-B","-S",str(Path(root)/NODE_READER),
       "--mode","local","--root",root,"--head",NODE_PARENT["head"]]
 for role,option in(("baseline","baseline-root"),("source_parent","source-parent-root"),
                     ("incoming","incoming-root"),("phase2","phase2-root")):
  argv.extend(("--"+option,bindings[role]["root"]))
 return argv+["--cargo-home",str(Path(cargo_home).resolve(strict=True)),"--output",str(output/"original")]

def original_n_receipt(report,capture,bindings,output):
 require(type(report)is dict and report.get("schema")=="trnm.current-cargo-graph-observation.v64"
         and report.get("status")=="CURRENT_V64_TWELVE_LOCKED_GRAPHS_AND_GENUINE_HISTORY_PASS_NOT_NATIVE_QUALIFICATION"
         and report.get("native_execution_qualified")is False and report.get("whole_chain_native")is False,
         "complete original N reader result")
 require(type(capture)is dict and capture.get("status")=="PASS_EXACT_COMMITTED_V64_METADATA_CAPTURE"
         and capture.get("exact_committed_current_qualified")is True
         and capture.get("native_execution_qualified")is False and capture.get("whole_chain_native")is False,
         "original N committed capture result")
 for key,wanted in(("metadata_command_count",12),("historical_metadata_command_count",28),("raw_stream_count",28)):
  require(type(capture.get(key))is int and capture[key]==wanted,"original N exact denominator: "+key)
 require(capture["expected_head"]==NODE_PARENT["head"]and capture["root"]==bindings["N"]["root"],
         "actual N capture root and HEAD")
 require(same(capture["source_before"],capture["source_after"])
         and same(report["source_binding"],capture["source_before"]),"full N source interval")
 current=report["source_binding"]["current"]
 require(current["head"]==NODE_PARENT["head"]and current["tree"]==NODE_PARENT["tree"]
         and same(current["logical_index"],bindings["N"]["logical_index"]),"N source Git identity")
 require(set(report["historical_executions"])==set(DOMAINS)
         and same(report["historical_executions"],capture["historical_executions"]),"all original nested historical executions")
 for role,spec in DOMAINS.items():
  row=report["historical_executions"][role]
  require(row["original_reader_executed"]is True and row["historical_metadata_executed"]is True
          and row["current_merged_qualified"]is False and row["native_execution_qualified"]is False
          and type(row["metadata_commands"])is int and row["metadata_commands"]==spec["metadata_commands"],
          "nested historical execution scope")
  require(same(row["root"],bindings[role])and same(row["historical_root"],bindings[spec["baseline"]]),
          "nested historical execution root identity")
  require(type(row["command"]["exit_code"])is int and row["command"]["exit_code"]==0
          and row["command"]["cwd"]==bindings[role]["root"],"nested actual historical command")
  for reference in (row["original_report"],row["capture"],row["command"]["stdout"],row["command"]["stderr"]):
   path=Path(reference["path"]);require(path.is_relative_to(output/"original/historical"),"nested evidence escaped output")
   body,_=read(path);require(same(identity(body),{k:reference[k]for k in("bytes","sha256")}),"nested historical evidence bytes")
 return {"current_metadata_commands":12,"nested_historical_metadata_commands":28,"total_metadata_commands":40,
         "historical_roles":list(DOMAINS),"raw_current_streams":28}

def run_node_parent(bindings,cargo_home,output,*,python="/usr/bin/python3"):
 output=Path(output)
 require(output.is_absolute()and output.resolve(strict=False)==output and not output.exists()and not output.is_symlink(),
         "fresh canonical historical N output")
 for row in bindings.values():
  source=Path(row["root"])
  require(not output.is_relative_to(source)and not source.is_relative_to(output),"historical evidence/root overlap")
 before=inspect_node_parent(bindings);output.mkdir(parents=True,mode=0o700)
 env={k:os.environ[k]for k in("PATH","HOME","RUSTUP_HOME","RUSTUP_TOOLCHAIN","LANG","LC_ALL","TMPDIR")if k in os.environ}
 env.update(CARGO_HOME=str(Path(cargo_home).resolve(strict=True)),CARGO_NET_OFFLINE="true",
            PYTHONDONTWRITEBYTECODE="1",GIT_OPTIONAL_LOCKS="0",GIT_NO_REPLACE_OBJECTS="1",
            GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0")
 argv=node_parent_argv(bindings,cargo_home,output,python)
 started=time.monotonic()
 failure=None;timed_out=False
 try:
  q=subprocess.run(argv,cwd=bindings["N"]["root"],env=env,capture_output=True,timeout=7200)
  code,stdout,stderr=q.returncode,q.stdout,q.stderr
 except subprocess.TimeoutExpired as error:
  code=None;stdout=error.stdout or b"";stderr=error.stderr or b"";timed_out=True
  failure={"type":type(error).__name__,"message":str(error)}
 except OSError as error:
  code=None;stdout=b"";stderr=b"";failure={"type":type(error).__name__,"message":str(error)}
 command={"argv":argv,"cwd":bindings["N"]["root"],"exit_code":code,"timed_out":timed_out,"launch_or_timeout_error":failure,
          "timeout_seconds":7200,"elapsed_seconds":time.monotonic()-started,
          "stdout":write_new(output/"stdout.raw",stdout),"stderr":write_new(output/"stderr.raw",stderr)}
 write_new(output/"command.json",canonical(command)+b"\n")
 require(type(code)is int and code==0 and not timed_out and failure is None,
         "original genuine N V64 reader failed; original raw output preserved")
 report_raw,_=read(output/"original/report.json");report=strict_json(report_raw)
 capture_ref=report["capture"];require(capture_ref["path"]==str(output/"original/capture.json"),"original N capture location")
 capture_raw,_=read(Path(capture_ref["path"]))
 require(same(identity(capture_raw),{k:capture_ref[k]for k in("bytes","sha256")}),"original N capture bytes")
 capture=strict_json(capture_raw);counts=original_n_receipt(report,capture,bindings,output)
 require(same(inspect_node_parent(bindings),before),"full historical N source interval")
 receipt={"schema":"trnm.genuine-historical-cargo-execution.v65","role":"node_parent",
          "root":before["root"],"artifacts":before["artifacts"],
          "source_interval":identity(canonical(before["sources"])),
          "original_report":{"path":str(output/"original/report.json"),**identity(report_raw)},
          "capture":capture_ref,"command":command,"denominators":counts,
          "nested_historical_executions":report["historical_executions"],
          "original_reader_executed":True,"historical_metadata_executed":True,
          "current_combined_qualified":False,"native_execution_qualified":False}
 write_new(output/"receipt.json",canonical(receipt)+b"\n")
 return receipt

# Explicit current-main source predecessor. The original N/C1/F/E readers above
# retain their own root tuple and execution receipt without rewriting globals.
PREDECESSOR = ("059d803645cc4d5c5c185d654ce031dcdb662e48",
               "487a13061c8cecfd96cdad5b86c4937c5debf906")
MAIN_ROOT_ORDER = (*ROOT_ORDER, "predecessor")
MAIN_ROOT_SPECS = {**ROOT_SPECS, "predecessor": PREDECESSOR}

def main_roots(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
               bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root):
 values=(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
         bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root)
 paths=tuple(map(Path,values))
 require(len(paths)==11 and len(set(paths))==11,"all eleven independent historical roots")
 for number,path in enumerate(paths):
  require(path.is_absolute()and path.resolve(strict=True)==path,"canonical main historical root")
  for other in paths[number+1:]:
   require(not path.is_relative_to(other)and not other.is_relative_to(path),"overlapping main historical roots")
 retained=combined_roots(*paths[:10])
 return {**retained,"predecessor":root_identity(paths[10],*PREDECESSOR)}

def retained_node_bindings(bindings):
 require(type(bindings)is dict and set(bindings)==set(MAIN_ROOT_ORDER),"complete eleven historical root bindings")
 for role,spec in MAIN_ROOT_SPECS.items():
  row=bindings[role]
  require(type(row)is dict and set(row)=={"root","head","tree","logical_index"}
          and (row["head"],row["tree"])==spec,"exact historical root identity: "+role)
  path=Path(row["root"])
  require(type(row["root"])is str and path.is_absolute()and str(path)==row["root"]
          and ".."not in path.parts,"canonical historical root binding")
  pin=row["logical_index"]
  require(type(pin)is dict and set(pin)=={"bytes","sha256"}and type(pin["bytes"])is int
          and pin["bytes"]>0 and type(pin["sha256"])is str
          and re.fullmatch(r"[0-9a-f]{64}",pin["sha256"]),"complete historical logical index identity")
 paths=[Path(bindings[role]["root"])for role in MAIN_ROOT_ORDER]
 require(all(a!=b and not a.is_relative_to(b)and not b.is_relative_to(a)
         for i,a in enumerate(paths)for b in paths[i+1:]),"historical root binding overlap")
 return {role:bindings[role]for role in ROOT_ORDER}

def inspect_main_node_parent(bindings):
 return inspect_node_parent(retained_node_bindings(bindings))

def run_main_node_parent(bindings,cargo_home,output,*,python="/usr/bin/python3"):
 retained=retained_node_bindings(bindings);output=Path(output)
 require(output.is_absolute()and output.resolve(strict=False)==output
         and not output.exists()and not output.is_symlink(),"fresh canonical main historical N output")
 for row in bindings.values():
  source=Path(row["root"])
  require(not output.is_relative_to(source)and not source.is_relative_to(output),
          "main historical evidence/root overlap")
 before=root_identity(Path(bindings["predecessor"]["root"]),*PREDECESSOR)
 require(same(before,bindings["predecessor"]),"genuine predecessor binding changed")
 result=run_node_parent(retained,cargo_home,output,python=python)
 require(same(root_identity(Path(bindings["predecessor"]["root"]),*PREDECESSOR),before),
         "genuine predecessor Git interval changed")
 return result
