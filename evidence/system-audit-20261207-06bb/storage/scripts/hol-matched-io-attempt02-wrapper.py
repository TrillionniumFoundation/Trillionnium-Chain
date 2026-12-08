import hashlib,json,os,pathlib,platform,subprocess,sys,time
root=pathlib.Path("/home/qian-qi/chain-storage-audit-06bb")
src=root/"source"
plan=json.load(sys.stdin)
plan_path=root/"hol-matched-io-attempt02-plan.json"
assert not plan_path.exists(), "plan path already exists; reconcile prior run"
assert plan["schema"]=="trnm-bep52-matched-io-plan-v2" and plan["expected_observations"]==36
subprocess.run(["bash","scripts/project-preflight.sh"],cwd=src,check=True,timeout=30)
assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=src,text=True).strip()=="dc4bbc311e9aaba73cd3b94fdc100d7fa9de3236"
sha=lambda b:hashlib.sha256(b).hexdigest()
manifest_path=root/"hol-final-source.json"
manifest_raw=manifest_path.read_bytes()
manifest=json.loads(manifest_raw)
assert sha(manifest_raw)=="0894148590f401dc33401003396b9e0a1672fe0ae2604a02e3dd891c3c996eca"
for entry in manifest["files"]:assert sha((src/entry["path"]).read_bytes())==entry["sha256"],entry["path"]
lock=src/"trillionnium/Cargo.lock"
assert sha(lock.read_bytes())=="a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e"
plan_path.write_text(json.dumps(plan,indent=2)+"\n")
snapshot=root/"hol-final-source-snapshot"
assert snapshot.is_dir(), "first run source snapshot retained"
paths={entry["path"] for entry in manifest["files"]}
paths.update(["trillionnium/Cargo.lock","trillionnium/Cargo.toml","rust-toolchain.toml","trillionnium/crates/trnm-data-availability/examples/parallel_throughput_observer/fixture.rs"])
for p in sorted(paths):
    dest=snapshot/p;assert dest.read_bytes()==(src/p).read_bytes(), p
elf=root/"target-native/release/examples/parallel_throughput_observer"
identity={"base":manifest["base"],"source_manifest_sha256":sha(manifest_raw),"executable_sha256":sha(elf.read_bytes()),"cargo_lock_sha256":sha(lock.read_bytes()),"plan_sha256":sha(plan_path.read_bytes()),"host":platform.node(),"platform":platform.platform(),"cpu_quota_percent":200,"memory_max_bytes":8589934592,"TMPDIR":str(root/"tmp"),"qualification":"HOLD_NO_GO","replaces_no_prior_observations":True,"change":"Unix nonblocking setup/data interleaving; new observation schema and operation IDs; all original quotas retained"}
identity_path=root/"hol-matched-io-attempt02-identity.json"
identity_path.write_text(json.dumps(identity,indent=2)+"\n")
argv=[str(elf),"--matched-io-v2"]
clock=time.monotonic_ns();start=time.time()
result=subprocess.run(argv,cwd=src/"trillionnium",capture_output=True,timeout=1100)
elapsed=time.monotonic_ns()-clock
(root/"hol-matched-io-attempt02.stdout.jsonl").write_bytes(result.stdout)
(root/"hol-matched-io-attempt02.stderr.log").write_bytes(result.stderr)
receipt={"command":argv,"exit_code":result.returncode,"start_unix_seconds":start,"elapsed_ns":elapsed,"raw_log_sha256":sha(result.stdout),"stderr_sha256":sha(result.stderr),"identity_sha256":sha(identity_path.read_bytes()),"rows":len(result.stdout.splitlines()),"classification":"local observations only; Unix setup/data interleaving; prior matrices retained separately","prior_wrapper_failure_retained":True,"source_unchanged":all(sha((src/e["path"]).read_bytes())==e["sha256"] for e in manifest["files"]),"binary_unchanged":sha(elf.read_bytes())==identity["executable_sha256"],"lock_unchanged":sha(lock.read_bytes())==identity["cargo_lock_sha256"]}
(root/"hol-matched-io-attempt02-receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
print(json.dumps(receipt),flush=True)
if result.stderr:print(result.stderr.decode(errors="replace")[-4000:],flush=True)
assert receipt["source_unchanged"] and receipt["binary_unchanged"] and receipt["lock_unchanged"]
raise SystemExit(result.returncode)
