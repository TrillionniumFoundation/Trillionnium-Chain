from __future__ import annotations
import ast, ctypes, ctypes.util, hashlib, json, math, os, random, shutil, struct, subprocess, sys, time
from pathlib import Path
D=Path(__file__).resolve().parent; S=D/'source'; sys.path.insert(0,str(S))
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import checked_source
# Exact retained public oracle definitions, without invoking unrelated test setup.
reference=(S/'hia/tests/test_bench_profile.py').read_text(); tree=ast.parse(reference)
names={'digest','bits','number','MPFRValue','MPFRReference','logarithm_inputs'}; constants={'ONE','HARD_CASES'}
for node in tree.body:
 if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names or isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id in constants for t in node.targets):
  exec(compile(ast.get_source_segment(reference,node),'<exact retained oracle fragment>','exec'),globals())
assert callable(logarithm_inputs)
values=logarithm_inputs(); specials=[0,1<<63,0x7ff0000000000000,0xfff0000000000000,0x8000000000000001,0xbff0000000000000,0xffefffffffffffff]
for sign in (0,1<<63): specials += [sign|0x7ff0000000000000|p for p in (1,0x123,1<<51,(1<<51)+0x456,(1<<52)-1)]
# The original adapter L/F arms and float helper are retained verbatim. This is
# a projection of the independent Rust numerical oracle, not the full executor.
rs=(S/'hia/tests/rust_bench_profile_reference.rs').read_text(); fl=rs[rs.index('fn float('):rs.index('fn integer(')]; arms=rs[rs.index('            "L" => {'):rs.index('            "P" =>')]; main=rs[rs.index('fn main()'):]; main=main.replace(arms+'            "P" => profile(&words),\n',arms); assert 'profile(&words)' not in main and arms in main
(D/'rust_log_reference.rs').write_text('use std::io::{self, BufRead};\n'+fl+main)
subprocess.run(['rustc','--edition=2021','--deny=warnings',str(D/'rust_log_reference.rs'),'-o',str(D/'rust_log_reference')],check=True)
raw=''.join(f'L {v:016x}\n' for v in values+specials).encode(); (D/'original-input.raw').write_bytes(raw); rust=subprocess.run([str(D/'rust_log_reference')],input=raw,capture_output=True,check=True); assert not rust.stderr; (D/'original-output.raw').write_bytes(rust.stdout); refs=rust.stdout.decode().splitlines();assert len(refs)==len(values)+len(specials)
mpfr=MPFRReference(); mpfr_source={k:v for k,v in mpfr.identity.items() if k!='path'}; expected=[mpfr.ln(v) for v in values]
log=S/'hia/src/bench/logarithm.hepta'; stock=(D/'logarithm-stock.hepta').read_bytes(); candidate=(D/'logarithm-candidate.hepta').read_bytes(); modules={}; result={}; start=time.monotonic()
for backend in ('selfhost','direct'):
 for label,data in [('stock',stock),('candidate',candidate)]:
  log.write_bytes(data); m=NativeModule(log,byte_exports=('f0',),backend=backend); modules[(backend,label)]=m; shutil.copyfile(m.library,D/f'{backend}-{label}.so'); r=m.receipt; result[backend+'-'+label]={'artifact_sha256':m.artifact_sha256,'artifact_bytes':m.library.stat().st_size,'chain_migration':r['chain_migration'],'exports':r['exports']}; print('built',backend,label,m.artifact_sha256,flush=True)
log.write_bytes(stock)
# The actual original corpus, specials, extra near-one and subnormal cases,
# varied scratch patterns, malformed frames and short capacity controls.
base=b'BLOG0001'; frame=lambda v:base+struct.pack('<Q',v)
controlled=[1,2,(1<<52)-1,1<<52,ONE-1,ONE,ONE+1,0x3dc613955dc802f8,0x7fefffffffffffff,*specials]
extra=[]
for pattern in (bytes(1041),bytes(range(256))*4+bytes(range(17)),b'\xff'*1041):
 for v in controlled:extra.append((frame(v),bytes(range(33)),pattern,0,v))
frame_one=frame(ONE); refusals=[(frame_one[:n],b'\xa5'*16,b'\xc3'*1024,1,None) for n in range(16)]
refusals += [(frame_one+b'x',b'\xa5'*16,b'\xc3'*1024,1,None),(b'X'+frame_one[1:],b'\xa5'*16,b'\xc3'*1024,2,None)]
refusals += [(frame_one,b'\xa5'*n,b'\xc3'*1024,100,None) for n in (0,1,7,15)] + [(frame_one,b'\xa5'*16,b'\xc3'*n,100,None) for n in (0,1,127,1023)]
rows=[(frame(v),b'\xa5'*33,b'\xc3'*1041,0,v) for v in values+specials]+extra+refusals
records={}; prior_outputs=None
for backend in ('selfhost','direct'):
 stage={0:0,128:0,256:0}; outdig=hashlib.sha256(); checks=0; subtime=time.monotonic(); actual_values=[]; platform_diffs=[]
 for i in range(0,len(rows),64):
  batch=rows[i:i+64]; cases=[('f0',[x,y,z]) for x,y,z,_,_ in batch]; a=modules[(backend,'stock')].call_many(cases,timeout=60); b=modules[(backend,'candidate')].call_many(cases,timeout=60)
  for j,(meta,old,new) in enumerate(zip(batch,a,b)):
   x,y,z,status,v=meta; old.require_returned();new.require_returned();assert old.value==new.value==status and old.arguments==new.arguments,(backend,i+j,'actual full backing mismatch');assert new.arguments[0]==x
   outdig.update(struct.pack('<I',status));outdig.update(new.arguments[1]);outdig.update(new.arguments[2]);checks+=1
   if status: assert new.arguments==[x,y,z];continue
   actual,precision=struct.unpack_from('<QQ',new.arguments[1]);assert new.arguments[1][16:]==y[16:] and new.arguments[2][1024:]==z[1024:];stage[precision]+=1
   if i+j < len(values):
    assert actual==expected[i+j],(hex(v),'MPFR'); actual_values.append(actual)
    if v!=ONE:
     L=precision//32+1; span=8*L; ends=[]
     for slot in (11,12):
      digits=struct.unpack_from('<'+'Q'*L,new.arguments[2],slot*span);assert all(d<2**32 for d in digits);ends.append(sum(d<<(32*k) for k,d in enumerate(digits)))
     assert ends[1]-ends[0]==1<<21 and mpfr.encloses(v,precision,*ends)
    else: assert precision==0
   if i+j < len(values)+len(specials):
    refbits=int(refs[i+j][3:].split('|')[0],16);assert refs[i+j].startswith('ok ')
    if actual!=refbits:platform_diffs.append({'input':f'{v:016x}','native':f'{actual:016x}','rust':f'{refbits:016x}','text':refs[i+j].split('|')[1]})
    if i+j>=len(values):assert actual==refbits and precision==0 and new.arguments[2]==z[:1008]+bytes(8)+z[1016:]
    if v==0x3dc613955dc802f8: assert precision==256
  if i%1024==0:print('progress',backend,i,len(rows),flush=True)
 assert stage[128] and stage[256]; records[backend]={'complete_backing_pairs':checks,'complete_output_and_scratch_sha256':outdig.hexdigest(),'precision_counts':stage,'mpfr_finite_pairs':len(values),'mpfr_interval_enclosures':len(values)-1,'special_pairs':len(specials),'extra_pattern_pairs':len(extra),'atomic_refusals':len(refusals),'platform_raw_differences':platform_diffs,'duration_seconds':time.monotonic()-subtime}; print('parity complete',backend,checks,outdig.hexdigest(),flush=True)
 if prior_outputs is None: prior_outputs=outdig.hexdigest()
 else:assert prior_outputs==outdig.hexdigest()
# Preserve original four-place reference behavior for every finite bit result.
fmt_input=''.join(f'F {v:016x}\n' for v in expected).encode(); fmt=subprocess.run([str(D/'rust_log_reference')],input=fmt_input,capture_output=True,check=True); assert not fmt.stderr
assert all(a.split('|')[1]==b.split('|')[1] for a,b in zip(fmt.stdout.decode().splitlines(),refs[:len(values)]))
mpfr.close(); [m.close() for m in modules.values()]
report={'schema':'trnm.bench-radix256-exact-fraction-experimental.v1','results':records,'builds':result,'mpfr':mpfr_source,'original_rust_oracle_projection':{'source_sha256':digest((D/'rust_log_reference.rs').read_bytes()),'original_adapter_sha256':digest(rs.encode()),'binary_sha256':digest((D/'rust_log_reference').read_bytes()),'input_sha256':digest(raw),'output_sha256':digest(rust.stdout),'finite_final_rust_text_pairs':len(values)},'stock_source_sha256':digest(stock),'candidate_source_sha256':digest(candidate),'whole_report_cost_closed':False,'production_activation':False,'physical_arm_qualified':False,'duration_seconds':time.monotonic()-start}; (D/'parity-result.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n');print('PASS',digest((D/'parity-result.json').read_bytes()),flush=True)
