"""Fixed 4fa parent and reversible unpublished engineering source layers."""
from __future__ import annotations
import ast,copy,importlib.util,json,stat,types
from pathlib import Path
ROOT=Path(__file__).absolute().parents[3]
PREFIX="hia/platform/node_initialization_current_v1/"
CURRENT_PROJECTION=PREFIX+"combined4fa_projection.py"
CONTRACT=PREFIX+"combined4fa_source_contract.json"
CONTRACT_PIN={'bytes': 1756714, 'sha256': '29265a54790d6f3b045111605764203fc6795f9df4319ab5a2a8df8668527a20'}
BASE_COMMIT="4fa93f305488edd3adb7192d3d4683c93f53e6af"
BASE_TREE="f7a3b2991627c06a563a83196b565ddb9feec0c3"
ANCESTOR="4e6de45cde63be5df266388683c2470d046eb5bd"
SNAPSHOT="80aa9d3fc145a498acbaf0983037c17544de3392"
STORE="trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY="trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
CENSUS=PREFIX+"source_census.py"
ROLES=PREFIX+"combined4fa_parent_roles.json"
HISTORY_READER=PREFIX+"combined4fa_source_history.py"
RETAINED_PROJECTION=PREFIX+"retained_joint17_projection.py"
ORIGINAL_TESTS={"bytes":17519,"sha256":"bd964d320f797adab4cc1cf8adbbdf2be13d98053c9bc7013ce57f799c94eb2b"}
_h_path=Path(__file__).with_name("combined4fa_source_history.py")
_h_spec=importlib.util.spec_from_file_location("_fixed4fa_source_history",_h_path)
history=importlib.util.module_from_spec(_h_spec)
_h_spec.loader.exec_module(history)
require,identity=history.require,history.identity
GENERATED=('trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_db_metadata_statx_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_owner_metadata_statx_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_path_primitives_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_selfhost.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_selfhost.manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_existing_owner_lock_binding.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_archive.hex', 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json', 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_binding.rs', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_archive.hex', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_manifest.json', 'trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_binding.rs')
PURE_HELPERS={
 "database_metadata":("db_metadata_source.py","database33_source_history"),
 "owner_metadata":("owner_metadata_source.py","owner35_source_history"),
 "path_primitives":("path_primitives_source.py","path47_source_history"),
 "existing_owner":("existing_owner_source.py","existing49_source_history"),
 "existing_io":("existing_io_source.py","existing_io49_source_history")}

def _context(root):
 root=Path(root);raw,observed=history.read(root,CONTRACT)
 require(identity(raw)==CONTRACT_PIN,"fixed4fa source role contract differs")
 info=json.loads(raw)
 require(info["schema"]=="trnm.fixed4fa.combined-source-contract.v1"
  and info["status"]=="SOURCE_ROLES_AND_LAYERS_BOUND_PENDING_FRESH_QUALIFICATION"
  and info["actual_git_parent"]=={"commit":BASE_COMMIT,"tree":BASE_TREE,"previous_commit":"7854f0dbd84a5686aee80c04cf535d1bccc64949"}
  and info["qualified_ancestor"]==ANCESTOR and info["retained_source_snapshot"]==SNAPSHOT
  and info["retained_snapshot_final_postflight_pass"] is False
  and info["research_targets"]==[] and info["fresh_qualification_claimed"] is False,
  "fixed4fa source roles were conflated")
 h=history.History(root,overlays=info["current_reader_source_overlays"])
 require(h.actual(CONTRACT)==(raw,observed),"source contract interval changed")
 require(h.actual(HISTORY_READER,info["history_reader"])[0]==_h_path.read_bytes(),"executing history reader differs")
 require(h.actual(CURRENT_PROJECTION)[0]==Path(__file__).read_bytes(),"executing combined projection differs")
 roles=json.loads(h.actual(ROLES,info["parent_roles"])[0])
 require(roles["status"]=="PARENT_ROLES_VERIFIED_SOURCE_COMPOSITION_PENDING"
  and roles["actual_git_parent"]["commit"]==BASE_COMMIT and roles["actual_git_parent"]["tree"]==BASE_TREE
  and roles["actual_git_parent"]["qualified_by_this_evidence"] is False
  and roles["qualified_ancestor"]["commit"]==ANCESTOR
  and roles["retained_source_snapshot"]["commit"]==SNAPSHOT
  and roles["retained_source_snapshot"]["final_postflight_passed"] is False
  and roles["retained_source_snapshot"]["usable_as_canonical_parent"] is False
  and roles["current_source_composition_admitted"] is False
  and all(roles[k] is False for k in ("fresh_native_executed","fresh_node_executed","fresh_worker_executed","intermediate_published_parent_fabricated")),
  "original parent-role proof changed scope")
 return info,h,roles

def _actual_parent(info):
 return {"kind":"ACTUAL_FIXED_GIT_PARENT",**info["actual_git_parent"],
  "qualified_ancestor":ANCESTOR,"retained_source_snapshot":SNAPSHOT,
  "retained_snapshot_is_actual_parent":False,"intermediate_published_parents":[]}

def _retained_joint17(info,h):
 raw=h.actual(RETAINED_PROJECTION,info["retained_joint17_projection"])[0]
 module=types.ModuleType("_retained_joint17_source_projection")
 module.__file__=str(h.root/RETAINED_PROJECTION)
 exec(compile(raw,module.__file__,"exec"),module.__dict__)
 def historical_read(root,name,expected=None):
  require(Path(root)==h.root,"retained source reader root differs")
  payload,_=h.at(name,"retained_joint17")
  if expected is not None:require(identity(payload)==expected,"retained Joint17 source differs: "+name)
  return payload,h.actual(name)[1]
 module._read=historical_read
 _,_,proof=module._historical(h.root)
 require(proof["actual_parent"]["commit"]==ANCESTOR and proof["original_tests"]==ORIGINAL_TESTS,
  "retained Joint17 projection lost its qualified ancestor")
 chain=h.module("hia/platform/node_init_schema_validation_v1/store_chain.py")
 context=chain._context(h.root)
 try:
  context["prior_context"]["prior_context"]["prior"]._tests(h.actual(STORE)[0])
  require(chain.ORIGINAL_TESTS==ORIGINAL_TESTS,"actual combined initialization tests differ")
 finally:chain._close(context)
 h.check()
 return {"schema":"trnm.fixed4fa.retained-joint17-source-history.v1","snapshot":SNAPSHOT,
  "historical_source_projection":proof,"retained_snapshot_final_postflight_pass":False,
  "qualified_ancestor":ANCESTOR,"actual_combined_original_tests_verified":True,
  "old_product_pass_used_as_current":False,"snapshot_used_as_git_parent":False}

def _wrapper(info,h,kind,retained):
 e=h.evidence()
 return {"schema":"trnm.fixed4fa.retained-consumer-binding.v1","consumer":kind,
  "actual_parent":_actual_parent(info),"sources":e["sources"],"source_modes":e["source_modes"],
  "retained_source_only_proof":retained,"source_history":e,
  "complete_source_inverses_verified":True,"actual_current_source_bytes_bound":True,
  "retained_proof_is_current_qualification":False,"source_interval_unchanged":True,"whole_node_qualified":False}

def _pure_binding(info,h,kind):
 name,stage=PURE_HELPERS[kind];module=h.module(PREFIX+name)
 module.read=h.historical_read(stage);proof=module.consumer_binding(h.root)
 require(proof["actual_parent_admitted_here"] is False and proof["source_view_is_git_parent"] is False
  and proof["old_qualification_used_as_current"] is False and proof["complete_source_inverses_verified"] is True,
  "source-only consumer helper changed scope")
 return _wrapper(info,h,kind,proof)

def _literal_constant(h,name,key):
 raw=h.actual(name)[0]
 nodes=[n for n in ast.parse(raw,filename=name).body if isinstance(n,ast.Assign)
  and any(isinstance(t,ast.Name) and t.id==key for t in n.targets)]
 require(len(nodes)==1,"retained semantic fact constant is absent or duplicated")
 return ast.literal_eval(nodes[0].value)

def _derive_directory(h,which):
 joint=which=="joint27"
 helper=PREFIX+("directory_joint27_source.py" if joint else "directory_names29_source.py")
 module=h.module(helper)
 template_raw=h.actual(module.CONTRACT_PATH,module.CONTRACT_IDENTITY)[0]
 template=json.loads(template_raw)
 status="PENDING_ACTUAL_PUBLISHED_PATHEXISTS21" if joint else "PENDING_ACTUAL_PUBLISHED_DIRECTORYJOINT27"
 require(template["status"]==status and template["actual_published_parent"] is None
  and template["parent_qualification_evidence"] is None and template["parent_consumers"] is None
  and template["current_consumers"] is None and template["pending_fields"],
  "retained pending directory template was falsely bound")
 before_stage="path_exists21_source_history" if joint else "directory_joint27_source_history"
 after_stage="directory_joint27_source_history" if joint else "directory_names29_source_history"
 current={name:h.at(name,before_stage)[0] for name in (STORE,LIBRARY)}
 derived=copy.deepcopy(template)
 derived["parent_consumers"]={name:{**identity(raw),"mode":0o644} for name,raw in current.items()}
 require(len(derived["derived_stages"])==len(module.STAGES),"directory derived stage count differs")
 for stage,expected in zip(derived["derived_stages"],module.STAGES):
  require(stage["name"]==expected[0] and stage["leaf_namespace"]==expected[1]
   and stage["is_git_parent"] is False and stage["input_sources"] is None and stage["output_sources"] is None,
   "pending derived directory stage differs")
  stage["input_sources"]={name:{**identity(raw),"mode":0o644} for name,raw in current.items()}
  repeated={}
  for role,row in stage["consumers"].items():
   require(row["path"]==module.ROLE_PATHS[role] and row["mode"]==0o644,"directory source role differs")
   raw=current[row["path"]];edits=[]
   for edit in row["edits"]:
    require(edit["prior_offset"] is None and edit["current_offset"] is None,"pending directory offsets were invented")
    old,new=bytes.fromhex(edit["before_hex"]),bytes.fromhex(edit["after_hex"])
    require(old and new and old!=new and raw.count(old)==1,"exact directory edit is absent or duplicated: "+row["path"])
    edits.append((raw.index(old),old,new,edit))
   edits.sort(key=lambda item:item[0]);parts=[];cursor=growth=0
   for at,old,new,edit in edits:
    require(at>=cursor,"directory edits overlap")
    edit["prior_offset"]=at;edit["current_offset"]=at+growth
    parts.extend((raw[cursor:at],new));cursor=at+len(old);growth+=len(new)-len(old)
   row["edits"]=[edit for _,_,_,edit in edits]
   repeated[row["path"]]=b"".join(parts)+raw[cursor:]
  require(set(repeated)=={STORE,LIBRARY},"directory source role roster differs")
  current=repeated
  stage["output_sources"]={name:{**identity(raw),"mode":0o644} for name,raw in current.items()}
 derived["current_consumers"]={name:{**identity(raw),"mode":0o644} for name,raw in current.items()}
 require(current=={name:h.at(name,after_stage)[0] for name in current},
  "directory derivation differs from complete prepared source layer")
 recovered,inverse=module._stages(current,derived,"inverse")
 repeated,forward=module._stages(recovered,derived,"forward")
 require(repeated==current and recovered=={name:h.at(name,before_stage)[0] for name in current},
  "complete directory source roundtrip differs")
 historical={}
 for group in ("leaf_sources","retained_support_sources"):
  for name,pin in template[group].items():
   raw,mode=h.at(name,after_stage)
   require(identity(raw)==pin and mode==0o644,"directory leaf/support source differs: "+name)
   historical[name]={**pin,"mode":mode}
 if not joint:
  require(template["retained_parent_sources"] is None,"pending Names parent source map was invented")
  for name in module.RETAINED_PARENT_PATHS:
   raw,mode=h.at(name,"directory_joint27_source_history")
   historical[name]={**identity(raw),"mode":mode}
 h.check()
 return {"schema":"trnm.fixed4fa.directory-source-derivation.v1","kind":which,
  "pending_template":{"path":module.CONTRACT_PATH,"identity":module.CONTRACT_IDENTITY},
  "source_before_stage":before_stage,"source_after_stage":after_stage,
  "source_before":derived["parent_consumers"],"source_after":derived["current_consumers"],
  "derived_stages":derived["derived_stages"],"forward_proof":forward,"inverse_proof":inverse,
  "leaf_and_support_source_pins":historical,"actual_published_parent":None,
  "intermediate_published_parent_claimed":False,"complete_source_roundtrip_verified":True,
  "source_only":True,"product_qualification_claimed":False}

def _directory_binding(info,h,leaf):
 require(leaf in ("permissions","mkdir","metadata","names"),"unknown fixed4fa directory leaf")
 joint=_derive_directory(h,"joint27");names=_derive_directory(h,"names29")
 if leaf=="names":
  selected=names["derived_stages"][0]
  facts=_literal_constant(h,PREFIX+"directory_names29_qualification.py","NAMES_FACTS")
 else:
  selected=next(row for row in joint["derived_stages"] if row["name"]==leaf)
  facts=_literal_constant(h,PREFIX+"directory_joint27_qualification.py","LEAF_FACTS")[leaf]
 retained={"schema":"trnm.fixed4fa.directory-consumer-history.v1","leaf":leaf,
  "joint27":joint,"names29":names,"derived_stage":selected,**facts,
  "complete_source_inverses_verified":True,"source_interval_unchanged":True,
  "unpublished_views_are_git_parents":False,"product_qualification_claim":False}
 return _wrapper(info,h,leaf,retained)

def directory_consumer_binding(root,leaf_name):
 info,h,_=_context(root)
 return _directory_binding(info,h,leaf_name)

def names_consumer_binding(root):
 info,h,_=_context(root)
 return _directory_binding(info,h,"names")

def database_consumer_binding(root):
 info,h,_=_context(root)
 return _pure_binding(info,h,"database_metadata")

def owner_metadata_consumer_binding(root):
 info,h,_=_context(root)
 return _pure_binding(info,h,"owner_metadata")

def path_primitives_consumer_binding(root):
 info,h,_=_context(root)
 return _pure_binding(info,h,"path_primitives")

def existing_owner_consumer_binding(root):
 info,h,_=_context(root)
 return _pure_binding(info,h,"existing_owner")

def existing_io_consumer_binding(root):
 info,h,_=_context(root)
 return _pure_binding(info,h,"existing_io")

def recover_twentyone_consumers(current_sources,*,root=ROOT):
 info,h,_=_context(root)
 require(isinstance(current_sources,dict) and set(current_sources)=={STORE,LIBRARY},"both complete current consumers required")
 result={name:h.at(name,"path_exists21_source_history",raw=raw)[0] for name,raw in current_sources.items()}
 _derive_directory(h,"joint27");_derive_directory(h,"names29");h.check()
 return result

def _independent_pure_binding(root,kind):
 info,h,_=_context(root)
 return _pure_binding(info,h,kind)

def source_history_binding(root=ROOT):
 info,h,roles=_context(root)
 retained=_retained_joint17(info,h)
 directory=names_consumer_binding(root)
 components={kind:_independent_pure_binding(root,kind) for kind in PURE_HELPERS}
 for proof in (directory,*components.values()):
  for name,pin in proof["sources"].items():
   raw,observed=h.actual(name,pin)
   require(stat.S_IMODE(observed[2])==proof["source_modes"][name],"independent source proof mode differs: "+name)
 return {"schema":"trnm.fixed4fa.source-history-binding.v1","actual_parent":_actual_parent(info),
  "retained_joint17":retained,"directory_sources":directory,"components":components,
  "history":h.evidence(),"actual_git_parent_checked_by_this_reader":False,
  "source_only":True,"fresh_qualification_claimed":False}

def pre_census_parent_binding(root=ROOT):
 info,h,roles=_context(root);h.check()
 return {"schema":"trnm.fixed4fa.pre-census-parent-binding.v1","actual_parent":_actual_parent(info),
  "parent_roles":{"path":ROLES,"identity":info["parent_roles"]},
  "qualified_ancestor":roles["qualified_ancestor"]["commit"],
  "retained_snapshot":roles["retained_source_snapshot"]["commit"],
  "retained_snapshot_final_postflight_pass":False,
  "parent_source_git_entries":info["parent_source_git_entries"],
  "full_source_census_performed":False,"source_interval_unchanged":True,
  "actual_git_parent_checked_by_this_reader":False,"whole_node_qualified":False}

def current_binding(root=ROOT):
 info,h,roles=_context(root)
 retained=_retained_joint17(info,h)
 directory=names_consumer_binding(root)
 components={kind:_independent_pure_binding(root,kind) for kind in PURE_HELPERS}
 for proof in (directory,*components.values()):
  for name,pin in proof["sources"].items():
   raw,observed=h.actual(name,pin)
   require(stat.S_IMODE(observed[2])==proof["source_modes"][name],"independent source proof mode differs: "+name)
 census=h.module(CENSUS)
 require(tuple(census.GENERATED)==tuple(GENERATED),"combined generated metadata roster differs")
 historical_path="hia/platform/node_init_schema_validation_v1/install_publication.py"
 historical_pin=_literal_constant(h,PREFIX+"install_publication.py","SUPPORT_PINS")[historical_path]
 h.actual(historical_path,historical_pin)
 historical=h.module(historical_path)
 mandatory=tuple(sorted(set(historical.REQUIRED_CALLERS+historical.NATIVE_SOURCES
  +historical.SUPPORT_SOURCES+historical.TOOLING_SOURCES)))
 directory_path="hia/platform/node_directory_sync_v1/static_build.py"
 directory_pin=_literal_constant(h,PREFIX+"install_publication.py","SUPPORT_PINS")[directory_path]
 h.actual(directory_path,directory_pin)
 directory_builder=h.module(directory_path)
 qualification=h.module(PREFIX+"qualification_common.py")
 qualification_inputs=tuple(sorted(set(qualification.CALLERS)|set(qualification.RUNNER_PATHS)))
 require(not set(qualification_inputs).intersection(GENERATED),
  "qualification input roster contains generated Node metadata")
 mandatory=tuple(sorted(set(mandatory+directory_builder.SOURCES+directory_builder.REQUIRED_CALLERS
  +qualification_inputs)))
 for name in mandatory:h.actual(name)
 # Historical harnesses are byte-bound evidence, not extra Node crate roots.
 # Keep the two actual qualification CALLERS outside src/native as code roots;
 # current_elf_host.rs is loaded by Rust #[path], not by include!.
 scope,_=census.retained_functions(Path(root))
 packages=tuple(scope["package_manifests"](Path(root)))
 for manifest in packages:h.actual(manifest.relative_to(root).as_posix())
 package_roots=tuple(manifest.parent for manifest in packages)
 qualification_callers=(census.NODE+"/tests/native_node.rs",
                        census.NODE+"/tests/support/current_elf_host.rs")
 for name in qualification_callers:h.actual(name)
 retained_inputs=tuple(sorted(h.observed))
 rust_inputs={name for name in retained_inputs if name.endswith(".rs")
  and any((Path(root)/name).is_relative_to(package) for package in package_roots)}
 require(set(qualification_callers)<=rust_inputs,"actual Node qualification code root is outside its Cargo package")
 requested=sorted(set(info["required_callers"])|rust_inputs)
 names=census.caller_sources(Path(root),requested,bound_inputs=retained_inputs)
 require(not set(names).intersection(GENERATED),"combined generated metadata entered caller inputs")
 before={name:h.actual(name) for name in names}
 require(set(h.observed)<=set(before),"combined census omitted a source-history input")
 require(census.caller_sources(Path(root),requested,bound_inputs=retained_inputs)==names,"combined actual source inventory changed")
 h.check();chains={}
 for role,name in (("store_chain",STORE),("library_chain",LIBRARY)):
  prior,_=h.at(name,"retained_joint17")
  chains[role]={"current":identity(before[name][0]),"retained_joint17":identity(prior),
   "retained_joint17_is_git_parent":False,"source_history":h.evidence()["verified_inverses"],
   "complete_source_inverse_verified":True}
 return {"schema":"trnm.fixed4fa.merged-source-binding.v1",
  "sources":{name:identity(value[0]) for name,value in before.items()},
  "source_modes":{name:stat.S_IMODE(value[1][2]) for name,value in before.items()},
  **chains,"original_tests":ORIGINAL_TESTS,"actual_parent":_actual_parent(info),
  "parent_roles":{"path":ROLES,"identity":info["parent_roles"]},
  "parent_source_git_entries":info["parent_source_git_entries"],
  "historical_projection":retained,"directory_names29_source_binding":directory,
  "db_metadata_source_transition":components["database_metadata"],
  "owner_metadata_source_transition":components["owner_metadata"],
  "path_primitives_source_transition":components["path_primitives"],
  "existing_owner_source_transition":components["existing_owner"],
  "existing_io_source_transition":components["existing_io"],
  "source_interval_unchanged":True,"fresh_qualification_claimed":False,
  "whole_node_qualified":False,"production_activation":False}

def parent_git_entries_before_census(binding):
 require(binding["schema"]=="trnm.fixed4fa.pre-census-parent-binding.v1"
  and binding["actual_parent"]["commit"]==BASE_COMMIT and binding["source_interval_unchanged"] is True,
  "fixed4fa pre-census source-parent binding differs")
 return binding["parent_source_git_entries"]

def parent_git_entries(binding):
 require(binding["schema"]=="trnm.fixed4fa.merged-source-binding.v1"
  and binding["actual_parent"]["commit"]==BASE_COMMIT and binding["source_interval_unchanged"] is True,
  "fixed4fa source-parent binding differs")
 return binding["parent_source_git_entries"]

def published_sources(root=ROOT):
 return pre_census_parent_binding(root)["parent_source_git_entries"]

def historical_projection(root=ROOT):
 info,h,_=_context(root)
 return _retained_joint17(info,h)
