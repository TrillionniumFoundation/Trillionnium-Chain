"""Source-owned image pins. UNFROZEN is a mandatory refusal, never a fallback."""
import re
from .common import need
STATUS="QUALIFIED_FROM_ACTUAL_ARM_RUST_ORACLE"
ARCHIVE={'bytes': 197206, 'sha256': 'b1fdc3e05ff13634d7659821b2077e5083ab45f6eeb4fd1ec1134e2c4c91c980'}
OBJECT={'bytes': 197032, 'sha256': '0f06ebdde93e20fea21565ceb675295b07dca4020212194a91ad64b5e5c804ac'}
QUALIFICATION={'bytes': 769848, 'sha256': 'b98bdaa84525adcf91be797450562e7402e29864267af0bcbab4f604a8ff3bf4'}
SOURCE_HEAD='b2105df1cb996276596fd77c5f567eb50366faab'

def qualified():
 need(STATUS=="QUALIFIED_FROM_ACTUAL_ARM_RUST_ORACLE","Profile ARM image identity is not frozen")
 for value in(ARCHIVE,OBJECT,QUALIFICATION):
  need(set(value)=={"bytes","sha256"}and type(value["bytes"])is int and 0<value["bytes"]<=256<<20
       and isinstance(value["sha256"],str)and re.fullmatch("[0-9a-f]{64}",value["sha256"]),"source-owned qualified image pin")
 need(type(SOURCE_HEAD)is str and re.fullmatch("[0-9a-f]{40}",SOURCE_HEAD),"actual ARM qualification source head")
 return {"archive":dict(ARCHIVE),"object":dict(OBJECT)}
