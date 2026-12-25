#!/usr/bin/env python3
"""Regenerate the two retained x64 archives against the published clock caller.

Run as a module with explicit fixed compiler/toolchain paths and a fresh external
output. The original v5 producers, object gates and historical readers remain
unchanged. Only the exact 57c main-to-425d inverse is added before the clock
reader's direct shell.inverse call; current manifests bind physical sources.
This entry produces evidence and metadata externally and never installs them.
"""
from pathlib import Path
from types import SimpleNamespace
import argparse,hashlib,json,os,platform,stat,sys,traceback
sys.dont_write_bytecode=True
from hia.platform.worker_decisions_aarch64_v1 import source_history as history
from hia.platform.worker_profiles_successor_v5 import decisions_producer,clock_producer
from hia.tools import toolchain
ROOT=Path(__file__).resolve().parents[3]
SELF="hia/platform/worker_decisions_aarch64_v1/legacy_rebind.py"
HISTORY="hia/platform/worker_decisions_aarch64_v1/source_history.py"
HISTORY_PIN={"bytes":11169,"sha256":"80f2b5ae576dd9255f4a0b65829f22a93bf1c141d56f51fc1e1f1a7934b578ca"}
PRODUCERS=(("decisions",decisions_producer),("clock",clock_producer))
COMPILER={"bytes":673903,"sha256":"87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
NATIVE="trillionnium/crates/trnm-worker-task-state-boundary/native/"
def need(value,message):
 if not value:raise ValueError(message)
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read(path):
 path=Path(path);before=path.lstat()
 need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(before.st_mode) and before.st_nlink==1,"independent canonical legacy source")
 raw=path.read_bytes();need(history.frame(path.lstat())==history.frame(before),"legacy input changed during read")
 return raw,stat.S_IMODE(before.st_mode)
def source_pin(name):
 raw,mode=read(ROOT/name);need(mode in (0o600,0o644,0o755) and (name not in (SELF,HISTORY) or mode==0o644),"legacy source mode differs: "+name);return identity(raw)
def ref(path):
 raw,mode=read(path);return {"path":str(path),"identity":identity(raw),"mode":mode}
def save(path,value):
 path=Path(path);raw=(json.dumps(value,indent=2,sort_keys=True)+"\n").encode()
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 path.chmod(0o600);need(read(path)[0]==raw,"legacy evidence readback differs");return ref(path)
def historical_call(callback):
 need(Path(history.__file__).resolve()==ROOT/HISTORY and source_pin(HISTORY)==HISTORY_PIN,"fixed complete source-history implementation")
 need(source_pin(history.READER)==history.READER_PIN,"unchanged original shell reader")
 current,mode=history.current_file(ROOT/history.MAIN);parent=history.recover_main(current);need(mode==0o644,"published current main mode")
 journal_raw,journal_mode=history.current_file(ROOT/history.journal.JOURNAL_PATH)
 need(journal_mode==0o644 and identity(journal_raw)==history.JOURNAL_CURRENT,"exact published current V6 journal")
 original_inverse=history.shell.inverse;original_read=history.shell.read_regular;original_journal=history.journal.read_exact_source
 path_read_bytes,path_read_text=Path.read_bytes,Path.read_text
 observed={};main_reads=[];direct=[]
 for module,pin in history.JOURNAL_READERS:
  name=module.READER_PATH;need(Path(module.__file__).resolve()==ROOT/name and source_pin(name)==pin,"unchanged original journal reader")
  observed[name]=pin
 journal_before=history.joint.original_journal_binding(ROOT)
 need(journal_before["input"]=={"path":history.journal.JOURNAL_PATH,**history.JOURNAL_CURRENT} and journal_before["complete_new_to_previous_to_original_source_inverses"] is True,"complete original V6 inverse chain")
 def read_regular(path):
  path=Path(path);state=path.lstat();body=original_read(path);need(history.frame(path.lstat())==history.frame(state),"original shell reader input interval")
  if path.is_relative_to(ROOT):
   name=path.relative_to(ROOT).as_posix();pin=identity(body);need(name not in observed or observed[name]==pin,"original shell physical input changed");observed[name]=pin
  if path==ROOT/history.MAIN:
   need(body==current,"physical published current main changed");previous=history.recover_main(body);need(previous==parent,"complete current main inverse differs");main_reads.append(identity(body));return previous
  return body
 def inverse(name,raw):
  if name==history.MAIN and identity(raw)==history.CURRENT:
   need(raw==current and history.current_file(ROOT/history.MAIN)==(current,mode),"direct inverse must consume actual published main")
   previous=history.recover_main(raw);answer=original_inverse(name,previous)
   direct.append({"input":identity(raw),"clock_inverse":identity(previous),"retained_shell_inverse":identity(answer),"complete_clock_roundtrip_checked":True})
   return answer
  return original_inverse(name,raw)
 history.shell.read_regular=read_regular;history.shell.inverse=inverse
 try:result=callback()
 finally:
  history.shell.read_regular=original_read;history.shell.inverse=original_inverse
  need(history.journal.read_exact_source is original_journal and Path.read_bytes is path_read_bytes and Path.read_text is path_read_text,"unrelated journal or global file readers changed")
 need(len(main_reads)>=2 and result[history.MAIN]==history.CURRENT,"original shell capture and current physical main binding")
 need(result[history.journal.JOURNAL_PATH]==history.JOURNAL_CURRENT,"original V6 source map must bind physical current journal")
 need(history.current_file(ROOT/history.MAIN)==(current,mode) and history.current_file(ROOT/history.journal.JOURNAL_PATH)==(journal_raw,journal_mode),"complete physical main/journal interval")
 need(history.joint.original_journal_binding(ROOT)==journal_before,"complete original V6 inverse interval")
 result=dict(result)
 for name,pin in observed.items():
  need(source_pin(name)==pin and (name not in result or result[name]==pin),"historical reader and actual source map disagree");result[name]=pin
 need(all(source_pin(name)==pin for name,pin in result.items()),"complete source map must bind physical bytes")
 proof={"current_main":history.CURRENT,"retained_main":history.PARENT,"inverse_spans":[{"current_hex":a.hex(),"retained_hex":b.hex()} for a,b in history.SPANS],"complete_clock_inverse_and_forward_equal":True,"main_reader_calls":len(main_reads),"direct_clock_inverse_calls":direct,"original_v6_binding":journal_before,"physical_reader_inputs":observed,"original_v3_specific_map_collector_invoked":False,"journal_reader_unchanged":True,"both_original_shell_hooks_restored":True,"global_Path_methods_changed":False}
 return dict(sorted(result.items())),proof
def add_entry_sources(current):
 result=dict(current)
 for name in (SELF,HISTORY):
  pin=source_pin(name);need(name not in result or result[name]==pin,"legacy entry source collision");result[name]=pin
 forbidden={NATIVE+"current_profiles_v5/"+name for _,producer in PRODUCERS for name in producer.PUBLICATION}
 need(not set(result)&forbidden,"generated current metadata cannot bind itself")
 return dict(sorted(result.items()))
def captured_map(producer):
 need(producer.ROOT==ROOT,"original v5 producer belongs to another source root")
 current,proof=historical_call(producer.source_map)
 return add_entry_sources(current),proof
def validate_component(name,producer,directory,sources):
 paths=[directory/value for value in producer.PUBLICATION]
 raw,binding,encoded=[read(path)[0] for path in paths]
 manifest=json.loads(raw)
 old_paths=[ROOT/NATIVE/"current_profiles_v5"/value for value in producer.PUBLICATION]
 old_raw,old_binding,old_encoded=[read(path)[0] for path in old_paths];prior=json.loads(old_raw)
 need(manifest["sources"]==sources,"actual generated binding source map differs")
 need(encoded==old_encoded,"actual rebuilt archive bytes differ from the published carrier")
 need(identity(bytes.fromhex(encoded.decode()))==manifest["archive"]==prior["archive"],"actual archive manifest identity differs")
 need(('"' + identity(raw)["sha256"] + '"').encode() in binding,"typed build manifest hash differs")
 need(('"' + manifest["archive"]["sha256"] + '"').encode() in binding,"typed build archive hash differs")
 for key in ("objects","members","original_object","renamed_object","code"):
  if key in prior:need(manifest.get(key)==prior[key],"actual native member identity differs")
 need(manifest["backend"]=="selfhost" and manifest["self_hosted"] is True and manifest["fallback_used"] is False,"actual static backend differs")
 need(manifest["compiler_sha256"]==COMPILER["sha256"]==producer.COMPILER and manifest["toolchain_commit"]==producer.TOOLCHAIN and manifest["target"]=="x86_64-unknown-linux-gnu","fixed original compiler and target")
 for path,pin in sources.items():
  token=(json.dumps(path)+", "+str(pin["bytes"])+', "'+pin["sha256"]+'"').encode()
  need(token in binding,"complete typed source map row missing: "+path)
 need(len(manifest["objects"])==(30 if name=="decisions" else 2),"complete original object roster")
 original=json.loads(read(directory/"result.json")[0])
 need(original["status"]=="EMITTED_NOT_EXECUTED" and original["source_unchanged"] is True and original["manifest"]==manifest,"unaltered original producer result")
 for path,data in zip(paths,(raw,binding,encoded)):need(read(path)[0]==data,"generated metadata interval")
 for path,data in zip(old_paths,(old_raw,old_binding,old_encoded)):need(read(path)[0]==data,"retained metadata interval")
 return {"result":ref(directory/"result.json"),"generated":{path.name:ref(path) for path in paths},"retained":{path.name:ref(path) for path in old_paths},"archive":manifest["archive"],"original_objects_identical":True,"original_archive_hex_byte_identical":True,"source_count":len(sources)}
def build_component(name,producer,output,before,report):
 original_map=producer.source_map;directory=output/name
 def current_map():
  actual=dict(original_map())
  for path in before:
   if path not in actual:actual[path]=source_pin(path)
  actual=dict(sorted(actual.items()));need(actual==before,"complete original v5 source map or added entry source changed")
  return actual
 def action():
  actual=producer.build(directory);need(actual==directory,"original producer output differs")
  return current_map()
 producer.source_map=current_map
 try:after,proof=historical_call(action)
 finally:producer.source_map=original_map
 need(producer.source_map is original_map and add_entry_sources(after)==before,"complete original v5 source interval or hook restoration")
 report["build_source_history"]=save(output/(name+"-build-source-history.json"),proof)
 report.update(validate_component(name,producer,directory,before))
 need(all(source_pin(path)==pin for path,pin in before.items()),"complete current metadata source interval")
 return report
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument("--output",type=Path,required=True);parser.add_argument("--compiler",type=Path,required=True);parser.add_argument("--toolchain-root",type=Path,required=True)
 parser.add_argument("--sources-only",action="store_true");args=parser.parse_args()
 output=args.output.absolute();compiler=args.compiler.absolute();compiler_root=args.toolchain_root.absolute()
 need(platform.system()=="Linux" and platform.machine()=="x86_64","native retained Linux x86-64 producer required")
 need(ROOT.resolve()==ROOT and Path(__file__).resolve()==ROOT/SELF,"canonical current legacy entry")
 need(output.resolve()==output and not output.exists() and not output.is_relative_to(ROOT),"fresh canonical output outside source")
 need(compiler_root.resolve()==compiler_root and compiler_root.is_dir(),"explicit canonical existing pinned toolchain")
 need(identity(read(compiler)[0])==COMPILER,"actual fixed original selfhost compiler")
 os.umask(0o022);output.mkdir(mode=0o700)
 names=("HIA_TOOLCHAIN_ROOT","HIA_NATIVE_COMPILER","HIA_NATIVE_COMPILER_SHA256");previous={name:os.environ.get(name) for name in names}
 report={"schema":"trnm.worker-retained-x64-current-source-rebind.v1","status":"FAIL","source_root":str(ROOT),"entry":ref(ROOT/SELF),"source_history_implementation":ref(ROOT/HISTORY),"compiler":ref(compiler),"components":{},"ordinary_worker_executed":False,"whole_worker_qualified":False,"research_targets":[]}
 try:
  os.environ["HIA_TOOLCHAIN_ROOT"]=str(compiler_root);os.environ["HIA_NATIVE_COMPILER"]=str(compiler);os.environ["HIA_NATIVE_COMPILER_SHA256"]=COMPILER["sha256"]
  toolchain.pinned_toolchain()
  for name,producer in PRODUCERS:
   before,proof=captured_map(producer)
   if name=="clock":need(bool(proof["direct_clock_inverse_calls"]),"actual retained clock direct inverse must be observed")
   row={"sources":save(output/(name+"-sources.json"),before),"source_history":save(output/(name+"-source-history.json"),proof)}
   report["components"][name]=row
   if not args.sources_only:build_component(name,producer,output,before,row)
  report["compiler_unchanged"]=identity(read(compiler)[0])==COMPILER
  need(report["compiler_unchanged"],"fixed original compiler interval")
  report["status"]="CURRENT_V5_PHYSICAL_SOURCES_BOUND_NOT_EMITTED" if args.sources_only else "TWO_RETAINED_X64_ARCHIVES_IDENTICAL_FRESH_METADATA_NOT_WORKER_QUALIFIED"
 except BaseException as error:
  report["error"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
 finally:
  for name,value in previous.items():
   if value is None:os.environ.pop(name,None)
   else:os.environ[name]=value
  result=save(output/"result.json",report)
  print(json.dumps({"status":report["status"],"result":result,"error":report.get("error")},sort_keys=True),flush=True)
 raise SystemExit(1 if report["status"]=="FAIL" else 0)
if __name__=="__main__":main()
