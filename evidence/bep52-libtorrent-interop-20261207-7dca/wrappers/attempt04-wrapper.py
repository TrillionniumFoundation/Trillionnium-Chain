import hashlib,json,os,pathlib,subprocess,time
root=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-interop")
previous=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-multi-peer")
out=root/"trillionnium/target/bt-interop-observations"
prefix=root/"trillionnium/target/bt-interop-modern-tools"
subprocess.run(["bash","scripts/project-preflight.sh"],cwd=root,check=True,timeout=30)
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()=="dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236"
ready=json.loads((prefix/"ready.json").read_text())
assert ready["module_identity"]["version"]=="2.0.13.0"
assert ready["module_elf_sha256"]=="c1c943760fe9becfc41f91a0d5d20fcdda991d1556b87b0deb214b15376a3c22"
runner=out/"libtorrent_interop_runner_v2.py"
prior=json.loads((out/"attempt03-preregistered.json").read_text())
source=prior["source"]
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==sha for p,sha in source.items())
elf=pathlib.Path(prior["native_elf"]["path"])
assert hashlib.sha256(elf.read_bytes()).hexdigest()==prior["native_elf"]["sha256"]
python=pathlib.Path(ready["python"])
module=pathlib.Path(ready["module_identity"]["module"])
assert hashlib.sha256(python.read_bytes()).hexdigest()==ready["python_elf_sha256"]
assert hashlib.sha256(module.read_bytes()).hexdigest()==ready["module_elf_sha256"]
prereg={**prior,"schema":"trnm-libtorrent-native-interop-modern-inputs-v1","third_party_tools":ready,"prior_old_client_result":"2.0.12 source->native and wrong-torrent PASS, native->2.0.12 FAIL; original observations retained","unchanged_native_elf_source_fixture_limits_and_runner":True,"new_components":"unmodified publisher libtorrent 2.0.13 wheel and task-private CPython 3.13.18; no one-variable causal benchmark claim","upstream_fix_references":["https://github.com/arvidn/libtorrent/discussions/8463","https://github.com/arvidn/libtorrent/pull/8231","https://github.com/arvidn/libtorrent/pull/8236"]}
(out/"attempt04-preregistered.json").write_text(json.dumps(prereg,indent=2,sort_keys=True)+"\n")
argv=[str(python),"-s",str(runner),"--native",str(elf),"--output",str(out/"attempt04-interop")]
env=dict(os.environ);env.pop("LD_LIBRARY_PATH",None)
env.update(PYTHONPATH=ready["packages"],PYTHONNOUSERSITE="1",CARGO_INCREMENTAL="0")
start=time.time();clock=time.monotonic()
result=subprocess.run(argv,cwd=root,env=env,capture_output=True,timeout=280)
(out/"attempt04-interop.stdout.log").write_bytes(result.stdout);(out/"attempt04-interop.stderr.log").write_bytes(result.stderr)
receipt={"argv":argv,"start_unix_seconds":start,"end_unix_seconds":time.time(),"elapsed_seconds":time.monotonic()-clock,"exit_code":result.returncode,"stdout_sha256":hashlib.sha256(result.stdout).hexdigest(),"stderr_sha256":hashlib.sha256(result.stderr).hexdigest(),"native_elf_unchanged":hashlib.sha256(elf.read_bytes()).hexdigest()==prior["native_elf"]["sha256"],"source_unchanged":all(hashlib.sha256((root/p).read_bytes()).hexdigest()==sha for p,sha in source.items()),"lock_unchanged":hashlib.sha256((root/"trillionnium/Cargo.lock").read_bytes()).hexdigest()==prior["cargo_lock_sha256"],"python_elf_unchanged":hashlib.sha256(python.read_bytes()).hexdigest()==ready["python_elf_sha256"],"module_elf_unchanged":hashlib.sha256(module.read_bytes()).hexdigest()==ready["module_elf_sha256"]}
path=out/"attempt04-interop/result.json"
if path.exists():receipt["result"]=json.loads(path.read_text())
receipt["artifacts"]=[{"path":str(p.relative_to(out)),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted((out/"attempt04-interop").rglob("*")) if p.is_file()]
(out/"attempt04-receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
print(json.dumps({k:v for k,v in receipt.items() if k!="artifacts"}),flush=True)
if result.stderr:print(result.stderr.decode(errors="replace")[-4000:],flush=True)
assert all(receipt[k] for k in ["source_unchanged","native_elf_unchanged","lock_unchanged","python_elf_unchanged","module_elf_unchanged"])
raise SystemExit(result.returncode)
