import hashlib,json,os,pathlib,re,shutil,subprocess,time
root=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-interop")
previous=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-multi-peer")
out=root/"trillionnium/target/bt-interop-observations"
env=dict(os.environ,PATH="/home/qq/.cargo/bin:"+os.environ["PATH"],CARGO_TARGET_DIR=str(previous/"trillionnium/target/bt-parallel-build"),CARGO_INCREMENTAL="0",CARGO_BUILD_JOBS="2",RUST_TEST_THREADS="1")
records=[]
def run(label,argv,timeout=180):
 start=time.time();clock=time.monotonic()
 result=subprocess.run(argv,cwd=root,env=env,capture_output=True,timeout=timeout)
 (out/(label+".stdout.log")).write_bytes(result.stdout);(out/(label+".stderr.log")).write_bytes(result.stderr)
 row={"label":label,"argv":argv,"start_unix_seconds":start,"end_unix_seconds":time.time(),"elapsed_seconds":time.monotonic()-clock,"exit_code":result.returncode,"stdout_sha256":hashlib.sha256(result.stdout).hexdigest(),"stderr_sha256":hashlib.sha256(result.stderr).hexdigest(),"test_summaries":re.findall(r"test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored",result.stdout.decode(errors="replace"))}
 records.append(row);(out/(label+"-receipt.json")).write_text(json.dumps(row,indent=2)+"\n")
 print(json.dumps(row),flush=True)
 if result.returncode:print(result.stderr.decode(errors="replace")[-5000:],flush=True);raise SystemExit(result.returncode)
 return result
run("attempt05-preflight",["bash","scripts/project-preflight.sh"],30)
prior=json.loads((out/"attempt04-preregistered.json").read_text())
receipt=json.loads((out/"attempt04-receipt.json").read_text())
assert receipt["exit_code"]==0 and receipt["result"]["passed"]
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==sha for p,sha in prior["source"].items())
elf=pathlib.Path(prior["native_elf"]["path"]);frozen_elf=out/"frozen-interop-native-7bc4724f.elf"
assert not frozen_elf.exists()
shutil.copyfile(elf,frozen_elf)
assert hashlib.sha256(frozen_elf.read_bytes()).hexdigest()==prior["native_elf"]["sha256"]
runner=root/"trillionnium/crates/trnm-data-availability/examples/bep52_interop_observer/libtorrent_runner.py"
assert not runner.exists();runner.parent.mkdir()
runner.write_bytes((out/"libtorrent_interop_runner_v2.py").read_bytes())
source={p:sha for p,sha in prior["source"].items() if not p.startswith("trillionnium/target/")}
source[str(runner.relative_to(root))]=hashlib.sha256(runner.read_bytes()).hexdigest()
identity={"base_commit":"dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236","source":source,"cargo_lock_sha256":prior["cargo_lock_sha256"],"frozen_interop_elf":{"path":str(frozen_elf),"bytes":frozen_elf.stat().st_size,"sha256":hashlib.sha256(frozen_elf.read_bytes()).hexdigest()},"runner_bytes_equal_original_tested_v2":True,"scope":"17 Rust sources (16 inherited plus one example) and byte-identical Python observation harness; no production protocol change"}
(out/"implementation-interop-v1.json").write_text(json.dumps(identity,indent=2,sort_keys=True)+"\n")
run("attempt05-metadata",["/home/qq/.cargo/bin/cargo","+1.95.0","metadata","--locked","--offline","--format-version","1","--no-deps","--manifest-path","trillionnium/Cargo.toml"],60)
assert len(json.loads((out/"attempt05-metadata.stdout.log").read_text())["packages"])==26
cargo=["/home/qq/.cargo/bin/cargo","+1.95.0"]
flags=["--locked","--offline","--manifest-path","trillionnium/Cargo.toml","-p","trnm-data-availability"]
run("attempt05-da-all-targets",cargo+["test"]+flags+["--all-targets","--all-features","--","--test-threads=1"],300)
run("attempt05-da-doc",cargo+["test"]+flags+["--doc","--all-features"],90)
run("attempt05-clippy",cargo+["clippy"]+flags+["--all-targets","--all-features","--","-D","warnings"],180)
run("attempt05-fmt",cargo+["fmt","--manifest-path","trillionnium/Cargo.toml","--all","--check"],60)
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==sha for p,sha in source.items())
assert hashlib.sha256((root/"trillionnium/Cargo.lock").read_bytes()).hexdigest()==prior["cargo_lock_sha256"]
perf=previous/"trillionnium/target/bt-parallel-build/release/examples/parallel_throughput_observer"
assert hashlib.sha256(perf.read_bytes()).hexdigest()=="78fffa8b34e0188826ab87fba29d5b75a32dd502beaba8479d11cdd41820d6a4"
assert hashlib.sha256(frozen_elf.read_bytes()).hexdigest()==prior["native_elf"]["sha256"]
summary={"schema":"trnm-bep52-interop-native-validation-v1","records":records,"source":source,"source_unchanged":True,"frozen_interop_elf":identity["frozen_interop_elf"],"frozen_performance_elf_unchanged":True,"cargo_lock_unchanged":True,"workspace_packages":26,"CARGO_INCREMENTAL":"0","requested_cpus":2,"co_tenant_bazel_build_may_run":True,"qualification":"HOLD_NO_GO","production_activation":False}
(out/"attempt05-observation.json").write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")
print(json.dumps({"status":"PASS_NATIVE_COMPONENT","records":len(records),"source_files":len(source),"all_summaries":{r["label"]:r["test_summaries"] for r in records}}),flush=True)
