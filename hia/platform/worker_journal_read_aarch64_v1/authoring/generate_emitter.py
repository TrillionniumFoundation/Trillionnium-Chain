"""Author the callable ARM platform image around exact original HIA validator text."""
from pathlib import Path
import argparse,struct
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN,unique_values
from hia.platform.worker_journal_read_aarch64_v1 import contract

def reference(body,file_image):
 if (len(body),contract.digest(body))!=(contract.FILLED_BODY_BYTES,contract.FILLED_BODY_SHA256):
  raise ValueError("Complete linked platform body differs")
 if (len(file_image),contract.digest(file_image))!=(12288,contract.FILE_IMAGE_SHA256):
  raise ValueError("Published actual HIA File dependency differs")
 ident=b"\x7fELF\x02\x01\x01"+bytes(9)
 header=struct.pack("<16sHHIQQQIHHHHHH",ident,3,183,1,0,64,0,0,64,56,3,0,0,0)
 segments=struct.pack("<IIQQQQQQ",1,5,0,0,0,contract.RX_BYTES,contract.RX_BYTES,4096)
 segments+=struct.pack("<IIQQQQQQ",1,6,contract.RX_BYTES,contract.RX_BYTES,contract.RX_BYTES,4096,4096,4096)
 segments+=struct.pack("<IIQQQQQQ",0x6474E551,6,0,0,0,0,0,16)
 image=header+segments+body+file_image
 contract.inspect_image(image)
 return image

def generate(body,file_image):
 image=reference(body,file_image)
 source=f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_read_aarch64_composer_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  exact:usize = const() {{"value":{8+contract.VALIDATOR_TEXT_BYTES}}}
  valid:bool = compare.eq(n,exact)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(contract.REQUEST,"little")}}}
  valid:bool = compare.eq(value,expected)
  branch valid capacity(request,image) refuse()
block capacity(request:readbuf,image:mutbuf)
  n:usize = buffer.len(image)
  required:usize = const() {{"value":{contract.IMAGE_BYTES}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(request,image) refuse()
block construct(request:readbuf,image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
  copied:u64 = call(request,image) {{"function":"wjra_validator_copy"}}
  size:u32 = const() {{"value":{contract.IMAGE_BYTES}}}
  ret(size)
block refuse()
  code:u32 = const() {{"value":4294967294}}
  ret(code)
end

'''
 source+=MAIN[MAIN.index("fn wpio_read64"):MAIN.index("fn wpio_prefix")]
 source+=MAIN[MAIN.index("fn wpio_prefix"):].replace('"value":4096','"value":'+str(contract.IMAGE_BYTES))
 words=[(at,int.from_bytes(image[at:at+8],"little")) for at in range(0,contract.IMAGE_BYTES,8)
        if any(image[at:at+8]) and not contract.VALIDATOR_IMAGE_AT<=at<contract.VALIDATOR_IMAGE_AT+contract.VALIDATOR_TEXT_BYTES]
 groups=[words[start:start+128] for start in range(0,len(words),128)]
 for i in range(len(groups)):
  source+=f'  part_{i}:u64 = call(out) {{"function":"wjra_literals_{i}"}}\n'
 source+='  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
 for i,group in enumerate(groups):
  source+=f'fn wjra_literals_{i}(out:mutbuf) -> (u64) effects(read,write,trap) entry(entry)\nblock entry(out:mutbuf)\n'
  for at,value in group:
   source+=(f'  at_{at}:u64 = const() {{"value":{at}}}\n'
            f'  value_{at}:u64 = const() {{"value":{value}}}\n'
            f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) {{"function":"wpio_put64"}}\n')
  source+='  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
 source+=f'''fn wjra_validator_copy(request:readbuf,image:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  jump loop(request,image,zero)
block loop(request:readbuf,image:mutbuf,index:u64)
  size:u64 = const() {{"value":{contract.VALIDATOR_TEXT_BYTES}}}
  complete:bool = compare.eq(index,size)
  branch complete done() copy(request,image,index)
block copy(request:readbuf,image:mutbuf,index:u64)
  prefix:u64 = const() {{"value":8}}
  input_offset:u64 = int.add.wrap(index,prefix)
  input_index:usize = int.cast(input_offset) {{"mode":"wrap"}}
  byte:u8 = buffer.load(request,input_index)
  target:u64 = const() {{"value":{contract.VALIDATOR_IMAGE_AT}}}
  output_offset:u64 = int.add.wrap(index,target)
  output_index:usize = int.cast(output_offset) {{"mode":"wrap"}}
  _ = buffer.store(image,output_index,byte)
  one:u64 = const() {{"value":1}}
  next:u64 = int.add.wrap(index,one)
  jump loop(request,image,next)
block done()
  zero:u64 = const() {{"value":0}}
  ret(zero)
end

'''
 return unique_values(source).encode().removesuffix(b"\n")

if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument("--body",type=Path,required=True)
 parser.add_argument("--file-image",type=Path,required=True)
 parser.add_argument("--check",action="store_true")
 args=parser.parse_args();raw=generate(args.body.read_bytes(),args.file_image.read_bytes())
 output=Path(__file__).resolve().parents[1]/"emitter.hepta"
 if args.check:
  if output.read_bytes()!=raw:raise ValueError("Explicit ARM reader HIA constructor source differs")
 else:
  with output.open("xb") as stream:stream.write(raw)
