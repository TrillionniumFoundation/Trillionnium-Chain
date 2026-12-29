from pathlib import Path
import hashlib,json,os,shutil,subprocess
prefix=Path("/home/alex/chain-hia-worker-children-source-849732")
root=Path(str(prefix)+"-recovery-source-r1");base=Path("/home/alex/chain-hia-bench-849732-source-r1")
env=dict(os.environ,GIT_OPTIONAL_LOCKS="0",GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0",PYTHONDONTWRITEBYTECODE="1")
def git(where,*args,input=None):
 return subprocess.run(["git",*args],cwd=where,env=env,input=input,check=True,capture_output=True,timeout=120).stdout
subprocess.run(["bash","scripts/project-preflight.sh"],cwd=root,env=env,check=True,timeout=120)
want_head="c27883a1f33f76c5dfde82d4743d051f853a0f67";want_tree="42bd9e0f56f2ca832bf68b1794f1e4f9a5a28e50"
assert git(base,"rev-parse","HEAD").decode().strip()==git(root,"rev-parse","HEAD").decode().strip()==want_head

def exact_index_tree():
 raw=git(root,"ls-files","--stage","-z")
 actual=[]
 for item in raw.split(b"\0"):
  if item:
   meta,name=item.split(b"\t",1);mode,oid,stage=meta.split()
   assert stage==b"0";actual.append((name,mode,oid))
 expected=[]
 for item in git(root,"ls-tree","-r","-z","HEAD").split(b"\0"):
  if item:
   meta,name=item.split(b"\t",1);mode,kind,oid=meta.split();expected.append((name,mode,oid))
 assert sorted(actual)==sorted(expected)
 assert git(root,"rev-parse","HEAD^{tree}").decode().strip()==want_tree
 return hashlib.sha256(raw).hexdigest()

index_entries_sha256=exact_index_tree()
diagnosis=json.loads(Path(str(prefix)+"-sparse-diagnosis-r1.json").read_bytes())
flags={x[2:].decode():x[:1].decode() for x in git(base,"ls-files","-t","-z").split(b"\0") if x}
index={}
for x in git(base,"ls-files","--stage","-z").split(b"\0"):
 if x:
  meta,name=x.split(b"\t",1);mode,oid,stage=meta.decode().split();assert stage=="0";index[name.decode()]={"mode":mode,"git_blob":oid}
inherited=[x for x in diagnosis["all_missing"] if x["inherited_source_flag"]=="S"]
needed=diagnosis["missing_not_inherited_sparse"]
for row in diagnosis["all_missing"]:
 assert flags[row["path"]]==row["inherited_source_flag"] and index[row["path"]]=={k:row[k] for k in ("mode","git_blob")}
assert len(inherited)==48389 and len(needed)==489
restored=[];unknown=[]
def put(row,raw):
 assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"]
 target=root/row["path"];assert not target.exists() and not target.is_symlink();target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);target.chmod(0o755 if row["mode"]=="100755" else 0o644)
 restored.append({"path":row["path"],"git_blob":row["git_blob"],"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"mode":row["mode"]})
for row in needed:
 path=base/row["path"]
 if path.is_file() and path.resolve()==path:
  raw=path.read_bytes()
  if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"]:
   put(row,raw);continue
 q=subprocess.run(["git","cat-file","blob",row["git_blob"]],cwd=root,env=env,capture_output=True,timeout=30)
 if q.returncode==0:put(row,q.stdout)
 else:unknown.append(row)
if unknown:
 git(root,"-c","fetch.negotiationAlgorithm=noop","fetch","--no-tags","--no-write-fetch-head","--filter=blob:none","origin","--stdin",input=("\n".join(x["git_blob"] for x in unknown)+"\n").encode())
 for row in unknown:put(row,git(root,"cat-file","blob",row["git_blob"]))
backup=Path(str(prefix)+"-index-before-inherited-sparse-r2")
shutil.copyfile(root/".git/index",backup)
before_index_entries_sha256=index_entries_sha256
git(root,"update-index","--skip-worktree","-z","--stdin",input=b"".join(x["path"].encode()+b"\0" for x in inherited))
index_entries_sha256=exact_index_tree()
actual={x[2:].decode():x[:1].decode() for x in git(root,"ls-files","-t","-z").split(b"\0") if x}
assert index_entries_sha256==before_index_entries_sha256
assert all(actual[x["path"]]=="S" and not (root/x["path"]).exists() for x in inherited)
assert all((root/x["path"]).is_file() and actual[x["path"]]!="S" for x in needed)
result={"schema":"trnm.private-checkout-inherited-sparse-restoration.v1","head":want_head,"index_tree_before":want_tree,"index_tree_after":want_tree,"inherited_sparse_source":str(base),"inherited_sparse_count":len(inherited),"new_sparse_exclusions":0,"index_entries_sha256":index_entries_sha256,"restored_original_non_sparse_count":len(restored),"files":restored,"backup":{"path":str(backup),"sha256":hashlib.sha256(backup.read_bytes()).hexdigest()},"source_or_test_code_changed":False,"other_checkouts_changed":False}
Path(str(prefix)+"-sparse-restoration-r2.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n");print(json.dumps({k:v for k,v in result.items() if k!="files"},sort_keys=True))
