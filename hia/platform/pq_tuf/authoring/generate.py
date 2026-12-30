"""Author native canonicalization; dependency functions remain byte-identical."""
from pathlib import Path
import hashlib,json,os,re,sys
ROOT=Path(__file__).resolve().parents[4];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from hia.platform.execution_state.build import declarations
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source,signatures
HELPERS=('hia/platform/execution_state/value.hepta','hia/src/codec/json_primitives.hepta',
 'hia/src/crypto/sha512_stream.hepta','hia/src/crypto/sha512_arena.hepta')
def generate():
 sys.path.insert(0,os.environ['HIA_TOOLCHAIN_ROOT'])
 from hepta.hia_agent_assembly import assemble_program
 functions={};api={};hashes={}
 for name in HELPERS:
  raw=(ROOT/name).read_bytes();hashes[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
  parsed=declarations(raw);sigs=signatures(raw.decode());parsed.pop('f0',None);sigs.pop('f0',None)
  if set(parsed)&set(functions):raise ValueError('Ambiguous helper')
  functions.update(parsed);api.update(sigs)
 own=compile_source((HERE/'presign.py').read_text(),api,program='trnm_pq_tuf_presigning_v1').encode()
 names=set(declarations(own))
 pending={n.decode() for n in re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"',own)}-names;selected=set()
 while pending:
  name=pending.pop()
  if name in selected:continue
  if name not in functions:raise ValueError('Unknown helper: '+name)
  selected.add(name);pending.update({n.decode() for n in re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"',functions[name])}-selected-names)
 combined=own+b''.join(functions[name] for name in sorted(selected));assemble_program(combined)
 return combined,{'schema':'trnm.pq-tuf-presigning-authoring.v1','source_sha256':hashlib.sha256(combined).hexdigest(),
 'bytes':len(combined),'functions':len(declarations(combined)),'byte_identical_helpers':sorted(selected),
 'helper_sources':hashes,'runtime_host_proxy':False,'qualified':False}
if __name__=='__main__':
 target=Path(sys.argv[1]);target.mkdir(mode=0o700);raw,receipt=generate()
 (target/'presign.hepta').write_bytes(raw);(target/'authoring.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
 print(json.dumps(receipt,sort_keys=True))
