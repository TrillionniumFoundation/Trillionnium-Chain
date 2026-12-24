"""Exact canonical library inverse before the retained owner shell readers.

The current library remains the physical source of every production manifest.
Only the retained reader receives the complete pinned owner predecessor.
"""
import hashlib,json,stat
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
LIB="trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs"
MAIN="trillionnium/crates/trnm-worker-agent/src/main.rs"
RETAINED="hia/tests/worker_shell_path_merge_original.py"
RETAINED_PIN=(5434,"5b61470fe2481e9dfc3df74a72acb100c21150665cd064cb6501f44190049c10",420)
PROOF="hia/platform/worker_shell_program/canonical_merge_source_inverse.json"
PROOF_PIN=(29557, 'd85a93bc1c206cf7c9b79421960337674e4fdc9f14985e507986cf05a5b1780e', 420)
def require(ok,message):
 if not ok:raise ValueError(message)
def identity(raw,mode):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"mode":mode}
def _read(path):
 path=Path(path)
 require(path.is_absolute() and path.resolve(strict=True)==path
         and not any(p.is_symlink() for p in (path,*path.parents)),
         "canonical shell source alias")
 before=path.lstat()
 require(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"canonical shell source type")
 raw=path.read_bytes();after=path.lstat()
 fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
 require(all(getattr(before,k)==getattr(after,k) for k in fields),
         "canonical shell source changed while read")
 return raw,stat.S_IMODE(before.st_mode)
def _context(root):
 root=Path(root)
 require(root.is_absolute() and root.resolve(strict=True)==root and root==ROOT,
         "canonical shell reader belongs to another source root")
 observed={}
 def read(path):
  path=Path(path)
  require(path.is_relative_to(root),"canonical shell read escaped source root")
  row=_read(path)
  require(path not in observed or observed[path]==row,"canonical shell repeated source differs")
  observed[path]=row
  return row
 proofraw,proofmode=read(root/PROOF)
 require((len(proofraw),hashlib.sha256(proofraw).hexdigest(),proofmode)==PROOF_PIN,
         "canonical shell whole inverse identity")
 document=json.loads(proofraw)
 require(document["schema"]=="trnm.worker-shell-path-canonical-merge.source-inverse.v1"
         and set(document["sources"])=={LIB}
         and document["retained_reader"]=={"path":RETAINED,"bytes":RETAINED_PIN[0],
             "sha256":RETAINED_PIN[1],"mode":RETAINED_PIN[2]},
         "canonical shell inverse source roster")
 proof=document["sources"][LIB]
 previous=bytes.fromhex(proof["before_hex"]);current=bytes.fromhex(proof["after_hex"])
 raw,mode=read(root/LIB)
 require(identity(previous,mode)==proof["before"] and identity(current,mode)==proof["after"]
         and raw==current,"canonical shell complete source identity")
 edits=proof["edits"]
 prior_end=current_end=0
 for row in edits:
  before=bytes.fromhex(row["before_hex"]);after=bytes.fromhex(row["after_hex"])
  p=row["prior_offset"];c=row["current_offset"]
  require(type(p) is int and type(c) is int and p>=prior_end and c>=current_end
          and previous[p:p+len(before)]==before and current[c:c+len(after)]==after,
          "canonical shell source edit interval")
  prior_end=p+len(before);current_end=c+len(after)
 forward=previous;backward=current
 for row in reversed(edits):
  x=bytes.fromhex(row["before_hex"]);y=bytes.fromhex(row["after_hex"])
  p=row["prior_offset"];c=row["current_offset"]
  require(forward[p:p+len(x)]==x and backward[c:c+len(y)]==y,
          "canonical shell source edit bytes")
  forward=forward[:p]+y+forward[p+len(x):]
  backward=backward[:c]+x+backward[c+len(y):]
 require(forward==current and backward==previous,"canonical shell whole source roundtrip")
 retained_raw,retained_mode=read(root/RETAINED)
 require((len(retained_raw),hashlib.sha256(retained_raw).hexdigest(),retained_mode)==RETAINED_PIN,
         "canonical shell retained helper differs")
 def module(suffix):
  namespace={"__name__":"hia.tests.worker_shell_path_merge_original_"+suffix,
             "__package__":"hia.tests","__file__":str(root/RETAINED)}
  exec(compile(retained_raw,str(root/RETAINED),"exec"),namespace)
  return namespace
 legacy=module("canonical_predecessor")
 def predecessor_read(path):
  value=read(path)
  if Path(path)==root/LIB:
   require(value==(current,mode),"canonical shell physical predecessor interval")
   return previous,mode
  return value
 legacy["_read"]=predecessor_read
 view=module("canonical_current")
 view["_read"]=read
 def recover(the_root,relative,actual=None):
  require(Path(the_root)==root and relative in (MAIN,LIB),
          "canonical shell undeclared retained projection")
  if relative==LIB:
   require(read(root/LIB)==(current,mode) and (actual is None or actual==current),
           "canonical shell retained callback current bytes")
   return legacy["recover_source"](root,relative,previous)
  return legacy["recover_source"](root,relative,actual)
 view["recover_source"]=recover
 def finish():
  require(all(_read(path)==row for path,row in observed.items()),
          "canonical shell complete source read interval")
  return {"path":PROOF,"bytes":PROOF_PIN[0],"sha256":PROOF_PIN[1],"mode":PROOF_PIN[2],
          "current":proof["after"],"retained_owner":proof["before"],
          "retained_reader":RETAINED,"retained_reader_pin":list(RETAINED_PIN),
          "complete_roundtrip":True,"physical_current_source_preserved":True,
          "retained_helper_functions_unchanged":True}
 return view,finish
def original_main_binding(root=ROOT):
 view,finish=_context(root)
 result=view["original_main_binding"](Path(root))
 return {**result,"canonical_library_source_inverse":finish()}
def original_audit_binding(root=ROOT):
 view,finish=_context(root)
 result=view["original_audit_binding"](Path(root))
 return {**result,"canonical_library_source_inverse":finish()}
