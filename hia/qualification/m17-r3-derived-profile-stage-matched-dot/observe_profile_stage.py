"""Exact retained original ordinary profile corpus; no timing if raw mismatch."""
from pathlib import Path
from collections import Counter
import hashlib,json,os,random,subprocess
ROOT=Path(__file__).resolve().parent
OUT=Path(os.environ["TRNM_M17_PROFILE_STAGE_EVIDENCE"])
def ident(p):
    raw=p.read_bytes();return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
source=json.loads((OUT/"source-receipt.json").read_text())
for p,expected in source["exact_retained_fragments"].items():assert ident(ROOT/p)==expected
assert ident(ROOT/"profile_profile_native.o")==source["numeric_profile_object"]
scope={"random":random,"U64":(1<<64)-1}
exec(compile((ROOT/"profile_inputs_original.py").read_text(),"profile_inputs_original.py","exec"),scope)
rows=scope["profile_inputs"]()
assert len(rows)==233
fixture=OUT/"public-profile-inputs.txt";fixture.write_text("".join(" ".join(f"{v:016x}" for v in row)+"\n" for row in rows))
rust=os.environ["RUSTC"]
version=subprocess.check_output([rust,"--version"],text=True).strip()
assert version.split()[1]=="1.95.0"
bin=OUT/"profile-stage-parity"
subprocess.run([rust,"--edition=2021",str(ROOT/"profile_stage.rs"),"-C","link-arg="+str(ROOT/"profile_profile_native.o"),"-o",str(bin)],check=True)
actual=subprocess.run([str(bin)],input=fixture.read_bytes(),capture_output=True,check=True,timeout=90)
assert not actual.stderr
raw=OUT/"profile-stage-results.txt";raw.write_bytes(actual.stdout)
results=actual.stdout.decode().splitlines()
assert len(results)==len(rows)*51
mismatches=[];display_mismatches=[]
for ix,row in enumerate(results):
    index,field,oldbits,newbits,oldtext,newtext=row.split("|")
    assert int(index)==ix//51 and int(field)==ix%51
    if oldbits!=newbits:mismatches.append({"case":int(index),"field":int(field),"rust_bits":oldbits,"native_bits":newbits,"rendered_text_equal":oldtext==newtext})
    if oldtext!=newtext:display_mismatches.append({"case":int(index),"field":int(field)})
report={"schema":"trnm.m17.r3.derived-profile-stage-identity-parity.v1","status":"PASS_FORMATTED_FIELDS_RAW_DIFFERENCE_HOLD_COST" if mismatches and not display_mismatches else "PASS_EXACT_RAW_PARITY_ELIGIBLE_FOR_MATCHED_COST" if not mismatches else "HOLD_FORMATTED_MISMATCH","authority":"HOLD_M17_FULL_REPORT_COST","current_commit":"dfd8865efda5812b4cb7e1f2bdc9f65bb0176a49","current_tree":"696316831b0342d46699c7cf6b09d834fb1fca54","source_receipt":ident(OUT/"source-receipt.json"),"sources":source,"actual_public_original_corpus":ident(fixture),"actual_native_original_pairs":len(rows),"actual_field_pairs":len(results),"raw_bit_mismatches":len(mismatches),"raw_mismatch_fields":dict(Counter(str(r["field"]) for r in mismatches)),"raw_mismatch_details":mismatches,"formatted_text_mismatches":len(display_mismatches),"formatted_mismatch_details":display_mismatches,"actual_fixed_derived_payload_bytes":416,"actual_results":ident(raw),"actual_rust_harness":ident(ROOT/"profile_stage.rs"),"actual_driver":ident(ROOT/"observe_profile_stage.py"),"actual_binary":ident(bin),"rust_version":version,"native_bridge_exact_existing_input_canary_checks_retained":True,"measurement_performed":False,"scope":"ordinary 51-word derived GroupingProfile diagnostics, exact existing public profile_inputs only. Actual original retained typed profile methods and public selected R3 object; original bridge native fragment retained. No report rendering, typed report frame, external owner, security behavior, allocation optimization, or default activation. A raw mismatch cannot support matched bit-identical cost comparison; formatted equality is distinct."}
output=OUT/"public-observation.json";output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
print(json.dumps({"identity":ident(output),"actual_pairs":len(rows),"field_pairs":len(results),"raw_mismatches":len(mismatches),"mismatch_fields":report["raw_mismatch_fields"],"formatted_mismatches":len(display_mismatches),"status":report["status"]},sort_keys=True))
