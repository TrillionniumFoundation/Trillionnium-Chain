"""Source-owned image pins. UNFROZEN is a mandatory refusal, never a fallback."""
import re
from .common import need
STATUS="UNFROZEN"
ARCHIVE={"bytes":0,"sha256":"UNFROZEN"}
OBJECT={"bytes":0,"sha256":"UNFROZEN"}
QUALIFICATION={"bytes":0,"sha256":"UNFROZEN"}
SOURCE_HEAD="UNFROZEN"

def qualified():
 need(STATUS=="QUALIFIED_FROM_ACTUAL_ARM_RUST_ORACLE","Schedule ARM image identity is not frozen")
 for value in(ARCHIVE,OBJECT,QUALIFICATION):
  need(set(value)=={"bytes","sha256"}and type(value["bytes"])is int and 0<value["bytes"]<=256<<20
       and isinstance(value["sha256"],str)and re.fullmatch("[0-9a-f]{64}",value["sha256"]),"source-owned qualified image pin")
 need(type(SOURCE_HEAD)is str and re.fullmatch("[0-9a-f]{40}",SOURCE_HEAD),"actual ARM qualification source head")
 return {"archive":dict(ARCHIVE),"object":dict(OBJECT)}
