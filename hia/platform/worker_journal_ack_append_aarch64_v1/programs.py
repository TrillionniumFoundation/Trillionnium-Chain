"""Emit unchanged original Ack serialization and append admission with actual slices."""
from pathlib import Path
import hashlib
from . import borrowed_extents as entry
from hia.platform.worker_clock_aarch64_v1 import static_build as support

ROOT=Path(__file__).resolve().parents[3]
PROGRAMS={
 "append-policy":{"source":"hia/src/worker_agent/journal_append_policy.hepta",
  "bytes":7838,"sha256":"d0854d13c34e82573b464934fba5ed5d4e7d699f54409ba818efd444c0c60bc2",
  "core":"fe280a0e752138ca1c0c72c80977d29c774cb9f36f520e1501b28d6654a613e1",
  "imports":["abort"]},
 "ack-encoder":{"source":"hia/src/worker_agent/journal_ack_record_encode.hepta",
  "bytes":38880,"sha256":"27a68948b567a3c5f1bc76f9950d9bc53d9c63ff35c9fb588e503a3496207eb1",
  "core":"8d3a806ff97aff5b4dc7ba26c7ad0c2b833d05f94ccc3971c822b538f86ccf20",
  "imports":["abort","memcpy"]},
}

def build(api,role,output,compiler):
 support.need(role in PROGRAMS,"explicit Ack original-program role")
 spec=PROGRAMS[role];source=ROOT/spec["source"];raw=source.read_bytes()
 support.need(len(raw)==spec["bytes"] and hashlib.sha256(raw).hexdigest()==spec["sha256"],"complete original HIA program")
 output=Path(output);output.mkdir(mode=0o700)
 receipt,core,baseline=entry.build(api,source,output/"program.o",output/"bounded-program.o",compiler)
 current=(output/"program.o").read_bytes();reference=(output/"bounded-program.o").read_bytes()
 proof=entry.verify_emission(current,receipt,core,reference,baseline,api,compiler)
 support.need(receipt["core_sha256"]==baseline["core_sha256"]==spec["core"],"fixed original verified Core")
 support.need(receipt["binary_inventory"]["undefined"]==spec["imports"],"complete original direct API import roster")
 support.need(source.read_bytes()==raw,"complete original HIA source interval")
 return receipt,core,baseline,proof
