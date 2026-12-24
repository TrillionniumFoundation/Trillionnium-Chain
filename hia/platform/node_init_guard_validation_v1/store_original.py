"""Restore the exact frozen Node18 source; actual Node18 acceptance is separate."""
from pathlib import Path
import hashlib,json,stat
INVERSE_ID = {'bytes': 25931, 'sha256': '036e5580baf26036d4ebc994f67e79edd30f356e46cf66507a07eabb6feeed9e'}
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def need(ok,message):
 if not ok:raise ValueError(message)
def contract():
 path=Path(__file__).with_name("store_inverse.json")
 need(path.resolve(strict=True)==path and stat.S_ISREG(path.lstat().st_mode) and path.lstat().st_nlink==1,"Noncanonical guard inverse")
 raw=path.read_bytes();need(identity(raw)==INVERSE_ID,"Guard inverse identity differs")
 value=json.loads(raw);need(value["schema"]=="trnm.node-init-guards.store-inverse.v1","Guard inverse schema differs")
 return value
def recover_store(raw):
 value=contract();need(identity(raw)==value["current"],"Complete guard store differs")
 restored=raw
 for row in reversed(value["regions"]):
  before,after=bytes.fromhex(row["before_hex"]),bytes.fromhex(row["after_hex"])
  need(identity(before)==row["before"] and identity(after)==row["after"] and restored.count(after)==1,"Guard inverse region differs")
  restored=restored.replace(after,before,1)
 need(identity(restored)==value["original"],"Whole frozen Node18 store was not recovered")
 return restored
def recover_library(raw):
 row=contract()["library"];before,after=bytes.fromhex(row["before_hex"]),bytes.fromhex(row["after_hex"])
 need(raw==after and identity(raw)==row["current"] and identity(before)==row["original"],"Whole guard library inverse differs")
 return before
