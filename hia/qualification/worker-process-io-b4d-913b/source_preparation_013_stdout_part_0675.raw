"""Source-bound original std fixed Duration/None socket timeout differential qualification."""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
COMPILER_SHA='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
PARENT='a148b0c21cc5433bcb06a5e684516be0747b0261'
INGRESS_SHA='5c3fa400b4b7e9dc2d3331b0a37848e2d421c18d886abaaf6bb288e405f24f64'
FILES=('step.hepta','linux_x64.S','abi_check.c','socket_timeout.rs','CONTRACT.md','ingress-callers-original.txt',
 'rust-std-timeout-exact.rs','rust-std-timeout-forwarding-and-setsockopt-exact.rs','rust-std-cvt-exact.rs',
 'rust-std-zero-timeout-exact.rs','std-source-identities.json','qualify.py')
EXPECTED_OBJECTS={'direct':'32d538d7cb765fd736d9a14ca9e1f9ed01a802aa546c1681561241174cce44e0','selfhost':'60bd74179be9ed4f82652370bdc9e8120a3fe3b55aece2cf48893efb5d5def80'}
def ident(p):
 b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def run(argv,env,cwd,timeout=180):
 p=subprocess.run([str(x) for x in argv],env=env,cwd=cwd,capture_output=True,text=True,timeout=timeout)
 if p.returncode:raise RuntimeError((argv[0],p.returncode,p.stdout[-2000:],p.stderr[-2000:]))
 return p.stdout,p.stderr
def verify_original(a):
 if ident(a.original_ingress)['sha256']!=INGRESS_SHA:raise ValueError('original Git ingress bytes differ')
 lines=a.original_ingress.read_text().splitlines(keepends=True);excerpt='';counts=[]
 needles=['                        socket.set_read_timeout(Some(Duration::from_secs(5)))?;','                        socket.set_write_timeout(Some(Duration::from_secs(5)))?;','    stream.set_read_timeout(Some(Duration::from_secs(5)))?;','    stream.set_write_timeout(Some(Duration::from_secs(5)))?;']
 for needle in needles:
  hits=[i for i,l in enumerate(lines) if l.rstrip('\n')==needle];counts.append(len(hits))
  for i in hits:excerpt+=f'original lines {i-3+1}-{i+4}\n'+''.join(lines[i-3:i+4])+'\n'
 if counts!=[1,1,4,4] or (HERE/'ingress-callers-original.txt').read_text()!=excerpt.rstrip('\n')+'\n':raise ValueError('original caller contexts differ')
 std=a.rustc.parent.parent/'lib/rustlib/src/rust'
 identities=json.loads((HERE/'std-source-identities.json').read_text())
 names={'library/std/src/sys/net/connection/socket/unix.rs':'rust-std-timeout-exact.rs','library/std/src/sys/net/connection/socket/mod.rs':'rust-std-timeout-forwarding-and-setsockopt-exact.rs','library/std/src/sys/pal/unix/mod.rs':'rust-std-cvt-exact.rs','library/std/src/io/error.rs':'rust-std-zero-timeout-exact.rs'}
 if set(identities)!=set(names):raise ValueError('std source roster differs')
 for rel,name in names.items():
  p=std/rel
  if ident(p)!=identities[rel]:raise ValueError('original std source bytes differ '+rel)
  s=p.read_text()
  def fn(start):
   i=s.index(start);j=s.index('\n    }',i)+6;return s[i:j]
  if 'socket/unix.rs' in rel:t=fn('pub fn set_timeout(')
  elif 'socket/mod.rs' in rel:
   i=s.index('pub unsafe fn setsockopt<T>');j=s.index('\n}',i)+2;t=fn('pub fn set_read_timeout(')+'\n\n'+fn('pub fn set_write_timeout(')+'\n\n'+s[i:j]
  elif 'pal/unix' in rel:
   i=s.index('pub fn cvt<T: IsMinusOne>');j=s.index('\n}',i)+2;t=s[i:j]
  else:
   i=s.index('pub(crate) const ZERO_TIMEOUT:');j=s.index(';',i)+1;t=s[i:j]
  if (HERE/name).read_text()!=t+'\n':raise ValueError('retained exact fragment differs '+name)
 return identities
def main():
 p=argparse.ArgumentParser()
 for name in ('out','compiler','rustc','original-ingress'):p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args()
 if not all(x.is_absolute() for x in (a.out,a.compiler,a.rustc,a.original_ingress)):raise ValueError('absolute explicit paths required')
 out=a.out
 if out.is_relative_to(ROOT):raise ValueError('fresh external output required')
 out.mkdir()
 before={f:ident(HERE/f) for f in FILES}
 report={'status':'PENDING','source_parent':PARENT,'original_ingress_sha256':INGRESS_SHA,'source_identities':before,'actual_backends':{},'ordinary_consumer_activated':False,'production_activation':False,'whole_node_qualified':False,'whole_chain_native':False}
 def write(): (out/'result.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
 try:
  if ident(a.compiler)['sha256']!=COMPILER_SHA:raise ValueError('compiler differs')
  report['rust_std_source_identities']=verify_original(a)
  env={**os.environ,'PATH':str(a.rustc.parent)+':/usr/bin:/bin','LD_LIBRARY_PATH':str(a.rustc.parent.parent/'lib'),'PYTHONDONTWRITEBYTECODE':'1'}
  rust,_=run([a.rustc,'-V'],env,out)
  if not rust.startswith('rustc 1.95.0 '):raise ValueError('pinned Rust 1.95.0 required')
  report['rustc_version']=rust.strip();report['compiler_sha256']=COMPILER_SHA
  os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.path.insert(0,str(ROOT))
  from hia.tools.toolchain import build_native
  abi=out/'abi_check.o';transport=out/'linux_x64.o'
  run(['cc','-c',HERE/'abi_check.c','-o',abi],env,out);run(['cc','-c',HERE/'linux_x64.S','-o',transport],env,out)
  report['linux_abi_static_assertions_passed']=True;report['transport']=ident(transport)
  for backend in ('direct','selfhost'):
   print('START',backend,flush=True)
   obj=out/(backend+'.o');kw={} if backend=='direct' else {'compiler':a.compiler,'compiler_sha256':COMPILER_SHA}
   receipt,provenance=build_native(HERE/'step.hepta',obj,byte_exports=('f0',),kind='object',backend=backend,**kw)
   (out/(backend+'-receipt.json')).write_text(json.dumps(receipt,indent=2)+'\n');(out/(backend+'-provenance.json')).write_text(json.dumps(provenance,indent=2)+'\n')
   if ident(obj)['sha256']!=EXPECTED_OBJECTS[backend]:raise ValueError('native compiler output differs from exact preflight')
   exe=out/(backend+'-tests')
   run([a.rustc,'--edition=2021','--test',HERE/'socket_timeout.rs','-C','link-arg='+str(obj),'-C','link-arg='+str(transport),'-o',exe],env,out)
   stdout,stderr=run([exe,'--test-threads=1','--nocapture'],env,out,timeout=300)
   (out/(backend+'-tests.stdout')).write_text(stdout);(out/(backend+'-tests.stderr')).write_text(stderr)
   if '6 passed; 0 failed; 0 ignored' not in stdout:raise ValueError('actual test roster differs')
   trace=out/(backend+'-setsockopt.strace')
   run(['strace','-f','-s','64','-xx','-e','trace=setsockopt','-o',trace,exe,'exact_one_setsockopt_and_zero_duration_no_call','--exact','--test-threads=1'],env,out)
   lines=[l for l in trace.read_text().splitlines() if 'SO_RCVTIMEO' in l or 'SO_SNDTIMEO' in l]
   regex=r'setsockopt\(\d+, SOL_SOCKET, (SO_RCVTIMEO(?:_OLD)?|SO_SNDTIMEO(?:_OLD)?), \{tv_sec=(\d+), tv_usec=(\d+)\}, 16\)\s+= 0'
   parsed=[]
   for l in lines:
    m=re.search(regex,l)
    if m:
     parsed.append([m.group(1).replace('_OLD',''),int(m.group(2)),int(m.group(3))])
     continue
    # Older strace decodes SO_*TIMEO_OLD as raw bytes. Require all
    # sixteen LP64 timeval bytes, not an opaque/truncated pointer.
    raw=re.search(r'setsockopt\(\d+, SOL_SOCKET, (SO_RCVTIMEO(?:_OLD)?|SO_SNDTIMEO(?:_OLD)?), "((?:\\x[0-9a-f]{2}){16})", 16\)\s+= 0',l)
    if not raw:raise ValueError('actual timeout syscall trace differs '+l)
    b=bytes.fromhex(raw.group(2).replace(r'\x',''))
    parsed.append([raw.group(1).replace('_OLD',''),int.from_bytes(b[:8],'little',signed=True),int.from_bytes(b[8:],'little',signed=True)])
   expected=[['SO_RCVTIMEO',0,1],['SO_RCVTIMEO',0,0],['SO_SNDTIMEO',5,0],['SO_SNDTIMEO',0,0]]*2
   if parsed!=expected:raise ValueError('actual original/HIA one-call timeout roster differs')
   report['actual_backends'][backend]={'runtime_tests':6,'actual_timeout_calls':8,'actual_timeout_requests':parsed,'actual_zero_duration_no_call':True,'object':ident(obj),'test_elf':ident(exe),'trace':ident(trace),'test_stdout':ident(out/(backend+'-tests.stdout'))}
   write();print(backend,'PASS_REAL_TIMEOUT_TESTS',flush=True)
  if before!={f:ident(HERE/f) for f in FILES}:raise ValueError('standalone source interval changed')
  verify_original(a);report['source_interval_unchanged']=True;report['status']='PASS_STANDALONE_SOCKET_FIXED_TIMEOUT';write();print(report['status'],flush=True)
 except BaseException as e:
  report['status']='FAIL';report['error']=str(e);write();raise
if __name__=='__main__':main()
