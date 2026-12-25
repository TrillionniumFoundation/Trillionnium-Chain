from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import copy,hashlib,json,os,socket,stat,subprocess,sys,time,traceback
d=json.load(sys.stdin);P=Path(d["publication_root"]);R=P/"repository";O=P/"scope-description-commit-r1";BASE=d["base"];TREE=d["tree"];BRANCH=d["branch"];REF="refs/heads/"+BRANCH;CANONICAL="refs/heads/feature/chain-hia-native"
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
need(not O.exists() and not Q.exists(),"fresh bounded correction output");O.mkdir(mode=0o700);commands=[];commit=None;tree_oid=None;tunnel=None;sshout=None;ssherr=None;published={};push_performed=False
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
 previous_raw=fixed(d["previous_publication"]);previous=json.loads(previous_raw);outer_raw=fixed(d["previous_supervision"]);outer=json.loads(outer_raw);a=json.loads(fixed(previous["assembly"]));g=json.loads(fixed(a["source_gates"]))
 terminal=json.loads(d["previous_terminal_original_json"])
 need(terminal["job_id"]==d["previous_job_id"] and terminal["state"]=="succeeded" and terminal["exit_code"]==0 and terminal["output_complete"] and terminal["output_durable"]
  and not any(terminal[k] for k in ("cancelled","timed_out","automatic_retry")),"preceding real publication natural durable terminal")
 need(previous["status"]=="PUSHED_AND_GIT_AND_GITHUB_READBACK_VERIFIED" and outer["status"]=="QUALIFIED_FILE_COMMITTED_PUSHED_AND_REMOTE_VERIFIED"
  and previous["commit"]==outer["commit"]==BASE=="e35bd1144fadea781219cc7e9c228dabd8a01cab"
  and previous["tree"]==outer["tree"]==TREE=="fbef46786459f50eb9e6ae9dc70c26febb22803d"
  and previous["remote_after"]==BASE and previous["branch"]==BRANCH=="feature/chain-hia-worker-file-arm64-913b"
  and previous["force_push"] is False and previous["original_hooks_enabled"] and outer["owned_tunnel_closed"],"actual preceding normal publication")
 need(a["status"]=="QUALIFIED_FILE_AND_COMPLETE_ORIGINAL_EVIDENCE_ASSEMBLED" and len(a["product_paths"])==12 and len(a["qualification_paths"])==2004,"complete actual preceding source and evidence")
 projection_path=P/"scope-description-projection-r1/result.json";projection_raw=read(projection_path)[0];projection=json.loads(projection_raw)
 need(read(P/"scope-description-projection-r1/control.py")[0]==d["projection_control"].encode()
  and projection["status"]=="EXACT_SCOPE_DESCRIPTION_AND_EXISTING_SOURCE_PIN_CORRECTION_DEFINED_NOT_APPLIED"
  and projection["original_source_gates"]==a["source_gates"] and projection["current_source_map"]==g["publication_source_map"] and projection["foundation_id"]=="platform/worker-journal-file-aarch64-v1"
  and set(projection["changes"])=={M,C} and projection["all_ten_published_product_code_files_unchanged"]
  and projection["all_other_metadata_fields_and_corpus_bytes_unchanged"],"exact finite scope wording projection")
 projection_ref={"path":str(projection_path),"identity":ident(projection_raw)}
 source_rows=json.loads(fixed(a["publication_source_git_identities"]));qualified_rows=json.loads(fixed(a["qualified_source_git_identities"]));all_before=dict(source_rows);all_before.update(a["changed_paths"])
 need(len(source_rows)==len(qualified_rows)==10779 and len(all_before)==12783 and namespace(R)==set(all_before),"complete preceding physical source namespace")
 S=Path(g["qualified_root"])/"repository";need(namespace(S)==set(qualified_rows),"frozen original qualification namespace")
 def check(root,item):
  n,w=item;b,m=read(root/n);need(ident(b)==w["identity"] and m==w["posix_mode"] and blob(b)==w["blob"],"complete source identity: "+n);return n
 with ThreadPoolExecutor(max_workers=8) as pool:
  need(len(list(pool.map(lambda x:check(R,x),all_before.items())))==12783,"all publication sources")
  need(len(list(pool.map(lambda x:check(S,x),qualified_rows.items())))==10779,"all frozen qualification sources")
 need(ident(read(S/".git/index")[0])==g["qualified_repository_index"],"frozen original Git index")
 frozen_refs=git("frozen-source-refs-before",["show-ref"],S);need(ident(frozen_refs)==g["qualified_repository_refs_identity"],"frozen source refs")
 run("original-preflight-before",["/bin/bash","scripts/project-preflight.sh","--dev"])
 need(git("exact-preceding-commit",["rev-parse","HEAD"]).decode().strip()==BASE and git("exact-preceding-tree",["rev-parse","HEAD^{tree}"]).decode().strip()==TREE
  and git("exact-branch",["symbolic-ref","HEAD"]).decode().strip()==REF and not git("original-clean-tree",["status","--porcelain=v1","-z","--untracked-files=all"]),"exact original committed clean state")
 need(git("original-origin",["remote","get-url","origin"]).decode().strip()=="https://github.com/TrillionniumFoundation/Trillionnium-Chain.git","original origin")
 parent_raw=git("full-actual-parent-tree",["ls-tree","-r","-z","--full-tree",BASE]);parent=tree_map(parent_raw);need(len(parent)==59530,"full actual published parent tree")
 for n,w in all_before.items():need(parent[n]=={"mode":w["mode"],"kind":"blob","blob":w["blob"]},"physical source binds actual File parent")
 mb=fixed(projection["changes"][M]["before"]);ma=fixed(projection["changes"][M]["after"]);cb=fixed(projection["changes"][C]["before"]);ca=fixed(projection["changes"][C]["after"])
 need(read(R/M)[0]==mb and read(R/C)[0]==cb,"exact original publication metadata bytes")
 meta=json.loads(mb);newmeta=json.loads(ma);selected=[x for x in meta["native_foundations"] if x["id"]==projection["foundation_id"]];need(len(selected)==1,"one existing File ownership row")
 oldtail="Publication adds this ownership record after the measured code freeze; all ten qualified File source files remain byte-identical."
 newtail="Publication adds this ownership record after the measured code freeze. The frozen qualification source root and executed artifacts are unchanged. Nine published File source files remain byte-identical; verification.py differs only by one removed final LF byte, with an exact byte inverse and the same Python AST including all source locations."
 need(selected[0]["scope"].endswith(oldtail) and mb.count(oldtail.encode())==ma.count(newtail.encode())==1
  and mb.replace(oldtail.encode(),newtail.encode(),1)==ma and ma.replace(newtail.encode(),oldtail.encode(),1)==mb,"exact complete scope sentence byte inverse")
 em=copy.deepcopy(meta);[x for x in em["native_foundations"] if x["id"]==projection["foundation_id"]][0]["scope"]=selected[0]["scope"][:-len(oldtail)]+newtail
 need(newmeta==em and projection["corrected_scope"]==[x for x in em["native_foundations"] if x["id"]==projection["foundation_id"]][0]["scope"],"all other ownership fields unchanged")
 oldpin=blob(mb);newpin=blob(ma);oldcorpus=json.loads(cb);expected_corpus=copy.deepcopy(oldcorpus);expected_corpus["pinned_blobs"][M]=newpin
 ot=('    "'+M+'": "'+oldpin+'"').encode();nt=('    "'+M+'": "'+newpin+'"').encode()
 need(oldcorpus["pinned_blobs"][M]==oldpin and cb.count(ot)==ca.count(nt)==1 and cb.replace(ot,nt,1)==ca and ca.replace(nt,ot,1)==cb
  and json.loads(ca)==expected_corpus and len(cb)==len(ca) and len(oldcorpus["pinned_blobs"])==3819,"one exact existing source pin and all historical fields unchanged")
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
 before_map=json.loads(fixed(g["publication_source_map"]));after_map=json.loads(fixed(projection["candidate_source_map"]))
 need(set(before_map)==set(after_map) and [n for n in sorted(before_map) if before_map[n]!=after_map[n]]==[M,C],"only description metadata and mechanical source registration")
 for n,raw in ((M,ma),(C,ca)):
  row=projection["changes"][n];need(read(R/n)[0]==fixed(row["before"]),"original bytes immediately before correction")
  temp=O/(Path(n).name+".to-apply");put(temp,raw,row["mode"]);os.replace(temp,R/n);need(read(R/n)==(raw,row["mode"]),"exact scoped metadata write")
 for n,w in source_rows.items():
  raw,mode=read(R/n);target=after_map[n];need(ident(raw)=={k:target[k] for k in ("bytes","sha256")} and mode==target["mode"],"complete current product source mapping")
  if n not in (M,C):need(ident(raw)==w["identity"],"all product code and other sources unchanged")
 migration=json.loads(run("original-full-migration",["/opt/homebrew/bin/python3","-B","hia/tools/check_migration.py"],timeout=900))
 need(migration["result"]=="PASS" and migration["retired_packages"]==0 and migration["legacy_packages_accounted_for"]==26 and len(migration["open_gates"])==9 and migration["whole_chain_native"] is False,"all original migration gates")
 run("original-preflight-after-correction",["/bin/bash","scripts/project-preflight.sh","--dev"])
 Q.mkdir(parents=True,mode=0o755)
 public("projection-original.json",projection_raw);public("ownership-before.json",mb);public("ownership-after.json",ma);public("corpus-before.json",cb);public("corpus-after.json",ca)
 public("product-source-map-before.json",fixed(g["publication_source_map"]));public("product-source-map-after.json",fixed(projection["candidate_source_map"]))
 public("complete-parent-materialized-source-map.json",jb(all_before));public("preceding-publication-original.json",previous_raw);public("preceding-supervision-original.json",outer_raw)
 public("correction-controller.py",d["control"].encode());public("correction-inputs-original.json",jb(d));public("source-projection-control.py",d["projection_control"].encode())
 for label,raw in d["previous_runtime_originals"].items():need(label==Path(label).name,"closed original runtime filename");public("previous-runtime/"+label,raw.encode())
 for label,row in (("previous-source-gates",a["source_gates"]),("whitespace-projection",g["whitespace_application"]),("original-corpus-transition",g["corpus_application"])):public(label+".json",fixed(row))
 for row in previous["commands"]:
  tag=row["tag"];need(tag==Path(tag).name,"closed original prior command tag")
  public("previous-publication-commands/"+tag+".json",jb(row))
  for stream in ("stdout","stderr"):public("previous-publication-commands/"+tag+"."+stream+".raw",fixed(row[stream]))
 public("scope-projection-inputs-original.json",read(P/"scope-description-projection-r1/inputs-original.json")[0])
 for row in commands:
  tag=row["tag"]
  public("precommit-commands/"+tag+".json",jb(row))
  for stream in ("stdout","stderr"):public("precommit-commands/"+tag+"."+stream+".raw",fixed(row[stream]))
 correction={"schema":"trnm.worker-file.published-scope-description-correction.v1","status":"SCOPE_DESCRIPTION_CORRECTED_ORIGINAL_SOURCE_GATES_PASSED","parent":BASE,"parent_tree":TREE,"branch":BRANCH,"projection_identity":ident(projection_raw),"exact_product_paths":[M,C],"all_ten_code_files_byte_identical_to_preceding_file_publication":True,"nine_code_files_byte_identical_to_original_qualification":True,"remaining_verifier_has_only_previously_verified_single_lf_projection":True,"python_logic_or_hia_native_artifacts_changed":False,"native_qualification_reexecuted":False,"old_qualification_and_publication_records_retained":True,"corrected_scope":projection["corrected_scope"],"old_current_metadata_pin":oldpin,"new_current_metadata_pin":newpin,"all_other_3818_current_pins_and_all_historical_corpus_fields_unchanged":True,"product_source_count":10779,"previous_complete_materialized_count":12783,"original_migration":migration,"whole_chain_qualified":False,"research_targets":[]}
 public("report.json",jb(correction))
 public("README.md",(""+
 "# File ownership description correction\n\n"+
 "This follow-up corrects the final sentence of the existing File ownership row. "+
 "Nine published source files are byte-identical to the frozen native qualification; "+
 "the verifier has the already documented single final LF removal with an identical located Python AST. "+
 "All ten published code files and all executed artifacts are byte-identical to the preceding File commit.\n\n"+
 "The existing corpus pin for this metadata file is updated to the actual new Git blob. "+
 "The other 3,818 current pins and every historical corpus field remain unchanged. "+
 "The original migration, staged boundary, hooks, exact committed links and normal push gates are retained.\n\n"+
 "See [report.json](report.json), [projection-original.json](projection-original.json), "+
 "[product-source-map-before.json](product-source-map-before.json), [product-source-map-after.json](product-source-map-after.json), "+
 "and [preceding-publication-original.json](preceding-publication-original.json). "+
 "This correction does not rerun or extend native qualification.\n").encode())
 changes={n:{"identity":ident(read(R/n)[0]),"blob":blob(read(R/n)[0]),"mode":"100755" if read(R/n)[1]&0o111 else "100644","posix_mode":read(R/n)[1]} for n in (M,C)};changes.update(published)
 need(namespace(R)==set(all_before)|set(published),"complete final namespace only has declared evidence additions")
 for n,w in all_before.items():
  if n not in (M,C):check(R,(n,w))
 delta=git("complete-visible-correction",["status","--porcelain=v1","-z","--untracked-files=all"]);need({x[3:].decode() for x in delta.split(b"\0") if x}==set(changes),"exact two metadata files and declared evidence")
 paths=put(O/"reviewed-paths.nul",b"".join(n.encode()+b"\0" for n in sorted(changes)))
 git("stage-exact-correction",["add","--sparse","--pathspec-from-file="+paths["path"],"--pathspec-file-nul"])
 staged={}
 for part in git("complete-correction-stage",["ls-files","--stage","-z"]).split(b"\0"):
  if part:
   h,n=part.split(b"\t",1);mode,oid,k=h.decode().split();need(k=="0" and n.decode() not in staged,"unique stage");staged[n.decode()]={"mode":mode,"kind":"commit" if mode=="160000" else "blob","blob":oid}
 expected=dict(parent);expected.update({n:{"mode":w["mode"],"kind":"blob","blob":w["blob"]} for n,w in changes.items()});need(staged==expected,"complete parent plus exact correction stage")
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
 result={"schema":"trnm.worker-file.scope-description-normal-publication.v1","status":"FILE_SCOPE_CORRECTION_PUSHED_AND_GIT_AND_GITHUB_VERIFIED","commit":commit,"tree":tree_oid,"parent":BASE,"branch":BRANCH,"remote_ref":REF,"remote_after":commit,"preceding_publication":d["previous_publication"],"preceding_supervision":d["previous_supervision"],"projection":projection_ref,"source_map_before":g["publication_source_map"],"source_map_after":projection["candidate_source_map"],"exact_product_paths":[M,C],"qualification_evidence_paths":sorted(published),"changed_paths":changes,"complete_parent_tree_entries":len(parent),"complete_candidate_tree_entries":len(expected),"complete_materialized_source_count":len(all_before)+len(published),"maximum_new_git_file_bytes":max(w["identity"]["bytes"] for w in changes.values()),"all_new_git_files_bounded_to_sixteen_mib":True,"all_ten_published_code_files_unchanged":True,"frozen_original_qualification_unchanged":True,"native_qualification_reexecuted":False,"all_preceding_publication_evidence_retained":True,"metadata_description_and_existing_source_binding_only":True,"original_hooks_enabled":True,"original_commit_links":{"path":str(links/"result.json"),"identity":ident(linkraw)},"canonical_before":canonical_before,"canonical_after":canonical_after,"canonical_modified_by_this_job":False,"push_performed":True,"forced_push":False,"original_account_and_tls_preserved":True,"commands":commands,"research_targets":[]}
except BaseException as e:
 save(O/"failure.json",{"error":repr(e),"traceback":traceback.format_exc(),"commit":commit,"tree":tree_oid,"push_performed":push_performed,"commands":commands});raise
finally:
 if tunnel is not None:
  if tunnel.poll() is None:tunnel.terminate()
  tunnel.wait(timeout=20);sshout.close();ssherr.close()
  save(O/"owned-tunnel-lifecycle.json",{"argv":ssh,"pid":tunnel.pid,"returncode":tunnel.returncode,"closed_by_owning_controller":True,"stdout_identity":ident(read(O/"ssh.stdout.raw")[0]),"stderr_identity":ident(read(O/"ssh.stderr.raw")[0])})
result["owned_tunnel_closed"]=True;ref=save(O/"result.json",result);print(json.dumps({"status":result["status"],"result":ref,"commit":commit,"tree":tree_oid,"parent":BASE,"branch":BRANCH,"source_map_after":result["source_map_after"],"complete_parent_tree_entries":len(parent),"complete_candidate_tree_entries":len(expected),"complete_materialized_source_count":result["complete_materialized_source_count"]},sort_keys=True))
