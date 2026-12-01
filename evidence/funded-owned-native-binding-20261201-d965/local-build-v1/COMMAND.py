import hashlib,json,os,pathlib,subprocess,time
work=pathlib.Path("/tmp/chain-native-cost-validation-20261201-d965")
out=pathlib.Path("/tmp/chain-native-cost-validation-build-d965-v1")
out.mkdir(mode=0o700)
env=dict(os.environ,CARGO_HOME="/tmp/chain-funded-owned-20261130-d965/native-cargo-home-v1",CARGO_TARGET_DIR=str(out/"target"),CARGO_BUILD_JOBS="2",PYTHONDONTWRITEBYTECODE="1")
env["PATH"]="/home/qian-qi/.cargo/bin:"+env.get("PATH","")
rows=[]
def run(name,cmd,timeout):
 t=time.monotonic_ns()
 with (out/(name+".stdout")).open("xb") as stdout,(out/(name+".stderr")).open("xb") as stderr:
  try:p=subprocess.run(cmd,cwd=work,env=env,stdout=stdout,stderr=stderr,timeout=timeout);code=p.returncode
  except subprocess.TimeoutExpired:code=None
 row=dict(stage=name,command=cmd,returncode=code,wall_ns=time.monotonic_ns()-t)
 for kind in ("stdout","stderr"):
  row[kind+"_sha256"]=hashlib.sha256((out/(name+"."+kind)).read_bytes()).hexdigest()
 rows.append(row);(out/"RESULT.json").write_text(json.dumps(rows,sort_keys=True,indent=2)+"\n")
 print(json.dumps(row,sort_keys=True),flush=True)
 return code
paths=["trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2.rs","trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs","trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/funded_owned_cost.rs"]
if run("format",["/home/qian-qi/.cargo/bin/rustfmt","+1.95.0","--edition","2021","--config","skip_children=true",*paths],60)!=0:raise SystemExit(1)
(out/"SOURCE_SHA256.json").write_text(json.dumps({p:hashlib.sha256((work/p).read_bytes()).hexdigest() for p in paths},sort_keys=True,indent=2)+"\n")
if run("preflight",["/usr/bin/bash","scripts/project-preflight.sh","--audit"],120)!=0:raise SystemExit(1)
if run("build",["/home/qian-qi/.cargo/bin/cargo","+1.95.0","test","--locked","--manifest-path",str(work/"trillionnium/Cargo.toml"),"-p","trnm-pon-node","--test","native_task_operation_v2","--no-run","--message-format=json"],1500)!=0:raise SystemExit(1)
artifacts=[]
for line in (out/"build.stdout").read_text().splitlines():
 try:item=json.loads(line)
 except json.JSONDecodeError:continue
 if item.get("reason")=="compiler-artifact" and item.get("executable") and item.get("target",{}).get("name")=="native_task_operation_v2":artifacts.append(item["executable"])
if len(artifacts)!=1:raise ValueError("exact ELF required")
binary=artifacts[0]
(out/"ELF.json").write_text(json.dumps(dict(path=binary,bytes=pathlib.Path(binary).stat().st_size,sha256=hashlib.sha256(pathlib.Path(binary).read_bytes()).hexdigest()),sort_keys=True)+"\n")
codes=[run("native-controls",[binary,"funded_owned_cost::","--nocapture"],60)]
for i,test in enumerate(["circuit_evaluation::bound_identity_versions_select_exact_request_and_delivery_namespaces","circuit_evaluation::retained_evaluation_reopens_the_same_native_payment_from_copied_stores","circuit_evaluation::retained_historical_a_reopens_the_same_native_payment_from_copied_stores","circuit_evaluation::retained_plain_paired_intake_reopens_the_same_payment_from_copied_stores"]):
 codes.append(run(f"retained-{i}",[binary,test,"--exact","--nocapture"],60))
raise SystemExit(0 if all(c==0 for c in codes) else 1)
