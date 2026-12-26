"""Author the ARM callable append object around the exact actual HIA Reader image.

The HIA constructor retains the original request, tag, capacity and atomic-refusal
contract. Native reference instruction/data bytes are retained outside two exact
reader holes. This authoring unit does not claim ordinary stdin transport.
"""
from pathlib import Path
import argparse,hashlib,json
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN,unique_values
from hia.platform.worker_process_aarch64_v1 import elf_binding as elf
from hia.platform.worker_journal_read_aarch64_v1 import contract as reader

REQUEST=b"WJASIMG1"
REFERENCE_ID={"bytes":70304,"sha256":"12c21f3fdfc5a0f85f77a5c315a3cce8eee397a0ca995c59215abd00374f93d9"}

def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def need(value,message):
 if not value:raise ValueError(message)

def reference(raw,reader_image):
 need(identity(raw)==REFERENCE_ID,"complete actually qualified native append object")
 reader.inspect_image(reader_image)
 parts=elf.elf_parts(raw)
 need(parts["header"][0:3]==(1,183,1),"AArch64 relocatable reference")
 holes=[]
 for name,size,start,flags in ((".wja_read_rx",57344,0,6),(".wja_read_rw",4096,57344,3)):
  matches=[(i,s) for i,s in enumerate(parts["sections"]) if parts["names"][i]==name]
  need(len(matches)==1,"unique complete reader section")
  index,section=matches[0]
  need(section[2]==flags and section[5]==size and section[8]==4096 and section[4]%8==0 and size%8==0,"exact reader section geometry and storage")
  need(parts["section"](index)==reader_image[start:start+size],"all actual reader bytes unchanged")
  holes.append((section[4],size,start))
 need(len(raw)%8==0 and len(raw)<1<<20 and len(parts["relocations"])==12,"complete original constructor profile and actual relocation count")
 need(all(a[0]+a[1]<=b[0] for a,b in zip(holes,holes[1:])),"disjoint ordered reader holes")
 return holes

def generate(raw, reader_image):
    holes = reference(raw, reader_image)
    required = 8 + 61440
    size = len(raw)
    source = f'''hia-asm.v1 hepta.hia.program.v8 trnm_worker_journal_append_aarch64_shared_constructor_v1

fn f0(request:readbuf,image:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf,scratch:mutbuf)
  n:usize = buffer.len(request)
  expected:usize = const() {{"value":{required}}}
  valid:bool = compare.eq(n,expected)
  branch valid tag(request,image) refuse()
block tag(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  value:u64 = call(request,zero) {{"function":"wpio_read64"}}
  expected:u64 = const() {{"value":{int.from_bytes(REQUEST, "little")}}}
  valid:bool = compare.eq(value,expected)
  branch valid capacity(request,image) refuse()
block capacity(request:readbuf,image:mutbuf)
  n:usize = buffer.len(image)
  required:usize = const() {{"value":{size}}}
  valid:bool = compare.ge(n,required)
  branch valid construct(request,image) refuse()
block construct(request:readbuf,image:mutbuf)
  ignored:u64 = call(image) {{"function":"wpio_prefix"}}
'''
    for index in range(len(holes)):
        source += f'  copied_{index}:u64 = call(request,image) {{"function":"wja_copy_{index}"}}\n'
    source += f'''  size:u32 = const() {{"value":{size}}}
  ret(size)
block refuse()
  code:u32 = const() {{"value":4294967294}}
  ret(code)
end

'''
    source += MAIN[MAIN.index("fn wpio_read64"):MAIN.index("fn wpio_prefix")]
    source += MAIN[MAIN.index("fn wpio_prefix"):].replace('"value":4096', '"value":'+str(size))
    words = [(at, int.from_bytes(raw[at:at+8], "little")) for at in range(0, size, 8)
             if any(raw[at:at+8]) and not any(begin <= at < begin+length for begin, length, _ in holes)]
    groups = [words[start:start+128] for start in range(0, len(words), 128)]
    for index in range(len(groups)):
        source += f'  part_{index}:u64 = call(out) {{"function":"wja_literals_{index}"}}\n'
    source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, group in enumerate(groups):
        source += (f'fn wja_literals_{index}(out:mutbuf) -> (u64) effects(read,write,trap) entry(entry)\n'
                   'block entry(out:mutbuf)\n')
        for at, value in group:
            source += (f'  at_{at}:u64 = const() {{"value":{at}}}\n'
                       f'  value_{at}:u64 = const() {{"value":{value}}}\n'
                       f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) {{"function":"wpio_put64"}}\n')
        source += '  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n\n'
    for index, (target, length, start) in enumerate(holes):
        source += f'''fn wja_copy_{index}(request:readbuf,image:mutbuf) -> (u64) effects(read,write,trap) entry(entry)
block entry(request:readbuf,image:mutbuf)
  zero:u64 = const() {{"value":0}}
  jump loop(request,image,zero)
block loop(request:readbuf,image:mutbuf,index:u64)
  size:u64 = const() {{"value":{length}}}
  complete:bool = compare.eq(index,size)
  branch complete done() copy(request,image,index)
block copy(request:readbuf,image:mutbuf,index:u64)
  prefix:u64 = const() {{"value":{8+start}}}
  input_offset:u64 = int.add.wrap(index,prefix)
  input_index:usize = int.cast(input_offset) {{"mode":"wrap"}}
  byte:u8 = buffer.load(request,input_index)
  target:u64 = const() {{"value":{target}}}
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
    return (unique_values(source).rstrip('\n') + '\n').encode()

if __name__=="__main__":
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument("--reference",type=Path,required=True)
 parser.add_argument("--reader-image",type=Path,required=True)
 parser.add_argument("--output",type=Path,required=True)
 args=parser.parse_args()
 with args.output.open("xb") as output:
  output.write(generate(args.reference.read_bytes(),args.reader_image.read_bytes()))
