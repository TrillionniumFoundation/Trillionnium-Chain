"""Author the reviewed AArch64 ordinary File platform image as explicit HIA."""
from pathlib import Path
import argparse,hashlib,struct
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN,unique_values
BODY_BYTES=7961
BODY_SHA256="bd49cd8b920e9620026c230ff7345b035bec47dd66306b396ba1d46f90c664fe"
IMAGE_BYTES=12288
RX_BYTES=8192
REQUEST=b"WJFSTD01"
def reference(body):
 if len(body)!=BODY_BYTES or hashlib.sha256(body).hexdigest()!=BODY_SHA256:
  raise ValueError("Reviewed native AArch64 instruction image differs")
 ident=b"\x7fELF\x02\x01\x01"+bytes(9)
 header=struct.pack("<16sHHIQQQIHHHHHH",ident,3,183,1,4096,64,0,0,64,56,3,0,0,0)
 loads=struct.pack("<IIQQQQQQ",1,5,0,0,0,RX_BYTES,RX_BYTES,4096)
 loads+=struct.pack("<IIQQQQQQ",1,6,RX_BYTES,RX_BYTES,RX_BYTES,4096,4096,4096)
 loads+=struct.pack("<IIQQQQQQ",0x6474E551,6,0,0,0,0,0,16)
 image=header+loads+body
 if len(image)>IMAGE_BYTES or image[RX_BYTES:]!=bytes(len(image)-RX_BYTES):
  raise ValueError("Ordinary image code/state geometry differs")
 return image.ljust(IMAGE_BYTES,b"\0")
def generate(body):
 image=reference(body)
 source=f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_file_stdio_aarch64_emitter_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  eight:usize = const() {{"value":8}}
  valid:bool = compare.eq(n,eight)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(REQUEST,"little")}}}
  valid:bool = compare.eq(value,expected)
  branch valid capacity(image) refuse()
block capacity(image:mutbuf)
  n:usize = buffer.len(image)
  required:usize = const() {{"value":{IMAGE_BYTES}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(image) refuse()
block construct(image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
  size:u32 = const() {{"value":{IMAGE_BYTES}}}
  ret(size)
block refuse()
  code:u32 = const() {{"value":4294967294}}
  ret(code)
end

'''
 source+=MAIN[MAIN.index("fn wpio_read64"):MAIN.index("fn wpio_prefix")]
 source+=MAIN[MAIN.index("fn wpio_prefix"):].replace('"value":4096','"value":'+str(IMAGE_BYTES))
 for at in range(0,IMAGE_BYTES,8):
  value=int.from_bytes(image[at:at+8],"little")
  if value:
   source+=(f'  at_{at}:u64 = const() {{"value":{at}}}\n'
            f'  value_{at}:u64 = const() {{"value":{value}}}\n'
            f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) {{"function":"wpio_put64"}}\n')
 return unique_values(source+'  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n').encode()
if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument("--text",type=Path,required=True)
 parser.add_argument("--check",action="store_true")
 args=parser.parse_args();raw=generate(args.text.read_bytes())
 destination=Path(__file__).resolve().parents[1]/"emitter.hepta"
 if args.check:
  if destination.read_bytes()!=raw:raise ValueError("HIA platform constructor source differs")
 else:
  with destination.open("xb") as stream:stream.write(raw)
