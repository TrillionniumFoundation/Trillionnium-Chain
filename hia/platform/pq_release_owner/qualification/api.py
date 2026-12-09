"""Qualification-only declarations for ordinary public native C calls."""
from pathlib import Path
import ctypes as C,fcntl,hashlib,os
P=C.c_void_p;U=C.c_uint64
class Result(C.Structure):_fields_=[("status",U),("value",P)]
class View(C.Structure):_fields_=[("data",P),("size",U)]
RELEASE={
 "root_from_rlr1":(Result,P,U),"root_rlr1":(View,P),
 "root_signing_message":(Result,P),"root_digest":(Result,P),
 "initial_prepare_pinned":(Result,P,P,U),"initial_matches_root":(U,P,P,P),
 "bootstrap_pinned":(Result,P,P,U),"bootstrap_pinned_with_material":(Result,P,P,U,P),
 "authority_checkpoint":(View,P),"authority_root_digest":(View,P),
 "authority_root_generation":(U,P),"authority_role_version":(U,P,U),
 "authority_current_content":(View,P,U),"message_bytes":(View,P),"digest_bytes":(View,P),
 "text_bytes":(View,P),"error_code":(U,P),"error_display":(Result,P),"kind":(U,P),"drop":(U,P)}
PQ={"seed_copy":(Result,P,U),"public_spki_from_seed":(Result,P),
    "identity_spki":(View,P),"identity_key_id":(View,P),"drop":(U,P),"kind":(U,P)}
def buffer(raw):return C.create_string_buffer(raw,max(1,len(raw)))
def data(view):
 assert bool(view.data) or view.size==0
 return C.string_at(view.data,view.size) if view.size else b""
def load(path,sha):
 raw=Path(path).read_bytes();assert hashlib.sha256(raw).hexdigest()==sha
 fd=os.memfd_create("pq-release-initial-owner",os.MFD_ALLOW_SEALING)
 try:
  at=0
  while at<len(raw):
   n=os.write(fd,raw[at:]);assert n>0;at+=n
  fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
  library=C.CDLL("/proc/self/fd/"+str(fd))
 finally:os.close(fd)
 tables=[]
 for prefix,signatures in (("trnm_pq_",PQ),("trnm_pq_release_",RELEASE)):
  functions={}
  for name,types in signatures.items():
   f=getattr(library,prefix+name);f.restype=types[0];f.argtypes=list(types[1:]);functions[name]=f
  tables.append(functions)
 return library,*tables
