"""Restore the exact isolated source capsule and preexisting fixture bytes."""
from pathlib import Path
import argparse,hashlib,json,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--output",required=True,type=Path);a=ap.parse_args()
    target=a.output.absolute()
    if target.exists() or ROOT==target or ROOT in target.parents:raise ValueError("new external output only")
    manifest=json.loads((HERE/"source-extraction.json").read_text())
    fixture=(ROOT/"hia/tests/fixtures/bench_report_fixed_point_v1.json").read_bytes()
    assert ident(fixture)==manifest["historical_fixture"]
    assert ident((ROOT/"trillionnium/crates/trnm-bench/src/main.rs").read_bytes())==manifest["original_main"]
    assert ident((ROOT/"trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs").read_bytes())==manifest["original_bridge"]
    case=json.loads(fixture)["witnesses"][0]
    assert case["version"]=="BRPT0001" and case["original_rust_cli"]
    prefix=bytes.fromhex(case["frame_prefix_hex"]);body=case["unmarked_body_utf8"].encode()
    path="輪郭 é/候補\r\nline\n終".encode();basename="要約-🥸.txt".encode()
    state=prefix[:816]+struct.pack("<4Q",2,len(path),len(basename),0)+path+basename
    assert ident(prefix)==manifest["original_typed_prefix"] and ident(body)==manifest["original_captured_body"] and ident(state)==manifest["state2_typed_frame"]
    capsule=json.loads((HERE/"exact-source-capsule.json").read_text())
    assert capsule["schema"]=="trnm.m17.complete-renderer-exact-source-capsule.v1"
    target.mkdir()
    for n,row in capsule["files"].items():
        assert Path(n).name==n and n.endswith(".rs")
        b=row["text"].encode();assert ident(b)==row["identity"]
        with (target/n).open("xb") as f:f.write(b)
    for n,b in (("fixture-prefix.bin",prefix),("fixture-body.bin",body),("fixture-state2.bin",state)):
        with (target/n).open("xb") as f:f.write(b)
if __name__=="__main__":main()
