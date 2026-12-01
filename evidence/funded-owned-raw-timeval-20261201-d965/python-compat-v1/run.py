import hashlib,json,os,pathlib,platform,subprocess,time
root=pathlib.Path("/tmp/chain-raw-local-compat-20261201-d965")
out=pathlib.Path("/tmp/chain-raw-local-compat-observation-20261201-d965-v1")
out.mkdir(mode=0o700)
modules=["test_dev_circuit_evaluation","test_dev_intake_evaluation","test_dev_loop_identity","test_dev_runtime_artifacts","test_dev_semantic_receipts","test_dev_evaluation_attempt","test_dev_evaluation_payment"]
paths=sorted((root/"scripts").glob("dev_*.py"))+[root/"scripts"/(name+".py") for name in modules]
pins={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
(out/"SOURCE_SHA256.json").write_text(json.dumps(pins,sort_keys=True,indent=2)+"\n")
command=[os.sys.executable,"-B","-m","unittest","-v",*modules]
start=time.monotonic_ns()
with (out/"stdout").open("xb") as stdout,(out/"stderr").open("xb") as stderr:
    result=subprocess.run(command,cwd=root/"scripts",stdout=stdout,stderr=stderr,timeout=120)
record=dict(command=command,cwd=str(root/"scripts"),returncode=result.returncode,wall_ns=time.monotonic_ns()-start,python=platform.python_version(),kernel=platform.release(),base_head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip(),tracked_source_is_dirty=True,funded_execution_qualified=False,native_payment_qualified=False)
for stream in ("stdout","stderr"):record[stream+"_sha256"]=hashlib.sha256((out/stream).read_bytes()).hexdigest()
(out/"RESULT.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
print(json.dumps(record,sort_keys=True))
print((out/"stderr").read_text())
for p,pin in pins.items():assert hashlib.sha256((root/p).read_bytes()).hexdigest()==pin
raise SystemExit(result.returncode)
