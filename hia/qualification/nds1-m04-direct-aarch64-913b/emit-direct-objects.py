from pathlib import Path
import hashlib,importlib.util,json,os,platform,sys,traceback
UP=Path(sys.argv[1]);CHAIN=Path(sys.argv[2]);OUT=Path(sys.argv[3]);TARGET="aarch64-unknown-linux-gnu"
def need(ok,msg):
 if not ok:raise ValueError(msg)
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def write(p,b):
 with p.open("xb") as f:f.write(b)
 return {"path":str(p),"identity":ident(b)}
def jb(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
events=[]
def no_external(event,args):
 if event in ("subprocess.Popen","os.system","os.posix_spawn","os.exec","os.fork","os.forkpty","os.spawn"):
  events.append(event);raise RuntimeError("external execution is forbidden during direct HIA object construction")
sys.addaudithook(no_external)
try:
 sys.path.insert(0,str(UP));import hepta
 need(Path(hepta.__file__).resolve()==UP/"hepta/__init__.py","upstream package differs")
 from hepta.hia_agent_assembly import assemble_program
 from hepta.hia_core_api import build_core
 from hepta.object_symbols import inspect_object_symbols
 helper_path=CHAIN/"hia/tools/toolchain.py";helper_raw=helper_path.read_bytes();need(ident(helper_raw)=={"bytes":14370,"sha256":"c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"},"original pure composition helper differs")
 spec=importlib.util.spec_from_file_location("_original_chain_composition",helper_path);helper=importlib.util.module_from_spec(spec);sys.modules[spec.name]=helper;exec(compile(helper_raw,str(helper_path),"exec"),helper.__dict__)
 lock=(CHAIN/"hia/toolchain.lock.json").read_bytes();need(ident(lock)=={"bytes":221,"sha256":"8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"},"original stock toolchain lock changed")
 selected={"nds1":("hia/platform/node_directory_sync_v1/step.hepta","ebe18e37e12aa396cb22ec0a437adab9b6dd0791991c9cb0b6dd921b2969b518","d025b50101e390eb7807e7a66c07227c82271c1e13ca6556a6caa1c11b631d77"),"m04":("hia/platform/tcp_frame_io_v1/step.hepta","4473adf01143b4bbb620631bad8db669369e5821e4a74b8b26ea8976d134510a",None)}
 builds={}
 for role,(rel,want,composed_sha) in selected.items():
  source=CHAIN/rel;need(hashlib.sha256(source.read_bytes()).hexdigest()==want,"original HIA source differs")
  folder=OUT/role;folder.mkdir(mode=0o700);composed,inputs=helper.compose_source(source)
  if composed_sha is not None:need(hashlib.sha256(composed).hexdigest()==composed_sha,"original composed HIA text differs")
  input_rows={}
  for p,b in inputs:need(p.read_bytes()==b,"composition input changed");input_rows[p.relative_to(CHAIN).as_posix()]=ident(b)
  checked=assemble_program(composed);value=checked.as_dict();need(value["schema"]=="hepta.hia.program.v8","actual Core schema differs")
  entry=next(f for f in value["functions"] if f["name"]=="f0");need([p["type"] for p in entry["params"]]==["readbuf","mutbuf","mutbuf"] and entry["returns"]==["u32"],"borrowed f0 contract differs")
  composed_ref=write(folder/"composed.hepta",composed);core_ref=write(folder/"core.json",checked.canonical_bytes)
  receipt=build_core(checked,folder/"program.o",backend="aarch64-direct",target=TARGET,foreign_buffer_exports=(("f0",1<<20),))
  obj=(folder/"program.o").read_bytes();inventory=inspect_object_symbols(obj,"ELF64",183)
  need(receipt["ok"] is True and receipt["status"]=="native_emitted_not_executed" and receipt["target"]==TARGET and receipt["profile"]=="hepta.hia.program.direct-linux-aarch64-borrowed-bytes-main-reference.v1","direct producer receipt differs")
  need(receipt["artifact_sha256"]==hashlib.sha256(obj).hexdigest() and receipt["artifact_bytes"]==len(obj) and "f0" in inventory["defined"] and inventory["undefined"]<=frozenset({"abort","calloc","malloc","free","memset","memcpy","memmove"}),"direct object/ABI differs")
  need(not events,"external execution attempted")
  for p,b in inputs:need(p.read_bytes()==b,"HIA inputs changed during emission")
  for name,digest in receipt["source_identity"].items():need(hashlib.sha256((UP/"hepta"/name).read_bytes()).hexdigest()==digest,"declared upstream source differs")
  rr=write(folder/"producer-receipt.json",jb(receipt));builds[role]={"source":rel,"source_inputs":input_rows,"composed":composed_ref,"core":core_ref,"producer_receipt":rr,"object":{"path":str(folder/"program.o"),"identity":ident(obj)},"exports":sorted(inventory["defined"]),"imports":sorted(inventory["undefined"]),"extra_exports_beyond_f0":sorted(inventory["defined"]-{"f0"}),"source_identity":receipt["source_identity"]}
 need(helper_path.read_bytes()==helper_raw and (CHAIN/"hia/toolchain.lock.json").read_bytes()==lock,"original chain build contract changed")
 result={"schema":"trnm.chain.fresh-direct-aarch64-object-observation.v1","status":"FRESH_DIRECT_AARCH64_OBJECTS_EMITTED_NOT_EXECUTED","compiler_repository":"TrillionniumFoundation/Hepta","compiler_revision":"62649f3b05e84ef1309837de52958ca6df8fb923","compiler_tree":"189b18b3532ac745743e4deed2d560ec10250f27","chain_commit":"2d4f58eb8d7b3955b49abc4e2f4a9dfba86d4083","chain_tree":"d101d8e8a49672f47d7e534e6702d16af057ec23","host_system":platform.system(),"host_machine":platform.machine(),"python":sys.version,"target":TARGET,"explicit_backend":"aarch64-direct","builds":builds,"external_execution_attempts":events,"target_programs_executed":False,"fresh_hia_compilation":True,"stock_toolchain_contract_changed":False,"self_hosted_compiler":False,"whole_chain_native":False,"research_targets":[]}
 ref=write(OUT/"result.json",jb(result));print(json.dumps({"status":result["status"],"result":ref,"objects":{k:v["object"] for k,v in builds.items()},"exports":{k:v["exports"] for k,v in builds.items()}},sort_keys=True))
except BaseException as e:
 write(OUT/"failure.json",jb({"error":repr(e),"traceback":traceback.format_exc(),"external_execution_attempts":events,"products_executed":False}));raise
