"""Text authoring only; native HIA admission/emission remains required."""
import argparse,ast,hashlib,importlib.util,json,re,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent.parent
SSA_SHA256="5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e"
WITNESS_SHA256="18684092d5a701e4a11587361b0181d2ce80e8ec194e3092b7e6276b9a81a561"
HELPERS=("cp_read","cp_get","cp_put","cp_copy","cp_wcopy","cp_equal","cp_equal_read","cp_compare")
def derive(root):
 helper=root/"hia/platform/model_state_owner/authoring/structured_ssa.py"
 witness=root/"trillionnium/crates/trnm-pon-node/src/pq_rollback_witness.rs"
 assert hashlib.sha256(helper.read_bytes()).hexdigest()==SSA_SHA256
 original=witness.read_bytes()
 assert hashlib.sha256(original).hexdigest()==WITNESS_SHA256
 spec=importlib.util.spec_from_file_location("wc13_frozen_ssa",helper)
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 cp=root/"hia/src/control_plane/core.hepta";signatures=module.signatures(cp.read_text())
 api={name:signatures[name] for name in HELPERS}
 domain_sources=[]
 for label,size in (("REQUEST",44),("REPLY",42)):
  match=re.search(r'(?m)^const '+label+r'_DOMAIN: &\[u8\] = (b".*");$',original.decode())
  assert match,label
  raw=ast.literal_eval(match.group(1));assert isinstance(raw,bytes) and len(raw)==size
  lines=["def wc13_"+label.lower()+"_domain(s: mutbuf) -> u64:"]
  lines += ["    store_byte(s, "+str(8192+i)+", "+str(value)+")" for i,value in enumerate(raw)]
  lines.append("    return "+str(len(raw)))
  domain_sources.append("\n".join(lines)+"\n")
 source=(HERE/"authoring/current.dsl.py").read_text()+"\n"+"\n".join(domain_sources)
 text=module.compile_source(source,api,program="trnm_generation_witness_current_v13")
 inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (helper,witness,cp)}
 return text,inputs
def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument("--reference-root",type=Path,required=True)
 parser.add_argument("--check",action="store_true")
 args=parser.parse_args();root=args.reference_root.resolve(strict=True)
 subprocess.run(["bash",root/"scripts/project-preflight.sh","--dev"],cwd=root,check=True,capture_output=True,timeout=30)
 text,inputs=derive(root);path=HERE/"owner.hepta"
 if args.check:
  assert path.read_text()==text,"HIA differs from exact textual authoring"
 else:path.write_text(text)
 print(json.dumps({"owner_sha256":hashlib.sha256(text.encode()).hexdigest(),"functions":text.count("\nfn "),"inputs":inputs,"native_execution":False,"mode":"check" if args.check else "write"},sort_keys=True))
if __name__=="__main__":main()
