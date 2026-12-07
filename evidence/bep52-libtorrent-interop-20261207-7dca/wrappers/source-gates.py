import hashlib,json,pathlib,re,subprocess,time
root=pathlib.Path("/home/qq/chain-closure-7dcacf/bt-interop")
out=root/"trillionnium/target/bt-interop-observations"
source=json.loads((out/"implementation-interop-v1.json").read_text())["source"]
commands=[
 ("review-preflight",["bash","scripts/project-preflight.sh"]),
 ("current-source-after-rebind",["python3","scripts/ci/pq_corpus_current_v2.py","--root",str(root)]),
 ("inventory-after-refresh",["python3","scripts/refresh_distributed_source_inventory.py","--check"]),
 ("negative-git-source",["python3","-m","unittest","discover","-s","scripts/ci","-p","test_ci_source_integrity.py","-v"]),
 ("negative-current-source",["python3","-m","unittest","discover","-s","scripts/ci","-p","test_pq_corpus_current_v2.py","-v"]),
 ("negative-frozen-source",["python3","-m","unittest","discover","-s","scripts/ci","-p","test_pq_research_integration.py","-v"]),
 ("post-inventory-fmt",["/home/qq/.cargo/bin/cargo","+1.95.0","fmt","--manifest-path","trillionnium/Cargo.toml","--all","--check"]),
 ("source-diff-check",["git","diff","--check"]),
]
records=[]
for label,argv in commands:
 start=time.time();clock=time.monotonic();r=subprocess.run(argv,cwd=root,capture_output=True,timeout=240)
 (out/(label+".stdout.log")).write_bytes(r.stdout);(out/(label+".stderr.log")).write_bytes(r.stderr)
 text=r.stdout.decode(errors="replace")+"\n"+r.stderr.decode(errors="replace")
 row={"label":label,"argv":argv,"start_unix_seconds":start,"end_unix_seconds":time.time(),"elapsed_seconds":time.monotonic()-clock,"exit_code":r.returncode,"stdout_sha256":hashlib.sha256(r.stdout).hexdigest(),"stderr_sha256":hashlib.sha256(r.stderr).hexdigest(),"unittest_summary":re.findall(r"Ran \d+ tests? in [^\n]+|\bOK\b|FAILED[^\n]*",text)}
 records.append(row);(out/"review-gates.json").write_text(json.dumps(records,indent=2,sort_keys=True)+"\n");print(json.dumps(row),flush=True)
 if r.returncode:raise SystemExit(r.returncode)
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==sha for p,sha in source.items())
print(json.dumps({"all_gates_passed":True,"gates":len(records),"tested_source_files":len(source),"source_unchanged":True}),flush=True)
