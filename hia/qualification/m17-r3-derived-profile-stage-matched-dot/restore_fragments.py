"""Restore exact retained public fragments in an isolation directory only."""
from pathlib import Path
import hashlib,json,sys
ROOT=Path(__file__).resolve().parent
target=Path(sys.argv[1]).absolute()
if not target.is_dir():raise ValueError("existing isolated target required")
data=json.loads((ROOT/"source-fragments.json").read_text())
for name,row in data["files"].items():
    if Path(name).name!=name:raise ValueError("fragment name")
    raw=row["utf8"].encode()
    assert len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"]
    with (target/name).open("xb") as out:out.write(raw)
