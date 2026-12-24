import hashlib,json,os,pathlib,subprocess,sys,tarfile,time
bundle=pathlib.Path("/tmp/chain-exposure-d01ae8c518bc-source.tar.gz")
assert hashlib.sha256(bundle.read_bytes()).hexdigest()=="9126ddae33aa5597866db0e6b52b76c898fb8bc01539b8d70dd186da82c32110", "bundle identity differs"
binary=pathlib.Path("/tmp/hepta-chain-owner-20261219-5f90a61e/trnm-external-node-checkpoint-v2")
expected_binary="e8fd925bb8a71ff0c5d37e78f606bff8b55157fc7ffe7feda19e7405f1a9ea14"
assert binary.is_file(), "original native binary missing"
assert hashlib.sha256(binary.read_bytes()).hexdigest()==expected_binary, "original native binary changed"
root=pathlib.Path("/tmp/chain-exposure-d01ae8c518bc")
root.mkdir(mode=0o700)
sources={"useful_learning_gate.py":"a5392ac05ab1fc64670fa8b9b017953b6bd7a5979af8c3ea14a567720851430f","checkpoint_owner.py":"c462cfd5537854ba8b34cd7e826e4cb91b05e0406df5dd61e834870cbc73317d","checkpoint_transport.py":"2466f8da4590e61b32ea077f023f9bc443e06cec3f161776fcd667e31664f743","test_useful_learning_gate.py":"97d1af3f65aadd198a1a43f155e5d14b3cb5f5205c9fe54798c464e5fb81219b","test_checkpoint_owner.py":"12e2b915520c0f557e5f616521e615a85f84af2873b52fae15064c5b68e496d5","test_checkpoint_transport.py":"940608a9e2f076c3f333586031c2381c0c92edcbfc9784655f43c3549c119f78","durable_owner_evidence/run_002/checkpoint_transport.py.source":"54f79e2cf54d424b914dacc81fc08dcd02dc0235930a3fb24ee1d14701bdeb02"}
with tarfile.open(bundle) as archive:
 assert set(archive.getnames())==set(sources), "source roster differs"
 for name,digest in sources.items():
  member=archive.getmember(name)
  assert member.isfile(), "source must be regular"
  data=archive.extractfile(member).read()
  assert hashlib.sha256(data).hexdigest()==digest, "source bytes differ"
  path=root/name
  path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
  with path.open("xb") as stream: stream.write(data)
env=dict(os.environ,TRNM_CHECKPOINT_BIN=str(binary),PYTHONDONTWRITEBYTECODE="1")
command=[sys.executable,"-B","-m","unittest","discover","-s",str(root),"-p","test_*.py","-v"]
start=time.monotonic()
run=subprocess.run(command,env=env,text=True,capture_output=True,timeout=180)
(root/"native-tests.log").write_text(run.stdout+run.stderr)
result={"schema":"trajectory-useful-learning-exposure-v2-validation","source_base":"993b3d1153fbf5150715c324f02a7aef67d61652","python":sys.version,"command":command,"host":"desktop","binary_sha256":expected_binary,"source_sha256":sources,"exit_code":run.returncode,"elapsed_seconds":time.monotonic()-start,"same_source_after":all(hashlib.sha256((root/name).read_bytes()).hexdigest()==digest for name,digest in sources.items()),"native_binary_unchanged":hashlib.sha256(binary.read_bytes()).hexdigest()==expected_binary,"production_activation":False,"old_ledger_migrated":False}
(root/"native-result.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result))
print(run.stdout+run.stderr)
sys.exit(run.returncode)
