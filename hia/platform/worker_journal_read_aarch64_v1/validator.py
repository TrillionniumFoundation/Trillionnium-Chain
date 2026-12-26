"""Emit the unchanged original stream validator with an explicit reader slice ABI."""
from pathlib import Path
from hia.platform.worker_clock_aarch64_v1 import static_build as support
from hia.platform.worker_journal_read_aarch64_v1 import borrowed_extents,contract
ROOT=Path(__file__).resolve().parents[3]
SOURCE=ROOT/"hia/src/worker_agent/journal_stream_validate.hepta"
need,identity,read,jb=support.need,support.identity,support.read,support.jb

def build(api,output,compiler):
 output=Path(output);need(not output.exists() and output.parent.resolve()==output.parent,"Fresh reader validator directory")
 output.mkdir(mode=0o700)
 source=read(SOURCE)[0]
 need(len(source)==28810 and identity(source)["sha256"]==contract.VALIDATOR_SOURCE_SHA256,"Unchanged complete original HIA program")
 receipt,core,reference=borrowed_extents.build(api,SOURCE,output/"validator.o",output/"bounded-validator.o",compiler)
 raw=read(output/"validator.o")[0];bounded=read(output/"bounded-validator.o")[0]
 need(identity(raw)=={"bytes":36408,"sha256":contract.VALIDATOR_OBJECT_SHA256},"Independently bound original ARM object")
 need(receipt["core_sha256"]==reference["core_sha256"]==contract.VALIDATOR_CORE_SHA256,"Exact original self-hosted Core")
 need(receipt["binary_inventory"]["undefined"]==["abort"],"Only the original complete validator import")
 proof=borrowed_extents.verify_emission(raw,receipt,core,bounded,reference,api,compiler)
 for name,value in (("validator.receipt.json",receipt),("bounded-validator.receipt.json",reference),
                    ("validator.core.json",core),("entry-preservation.json",proof)):
  with (output/name).open("xb") as stream:stream.write(jb(value))
 need(read(SOURCE)[0]==source,"Original HIA source interval")
 return receipt,core,reference,proof
