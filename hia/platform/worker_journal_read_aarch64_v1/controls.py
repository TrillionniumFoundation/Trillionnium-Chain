"""Original C11/C++17 reader caller with explicit ARM include and offset projection."""
from pathlib import Path
from hia.platform.worker_journal_read_aarch64_v1 import contract
from hia.platform.worker_journal_read.original import ROOT,require
from hia.platform.worker_journal_read.controls import caller_expected,caller_command

def caller_source():
 source=ROOT/"hia/platform/worker_journal_read/caller.c"
 raw=source.read_bytes()
 import hashlib
 require(hashlib.sha256(raw).hexdigest()=="d8b8565b827bbb5155a8960d19eb1c2a7a8af827e084723bf41164f9856a989e",
         "Complete unchanged original reader caller required")
 old='#include "worker_journal_read/worker_journal_read.h"'
 new='#include "worker_journal_read_aarch64_v1/worker_journal_read.h"'
 text=raw.decode();require(text.count(old)==1,"Unique original public header")
 text=text.replace(old,new,1)
 values={"IMAGE_BYTES":contract.IMAGE_BYTES,"RX_BYTES":contract.RX_BYTES,
         **{name.upper():value for name,value in contract.ENTRIES.items()}}
 for name,value in values.items():
  text=text.replace("@"+name+"@",str(value))
 require("@" not in text,"Complete actual ARM caller geometry")
 return text.encode()
