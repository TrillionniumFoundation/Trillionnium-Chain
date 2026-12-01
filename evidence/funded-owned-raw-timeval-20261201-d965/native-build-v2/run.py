import hashlib,json,os,pathlib,signal,subprocess,time
work=pathlib.Path("/tmp/chain-raw-owned-cost-20261201-d965")
out=pathlib.Path("/tmp/chain-raw-native-build-20261201-d965-v2")
out.mkdir(mode=0o700)
env=dict(os.environ,CARGO_HOME="/tmp/chain-funded-owned-20261130-d965/native-cargo-home-v1",CARGO_TARGET_DIR="/tmp/chain-raw-native-build-20261201-d965-v1/target",CARGO_BUILD_JOBS="2",PYTHONDONTWRITEBYTECODE="1")
env["PATH"]="/home/qian-qi/.cargo/bin:"+env.get("PATH","")
previous=pathlib.Path("/tmp/chain-raw-native-build-20261201-d965-v1")
previous_elf=json.loads((previous/"ELF.json").read_bytes())
source=pathlib.Path(previous_elf["path"])
saved=previous/"FAILED_CONTROL_NATIVE_TEST_ELF"
with source.open("rb") as original,saved.open("xb") as retained:
 checksum=hashlib.sha256();count=0
 while True:
  block=original.read(1024*1024)
  if not block:break
  retained.write(block);checksum.update(block);count+=len(block)
 retained.flush();os.fsync(retained.fileno())
assert count==previous_elf["bytes"] and checksum.hexdigest()==previous_elf["sha256"]
(previous/"FAILED_ELF_RETENTION.json").write_text(json.dumps(dict(path=str(saved),bytes=count,sha256=checksum.hexdigest(),retained_before_private_target_reuse=True),sort_keys=True)+"\n")
rows=[]
def sha(path):
 h=hashlib.sha256()
 with pathlib.Path(path).open("rb") as stream:
  for block in iter(lambda:stream.read(1024*1024),b""):h.update(block)
 return h.hexdigest()
def run(name,cmd,timeout):
 start=time.monotonic_ns();expired=False
 with (out/(name+".stdout")).open("xb") as stdout,(out/(name+".stderr")).open("xb") as stderr:
  child=subprocess.Popen(cmd,cwd=work,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
  try:code=child.wait(timeout=timeout)
  except subprocess.TimeoutExpired:
   expired=True
   if child.poll() is None:
    os.killpg(child.pid,signal.SIGTERM)
    try:child.wait(timeout=10)
    except subprocess.TimeoutExpired:
     if child.poll() is None:os.killpg(child.pid,signal.SIGKILL)
     child.wait(timeout=10)
   code=child.returncode
 row=dict(stage=name,command=cmd,returncode=code,timed_out=expired,wall_ns=time.monotonic_ns()-start)
 for kind in ("stdout","stderr"):row[kind+"_sha256"]=sha(out/(name+"."+kind))
 rows.append(row);(out/"RESULT.json").write_text(json.dumps(rows,sort_keys=True,indent=2)+"\n")
 print(json.dumps(row,sort_keys=True),flush=True)
 return None if expired else code
paths=["trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2.rs","trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs","trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/funded_owned_cost.rs"]
if run("preflight",["/usr/bin/bash","scripts/project-preflight.sh","--audit"],120)!=0:raise SystemExit(1)
if run("raw-abi",["/usr/bin/python3","-I","-B","evidence/funded-owned-raw-timeval-20261201-d965/run_abi_probe.py",str(out/"raw-abi")],90)!=0:raise SystemExit(1)
if run("format",["/home/qian-qi/.cargo/bin/rustfmt","+1.95.0","--edition","2021","--config","skip_children=true",*paths],60)!=0:raise SystemExit(1)
if run("inventory",["/usr/bin/python3","-B","scripts/refresh_distributed_source_inventory.py"],120)!=0:raise SystemExit(1)
tracked=paths+["scripts/"+p for p in ["dev_circuit_evaluation.py","dev_intake_evaluation.py","dev_loop_identity.py","dev_runtime_artifacts.py","dev_evaluation_payment.py","cell_learning_business_economics.py","cell_adoption_readback.py","dev_funded_owned_evaluation.py","dev_owned_evaluation.py","w1_owned_process_collector_v1.py","dev_owned_wait4_timeval.py"]]+["trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"]
pins={p:sha(work/p) for p in tracked}
(out/"SOURCE_SHA256.json").write_text(json.dumps(pins,sort_keys=True,indent=2)+"\n")
vfs=os.statvfs(out)
(out/"ENVIRONMENT.json").write_text(json.dumps(dict(base_head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=work,text=True).strip(),tracked_source_is_dirty=True,target=env["CARGO_TARGET_DIR"],reused_private_build_cache=True,cargo_home=env["CARGO_HOME"],rust_profile="original-default-test-1.95.0",available_bytes=vfs.f_bavail*vfs.f_frsize,physical_cpu_provenance_authenticated=False),sort_keys=True,indent=2)+"\n")
text=(work/"trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs").read_text()
chunks=out/"inventory-parts";chunks.mkdir()
metadata=[]
for i in range(0,len(text),16000):
 path=chunks/f"part-{i//16000:04d}.txt";path.write_text(text[i:i+16000]);metadata.append(dict(path=str(path),sha256=sha(path)))
(out/"INVENTORY_EXPORT.json").write_text(json.dumps(dict(path="trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs",sha256=pins["trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"],parts=metadata),sort_keys=True,indent=2)+"\n")
if run("build",["/home/qian-qi/.cargo/bin/cargo","+1.95.0","test","--locked","--manifest-path",str(work/"trillionnium/Cargo.toml"),"-p","trnm-pon-node","--test","native_task_operation_v2","--no-run","--message-format=json"],1500)!=0:raise SystemExit(1)
artifacts=[]
for line in (out/"build.stdout").read_text().splitlines():
 try:item=json.loads(line)
 except json.JSONDecodeError:continue
 if item.get("reason")=="compiler-artifact" and item.get("executable") and item.get("target",{}).get("name")=="native_task_operation_v2":artifacts.append(item["executable"])
assert len(artifacts)==1
binary=artifacts[0]
(out/"ELF.json").write_text(json.dumps(dict(path=binary,bytes=pathlib.Path(binary).stat().st_size,sha256=sha(binary)),sort_keys=True)+"\n")
codes=[run("native-controls",[binary,"funded_owned_cost::","--nocapture"],60)]
for i,test in enumerate(["circuit_evaluation::bound_identity_versions_select_exact_request_and_delivery_namespaces","circuit_evaluation::retained_evaluation_reopens_the_same_native_payment_from_copied_stores","circuit_evaluation::retained_historical_a_reopens_the_same_native_payment_from_copied_stores","circuit_evaluation::retained_plain_paired_intake_reopens_the_same_payment_from_copied_stores"]):
 codes.append(run(f"retained-{i}",[binary,test,"--exact","--nocapture"],60))
for name,pin in pins.items():assert sha(work/name)==pin,name
raise SystemExit(0 if all(c==0 for c in codes) else 1)
