from pathlib import Path
import argparse, gzip, hashlib, json
parser=argparse.ArgumentParser(description="Verify recorded qualification bytes and optional source snapshot")
parser.add_argument("--source-root",type=Path)
args=parser.parse_args()
here=Path(__file__).resolve().parent
manifest=json.loads((here/"manifest.json").read_bytes())
def ident(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
for row in manifest["artifacts"]:
    path=here/row["path"]
    assert path.resolve().is_relative_to(here),row["path"]
    raw=path.read_bytes()
    assert ident(raw)==row["gzip"],row["path"]
    assert raw[4:8]==bytes(4),row["path"]
    assert ident(gzip.decompress(raw))==row["raw"],row["path"]
for name,expected in manifest["supporting_files"].items():
    assert ident((here/name).read_bytes())==expected,name
if args.source_root:
    for name,expected in manifest["qualified_source_map"].items():
        assert ident((args.source_root/name).read_bytes())==expected,name
print(json.dumps({"status":"PASS_EVIDENCE_INTEGRITY","artifacts":len(manifest["artifacts"]),"source_files_checked":len(manifest["qualified_source_map"]) if args.source_root else 0}))
