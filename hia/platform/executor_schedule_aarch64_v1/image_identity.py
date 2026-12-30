"""Source-owned image pins. UNFROZEN is a mandatory refusal, never a fallback."""
import re
from .common import need
STATUS="QUALIFIED_FROM_ACTUAL_ARM_RUST_ORACLE"
ARCHIVE={'bytes': 226790, 'sha256': 'b95d6f8d5823fac34901fd1d8008ef47d7383be4b5786e1b7fa54b0ed6622e27'}
OBJECT={'bytes': 226616, 'sha256': 'bfd773c537df1d9e42dfd34bf8158532f59af3397e378283c0e7b743dd63cdab'}
QUALIFICATION={'bytes': 999357, 'sha256': '2a5622330fe97fa07453985b4d9fe9bd4f9ac00154cb80a45e5794edd2d34710'}
SOURCE_HEAD='b2105df1cb996276596fd77c5f567eb50366faab'

def qualified():
 need(STATUS=="QUALIFIED_FROM_ACTUAL_ARM_RUST_ORACLE","Schedule ARM image identity is not frozen")
 for value in(ARCHIVE,OBJECT,QUALIFICATION):
  need(set(value)=={"bytes","sha256"}and type(value["bytes"])is int and 0<value["bytes"]<=256<<20
       and isinstance(value["sha256"],str)and re.fullmatch("[0-9a-f]{64}",value["sha256"]),"source-owned qualified image pin")
 need(type(SOURCE_HEAD)is str and re.fullmatch("[0-9a-f]{40}",SOURCE_HEAD),"actual ARM qualification source head")
 return {"archive":dict(ARCHIVE),"object":dict(OBJECT)}
