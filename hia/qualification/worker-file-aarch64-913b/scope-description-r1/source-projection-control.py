from pathlib import Path
import copy,hashlib,json,os,stat,sys
d=json.load(sys.stdin);P=Path(d["publication_root"]);R=P/"repository";O=P/"scope-description-projection-r1";O.mkdir(mode=0o700);M="config/hia-migration-additions-v2.json";C="config/pon/pq-cross-branch-corpus-v1.json"
def need(x,m):
 if not x:raise ValueError(m)
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def jb(x):return (json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
def read(p):
 p=Path(p);a=p.lstat();need(p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1,"canonical regular file");b=p.read_bytes();z=p.lstat();need((a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns),"stable source");return b,stat.S_IMODE(a.st_mode)
def fixed(r):
 b,m=read(r["path"]);need(ident(b)==r["identity"],"fixed identity");return b
def put(n,b):
 p=O/n
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 p.chmod(0o600);need(read(p)[0]==b,"complete write");return {"path":str(p),"identity":ident(b),"mode":0o600}
put("control.py",d["control"].encode());put("inputs-original.json",jb(d))
g=json.loads(fixed(d["source_gates"]));current=json.loads(fixed(g["publication_source_map"]));mb,mm=read(R/M);cb,cm=read(R/C)
need(ident(mb)=={k:current[M][k] for k in ("bytes","sha256")} and ident(cb)=={k:current[C][k] for k in ("bytes","sha256")},"current published source identities")
meta=json.loads(mb);selected=[x for x in meta["native_foundations"] if x["id"]==d["foundation_id"]];need(len(selected)==1,"one existing File ownership row");row=selected[0]
oldtail="Publication adds this ownership record after the measured code freeze; all ten qualified File source files remain byte-identical."
newtail="Publication adds this ownership record after the measured code freeze. The frozen qualification source root and executed artifacts are unchanged. Nine published File source files remain byte-identical; verification.py differs only by one removed final LF byte, with an exact byte inverse and the same Python AST including all source locations."
need(row["scope"].endswith(oldtail) and mb.count(oldtail.encode())==1,"exact outdated scope sentence")
ma=mb.replace(oldtail.encode(),newtail.encode(),1);expected=copy.deepcopy(meta);selected_expected=[x for x in expected["native_foundations"] if x["id"]==d["foundation_id"]];selected_expected[0]["scope"]=row["scope"][:-len(oldtail)]+newtail
need(json.loads(ma)==expected and ma.replace(newtail.encode(),oldtail.encode(),1)==mb,"scope-only exact metadata inverse")
oldpin=blob(mb);newpin=blob(ma);corpus=json.loads(cb);need(corpus["pinned_blobs"][M]==oldpin,"current existing metadata pin")
ot=('    "'+M+'": "'+oldpin+'"').encode();nt=('    "'+M+'": "'+newpin+'"').encode();need(cb.count(ot)==1,"one exact source pin token")
ca=cb.replace(ot,nt,1);ec=copy.deepcopy(corpus);ec["pinned_blobs"][M]=newpin
need(json.loads(ca)==ec and ca.replace(nt,ot,1)==cb and len(cb)==len(ca) and len(ec["pinned_blobs"])==3819,"single source identity binding inverse")
updated=copy.deepcopy(current);updated[M]={**ident(ma),"mode":mm};updated[C]={**ident(ca),"mode":cm}
need([n for n in sorted(current) if current[n]!=updated[n]]==[M,C],"exact two source metadata changes")
changes={M:{"before":put("ownership-before.json",mb),"after":put("ownership-candidate.json",ma),"before_blob":oldpin,"after_blob":newpin,"old_token_hex":oldtail.encode().hex(),"new_token_hex":newtail.encode().hex(),"mode":mm},C:{"before":put("corpus-before.json",cb),"after":put("corpus-candidate.json",ca),"before_blob":blob(cb),"after_blob":blob(ca),"old_token_hex":ot.hex(),"new_token_hex":nt.hex(),"mode":cm}}
for n,w in current.items():
 b,m=read(R/n);need(ident(b)=={k:w[k] for k in ("bytes","sha256")} and m==w["mode"],"complete publication source unchanged during projection")
r={"schema":"trnm.worker-file.ownership-scope-description-projection.v1","status":"EXACT_SCOPE_DESCRIPTION_AND_EXISTING_SOURCE_PIN_CORRECTION_DEFINED_NOT_APPLIED","foundation_id":d["foundation_id"],"old_scope":row["scope"],"corrected_scope":selected_expected[0]["scope"],"changes":changes,"current_source_map":g["publication_source_map"],"candidate_source_map":put("candidate-source-map.json",jb(updated)),"original_source_gates":d["source_gates"],"whitespace_application":g["whitespace_application"],"all_ten_published_product_code_files_unchanged":True,"original_frozen_qualification_unchanged":True,"all_other_metadata_fields_and_corpus_bytes_unchanged":True,"only_original_description_corrected":True,"original_checks_or_thresholds_changed":False,"product_source_written":False}
rr=put("result.json",jb(r));print(json.dumps({"result":rr,"status":r["status"],"changes":changes,"candidate_source_map":r["candidate_source_map"],"corrected_scope":r["corrected_scope"]},sort_keys=True))
