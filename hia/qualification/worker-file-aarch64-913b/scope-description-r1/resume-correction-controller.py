from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import copy,gzip,hashlib,json,os,socket,stat,subprocess,sys,tarfile,time,traceback
d=json.load(sys.stdin);P=Path(d["publication_root"]);R=P/"repository";O=P/"scope-description-commit-r2";BASE=d["base"];TREE=d["tree"];BRANCH=d["branch"];REF="refs/heads/"+BRANCH;CANONICAL="refs/heads/feature/chain-hia-native"
M="config/hia-migration-additions-v2.json";C="config/pon/pq-cross-branch-corpus-v1.json";PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md";QREL="hia/qualification/worker-file-aarch64-913b/scope-description-r1";Q=R/QREL
ENV=dict(os.environ,PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",PYTHONDONTWRITEBYTECODE="1",GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0",GH_HOST="github.com",GIT_CONFIG_COUNT="10",GIT_CONFIG_KEY_0="credential.helper",GIT_CONFIG_VALUE_0="",GIT_CONFIG_KEY_1="credential.https://github.com.helper",GIT_CONFIG_VALUE_1="!/opt/homebrew/bin/gh auth git-credential",GIT_CONFIG_KEY_2="core.hooksPath",GIT_CONFIG_VALUE_2=".githooks",GIT_CONFIG_KEY_3="http.lowSpeedLimit",GIT_CONFIG_VALUE_3="1",GIT_CONFIG_KEY_4="http.lowSpeedTime",GIT_CONFIG_VALUE_4="600",GIT_CONFIG_KEY_5="http.version",GIT_CONFIG_VALUE_5="HTTP/1.1",GIT_CONFIG_KEY_6="gc.auto",GIT_CONFIG_VALUE_6="0",GIT_CONFIG_KEY_7="maintenance.auto",GIT_CONFIG_VALUE_7="false",GIT_CONFIG_KEY_8="http.sslVerify",GIT_CONFIG_VALUE_8="true",GIT_CONFIG_KEY_9="http.proxy",GIT_CONFIG_VALUE_9="")
for k in list(ENV):
 if k.startswith("GIT_TRACE") or k in ("GIT_CURL_VERBOSE","GH_DEBUG","GIT_DIR","GIT_COMMON_DIR","GIT_WORK_TREE","GIT_INDEX_FILE","GIT_OBJECT_DIRECTORY","GIT_ALTERNATE_OBJECT_DIRECTORIES"):ENV.pop(k,None)
def need(x,m):
 if not x:raise ValueError(m)
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def jb(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def read(p):
 p=Path(p);a=p.lstat();need(p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1,"canonical independent original: "+str(p))
 b=p.read_bytes();z=p.lstat();need((a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"stable complete input")
 return b,stat.S_IMODE(a.st_mode)
def fixed(r):
 b,m=read(r["path"]);need(ident(b)==r["identity"],"fixed original differs: "+r["path"]);return b
def put(p,b,mode=0o600):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 p.chmod(mode);need(read(p)==(b,mode),"complete readback");return {"path":str(p),"identity":ident(b),"mode":mode}
def save(p,x):return put(p,jb(x))
need(not O.exists() and Q.is_dir(),"fresh resume output and exact pending correction evidence");O.mkdir(mode=0o700);commands=[];commit=None;tree_oid=None;tunnel=None;sshout=None;ssherr=None;published={};push_performed=False
def run(tag,argv,cwd=R,timeout=600):
 argv=list(map(str,argv));v=subprocess.run(argv,cwd=cwd,env=ENV,stdin=subprocess.DEVNULL,capture_output=True,timeout=timeout)
 row={"tag":tag,"argv":argv,"cwd":str(cwd),"returncode":v.returncode,"stdout":put(O/(tag+".stdout.raw"),v.stdout),"stderr":put(O/(tag+".stderr.raw"),v.stderr)}
 commands.append(row);save(O/(tag+".command.json"),row);need(v.returncode==0,"original command failed: "+tag);return v.stdout
def git(tag,args,cwd=R,timeout=600):return run(tag,["/usr/bin/git",*args],cwd,timeout)
def tree_map(raw):
 out={}
 for part in raw.split(b"\0"):
  if part:
   h,n=part.split(b"\t",1);mode,kind,oid=h.decode().split();name=n.decode();need(name not in out,"unique full tree");out[name]={"mode":mode,"kind":kind,"blob":oid}
 return out
def namespace(root):
 names=set()
 for directory,dirs,files in os.walk(root,followlinks=False):
  p=Path(directory)
  if p==root:dirs[:]=[n for n in dirs if n!=".git"]
  for n in dirs:need(not (p/n).is_symlink(),"linked physical source directory")
  for n in files:names.add((p/n).relative_to(root).as_posix())
 return names
def public(name,raw):
 need(len(raw)<=16*1024*1024,"bounded public correction file")
 p=Q/name;put(p,raw,0o644);rel=p.relative_to(R).as_posix();need(rel not in published,"unique evidence path")
 published[rel]={"identity":ident(raw),"blob":blob(raw),"mode":"100644","posix_mode":420}
def remote(tag,ref):
 rows=git(tag,["ls-remote","origin",ref]).decode().splitlines()
 if not rows:return None
 need(len(rows)==1 and rows[0].split()[1]==ref,"exact original remote reference");return rows[0].split()[0]
try:
 save(O/"inputs-original.json",d);put(O/"controller.py",d["control"].encode())
 previous_raw=fixed(d["previous_publication"]);previous=json.loads(previous_raw);outer=json.loads(fixed(d["previous_supervision"]));a=json.loads(fixed(previous["assembly"]));g=json.loads(fixed(a["source_gates"]))
 terminal=json.loads(d["previous_terminal_original_json"])
 need(terminal["state"]=="succeeded" and terminal["exit_code"]==0 and terminal["output_complete"] and terminal["output_durable"] and terminal["job_id"]==d["previous_job_id"]
  and not any(terminal[k] for k in ("cancelled","timed_out","automatic_retry")),"preceding actual File publication terminal")
 need(previous["status"]=="PUSHED_AND_GIT_AND_GITHUB_READBACK_VERIFIED" and outer["status"]=="QUALIFIED_FILE_COMMITTED_PUSHED_AND_REMOTE_VERIFIED"
  and previous["commit"]==outer["commit"]==BASE=="e35bd1144fadea781219cc7e9c228dabd8a01cab" and previous["tree"]==outer["tree"]==TREE=="fbef46786459f50eb9e6ae9dc70c26febb22803d"
  and previous["remote_after"]==BASE and previous["branch"]==BRANCH=="feature/chain-hia-worker-file-arm64-913b" and previous["force_push"] is False,"actual preceding published parent")
 A=P/"scope-description-commit-r1";failure=json.loads(fixed(d["previous_scope_failure"]))
 need(read(A/"controller.py")[0]==d["previous_scope_control"].encode() and failure["error"]=="ValueError('original command failed: original-staged-whitespace')"
  and failure["commit"] is None and failure["tree"] is None and failure["push_performed"] is False,"exact prior failed scope attempt")
 lifecycle=json.loads(read(A/"owned-tunnel-lifecycle.json")[0]);need(lifecycle["closed_by_owning_controller"] is True,"prior owning controller closed its tunnel after failure")
 projection_path=P/"scope-description-projection-r1/result.json";projection_raw=read(projection_path)[0];projection=json.loads(projection_raw);projection_ref={"path":str(projection_path),"identity":ident(projection_raw)}
 need(read(P/"scope-description-projection-r1/control.py")[0]==d["projection_control"].encode() and projection["status"]=="EXACT_SCOPE_DESCRIPTION_AND_EXISTING_SOURCE_PIN_CORRECTION_DEFINED_NOT_APPLIED"
  and projection["original_source_gates"]==a["source_gates"] and projection["current_source_map"]==g["publication_source_map"] and set(projection["changes"])=={M,C},"same exact reviewed source description projection")
 source_rows=json.loads(fixed(a["publication_source_git_identities"]));qualified_rows=json.loads(fixed(a["qualified_source_git_identities"]));all_before=dict(source_rows);all_before.update(a["changed_paths"])
 need(len(all_before)==12783 and len(source_rows)==len(qualified_rows)==10779,"complete original publication source roster")
 S=Path(g["qualified_root"])/"repository";need(namespace(S)==set(qualified_rows),"frozen original source namespace")
 def check(root,item):
  n,w=item;b,m=read(root/n);need(ident(b)==w["identity"] and m==w["posix_mode"] and blob(b)==w["blob"],"complete source identity: "+n);return n
 with ThreadPoolExecutor(max_workers=8) as pool:need(len(list(pool.map(lambda x:check(S,x),qualified_rows.items())))==10779,"complete frozen source")
 need(ident(read(S/".git/index")[0])==g["qualified_repository_index"],"frozen original index")
 frozen_refs=git("frozen-source-refs-before",["show-ref"],S);need(ident(frozen_refs)==g["qualified_repository_refs_identity"],"frozen original refs")
 run("original-preflight-before",["/bin/bash","scripts/project-preflight.sh","--dev"])
 need(git("exact-preceding-commit",["rev-parse","HEAD"]).decode().strip()==BASE and git("exact-preceding-tree",["rev-parse","HEAD^{tree}"]).decode().strip()==TREE and git("exact-branch",["symbolic-ref","HEAD"]).decode().strip()==REF,"exact pending branch parent")
 parent_raw=git("full-actual-parent-tree",["ls-tree","-r","-z","--full-tree",BASE]);parent=tree_map(parent_raw);need(len(parent)==59530,"all original parent entries")
 old_paths={n.decode() for n in read(A/"reviewed-paths.nul")[0].split(b"\0") if n}
 need({M,C}<old_paths and all(n in (M,C) or n.startswith(QREL+"/") for n in old_paths),"closed original reviewed scope delta")
 old_qpaths=old_paths-{M,C};need(namespace(R)==set(all_before)|old_qpaths and namespace(Q)=={n[len(QREL)+1:] for n in old_qpaths},"exact prior pending physical namespace")
 previous_stage=[x for x in failure["commands"] if x["tag"]=="complete-correction-stage"];need(len(previous_stage)==1,"one exact prior complete stage")
 current_stage=git("exact-prior-complete-stage",["ls-files","--stage","-z"]);need(current_stage==fixed(previous_stage[0]["stdout"]),"prior complete stage has not changed")
 put(O/"retained-previous-index",read(R/".git/index")[0])
 old_evidence={}
 for n in sorted(old_qpaths):
  raw,mode=read(R/n);need(n not in parent and len(raw)<=16*1024*1024,"only new bounded original scope evidence")
  old_evidence[n]={"identity":ident(raw),"blob":blob(raw),"mode":"100755" if mode&0o111 else "100644","posix_mode":mode}
 for n,w in all_before.items():
  need(parent[n]=={"mode":w["mode"],"kind":"blob","blob":w["blob"]},"complete source binds actual published parent")
  if n not in (M,C):check(R,(n,w))
 before_map=json.loads(fixed(g["publication_source_map"]));after_map=json.loads(fixed(projection["candidate_source_map"]))
 need(set(before_map)==set(after_map) and [n for n in sorted(before_map) if before_map[n]!=after_map[n]]==[M,C],"exact two already-applied metadata differences")
 mb=fixed(projection["changes"][M]["before"]);ma=fixed(projection["changes"][M]["after"]);cb=fixed(projection["changes"][C]["before"]);ca=fixed(projection["changes"][C]["after"])
 need(read(R/M)[0]==ma and read(R/C)[0]==ca and ident(mb)==source_rows[M]["identity"] and ident(cb)==source_rows[C]["identity"],"exact current metadata and old parent bytes")
 for n,row in projection["changes"].items():
  old=fixed(row["before"]);new=fixed(row["after"]);ot=bytes.fromhex(row["old_token_hex"]);nt=bytes.fromhex(row["new_token_hex"])
  need(old.count(ot)==new.count(nt)==1 and old.replace(ot,nt,1)==new and new.replace(nt,ot,1)==old and read(R/n)==(new,row["mode"]),"exact single token inverse")
 oldmeta=json.loads(mb);expected=copy.deepcopy(oldmeta);rows=[x for x in expected["native_foundations"] if x["id"]==projection["foundation_id"]];need(len(rows)==1,"one original ownership row");rows[0]["scope"]=projection["corrected_scope"]
 need(json.loads(ma)==expected and "Nine published File source files remain byte-identical" in projection["corrected_scope"]
  and "verification.py differs only by one removed final LF byte" in projection["corrected_scope"],"accurate scope and all other metadata fields unchanged")
 oldcorpus=json.loads(cb);ec=copy.deepcopy(oldcorpus);ec["pinned_blobs"][M]=blob(ma);need(json.loads(ca)==ec and oldcorpus["pinned_blobs"][M]==blob(mb) and len(oldcorpus["pinned_blobs"])==3819,"sole existing source pin")
 for n,w in source_rows.items():
  raw,mode=read(R/n);target=after_map[n];need(ident(raw)=={k:target[k] for k in ("bytes","sha256")} and mode==target["mode"],"complete unchanged corrected source map")
 route=json.loads(fixed(d["validated_transport"]));need(route["status"]=="EXISTING_AUTHORIZED_SSH_ROUTE_ORIGINAL_GITHUB_IDENTITY_AND_GIT_PASSED" and route["actual_account"]=="ProfHepta" and route["owned_tunnel_closed"],"proven existing normal route")
 sock=socket.socket();sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
 ssh=list(route["ssh_argv"]);at=ssh.index("-D");need(ssh[-1]=="desktop-ts" and ssh[ssh.index("-S")+1]=="none" and ssh[at+1].startswith("127.0.0.1:"),"exact owned SSH route");ssh[at+1]="127.0.0.1:"+str(port)
 sshout=(O/"ssh.stdout.raw").open("xb");ssherr=(O/"ssh.stderr.raw").open("xb");tunnel=subprocess.Popen(ssh,stdin=subprocess.DEVNULL,stdout=sshout,stderr=ssherr)
 deadline=time.monotonic()+40
 while True:
  need(tunnel.poll() is None,"owned SSH route exited")
  try:
   with socket.create_connection(("127.0.0.1",port),timeout=1):pass
   break
  except OSError:need(time.monotonic()<deadline,"owned SSH loopback readiness");time.sleep(.1)
 proxy="socks5://127.0.0.1:"+str(port);ENV.update(GIT_CONFIG_VALUE_9="socks5h://127.0.0.1:"+str(port),HTTPS_PROXY=proxy,HTTP_PROXY=proxy,https_proxy=proxy,http_proxy=proxy,NO_PROXY="",no_proxy="")
 need(run("actual-original-github-identity",["/opt/homebrew/bin/gh","api","user","--jq",".login"],timeout=180).decode().strip()=="ProfHepta","original local GitHub account")
 need(remote("actual-preceding-remote",REF)==BASE,"actual branch must still equal the preceding verified File commit")
 canonical_before=remote("canonical-read-before",CANONICAL)
 target=Q/"previous-publication-commands/ordinary-nonforced-push.stderr.raw";original_stream,original_mode=read(target)
 prior_push=[x for x in previous["commands"] if x["tag"]=="ordinary-nonforced-push"];need(len(prior_push)==1 and original_stream==fixed(prior_push[0]["stderr"]),"complete actual preceding GitHub stderr capture")
 diagnostic=fixed(d["previous_whitespace_output"]);need(b"previous-publication-commands/ordinary-nonforced-push.stderr.raw:" in diagnostic
  and all(not line.startswith(b"hia/") or line.startswith((QREL+"/previous-publication-commands/ordinary-nonforced-push.stderr.raw:").encode()) for line in diagnostic.splitlines()),"only recorded external raw stderr whitespace")
 readme_before,readme_mode=read(Q/"README.md");put(O/"README-before.md",readme_before,readme_mode)
 captured=O/"captured-github-original.stderr.raw";put(captured,original_stream,original_mode)
 old_map_ref=save(O/"prior-staged-publication-map.json",old_evidence)
 entries={}
 for directory,dirs,files in os.walk(A,followlinks=False):
  base=Path(directory)
  for name in dirs:need(not (base/name).is_symlink(),"no linked failed-attempt directory")
  for name in files:
   p=base/name;raw,mode=read(p);key="failed-attempt/"+p.relative_to(A).as_posix();entries[key]={"path":str(p),"identity":ident(raw),"mode":mode}
 for key,p in (("previous-evidence/README.md",O/"README-before.md"),("previous-evidence/captured-github.stderr.raw",captured),("previous-evidence/prior-staged-publication-map.json",O/"prior-staged-publication-map.json")):
  raw,mode=read(p);entries[key]={"path":str(p),"identity":ident(raw),"mode":mode}
 arc=O/"failed-scope-attempt-r1.tar.gz"
 with tarfile.open(arc,"x:gz",compresslevel=6) as tar:
  for key,row in sorted(entries.items()):tar.add(row["path"],arcname=key,recursive=False)
 with tarfile.open(arc,"r:gz") as tar:
  members={m.name:m for m in tar.getmembers()};need(set(members)==set(entries),"complete failed attempt archive namespace")
  for key,row in entries.items():
   m=members[key];need(m.isfile() and m.mode==row["mode"] and ident(tar.extractfile(m).read())==row["identity"] and ident(read(row["path"])[0])==row["identity"],"every failed attempt original byte and mode")
 arcraw=read(arc)[0];need(len(arcraw)<=16*1024*1024,"bounded complete failure archive")
 encoded=gzip.compress(original_stream,compresslevel=9,mtime=0);need(gzip.decompress(encoded)==original_stream,"lossless captured stderr encoding")
 public("previous-publication-commands/ordinary-nonforced-push.stderr.raw.gz",encoded);need(read(target)==(original_stream,original_mode),"raw original before archival removal");target.unlink()
 public("failed-scope-attempt-r1.tar.gz",arcraw);archive_ref={"path":str(Q/"failed-scope-attempt-r1.tar.gz"),"identity":ident(arcraw),"mode":420}
 public("prior-staged-publication-map.json",read(O/"prior-staged-publication-map.json")[0])
 encoding={"schema":"trnm.worker-file.exact-captured-stderr-gzip.v1","status":"COMPLETE_ORIGINAL_STDERR_RECONSTRUCTED_EQUAL","original_relative_path":"previous-publication-commands/ordinary-nonforced-push.stderr.raw","encoded_relative_path":"previous-publication-commands/ordinary-nonforced-push.stderr.raw.gz","encoding":"gzip","original_identity":ident(original_stream),"original_mode":original_mode,"encoded_identity":ident(encoded),"original_capture":prior_push[0]["stderr"],"all_original_bytes_reconstructed_equal":True,"no_original_stdout_or_stderr_bytes_trimmed_or_changed":True,"failed_attempt_archive":archive_ref,"failed_attempt_originals":entries,"original_failed_gate":d["previous_scope_failure"],"original_checker_and_whitespace_policy_unchanged":True}
 public("raw-capture-preservation.json",jb(encoding));encoding_ref={"path":str(Q/"raw-capture-preservation.json"),"identity":ident(jb(encoding)),"mode":420}
 public("resume-correction-controller.py",d["control"].encode());public("resume-correction-inputs-original.json",jb(d))
 paragraph=b"\nThe complete preceding GitHub stderr is retained as lossless gzip because its original remote output contains trailing spaces. See [raw-capture-preservation.json](raw-capture-preservation.json) for exact raw and encoded identities and [failed-scope-attempt-r1.tar.gz](failed-scope-attempt-r1.tar.gz) for the complete failed attempt. Decompression was compared byte for byte; the source checker and whitespace policy remain unchanged.\n"
 temp=O/"README-corrected.md";put(temp,readme_before+paragraph,readme_mode);os.replace(temp,Q/"README.md")
 added={"previous-publication-commands/ordinary-nonforced-push.stderr.raw.gz","failed-scope-attempt-r1.tar.gz","prior-staged-publication-map.json","raw-capture-preservation.json","resume-correction-controller.py","resume-correction-inputs-original.json"}
 old_rel={n[len(QREL)+1:] for n in old_qpaths};need(namespace(Q)==(old_rel-{"previous-publication-commands/ordinary-nonforced-push.stderr.raw"})|added,"only exact captured-stream encoding and declared preservation evidence")
 for n,w in old_evidence.items():
  if n not in (str(target.relative_to(R)),QREL+"/README.md"):check(R,(n,w))
 migration=json.loads(run("original-full-migration",["/opt/homebrew/bin/python3","-B","hia/tools/check_migration.py"],timeout=900))
 need(migration["result"]=="PASS" and migration["retired_packages"]==0 and migration["legacy_packages_accounted_for"]==26 and len(migration["open_gates"])==9 and migration["whole_chain_native"] is False,"unchanged original migration gates")
 published={}
 for rel in sorted(namespace(Q)):
  n=QREL+"/"+rel;raw,mode=read(R/n);need(mode==420 and len(raw)<=16*1024*1024,"complete bounded final preservation evidence")
  published[n]={"identity":ident(raw),"blob":blob(raw),"mode":"100644","posix_mode":mode}
 changes={n:{"identity":ident(read(R/n)[0]),"blob":blob(read(R/n)[0]),"mode":"100644","posix_mode":read(R/n)[1]} for n in (M,C)};changes.update(published)
 need(namespace(R)==set(all_before)|set(published),"complete final physical namespace")
 for n,w in all_before.items():
  if n not in (M,C):check(R,(n,w))
 stage_paths=old_paths|set(changes);pathref=put(O/"exact-reviewed-stage-paths.nul",b"".join(n.encode()+b"\0" for n in sorted(stage_paths)))
 git("stage-exact-preserved-correction",["add","-A","--sparse","--pathspec-from-file="+pathref["path"],"--pathspec-file-nul"])
 staged={}
 for part in git("complete-preserved-correction-stage",["ls-files","--stage","-z"]).split(b"\0"):
  if part:
   h,n=part.split(b"\t",1);mode,oid,k=h.decode().split();need(k=="0" and n.decode() not in staged,"unique full stage");staged[n.decode()]={"mode":mode,"kind":"commit" if mode=="160000" else "blob","blob":oid}
 expected=dict(parent);expected.update({n:{"mode":w["mode"],"kind":"blob","blob":w["blob"]} for n,w in changes.items()});need(staged==expected,"complete original parent plus exact preserved correction")
 git("original-staged-whitespace",["diff","--cached","--check"]);run("original-staged-boundary",["/bin/bash","scripts/project-preflight.sh","--staged"])
 tree_oid=git("actual-correction-tree",["write-tree"]).decode().strip();need(tree_map(git("complete-correction-tree",["ls-tree","-r","-z","--full-tree",tree_oid]))==expected,"actual complete correction tree")
 put(O/"commit-message.txt",b"docs(worker): align File ownership scope with the recorded EOF projection\n\nCorrect the ownership description to state nine byte-identical files and one exact EOF newline projection. Rebind only the existing source pin for this metadata file. Preserve the native qualification, all ten published code files, historical corpus records, original gates, and prior publication evidence.\n")
 git("ordinary-correction-commit-original-hooks",["commit","--file",O/"commit-message.txt"])
 commit=git("actual-correction-commit",["rev-parse","HEAD"]).decode().strip()
 need(git("actual-correction-sole-parent",["show","-s","--format=%P",commit]).decode().strip()==BASE and git("actual-correction-committed-tree",["rev-parse","HEAD^{tree}"]).decode().strip()==tree_oid
  and not git("actual-correction-clean",["status","--porcelain=v1","-z","--untracked-files=all"]),"exact committed correction")
 run("original-committed-preflight",["/bin/bash","scripts/project-preflight.sh","--dev"])
 links=O/"committed-links";run("original-actual-commit-links",["/opt/homebrew/bin/python3","-B",R/"hia/tools/check_commit_links.py","--repo",R,"--commit",commit,"--output",links],timeout=900)
 linkraw=read(links/"result.json")[0];link=json.loads(linkraw);need(link["result"]=="PASS" and link["commit"]==commit and link["tree"]==tree_oid and link["link_errors"]==0 and link["prefetch_batches"]==0 and link["executed_verifier_matches_commit"],"original exact committed links")
 need(remote("exact-branch-before-ordinary-push",REF)==BASE,"no concurrent branch publication")
 push_performed=True;git("ordinary-nonforced-correction-push",["-c","push.negotiate=true","push","--porcelain","origin","HEAD:"+REF],timeout=1800)
 need(remote("actual-correction-git-readback",REF)==commit,"actual remote Git correction")
 rr=json.loads(run("actual-correction-github-ref",["/opt/homebrew/bin/gh","api","repos/TrillionniumFoundation/Trillionnium-Chain/git/ref/"+REF[5:]],timeout=180));rc=json.loads(run("actual-correction-github-commit",["/opt/homebrew/bin/gh","api","repos/TrillionniumFoundation/Trillionnium-Chain/git/commits/"+commit],timeout=180))
 need(rr["ref"]==REF and rr["object"]["type"]=="commit" and rr["object"]["sha"]==commit and rc["sha"]==commit and rc["tree"]["sha"]==tree_oid and [x["sha"] for x in rc["parents"]]==[BASE],"actual GitHub ref/tree/sole parent")
 canonical_after=remote("canonical-read-after",CANONICAL)
 need(git("final-correction-head",["rev-parse","HEAD"]).decode().strip()==commit and not git("final-correction-clean",["status","--porcelain=v1","-z","--untracked-files=all"]),"actual final clean publication")
 for n,w in all_before.items():
  if n not in (M,C):check(R,(n,w))
 for n,w in changes.items():check(R,(n,w))
 with ThreadPoolExecutor(max_workers=8) as pool:need(len(list(pool.map(lambda x:check(S,x),qualified_rows.items())))==10779,"all frozen qualification sources retained")
 need(ident(read(S/".git/index")[0])==g["qualified_repository_index"] and git("frozen-source-refs-after",["show-ref"],S)==frozen_refs,"frozen qualification Git state retained")
 result={"schema":"trnm.worker-file.scope-description-normal-publication.v1","status":"FILE_SCOPE_CORRECTION_PUSHED_AND_GIT_AND_GITHUB_VERIFIED","commit":commit,"tree":tree_oid,"parent":BASE,"branch":BRANCH,"remote_ref":REF,"remote_after":commit,"preceding_publication":d["previous_publication"],"retained_failed_scope_attempt":d["previous_scope_failure"],"failed_scope_attempt_lossless_archive":archive_ref,"raw_capture_lossless_encoding":encoding_ref,"preceding_supervision":d["previous_supervision"],"projection":projection_ref,"source_map_before":g["publication_source_map"],"source_map_after":projection["candidate_source_map"],"exact_product_paths":[M,C],"qualification_evidence_paths":sorted(published),"changed_paths":changes,"complete_parent_tree_entries":len(parent),"complete_candidate_tree_entries":len(expected),"complete_materialized_source_count":len(all_before)+len(published),"maximum_new_git_file_bytes":max(w["identity"]["bytes"] for w in changes.values()),"all_new_git_files_bounded_to_sixteen_mib":True,"all_ten_published_code_files_unchanged":True,"frozen_original_qualification_unchanged":True,"native_qualification_reexecuted":False,"all_preceding_publication_evidence_retained":True,"metadata_description_and_existing_source_binding_only":True,"original_hooks_enabled":True,"original_commit_links":{"path":str(links/"result.json"),"identity":ident(linkraw)},"canonical_before":canonical_before,"canonical_after":canonical_after,"canonical_modified_by_this_job":False,"push_performed":True,"forced_push":False,"original_account_and_tls_preserved":True,"commands":commands,"research_targets":[]}
except BaseException as e:
 save(O/"failure.json",{"error":repr(e),"traceback":traceback.format_exc(),"commit":commit,"tree":tree_oid,"push_performed":push_performed,"commands":commands});raise
finally:
 if tunnel is not None:
  if tunnel.poll() is None:tunnel.terminate()
  tunnel.wait(timeout=20);sshout.close();ssherr.close()
  save(O/"owned-tunnel-lifecycle.json",{"argv":ssh,"pid":tunnel.pid,"returncode":tunnel.returncode,"closed_by_owning_controller":True,"stdout_identity":ident(read(O/"ssh.stdout.raw")[0]),"stderr_identity":ident(read(O/"ssh.stderr.raw")[0])})
result["owned_tunnel_closed"]=True;ref=save(O/"result.json",result);print(json.dumps({"status":result["status"],"result":ref,"commit":commit,"tree":tree_oid,"parent":BASE,"branch":BRANCH,"source_map_after":result["source_map_after"],"complete_parent_tree_entries":len(parent),"complete_candidate_tree_entries":len(expected),"complete_materialized_source_count":result["complete_materialized_source_count"]},sort_keys=True))
