'Exact V66 Cargo graphs for the genuine main source successor. Twelve actual current/C1 metadata commands retain their original arguments and budgets. The unchanged N V64 reader executes at N and retains all C1/F/E history. Current product bytes and 346 upstream sources are bound, without claiming native execution.'
from __future__ import annotations
import argparse,contextlib,gzip,hashlib,importlib,io,json,os,re,stat,subprocess,sys,tomllib,types
from pathlib import Path,PurePosixPath

SELF = 'scripts/ci/hia_exact_ci_graph_v66.py'
COMMON = 'scripts/ci/hia_verified_imports_v66.py'
HISTORY = 'scripts/ci/hia_genuine_graph_domains_v66.py'
AUTHORITY = 'config/pon/hia-current-cargo-graph-v66.json'
GRAPHS = 'hia/qualification/current-cargo-graph-v66/normalized-graphs.json.gz'
AUTHORITY_SHA = 'UNFROZEN'
SCHEMA = 'trnm.current-cargo-graph-observation.v66'
AUTHORITY_SCHEMA = 'trnm.current-cargo-graph-authority.v66'
WORKSPACE="trillionnium/Cargo.toml"
LOCK="trillionnium/Cargo.lock"
FUZZ_MANIFEST="tests/fuzz/Cargo.toml"
FUZZ_LOCK="tests/fuzz/Cargo.lock"
SELECTED_KEYS={"current_executor_profile_only":"executor-profile-only","current_executor_native_both":"executor-native-both",
               "current_bench_profile_only":"bench-profile-only","current_bench_native_both":"bench-native-both"}
SELECTED_ROLES={"executor-profile-only":("trnm-executor",False),"executor-native-both":("trnm-executor",True),
                "bench-profile-only":("trnm-bench",False),"bench-native-both":("trnm-bench",True)}
LEGACY_KEYS=frozenset(p+"_"+f+"_"+m for p in("old","current")for f in("workspace","fuzz")for m in("default","all"))
GRAPH_KEYS=LEGACY_KEYS|frozenset(SELECTED_KEYS)
METADATA_COMMAND_COUNT=12
COMMAND_COUNT=14
RAW_STREAM_COUNT=28
RUNNERS = ('scripts/ci/hia_exact_ci_graph_v66.py', 'scripts/ci/test_hia_exact_ci_graph_v66.py', '.github/workflows/hia-current-cargo-graph-v66.yml', 'hia/qualification/current-cargo-graph-v66/README.md')
RETAINED_INPUTS = ('scripts/ci/hia_verified_imports_v65.py', 'scripts/ci/hia_genuine_graph_domains_v65.py', 'scripts/ci/test_hia_genuine_graph_domains_v65.py', 'scripts/ci/hia_exact_current_graph_v65.py', 'scripts/ci/hia_exact_ci_inputs_v65.py', 'scripts/ci/test_hia_exact_ci_inputs_v65.py', '.github/workflows/generation-current-consumers-v65.yml', '.github/workflows/generation-witness-owned-transport-current-v6.yml', '.github/workflows/hia-release-unsigned-current-graph-v9.yml', 'hia/platform/release_unsigned_current_graph_v9/README.md', 'hia/platform/release_unsigned_current_graph_v9/__init__.py', 'hia/platform/release_unsigned_current_graph_v9/contract.py', 'hia/platform/release_unsigned_current_graph_v9/current.py', 'hia/platform/release_unsigned_current_graph_v9/source-transition.json', 'scripts/ci/README-hia-current-execution-v65.md', 'scripts/ci/hia_current_execution_scope_v65.py', 'scripts/ci/hia_current_graph_compat_v65.py', 'scripts/ci/join_generation_current_consumers_v65.py', 'scripts/ci/run_current_profile_v65_release_unsigned_current_v9.py', 'scripts/ci/run_generation_current_consumers_v65.py', 'scripts/ci/run_generation_witness_owned_transport_current_v6.py', 'scripts/ci/test_generation_witness_owned_transport_current_v6.py', 'scripts/ci/test_hia_generation_current_admission_v65.py', 'scripts/ci/test_hia_generation_feature_metadata_v65.py', 'scripts/ci/test_hia_release_unsigned_current_v9.py', 'hia/platform/mempool_durable_node_v1/qualify_combined_followups_v4.py', 'hia/platform/node_combined_snapshot_v1/README.md', 'hia/platform/node_combined_snapshot_v1/__init__.py', 'hia/platform/node_combined_snapshot_v1/native_receipts.py', 'hia/platform/node_combined_snapshot_v1/qualification_controller.py', 'hia/tests/test_mempool_durable_combined_followups_qualification_v4.py', 'hia/tests/test_node_combined_snapshot_qualification.py')
MAIN_NODE_INPUTS = ("hia/platform/mempool_durable_node_v1/qualify_main_followups_v5.py","hia/tests/test_node_main_followups_qualification.py","hia/platform/node_main_snapshot_v1/qualification_controller.py","hia/platform/node_main_snapshot_v1/native_receipts.py","hia/platform/node_main_snapshot_v1/__init__.py","hia/platform/node_main_snapshot_v1/README.md","hia/tests/test_node_main_snapshot_qualification.py",)
NEW_INPUTS = tuple(dict.fromkeys((*RETAINED_INPUTS, *MAIN_NODE_INPUTS,
    *("scripts/ci/hia_verified_imports_v66.py","scripts/ci/hia_genuine_graph_domains_v66.py","scripts/ci/hia_exact_current_graph_v66.py","scripts/ci/hia_exact_ci_inputs_v66.py","scripts/ci/test_hia_genuine_graph_domains_v66.py","scripts/ci/test_hia_exact_ci_inputs_v66.py","scripts/ci/hia_current_execution_scope_v66.py","scripts/ci/hia_current_graph_compat_v66.py","scripts/ci/run_generation_current_consumers_v66.py","scripts/ci/join_generation_current_consumers_v66.py","scripts/ci/test_hia_generation_current_admission_v66.py","scripts/ci/test_hia_generation_feature_metadata_v66.py",".github/workflows/generation-current-consumers-v66.yml","scripts/ci/README-hia-current-execution-v66.md","scripts/ci/run_generation_witness_owned_transport_current_v7.py","scripts/ci/test_generation_witness_owned_transport_current_v7.py",".github/workflows/generation-witness-owned-transport-current-v7.yml","hia/platform/release_unsigned_current_graph_v10/__init__.py","hia/platform/release_unsigned_current_graph_v10/contract.py","hia/platform/release_unsigned_current_graph_v10/current.py","hia/platform/release_unsigned_current_graph_v10/source-transition.json","hia/platform/release_unsigned_current_graph_v10/README.md","scripts/ci/run_current_profile_v66_release_unsigned_current_v10.py","scripts/ci/test_hia_release_unsigned_current_v10.py",".github/workflows/hia-release-unsigned-current-graph-v10.yml",))))
DOWNSTREAM_MODE_PATHS = frozenset(('scripts/ci/checkout_source_permissions_v3.py', 'scripts/ci/verify_checked_checkout_publications_v3.py', 'scripts/ci/tests/test_checkout_source_permissions_v3.py', 'scripts/ci/tests/test_verify_checked_checkout_publications_v3.py', 'config/hia/checkout-source-modes-v3.json', '.github/workflows/hia-checked-checkout-modes-v3.yml', 'scripts/ci/checkout_source_permissions_v4.py', 'scripts/ci/verify_checked_checkout_publications_v4.py', 'scripts/ci/tests/test_checkout_source_permissions_v4.py', 'scripts/ci/tests/test_verify_checked_checkout_publications_v4.py', 'config/hia/checkout-source-modes-v4.json', '.github/workflows/hia-checked-checkout-modes-v4.yml'))
DOWNSTREAM_MODE_PATHS = DOWNSTREAM_MODE_PATHS | frozenset((
 "scripts/ci/checkout_source_permissions_v5.py", "scripts/ci/verify_checked_checkout_publications_v5.py",
 "scripts/ci/tests/test_checkout_source_permissions_v5.py", "scripts/ci/tests/test_verify_checked_checkout_publications_v5.py",
 "config/hia/checkout-source-modes-v5.json", ".github/workflows/hia-checked-checkout-modes-v5.yml"))
PHYSICAL=("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns")

def need(ok,message):
 if not ok:raise ValueError("V64 graph: "+message)

def canonical(value):
 return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()

def same(left,right):
 return canonical(left)==canonical(right)

def ident(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def source_identity(raw):
 return ident(raw)|{"git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw,usedforsecurity=False).hexdigest()}

def strict_json(raw):
 def pairs(rows):
  out={}
  for key,value in rows:
   need(key not in out,"duplicate JSON key");out[key]=value
  return out
 def constant(value):raise ValueError("V64 graph: nonfinite JSON "+value)
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=constant)

def relative(name):
 need(type(name)is str and name and "\x00"not in name and not name.startswith("/")and str(PurePosixPath(name))==name
      and all(x not in("","..",".")for x in PurePosixPath(name).parts),"noncanonical relative path")
 return name

def read_regular(path,limit=64<<20):
 path=Path(path);need(path.is_absolute()and path.resolve(strict=True)==path,"linked source path")
 before=path.lstat();need(stat.S_ISREG(before.st_mode)and before.st_nlink==1 and before.st_size<=limit,"bounded regular source required")
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 try:
  stamp=lambda s:tuple(getattr(s,k)for k in PHYSICAL)
  held=os.fstat(fd);need(stamp(held)==stamp(before),"opening source interval")
  with os.fdopen(fd,"rb",closefd=False)as stream:raw=stream.read(limit+1)
  need(len(raw)==held.st_size and stamp(held)==stamp(os.fstat(fd))==stamp(path.lstat()),"reading source interval")
 finally:os.close(fd)
 need(stat.S_IMODE(held.st_mode)in(0o600,0o644,0o700,0o755),"unsafe source permissions")
 return raw

def git(root,*args):
 env={"PATH":"/usr/bin:/bin","LANG":"C","LC_ALL":"C","GIT_OPTIONAL_LOCKS":"0","GIT_NO_REPLACE_OBJECTS":"1",
      "GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null"}
 q=subprocess.run(["/usr/bin/git","--no-replace-objects",*args],cwd=root,env=env,capture_output=True,timeout=120)
 need(q.returncode==0,"real Git read failed: "+repr(args)+": "+q.stderr.decode(errors="replace"))
 return q.stdout

def tree(root,head):
 out={}
 for row in git(root,"ls-tree","-r","-z",head).split(b"\0"):
  if not row:continue
  lhs,name=row.split(b"\t",1);mode,kind,oid=lhs.decode().split()
  out[name.decode()]={"mode":mode,"kind":kind,"git_blob":oid}
 return out

def bound(root,head,name,entries=None):
 name=relative(name);raw=read_regular(root/name);entries=entries if entries is not None else tree(root,head);row=entries.get(name)
 need(type(row)is dict and row["kind"]=="blob"and row["mode"]in("100644","100755"),"missing committed source: "+name)
 need(source_identity(raw)["git_blob"]==row["git_blob"]and bool((root/name).stat().st_mode&0o111)==(row["mode"]=="100755"),
      "current Git body/executable class: "+name)
 return raw

def current_root(root,head):
 root=Path(root);need(type(head)is str and re.fullmatch(r"[0-9a-f]{40}",head)and root.is_absolute()and root.resolve(strict=True)==root,
                     "canonical root and explicit commit")
 need(git(root,"rev-parse","--show-toplevel").decode().strip()==str(root)
      and git(root,"rev-parse","HEAD").decode().strip()==head,"actual root/HEAD")
 need(not git(root,"status","--porcelain=v1","--untracked-files=all").strip(),"current tree is not clean")
 return {"head":head,"tree":git(root,"rev-parse","HEAD^{tree}").decode().strip(),
         "logical_index":ident(git(root,"ls-files","--stage","-t","-v","-z"))}

@contextlib.contextmanager
def dependencies(root,head,allowed=None):
 """Execute current graph helpers from fresh actual committed Python bytes."""
 need(Path(__file__).resolve(strict=True)==root/SELF,"graph runner came from another checkout")
 entries=tree(root,head);bound(root,head,SELF,entries);raw=bound(root,head,COMMON,entries)
 if allowed is not None:need(same(source_identity(raw),allowed.get(COMMON)),"frozen bootstrap source differs")
 module=types.ModuleType("_v66_verified_import_bootstrap");module.__file__=str(root/COMMON)
 exec(compile(raw,module.__file__,"exec",dont_inherit=True),module.__dict__)
 class FixedImports(module.VerifiedImports):
  def exec_module(self,loaded):
   if allowed is not None and loaded.__name__ in self.modules:
    name=self.modules[loaded.__name__][0]
    need(name in allowed and same(source_identity(bound(root,head,name,entries)),allowed[name]),
         "unbound or changed graph execution source: "+name)
   return super().exec_module(loaded)
 with FixedImports(root,head)as scope:
  history=importlib.import_module("hia_genuine_graph_domains_v66")
  epoch=importlib.import_module("hia.platform.worker_followup_main_profile_source_v1.source_history")
  core=importlib.import_module("hia_exact_ci_graph_v58")
  selected=importlib.import_module("hia_selected_consumer_graph_v63")
  yield history,epoch,core,selected,scope
  scope.check()
 need(bound(root,head,COMMON,entries)==raw,"bootstrap interval changed")

def command_roles():
 roles={}
 for period in("old","current"):
  for family,manifest in(("workspace",WORKSPACE),("fuzz",FUZZ_MANIFEST)):
   for mode in("default","all"):
    roles[period+"_"+family+"_"+mode]={"period":period,"family":family,"mode":mode,"manifest":manifest,
                                     "all_features":mode=="all","selected_consumer":None}
 for key,role in SELECTED_KEYS.items():
  consumer,both=SELECTED_ROLES[role];features=["hia-profile-native"]+(["hia-schedule-native"]if both else[])
  selection=",".join(n if consumer=="trnm-executor"else"trnm-executor/"+n for n in features)
  roles[key]={"period":"current","family":"selected","role":role,"manifest":"trillionnium/crates/"+consumer+"/Cargo.toml",
              "all_features":False,"features_argument":selection,"selected_consumer":consumer,
              "resolve_root":"local:crates/"+consumer+"@0.1.0","workspace_default_members":["local:crates/"+consumer+"@0.1.0"]}
 need(set(roles)==GRAPH_KEYS,"complete twelve command roles")
 return roles

def command_plan(root,baseline_root):
 plan={"cargo-version":{"argv":["cargo","--version"],"cwd":str(root),"timeout_seconds":15},
       "rustc-version":{"argv":["rustc","-Vv"],"cwd":str(root),"timeout_seconds":15}}
 for key,row in command_roles().items():
  source=baseline_root if row["period"]=="old"else root
  argv=["cargo","metadata","--locked","--offline","--manifest-path",str(source/row["manifest"]),"--format-version","1"]
  if row["all_features"]:argv.append("--all-features")
  if row["family"]=="selected":argv.extend(("--features",row["features_argument"]))
  plan[key]={"argv":argv,"cwd":str(source),"timeout_seconds":120}
 need(len(plan)==14,"complete fourteen command plan")
 return plan

def readback_commands(output,receipt,root,baseline_root):
 plan=command_plan(root,baseline_root);rows=receipt["commands"]
 need(type(rows)is list and len(rows)==14 and all(type(r)is dict for r in rows)
      and len({r["key"]for r in rows})==14 and {r["key"]for r in rows}==set(plan),"command outcome roster")
 for row in rows:
  wanted=plan[row["key"]]
  need(type(row["returncode"])is int and row["returncode"]==0 and row["timed_out"]is False and "launch_failure"not in row,"actual command failed")
  need(same({k:row[k]for k in("argv","cwd","timeout_seconds")},wanted),"exact command selection")
  for stream in("stdout","stderr"):
   ref=row[stream];name="raw/"+row["key"]+"."+stream
   need(type(ref)is dict and set(ref)=={"path","bytes","sha256"}and ref["path"]==name
        and type(ref["bytes"])is int and type(ref["sha256"])is str,"raw reference")
   need(same(ident(read_regular(output/name,32<<20)),{k:ref[k]for k in("bytes","sha256")}),"raw readback")
 return {"commands":14,"metadata_commands":12,"raw_streams":28}

def inspect_histories(history,values):
 bindings=history.main_roots(*values);roots={role:Path(row["root"])for role,row in bindings.items()}
 observed={role:history.inspect(role,roots[role],roots[history.DOMAINS[role]["baseline"]])
           for role in("baseline","source_parent","incoming")}
 observed["node_parent"]=history.inspect_main_node_parent(bindings);portable={}
 for role,value in observed.items():
  if role=="node_parent":
   portable[role]={"head":value["root"]["head"],"tree":value["root"]["tree"],
       "artifacts":value["artifacts"],"source_maps":value["authority_document"]["source_maps"],
       "normalized_payload":value["archive_payload"],
       "nested_historical_domains":value["authority_document"]["historical_domains"]}
  else:
   portable[role]={"head":value["root"]["head"],"tree":value["root"]["tree"],"artifacts":value["artifacts"],
       "historical_commit":value["historical_root"]["head"],"historical_tree":value["historical_root"]["tree"],
       "source_maps":value["authority_document"]["source_maps"],"normalized_payload":value["archive_payload"]}
 need(same(portable["node_parent"]["nested_historical_domains"],
           {role:portable[role]for role in("baseline","source_parent","incoming")}),
      "N retains the complete original C1/F/E source authorities")
 return observed,portable,bindings

def declared_sources(epoch):
 groups=(epoch.SOURCE_NAMES,epoch.TASK_DIRECTORY_SOURCE_NAMES,epoch.OWN,epoch.ADDITIONAL_SOURCE_NAMES)
 need(all(type(group)is tuple and len(group)==len(set(group))for group in groups),
      "literal complete main source groups required")
 names=set().union(*groups)
 need(type(epoch.CURRENT_SOURCE_COUNT)is int and epoch.CURRENT_SOURCE_COUNT==346 and len(names)==346,
      "complete frozen 346-source main source epoch")
 for name in names:relative(name)
 need(not names&set(epoch.OUTPUT_NAMES),"product entered main source epoch")
 return tuple(sorted(names))

def source_scope(histories,epoch):
 """Preserve declared history sources and the explicit combined source epoch."""
 groups={}
 for group in("documents","targets","readmes","extra"):
  names=set()
  for role in("source_parent","incoming","node_parent"):
   names.update(histories[role]["authority_document"]["source_maps"]["current"][group])
  if group=="extra":
   names.update(NEW_INPUTS);names.update(declared_sources(epoch))
   names.update(MAIN_DOWNSTREAM);names.update(product_names(epoch))
  need(not names&DOWNSTREAM_MODE_PATHS,"downstream checkout consumer became a graph input")
  groups[group]=sorted(names)
 need(not(set(RUNNERS)|{AUTHORITY,GRAPHS})&set(groups["extra"]),"self-referential graph source")
 return groups

def snapshot_current(root,head,histories,epoch):
 entries=tree(root,head);groups=source_scope(histories,epoch);maps={};physical={}
 for group,names in groups.items():
  maps[group]={}
  for name in names:
   raw=bound(root,head,name,entries);maps[group][name]=source_identity(raw)
   s=(root/name).stat();physical[name]={k:getattr(s,k)for k in PHYSICAL}
 workspace=tomllib.loads(bound(root,head,WORKSPACE,entries).decode());members=workspace["workspace"]["members"]
 need(type(members)is list and len(members)==len(set(members))
      and all(type(n)is str and not any(x in n for x in("*","?","["))for n in members),"literal workspace member roster")
 declared={WORKSPACE,LOCK,FUZZ_MANIFEST,FUZZ_LOCK}|{"trillionnium/"+relative(n)+"/Cargo.toml"for n in members}
 need(declared==set(groups["documents"]),"actual Cargo document closure differs")
 return maps,physical

def target_paths(graphs,period):
 names={target["src_path"].replace("@workspace/","trillionnium/",1).removeprefix("@repository/")
        for key,graph in graphs.items()if key.startswith(period+"_")
        for package in graph["packages"]if package["source"]is None for target in package["targets"]}
 need(all(relative(n).startswith(("trillionnium/crates/","tests/fuzz/"))for n in names),"nonlocal target source")
 return sorted(names)

def source_transition(histories,current):
 transitions={}
 for role in("source_parent","incoming","node_parent"):
  old=histories[role]["authority_document"]["source_maps"]["current"];rows={}
  for group in current:
   rows[group]={name:{"historical":old[group].get(name),"current":current[group].get(name)}
       for name in sorted(set(old[group])|set(current[group]))if not same(old[group].get(name),current[group].get(name))}
  transitions[role]=rows
 return transitions

def capture_graphs(core,selected,output,receipt,root,baseline_root,home):
 need(same(selected.ROLES,SELECTED_ROLES),"selected-consumer role implementation differs")
 receipt["versions"]=core._versions(output,receipt,root,home)
 graphs=core._actual_graphs(output,receipt,root,baseline_root,home)
 need(set(graphs)==LEGACY_KEYS,"original eight actual graphs")
 plan=command_plan(root,baseline_root);env=core._metadata_env(home)
 for key,role in SELECTED_KEYS.items():
  row=plan[key];raw=core._execute(output,receipt,key,row["argv"],root,env,row["timeout_seconds"])
  graphs[key]=selected.normalize_selected_consumer(strict_json(raw),root/"trillionnium",home,role,target_directory=root/"trillionnium/target")
 need(set(graphs)==GRAPH_KEYS,"complete twelve actual graphs")
 return graphs

def _reader_sources(root,head,scope):
 entries=tree(root,head)
 names=set(scope.check())|{COMMON}
 need(SELF not in names,"runner must remain the separate committed entrypoint")
 return {name:source_identity(bound(root,head,name,entries))for name in sorted(names)}

def _runners(root,head):
 entries=tree(root,head)
 return {name:source_identity(bound(root,head,name,entries))for name in RUNNERS}

def _admit_roots(root,head,history,values):
 current=current_root(root,head);bindings=history.main_roots(*values)
 for role,row in bindings.items():
  other=Path(row["root"])
  need(root!=other and not root.is_relative_to(other)and not other.is_relative_to(root),"independent current and historical roots")
  if role in("baseline","source_parent","incoming","T","S","D","N","predecessor"):git(root,"merge-base","--is-ancestor",row["head"],head)
 return current,bindings

def _archives(roots,home):
 """Read the union of actual official workspace/fuzz lock archives once."""
 locked={}
 for root in roots:
  for name,count in((LOCK,162),(FUZZ_LOCK,142)):
   packages=tomllib.loads(read_regular(root/name).decode())["package"]
   rows=[row for row in packages if "source"in row]
   need(len(rows)==count and len({(row["name"],row["version"])for row in rows})==count,"locked registry roster")
   for row in rows:
    need(row["source"]=="registry+https://github.com/rust-lang/crates.io-index"
         and type(row["checksum"])is str and re.fullmatch(r"[0-9a-f]{64}",row["checksum"]),"official registry identity")
    for field in("name","version"):
     need(type(row[field])is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]*",row[field]),"canonical archive name")
    label=row["name"]+"-"+row["version"]+".crate"
    need(label not in locked or locked[label]==row["checksum"],"conflicting locked checksum")
    locked[label]=row["checksum"]
 result={}
 for name,checksum in sorted(locked.items()):
  matches=list((home/"registry/cache").glob("*/"+name));need(len(matches)==1,"missing/ambiguous official archive: "+name)
  raw=read_regular(matches[0],64<<20);need(ident(raw)["sha256"]==checksum,"locked archive bytes: "+name)
  result[name]=ident(raw)
 return result

def _binding(root,head,history,epoch,scope,values):
 current,root_bindings=_admit_roots(root,head,history,values)
 histories,portable,observed=inspect_histories(history,values)
 need(same(root_bindings,observed),"historical root interval")
 args,kwargs=epoch_arguments(root,head,values);record=epoch.prepare_record(*args,**kwargs)
 combined=epoch_portable(epoch,record);maps,physical=snapshot_current(root,head,histories,epoch)
 for name,row in combined["current_sources"].items():
  need(same(maps["extra"][name],{k:row[k]for k in("bytes","sha256","git_blob")})
       and stat.S_IMODE(physical[name]["st_mode"])==row["mode"],"complete epoch/graph source or mode differs")
 products={name:{**maps["extra"][name],"mode":stat.S_IMODE(physical[name]["st_mode"])}for name in product_names(epoch)}
 need(all(type(row["mode"])is int and row["mode"]==0o644 for row in products.values()),"exact current product modes")
 return histories,{"current":current,"history_roots":root_bindings,"current_source_maps":maps,
       "current_source_physical":physical,"historical_domains":portable,
       "main_source_epoch":combined,"combined_source_view":record["view"],
       "current_product_inputs":products,"native_product_semantics_qualified_by_graph":False,
       "reader_sources":_reader_sources(root,head,scope),"runners":_runners(root,head)},record

def _payload_graphs(root,doc):
 compressed=read_regular(root/GRAPHS,32<<20)
 need(same(ident(compressed),doc["normalized_graph_archive"]),"current graph archive identity")
 with gzip.GzipFile(fileobj=io.BytesIO(compressed),mode="rb")as stream:payload=stream.read((128<<20)+1)
 need(len(payload)<=128<<20 and same(ident(payload),doc["normalized_graph_payload"]),"current graph payload identity")
 graphs=strict_json(payload);need(type(graphs)is dict and set(graphs)==GRAPH_KEYS,"twelve actual graph roles")
 return graphs

def _document(root):
 need(re.fullmatch(r"[0-9a-f]{64}",AUTHORITY_SHA)is not None,"V66 authority remains explicitly unfrozen")
 raw=read_regular(root/AUTHORITY,32<<20);need(ident(raw)["sha256"]==AUTHORITY_SHA,"unreviewed V66 authority")
 doc=strict_json(raw)
 expected={"schema","historical_execution_qualifies_current","native_execution_qualified","whole_chain_native",
           "command_roles","historical_domains","source_maps","reader_sources","source_transition",
           "main_source_epoch","current_product_inputs","native_product_semantics_qualified_by_graph",
           "normalized_graph_archive","normalized_graph_payload","graph_summaries","registry_archives"}
 need(type(doc)is dict and set(doc)==expected and doc["schema"]==AUTHORITY_SCHEMA
      and doc["native_execution_qualified"]is False and doc["historical_execution_qualifies_current"]is False
      and doc["whole_chain_native"]is False and doc["native_product_semantics_qualified_by_graph"]is False,
      "exact metadata-only V66 authority scope")
 need(same(doc["command_roles"],command_roles()),"frozen complete twelve command roles")
 need(set(doc["historical_domains"])=={"baseline","source_parent","incoming","node_parent"},
      "all four original Cargo authority domains required")
 return doc

def authority(root,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
              bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root):
 root=Path(root);head=git(root,"rev-parse","HEAD").decode().strip();doc=_document(root)
 values=root_values(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
                    bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root)
 with dependencies(root,head,doc["reader_sources"])as(history,epoch,core,selected,scope):
  histories,binding,_=_binding(root,head,history,epoch,scope,values)
  for field,wanted in(("historical_domains",doc["historical_domains"]),("current_source_maps",doc["source_maps"]["current"]),
       ("reader_sources",doc["reader_sources"]),("main_source_epoch",doc["main_source_epoch"]),
       ("current_product_inputs",doc["current_product_inputs"])):
   need(same(binding[field],wanted),"complete authority binding differs: "+field)
  graphs=_payload_graphs(root,doc)
  need(target_paths(graphs,"current")==sorted(binding["current_source_maps"]["targets"]),"current target roster")
  baseline_graphs=histories["baseline"]["graph_archive_data"]
  need(all(same(graphs["old_"+family],baseline_graphs["current_"+family])
       for family in("workspace_default","workspace_all","fuzz_default","fuzz_all")),"actual C1 graph lineage")
  need(same(source_transition(histories,binding["current_source_maps"]),doc["source_transition"]),"finite source transitions")
  need(same({k:core.v49.graph_summary(v)for k,v in graphs.items()},doc["graph_summaries"]),"full graph summaries")
 return doc,graphs

def verify_documents(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
                     bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root,doc,*,include_observation=False):
 root=Path(root);need(same(_document(root),doc),"authority bytes changed")
 values=root_values(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
                    bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root)
 with dependencies(root,head,doc["reader_sources"])as(history,epoch,core,selected,scope):
  _,binding,record=_binding(root,head,history,epoch,scope,values)
  for field,wanted in(("current_source_maps",doc["source_maps"]["current"]),("historical_domains",doc["historical_domains"]),
       ("reader_sources",doc["reader_sources"]),("main_source_epoch",doc["main_source_epoch"]),
       ("current_product_inputs",doc["current_product_inputs"])):
   need(same(binding[field],wanted),"complete committed source binding: "+field)
  entries=tree(root,head)
  binding["artifacts"]={name:source_identity(bound(root,head,name,entries))for name in(AUTHORITY,GRAPHS)}
 return (binding,record)if include_observation else binding

def _save(path,value):
 raw=canonical(value)+b"\n";path.parent.mkdir(parents=True,exist_ok=True)
 with path.open("xb")as stream:stream.write(raw)
 return ident(raw)

def _fresh(output,roots):
 need(output.is_absolute()and output.resolve(strict=False)==output and not output.exists()and not output.is_symlink(),"fresh canonical output directory")
 for root in roots:need(not output.is_relative_to(root)and not root.is_relative_to(output),"external output must not overlap sources")
 output.mkdir(parents=True,mode=0o700);(output/"raw").mkdir()

def _history_executions(history,root_bindings,home,output):
 # The unchanged N entry point executes its own unchanged C1/F/E entry points.
 return {"node_parent":history.run_main_node_parent(root_bindings,home,output/"node_parent",python="/usr/bin/python3")}

def generate(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
             bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root,home,output):
 values=root_values(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
                    bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root)
 roots=(root,*values);_fresh(output,roots)
 receipt={"schema":SCHEMA,"mode":"generate","status":"RUNNING","commands":[],"root":str(root),"expected_head":head,
          "native_execution_qualified":False,"whole_chain_native":False,"exact_committed_current_qualified":False}
 try:
  with dependencies(root,head)as(history,epoch,core,selected,scope):
   histories,before,observation=_binding(root,head,history,epoch,scope,values)
   receipt["source_before"]=before;receipt["source_epoch_observations"]=[observation]
   receipt["tools_before"]=core._tool_paths()
   receipt["registry_archives_before"]=_archives(graph_roots(root,values),home)
   receipt["historical_executions"]=_history_executions(history,before["history_roots"],home,output/"historical")
   graphs=capture_graphs(core,selected,output,receipt,root,baseline_root,home)
   need(target_paths(graphs,"current")==sorted(before["current_source_maps"]["targets"]),"actual current target source roster")
   baseline_graphs=histories["baseline"]["graph_archive_data"]
   need(all(same(graphs["old_"+family],baseline_graphs["current_"+family])
       for family in("workspace_default","workspace_all","fuzz_default","fuzz_all")),"actual C1 metadata differs")
   after_histories,after,after_observation=_binding(root,head,history,epoch,scope,values)
   receipt["source_epoch_observations"].append(after_observation)
   receipt["source_after"]=after;receipt["tools_after"]=core._tool_paths()
   receipt["registry_archives_after"]=_archives(graph_roots(root,values),home)
   need(same(before,after)and same(histories,after_histories)
        and same(receipt["tools_before"],receipt["tools_after"])
        and same(receipt["registry_archives_before"],receipt["registry_archives_after"]),"full source/tool/archive interval")
   receipt["raw_readback"]=readback_commands(output,receipt,root,baseline_root)
   payload=canonical(graphs);buffer=io.BytesIO()
   with gzip.GzipFile(fileobj=buffer,mode="wb",filename="",mtime=0)as stream:stream.write(payload)
   compressed=buffer.getvalue()
   with (output/"normalized-graphs.json.gz").open("xb")as stream:stream.write(compressed)
   doc={"schema":AUTHORITY_SCHEMA,"historical_execution_qualifies_current":False,
        "native_execution_qualified":False,"whole_chain_native":False,
        "native_product_semantics_qualified_by_graph":False,
        "command_roles":command_roles(),"historical_domains":before["historical_domains"],
        "main_source_epoch":before["main_source_epoch"],"current_product_inputs":before["current_product_inputs"],
        "source_maps":{"current":before["current_source_maps"]},"reader_sources":before["reader_sources"],
        "source_transition":source_transition(histories,before["current_source_maps"]),
        "normalized_graph_archive":ident(compressed),"normalized_graph_payload":ident(payload),
        "graph_summaries":{k:core.v49.graph_summary(v)for k,v in graphs.items()},
        "registry_archives":receipt["registry_archives_before"]}
   pin=_save(output/"authority.json",doc)
   receipt.update(status="GENERATED_V66_TWELVE_CURRENT_AND_GENUINE_N_HISTORY_NOT_COMMITTED_QUALIFICATION",
       authority={"path":"authority.json",**pin},
       normalized_graph_archive={"path":"normalized-graphs.json.gz",**ident(compressed)},
       metadata_command_count=12,raw_stream_count=28,historical_metadata_command_count=40,
       total_metadata_command_count=52,complete_source_epoch_count=346,current_product_input_count=128)
 except BaseException as error:
  receipt.update(status="FAILED",error={"type":type(error).__name__,"message":str(error)})
  core_file=output/"capture.json"
  if core_file.exists():
   with (output/"capture-final.json").open("xb")as stream:stream.write(canonical(receipt)+b"\n")
  else:_save(core_file,receipt)
  raise
 (output/"capture.json").write_bytes(canonical(receipt)+b"\n")
 return receipt

def verify(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
           bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root,home,output):
 values=root_values(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
                    bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root)
 roots=(root,*values);_fresh(output,roots);doc,expected=authority(root,*values)
 receipt={"schema":SCHEMA,"mode":"local","status":"RUNNING","commands":[],"root":str(root),"expected_head":head,
          "native_execution_qualified":False,"whole_chain_native":False,"exact_committed_current_qualified":False}
 try:
  with dependencies(root,head,doc["reader_sources"])as(history,epoch,core,selected,scope):
   before,observation=verify_documents(root,head,*values,doc,include_observation=True)
   receipt["source_before"]=before;receipt["source_epoch_observations"]=[observation]
   receipt["tools_before"]=core._tool_paths()
   archives=_archives(graph_roots(root,values),home);need(same(archives,doc["registry_archives"]),"official locked archive union")
   receipt["historical_executions"]=_history_executions(history,before["history_roots"],home,output/"historical")
   actual=capture_graphs(core,selected,output,receipt,root,baseline_root,home)
   need(same(actual,expected),"actual twelve complete current Cargo graphs differ")
   after,after_observation=verify_documents(root,head,*values,doc,include_observation=True)
   receipt["source_epoch_observations"].append(after_observation)
   receipt["source_after"]=after;receipt["tools_after"]=core._tool_paths()
   need(same(before,after)and same(receipt["tools_before"],receipt["tools_after"])
        and same(_archives(graph_roots(root,values),home),archives),"actual committed interval changed")
   receipt["raw_readback"]=readback_commands(output,receipt,root,baseline_root)
   need(same(authority(root,*values),(doc,expected)),"authority interval changed")
   receipt.update(status="PASS_EXACT_COMMITTED_V66_METADATA_CAPTURE",metadata_command_count=12,raw_stream_count=28,
       historical_metadata_command_count=40,total_metadata_command_count=52,
       complete_source_epoch_count=346,current_product_input_count=128,exact_committed_current_qualified=True)
   report={"schema":SCHEMA,"status":"CURRENT_V66_TWELVE_LOCKED_GRAPHS_AND_GENUINE_N_HISTORY_PASS_NOT_NATIVE_QUALIFICATION",
       "source_binding":before,"historical_executions":receipt["historical_executions"],
       "native_execution_qualified":False,"native_product_semantics_qualified_by_graph":False,
       "whole_chain_native":False,"graphs":doc["graph_summaries"],"registry_archives":archives}


 except BaseException as error:
  receipt.update(status="FAILED",error={"type":type(error).__name__,"message":str(error)})
  (output/"capture.json").write_bytes(canonical(receipt)+b"\n")
  raise
 (output/"capture.json").write_bytes(canonical(receipt)+b"\n")
 report["capture"]={"path":str(output/"capture.json"),**ident(read_regular(output/"capture.json"))}
 _save(output/"report.json",report)
 return report

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument("--root",type=Path,required=True);parser.add_argument("--head",required=True)
 options=("baseline-root","source-parent-root","incoming-root","publication-parent-root","subreaper-root",
          "bounded-root","arm-child-root","subreaper-parent-root","node-parent-root","phase2-root","predecessor-root")
 for name in(*options,"cargo-home","output"):parser.add_argument("--"+name,type=Path,required=True)
 parser.add_argument("--mode",choices=("generate","local"),default="local")
 args=parser.parse_args()
 roots=[args.root,*[getattr(args,n.replace("-","_"))for n in options]]
 need(all(p.is_absolute()and p.resolve(strict=True)==p for p in roots),"explicit canonical source roots")
 call=generate if args.mode=="generate"else verify
 result=call(roots[0],args.head,*roots[1:],args.cargo_home.resolve(strict=True),args.output.absolute())
 print(result["status"])
def root_values(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
                bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root):
 values=(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
         bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root)
 need(all(isinstance(p,Path)and p.is_absolute()and p.resolve(strict=True)==p for p in values),
      "all eleven canonical genuine historical roots required")
 return values

def epoch_arguments(root,head,values):
 need(type(values)is tuple and len(values)==11,"complete eleven-root graph history tuple")
 return (root,head,*values[:5]),dict(zip(
     ("bounded_root","arm_child_root","subreaper_parent_root","node_parent_root","predecessor_root"),
     (*values[5:9],values[10])))

def epoch_portable(epoch,record):
 need(type(record)is dict and set(record)=={"view","actual_source_contract_observation"},"complete actual source record")
 actual=record["actual_source_contract_observation"];view=record["view"]
 need(type(view)is dict and set(view)=={"schema","source_contract","historical_root","file_projection_performed"}
      and view["schema"]==epoch.VIEW_SCHEMA and view["file_projection_performed"]is False
      and same(view["source_contract"],epoch.contract_binding(actual)),"typed stable main epoch observation")
 value=view["source_contract"]
 for field in("committed_source_verified","all_four_source_ancestors_verified","genuine_predecessor_verified",
              "actual_main_ancestor_verified","genuine_task_directory_ancestor_verified"):
  need(value.get(field)is True,"genuine main source admission: "+field)
 need(value["file_projection_performed"]is False and same(value["transition_identity"],epoch.CONTRACT_IDENTITY),
      "exact frozen main source epoch")
 need(type(value.get("exact_main_evidence_pin_count"))is int and value["exact_main_evidence_pin_count"]==208,
      "complete genuine main evidence predecessor relation")
 need(set(value["current_sources"])==set(declared_sources(epoch))and len(value["current_sources"])==346,
      "complete current 346-source main epoch")
 need(not set(value["current_sources"])&set(epoch.OUTPUT_NAMES),"upstream source/product cycle")
 need(same(value["task_directory_source_anchor"],epoch.TASK_DIRECTORY_HOST_SUCCESSOR["source_anchor"]),
      "genuine task-directory host-source successor")
 return {"schema":epoch.CHECK_SCHEMA,"transition_identity":value["transition_identity"],
         "current_sources":value["current_sources"],"branch_anchors":epoch.ANCHORS,
         "historical_anchors":epoch.HISTORICAL_ROOTS,"predecessor_anchor":epoch.PREDECESSOR,
         "main_anchor":epoch.MAIN,"task_directory_source_anchor":value["task_directory_source_anchor"],
         "committed_source_verified":True,"genuine_predecessor_verified":True,
         "actual_main_ancestor_verified":True,"genuine_task_directory_ancestor_verified":True,
         "exact_main_evidence_pin_count":208,"historical_validators_changed":False,
         "file_projection_performed":False,"native_execution_qualified":False}

def product_names(epoch):
 need(type(epoch.OUTPUT_NAMES)is tuple and len(epoch.OUTPUT_NAMES)==125
      and len(set(epoch.OUTPUT_NAMES))==125,"complete declared main product exclusion roster")
 names=set(epoch.OUTPUT_NAMES)|set(TCP_PRODUCTS)
 need(len(names)==128 and not names&set(declared_sources(epoch)),
      "all 128 downstream product inputs outside the source epoch")
 for name in names:
  relative(name);need(name.startswith("trillionnium/crates/")and "/native/"in name,"literal native product path")
 return tuple(sorted(names))

def graph_roots(root,values):
 # Only these roots participate in actual Cargo metadata or its retained history.
 return (root,values[0],values[1],values[2],values[8],values[9])



MAIN_DOWNSTREAM = ('hia/platform/worker_followup_main_profile_source_v1/coexist.py', 'hia/platform/worker_followup_main_profile_source_v1/qualify_ordinary.py', 'hia/tests/test_worker_followup_main_ordinary.py')
TCP_PRODUCTS = ('trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_archive.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json')

if __name__=="__main__":main()
