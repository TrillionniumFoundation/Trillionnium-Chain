from pathlib import Path
import hashlib,importlib.util,json,os,stat,subprocess,tarfile,time
base=Path("/home/qian/chain-hia-c5bb-qualification-r1")
root=base/"four-mode-artifacts-r1"
out=base/"collector-independent-elf-v1"
helper=base/"collector_verify_elf.py"
EXPECTED_HELPER={"bytes":7143,"sha256":"325b799cb35b678054fe7d73fcb939cf4b77a6762d9be5c068b9dcd5b35d99dd"}
EXPECTED_TEXT={"bytes":10347,"sha256":"bbc7d5e32ea7eefb8e0c6960afe457e6c16a400e63810531ae97a7b8682797c6"}
EXPECTED_OBJECT={"bytes":10960,"sha256":"db38071abfad791fa82c54e178f30c6b4a39ae85431c46869d3fa4d8c5b80942"}
def identity(path):
 before=path.lstat();assert stat.S_ISREG(before.st_mode) and before.st_nlink==1
 assert path.resolve(strict=True)==path
 raw=path.read_bytes();after=path.lstat()
 assert (before.st_dev,before.st_ino,before.st_mode,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_mode,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"mode":stat.S_IMODE(after.st_mode)}
def ref(path):return {"path":str(path),**identity(path)}
def expected(path,pin):
 actual=identity(path)
 assert all(actual[k]==v for k,v in pin.items() if k in actual),(str(path),pin,actual)
 return actual
def put(path,value):
 raw=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
 with path.open("xb") as f:f.write(raw)
 assert path.read_bytes()==raw
assert not out.exists();out.mkdir(mode=0o700)
expected(helper,EXPECTED_HELPER);helper_before=identity(helper)
driver=Path(__file__).resolve(strict=True);driver_before=identity(driver)
spec=importlib.util.spec_from_file_location("collector_elf_inspector",helper);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
inputs={};manifests={}
for mode in ("feature-only","collector","all-five"):
 directory=root/mode;manifest=directory/"manifest.json";d=json.loads(manifest.read_text());manifests[mode]=d
 assert d["arm_and_node_publication_pending"] is True
 assert d["source_snapshot_sha256"]=="42037f9e9095c71a8270f8e74eaafe8b1d06a0046f3bad8fe911a91aae5aee5c"
 inputs[str(manifest)]=identity(manifest)
 put(out/(mode+"-input-manifest.json"),d)
 for name in ("unit.elf","worker.elf","collector-step.o"):
  path=directory/name;inputs[str(path)]=expected(path,d["files"][name])
 expected(directory/"collector-step.o",EXPECTED_OBJECT)
put(out/"inputs-before.json",inputs)
commands=[];selected=[];absence=[]
try:
 for mode in ("collector","all-five"):
  for name in ("unit","worker"):
   directory=root/mode;report=out/(mode+"-"+name+"-selected.json")
   argv=["/usr/bin/python3","-B",str(helper),"--object",str(directory/"collector-step.o"),"--executable",str(directory/(name+".elf")),"--consumer-kind","rust-worker","--expected-text-sha256",EXPECTED_TEXT["sha256"],"--output",str(report)]
   start=time.monotonic();p=subprocess.run(argv,capture_output=True,timeout=60)
   stdout=out/(mode+"-"+name+".stdout.raw");stderr=out/(mode+"-"+name+".stderr.raw")
   with stdout.open("xb") as f:f.write(p.stdout)
   with stderr.open("xb") as f:f.write(p.stderr)
   row={"argv":argv,"exit_code":p.returncode,"seconds":time.monotonic()-start,"stdout":ref(stdout),"stderr":ref(stderr)}
   commands.append(row);assert p.returncode==0 and not p.stderr,(argv,p.returncode,p.stderr.decode())
   result=json.loads(report.read_text());assert result==json.loads(p.stdout)
   assert result["status"]=="PASS" and result["complete_hia_text"]==EXPECTED_TEXT
   assert result["exact_occurrences"]==1 and result["worker_bridge_symbol_count"]>0
   assert result["native_execution_inferred"] is False
   selected.append({"mode":mode,"kind":name,"report":ref(report),"executable":result["executable"],"object":result["object"],"worker_bridge_symbol_count":result["worker_bridge_symbol_count"],"complete_hia_text":result["complete_hia_text"]})
 directory=root/"feature-only";obj=module.Elf(directory/"collector-step.o")
 assert obj.h[1]==1 and not any(s["type"] in (4,9) and s["size"] for s in obj.sections)
 assert not any(s["name"] and s["section"]==0 for s in obj.symbols);obj.entry()
 code=obj.text["data"];assert module.identity(code)==EXPECTED_TEXT
 for name in ("unit","worker"):
  exe=module.Elf(directory/(name+".elf"));assert exe.h[1] in (2,3)
  entries=[s for s in exe.symbols if s["section"] and s["name"]==module.SYMBOL]
  bridges=[s["name"] for s in exe.symbols if s["section"] and "trnm_worker_agent" in s["name"] and "native_collector" in s["name"]]
  rust=[s["name"] for s in exe.symbols if s["section"] and (s["name"] in ("rust_eh_personality","rust_begin_unwind") or s["name"].startswith("_RN"))]
  assert rust and any(s["section"] and "trnm_worker_agent" in s["name"] for s in exe.symbols)
  assert not entries and not bridges and exe.text["data"].count(code)==0 and exe.raw.count(code)==0
  assert exe.path.read_bytes()==exe.raw and obj.path.read_bytes()==obj.raw
  result={"schema":"trnm.collector-feature-only-absence.v1","status":"PASS_COLLECTOR_ABSENT","executable":ref(exe.path),"object":ref(obj.path),"complete_hia_text":EXPECTED_TEXT,"defined_collector_entries":entries,"defined_worker_collector_bridges":bridges,"full_hia_text_occurrences_in_text":0,"full_hia_text_occurrences_in_file":0,"rust_symbol_count":len(rust),"native_execution_inferred":False,"whole_worker_qualified":False}
  report=out/("feature-only-"+name+"-absence.json");put(report,result)
  absence.append({"kind":name,"report":ref(report),"executable":result["executable"]})
 after={path:identity(Path(path)) for path in inputs};assert after==inputs
 assert identity(helper)==helper_before and identity(driver)==driver_before
 put(out/"inputs-after.json",after)
 result={"schema":"trnm.collector-independent-native-elf-gates.v1","status":"PASS_SELECTED_BYTES_AND_FEATURE_ABSENCE","host_uname":list(os.uname()),"source_phase":"pre-ARM-and-Node-publication","selected_elf_count":len(selected),"feature_only_absence_elf_count":len(absence),"selected":selected,"feature_only_absence":absence,"commands":commands,"helper":ref(helper),"driver":ref(driver),"inputs_before":ref(out/"inputs-before.json"),"inputs_after":ref(out/"inputs-after.json"),"source_and_artifact_bytes_unchanged":True,"runtime_tests_rerun":False,"cargo_invoked":False,"native_execution_inferred":False,"reuse_requires_exact_final_elf_identity":True,"whole_worker_qualified":False}
 assert len(selected)==4 and len(absence)==2
 put(out/"result.json",result)
 for path in (helper,driver):
  with (out/path.name).open("xb") as f:f.write(path.read_bytes())
 capsule=base/"collector-independent-elf-v1.tar.gz"
 with tarfile.open(capsule,"x:gz") as archive:archive.add(out,arcname=out.name)
 print(json.dumps({"status":result["status"],"result":ref(out/"result.json"),"capsule":ref(capsule),"selected_elf_count":len(selected),"feature_only_absence_elf_count":len(absence),"selected":selected,"feature_only_absence":absence}),flush=True)
except BaseException as e:
 put(out/"failure.json",{"type":type(e).__name__,"message":str(e),"commands":commands})
 raise
