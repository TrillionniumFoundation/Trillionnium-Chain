"""Emit normalized parsed Values with unchanged reviewed presign helpers."""
from pathlib import Path
import argparse,hashlib,json,os,re,sys
ROOT=Path(__file__).resolve().parents[4]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT));sys.path.insert(0,os.environ["HIA_TOOLCHAIN_ROOT"])
from hia.platform.execution_state.build import declarations
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source,signatures
from hepta.hia_agent_assembly import assemble_program
PIN="4fb6e99a6abb95c4cbc150960446a6ea63b7f1d76b30826431f6622bd844d5e1"
def generate():
 raw=(ROOT/"hia/platform/pq_tuf/presign.hepta").read_bytes()
 if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError("Reviewed presign changed")
 funcs=declarations(raw);api=signatures(raw.decode());funcs.pop("f0");api.pop("f0")
 own=compile_source((HERE/"normalize_value.py").read_text(),api,program="trnm_tuf_normalized_value_owner_v1").encode()
 names=set(declarations(own))
 refs=lambda data:{n.decode() for n in re.findall(rb'"function":"([A-Za-z_][A-Za-z_0-9]*)"',data)}
 pending=refs(own)-names;selected=set()
 while pending:
  name=pending.pop()
  if name in selected:continue
  if name not in funcs:raise ValueError("Unknown helper "+name)
  selected.add(name);pending.update(refs(funcs[name])-selected-names)
 result=own+b"".join(funcs[name] for name in sorted(selected));assemble_program(result)
 return result,{"schema":"trnm.pq-tuf-value-authoring.v1","presign_source_sha256":PIN,"source_sha256":hashlib.sha256(result).hexdigest(),
 "bytes":len(result),"functions":len(declarations(result)),
 "byte_identical_helpers":{name:hashlib.sha256(funcs[name]).hexdigest() for name in sorted(selected)},
 "runtime_host_proxy":False,"qualified":False}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
 raw,proof=generate();target=HERE.parent/"value.hepta"
 if a.check:
  if target.read_bytes()!=raw:raise ValueError("Value source differs")
 else:target.write_bytes(raw)
 a.receipt.write_text(json.dumps(proof,indent=2,sort_keys=True)+"\n");print(json.dumps(proof,sort_keys=True))
