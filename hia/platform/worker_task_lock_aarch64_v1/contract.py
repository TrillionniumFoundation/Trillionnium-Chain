"""AArch64 TaskExecutionLock: genuine HIA path, explicit native ownership."""
from pathlib import Path
import hashlib,json
from hia.platform.worker_journal_lock_aarch64_v1 import contract as lock_contract
from hia.platform.worker_process_aarch64_v1.elf_binding import elf_parts
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
REQUEST=b"WTLARM01"
KERNEL_PAGE_BYTES=4096
LINK_FLAGS=["-m","aarch64linux","-shared","-z","max-page-size=4096","-z","separate-code","-z","defs","-z","noexecstack","-z","relro","-z","now","--build-id=none","--hash-style=both","-Bsymbolic-functions"]
PUBLIC=("trnm_worker_task_lock_acquire_v1","trnm_worker_task_lock_release_v1","trnm_worker_task_lock_snapshot_v1")
PATH_SOURCE="hia/src/worker_agent/task_lock_path.hepta"
LOCK_SHA256="a6067e5a2165f8cc3ec4540861a7338b1ff631fef9ec7ab097e3b4faa6fa9d28"
OBJECT_BYTES=23496
OBJECT_SHA256="297812e7c7e3f46f8757164a66d67bd3934753cfbb1c0e0ef6d6510e7d021c77"
ORIGINAL_SHA256="479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"
def digest(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,message):
 if not ok:raise ValueError(message)
def identity(path):
 raw=Path(path).read_bytes();return {"bytes":len(raw),"sha256":digest(raw)}
def save(path,value):
 with Path(path).open("x") as stream:stream.write(json.dumps(value,sort_keys=True,indent=2)+"\n")
def lock_image(raw):
 require(lock_contract.IMAGE_SHA256==LOCK_SHA256 and digest(raw)==LOCK_SHA256,"Qualified AArch64 JournalLock image differs")
 return lock_contract.inspect_image(raw)
def offsets():
 return "".join(f".set wtl_{name},wtl_lock_image+{offset}\n" for name,offset in sorted(lock_contract.ENTRIES.items()))+".set wtl_file_fatal,wtl_lock_image+11000\n"
def image_holes(raw):
 require(len(raw)==OBJECT_BYTES and digest(raw)==OBJECT_SHA256,"Exact source-owned AArch64 platform object differs")
 ep=elf_parts(raw);require(ep["header"][0]==1,"AArch64 ET_REL required")
 result=[]
 for name,size,start,flags in ((".wtl_lock_rx",16384,0,6),(".wtl_lock_rw",4096,16384,3)):
  found=[i for i,n in enumerate(ep["names"]) if n==name];require(len(found)==1,"Unique embedded image section required")
  s=ep["sections"][found[0]]
  require(s[5]==size and s[2]==flags and s[8]==4096 and s[4]%8==0,"Embedded image geometry differs")
  result.append((s[4],size,start))
 return result
