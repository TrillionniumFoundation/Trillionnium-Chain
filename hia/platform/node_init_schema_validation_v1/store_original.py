"""Restore the exact frozen Node19 source; actual Node19 acceptance is separate."""
from pathlib import Path
import hashlib,json,stat
INVERSE_ID = {'bytes': 20477, 'sha256': '1f62361545c50fe6c30d2b653e2f9633d9f79b2152cfb3ff305be2e11290f207'}
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def need(ok,message):
 if not ok:raise ValueError(message)
def contract():
 path=Path(__file__).with_name("store_inverse.json")
 need(path.resolve(strict=True)==path and stat.S_ISREG(path.lstat().st_mode) and path.lstat().st_nlink==1,"Noncanonical schema inverse")
 raw=path.read_bytes();need(identity(raw)==INVERSE_ID,"Schema inverse identity differs")
 value=json.loads(raw);need(value["schema"]=="trnm.node-init-schema.store-inverse.v1","Schema inverse schema differs")
 return value
def recover_store(raw):
 value=contract();need(identity(raw)==value["current"],"Complete schema store differs")
 restored=raw
 for row in reversed(value["regions"]):
  before,after=bytes.fromhex(row["before_hex"]),bytes.fromhex(row["after_hex"])
  need(identity(before)==row["before"] and identity(after)==row["after"] and restored.count(after)==1,"Schema inverse region differs")
  restored=restored.replace(after,before,1)
 need(identity(restored)==value["original"],"Whole frozen Node19 store was not recovered")
 return restored
def recover_library(raw):
 row=contract()["library"];before,after=bytes.fromhex(row["before_hex"]),bytes.fromhex(row["after_hex"])
 need(raw==after and identity(raw)==row["current"] and identity(before)==row["original"],"Whole schema library inverse differs")
 return before
