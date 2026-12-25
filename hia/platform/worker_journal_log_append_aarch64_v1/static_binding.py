"""Extend the unchanged static Ack inspector to the two actual Log members.

Only the explicit member roster is extended. The original complete ELF,
dynamic-symbol, relocation, Reader geometry and runtime checks are reused in
private function namespaces; no original module globals are changed.
"""
from pathlib import Path
from types import FunctionType
import copy
import hashlib
from hia.platform.worker_journal_ack_append_aarch64_v1 import static_binding as original

ORIGINAL_ID={"bytes":15394,"sha256":"8e26533748a8ff9ef5affc28507fca0e609e93ee08395fb6804f865895ac839c"}
LOG_PUBLIC=("trnm_worker_journal_append_log_borrowed_v1",
            "trnm_worker_journal_log_append_event_v1",
            "trnm_worker_journal_log_append_progress_v1")
LOG_ROLES={
 "log-adapter":{"entry":"trnm_worker_journal_log_append_event_v1",
                "exports":list(LOG_PUBLIC),
                "imports":["trnm_worker_journal_append_v1","wjla_encode_hia"]},
 "log-encoder":{"entry":"wjla_encode_hia","exports":["wjla_encode_hia"],
                "imports":["abort","memcpy"]},
}
def private_inspector():
 raw=Path(original.__file__).read_bytes()
 original.need({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}==ORIGINAL_ID,
               "complete fixed original Ack static inspector")
 original_roles=copy.deepcopy(original.ROLES)
 scope=dict(vars(original));scope["ROLES"]={**copy.deepcopy(original_roles),**copy.deepcopy(LOG_ROLES)}
 original.need(len(scope["ROLES"])==8 and set(LOG_ROLES).isdisjoint(original_roles),
               "only the exact two additive Log members")
 scope["ACK_PUBLIC"]=tuple(original.ACK_PUBLIC)+LOG_PUBLIC
 for name in ("bind_object","original_rust_runtime","inspect_static"):
  function=getattr(original,name)
  clone=FunctionType(function.__code__,scope,function.__name__,function.__defaults__,function.__closure__)
  clone.__kwdefaults__=copy.copy(function.__kwdefaults__)
  clone.__annotations__=dict(function.__annotations__)
  scope[name]=clone
 original.need(original.ROLES==original_roles and scope["bind_object"].__code__ is original.bind_object.__code__
               and scope["original_rust_runtime"].__code__ is original.original_rust_runtime.__code__
               and scope["inspect_static"].__code__ is original.inspect_static.__code__,
               "all original complete function code and module globals retained")
 return scope

def inspect_static(path,objects,image,*,command,fixture=None,original_rust=None):
 scope=private_inspector()
 result=scope["inspect_static"](path,objects,image,command=command,
                                fixture=fixture,original_rust=original_rust)
 bindings=result.pop("complete_six_object_text")
 original.need(set(bindings)==set(scope["ROLES"]) and len(bindings)==8
               and all(value["all_text_bytes_equal"] for value in bindings.values()),
               "all eight complete original and new native objects")
 result.update(complete_eight_object_text=bindings,complete_native_objects=8,
               complete_shared_ack_objects=6,complete_log_objects=2,
               shared_ack_inspector_identity=ORIGINAL_ID,
               private_roster_extension_only=True,original_inspector_globals_modified=False,
               one_append_reader_cache=True)
 return result
