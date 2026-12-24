"""Exact raw-path merge inverses before unchanged leaf/retry/audit readers."""
import builtins,hashlib,json,stat,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
MAIN="trillionnium/crates/trnm-worker-agent/src/main.rs"
LIB="trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs"
PROOF="hia/platform/worker_shell_program/source_inverse.json"
PIN=(351355, '8cb867323361b3922f10247df972b990b630ca12d271af4dd874a6ddf779222d')
AUDIT="hia/tests/worker_audit_original.py"
AUDIT_PIN=(94700, '94ecea842f3f20fb994e08d4195500095d47e20b3a6841a1a4d003c37df5be2d', 420)
def require(v,m):
 if not v: raise ValueError(m)
def _read(p):
 p=Path(p);a=p.lstat()
 require(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and not any(x.is_symlink() for x in (p,*p.parents)),"shell merge source alias")
 raw=p.read_bytes();b=p.lstat()
 keys=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
 require(all(getattr(a,k)==getattr(b,k) for k in keys),"shell merge source interval")
 return raw,stat.S_IMODE(a.st_mode)
def recover_source(root,relative,actual=None):
 root=Path(root);require(relative in (MAIN,LIB),"shell merge undeclared source")
 raw,mode=_read(root/relative);proofraw,_=_read(root/PROOF)
 require((len(proofraw),hashlib.sha256(proofraw).hexdigest())==PIN,"shell merge inverse identity")
 document=json.loads(proofraw)
 require(document["schema"]=="trnm.worker-shell-path-merge.source-inverse.v2" and set(document["sources"])=={MAIN,LIB},"shell merge inverse roster")
 proof=document["sources"][relative];previous=bytes.fromhex(proof["before_hex"]);current=bytes.fromhex(proof["after_hex"])
 for key,body in (("before",previous),("after",current)):
  require(proof[key]["bytes"]==len(body) and proof[key]["sha256"]==hashlib.sha256(body).hexdigest() and proof[key]["mode"]==mode,"shell merge complete identity")
 require(raw==current and (actual is None or actual==raw),"shell merge actual source differs")
 recovered=raw
 for row in reversed(proof["edits"]):
  x=bytes.fromhex(row["before_hex"]);y=bytes.fromhex(row["after_hex"]);at=row["current_offset"]
  require(recovered[at:at+len(y)]==y,"shell merge inverse span")
  recovered=recovered[:at]+x+recovered[at+len(y):]
 require(recovered==previous,"shell merge complete predecessor differs")
 forward=previous
 for row in reversed(proof["edits"]):
  x=bytes.fromhex(row["before_hex"]);y=bytes.fromhex(row["after_hex"]);at=row["prior_offset"]
  require(forward[at:at+len(x)]==x,"shell merge forward span")
  forward=forward[:at]+y+forward[at+len(x):]
 require(forward==raw and _read(root/relative)==(raw,mode),"shell merge forward or read interval")
 return previous,proof
def original_main_binding(root=ROOT):
 from hia.tests import worker_retry_main_original as retained
 require(Path(retained.__file__).resolve()==Path(root)/"hia/tests/worker_retry_main_original.py","shell merge retained reader root")
 previous,proof=recover_source(root,MAIN)
 historical=retained.recover_original_worker_main(previous)
 require(hashlib.sha256(historical).hexdigest()==retained.ORIGINAL_SHA256,"shell merge retained full original")
 return {"schema":"trnm.worker-shell-path-merge.retained-main.v1","actual":proof["after"],"previous":proof["before"],"retained_file_sha256":retained.ORIGINAL_SHA256,"complete_roundtrip":True,"research_targets":[]}
def original_audit_binding(root=ROOT):
 root=Path(root);require(root.resolve()==ROOT,"shell merge audit reader root")
 from hia.tests import worker_shell_program_original as finite
 require(Path(finite.__file__).resolve()==root/"hia/tests/worker_shell_program_original.py","shell merge old leaf reader root")
 raw,mode=_read(root/AUDIT)
 require((len(raw),hashlib.sha256(raw).hexdigest(),mode)==AUDIT_PIN,"shell merge retained audit reader identity")
 before,proof=recover_source(root,LIB)
 forwarded=[]
 def old_leaf_recover(the_root,relative,actual):
  require(Path(the_root)==root and relative==LIB,"shell merge audit undeclared projection")
  previous,checked=recover_source(root,relative,actual)
  require(previous==before and checked==proof,"shell merge audit interval")
  forwarded.append(relative)
  return finite.recover_source(root,relative,previous)
 leaf_view=types.SimpleNamespace(**vars(finite));leaf_view.recover_source=old_leaf_recover
 original_import=builtins.__import__
 def exact_import(name,globals=None,locals=None,fromlist=(),level=0):
  module=original_import(name,globals,locals,fromlist,level)
  if name=="hia.tests" and tuple(fromlist)==("worker_shell_program_original",) and level==0:
   view=types.SimpleNamespace(**vars(module));view.worker_shell_program_original=leaf_view;return view
  return module
 namespace={"__name__":"hia.tests.worker_audit_original_shell_merge_view","__package__":"hia.tests","__file__":str(root/AUDIT),"__builtins__":{**vars(builtins),"__import__":exact_import}}
 exec(compile(raw,str(root/AUDIT),"exec"),namespace)
 result=namespace["original_audit_binding"](root)
 require(forwarded==[LIB],"shell merge expected exact one old leaf projection")
 require(_read(root/AUDIT)==(raw,mode) and recover_source(root,LIB)==(before,proof),"shell merge audit source interval")
 return {**result,"raw_path_merge_source_inverse":{"path":PROOF,"bytes":PIN[0],"sha256":PIN[1],"current":proof["after"],"predecessor":proof["before"],"retained_audit_reader":AUDIT,"retained_audit_pin":list(AUDIT_PIN),"old_audit_functions_unchanged":True,"complete_roundtrip":True}}
