"""Author the exact Linux AArch64 Log platform object with the original constructor ABI.

Original HIA programs separately perform serialization and append admission.
This constructor retains source-owned platform instructions and makes no claim
that its literal ISA is rewritten business logic.
"""
from pathlib import Path
import argparse,hashlib
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN,unique_values
from hia.platform.worker_process_aarch64_v1 import elf_binding as elf

REQUEST=b"WJLAPOB1"
REFERENCE_ID={"bytes":4016,"sha256":"17e3ab5207b4528ccff7f38c4d415e8448f019e2f293e978e3bc2634bb01ed0c"}
PUBLIC=("trnm_worker_journal_append_log_borrowed_v1","trnm_worker_journal_log_append_event_v1","trnm_worker_journal_log_append_progress_v1")
IMPORTS=("trnm_worker_journal_append_v1","wjla_encode_hia")
def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def need(value,message):
 if not value:raise ValueError(message)
def reference(raw):
 need(identity(raw)==REFERENCE_ID,"complete actually assembled original ARM Log object")
 parts=elf.elf_parts(raw)
 need(parts["header"][0:3]==(1,183,1) and len(raw)%8==0 and 0<len(raw)<65536,"original bounded constructor extent and AArch64 relocatable object")
 need(sorted(s["name"] for s in parts["symbols"] if s["bind"] and s["index"]>0)==list(PUBLIC),"exact original three callable definitions")
 need(sorted(s["name"] for s in parts["symbols"] if s["name"] and not s["index"])==list(IMPORTS),"exact two original owner imports")
 alloc=[(i,s) for i,s in enumerate(parts["sections"]) if s[2]&2 and s[5]]
 need(len(alloc)==1 and parts["names"][alloc[0][0]]==".text" and alloc[0][1][2]==6,"complete platform text allocation")
 need(all(r["target_section"]==alloc[0][0] and r["type"]==283 and r["addend"]==0 for r in parts["relocations"]),"only complete original CALL26 platform transitions")
 need([(r["offset"],r["type"],r["symbol"]["name"],r["addend"]) for r in parts["relocations"]]==[(264,283,"wjla_encode_hia",0),(352,283,"trnm_worker_journal_append_v1",0)],"both actual original encoding/append transitions")
 need(sorted((s["name"],s["value"],s["size"],s["bind"],s["type"]) for s in parts["symbols"] if s["index"]==alloc[0][0] and s["type"]==2)==[("trnm_worker_journal_append_log_borrowed_v1",568,824,1,2),("trnm_worker_journal_log_append_event_v1",0,8,1,2),("trnm_worker_journal_log_append_progress_v1",8,8,1,2)],"three original complete callable extents")
 return raw

def generate(raw):
    raw = reference(raw)
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_log_append_aarch64_constructor_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  expected:usize = const() {{"value":8}}
  valid:bool = compare.eq(n,expected)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  actual:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(REQUEST, "little")}}}
  valid:bool = compare.eq(actual,expected)
  branch valid capacity(image) refuse()
block capacity(image:mutbuf)
  n:usize = buffer.len(image)
  expected:usize = const() {{"value":{len(raw)}}}
  valid:bool = compare.ge(n,expected)
  branch valid zero_start(image) refuse()
block zero_start(image:mutbuf)
  start:u64 = const() {{"value":0}}
  jump zero_loop(image,start)
block zero_loop(image:mutbuf,i:u64)
  maximum:u64 = const() {{"value":{len(raw)}}}
  done:bool = compare.eq(i,maximum)
  branch done constants(image) zero_byte(image,i)
block zero_byte(image:mutbuf,i:u64)
  at:usize = int.cast(i) {{"mode":"wrap"}}
  zero:u8 = const() {{"value":0}}
  _ = buffer.store(image,at,zero)
  one:u64 = const() {{"value":1}}
  next:u64 = int.add.wrap(i,one)
  jump zero_loop(image,next)
block constants(image:mutbuf)
'''
    for at in range(0, len(raw), 8):
        word = int.from_bytes(raw[at:at + 8], "little")
        if word:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  word_{at}:u64 = const() {{"value":{word}}}\n'
                       f'  stored_{at}:u64 = call(image,at_{at},word_{at}) {{"function":"wpio_put64"}}\n')
    source += (f'  result:u32 = const() {{"value":{len(raw)}}}\n  ret(result)\n'
               'block refuse()\n  code:u32 = const() {"value":4294967294}\n  ret(code)\nend\n')
    helpers = "\nfn wpio_read64" + MAIN.split("\nfn wpio_read64", 1)[1].split("\nfn wpio_prefix", 1)[0]
    return unique_values(source + helpers).rstrip("\n").encode() + b"\n"

if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument("--reference",type=Path,required=True)
 parser.add_argument("--output",type=Path,required=True)
 args=parser.parse_args()
 with args.output.open("xb") as stream:
  stream.write(generate(args.reference.read_bytes()))
