"""Emit the unchanged original Log encoder Core with actual synchronous slices."""
from pathlib import Path
import hashlib
from . import borrowed_extents as entry
from hia.platform.worker_clock_aarch64_v1 import static_build as support

ROOT=Path(__file__).resolve().parents[3]
SOURCE="hia/src/worker_agent/journal_log_record_encode.hepta"
SOURCE_ID={"bytes":37989,"sha256":"1009c472273fd8390e4105f9ea3177c857d5969e73eb0f3ad1deca3dba253aa7"}
CORE_SHA256="838a7bee27eb53f34489bce6c5dc93dceb06bcc1129305ce0a0ea9b6dfdc8911"

def build(api,output,compiler):
 source=ROOT/SOURCE;raw=source.read_bytes()
 support.need({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}==SOURCE_ID,"complete original Log HIA source")
 output=Path(output);output.mkdir(mode=0o700)
 receipt,core,baseline=entry.build(api,source,output/"program.o",output/"bounded-program.o",compiler)
 current=(output/"program.o").read_bytes();reference=(output/"bounded-program.o").read_bytes()
 proof=entry.verify_emission(current,receipt,core,reference,baseline,api,compiler)
 support.need(receipt["core_sha256"]==baseline["core_sha256"]==CORE_SHA256,"fixed original verified Log Core")
 support.need(receipt["binary_inventory"]==baseline["binary_inventory"],"every actual original direct API import and export")
 support.need(source.read_bytes()==raw,"complete original Log HIA source interval")
 return receipt,core,baseline,proof
