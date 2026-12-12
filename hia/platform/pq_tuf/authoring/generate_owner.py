"""Author fixed syscall bytes; the actual product is emitted by native HIA."""
from pathlib import Path
import argparse,hashlib,struct,subprocess,tempfile
from hia.platform.worker_proc_identity.authoring.generate_emitter import MAIN,unique_values
HERE=Path(__file__).resolve().parents[1]
PREFIX=4096
def reference():
 with tempfile.TemporaryDirectory(prefix='trnm-tuf-owner-author-') as name:
  d=Path(name);obj=d/'adapter.o';text=d/'adapter.text'
  subprocess.run(['as','--64',HERE/'adapter_linux_x64.S','-o',obj],check=True,capture_output=True,timeout=30,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
  reloc=subprocess.run(['readelf','-rW',obj],check=True,capture_output=True,timeout=30,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
  if b'There are no relocations' not in reloc.stdout or reloc.stderr:raise ValueError('Unresolved owner relocation')
  subprocess.run(['objcopy','--only-section=.text','-O','binary',obj,text],check=True,capture_output=True,timeout=30,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'})
  raw=text.read_bytes()
 ident=b'\x7fELF\x02\x01\x01'+bytes(9)
 header=struct.pack('<16sHHIQQQIHHHHHH',ident,2,62,1,0x4000B0,64,0,0,64,56,2,0,0,0)
 load=struct.pack('<IIQQQQQQ',1,5,0,0x400000,0x400000,0,0,4096)
 stack=struct.pack('<IIQQQQQQ',0x6474E551,6,0,0,0,0,0,16)
 prefix=header+load+stack+raw
 if len(prefix)>PREFIX:raise ValueError('Owner overlaps native kernel')
 return prefix.ljust(PREFIX,b'\0'),raw
def generate():
 prefix,raw=reference()
 source=MAIN.replace('trnm_worker_proc_identity_emitter_v1','trnm_pq_tuf_message_owner_emitter_v1')
 if source.count('compare.le(mode,one)')!=1:raise ValueError('Unexpected emitter selector')
 source=source.replace('compare.le(mode,one)','compare.eq(mode,zero)')
 for at in range(0,PREFIX,8):
  value=int.from_bytes(prefix[at:at+8],'little')
  if value:source+=(f'  at_{at}:u64 = const() {{"value":{at}}}\n'
    f'  value_{at}:u64 = const() {{"value":{value}}}\n'
    f'  ignored_{at}:u64 = call(out,at_{at},value_{at}) {{"function":"wpio_put64"}}\n')
 return unique_values(source+'  zero:u64 = const() {"value":0}\n  ret(zero)\nend\n').encode(),raw
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');args=p.parse_args()
 source,raw=generate();target=HERE/'emitter.hepta'
 if args.check:
  if target.read_bytes()!=source:raise ValueError('Native emitter source differs')
 else:target.write_bytes(source)
 print({'emitter_sha256':hashlib.sha256(source).hexdigest(),'adapter_bytes':len(raw),'adapter_sha256':hashlib.sha256(raw).hexdigest()})
