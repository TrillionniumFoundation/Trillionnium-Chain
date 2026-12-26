"""Check the exact supplied files against the six independently pinned public blobs."""
from pathlib import Path
import hashlib
import json
import sys
from verify import COMMIT, ROOT, require

if len(sys.argv) != 2:
    raise SystemExit("check_sources.py PUBLIC_SOURCE_ROOT")
src = Path(sys.argv[1]).resolve(strict=True)
manifest = json.loads((ROOT / "source.json").read_text())
require(manifest["commit"] == COMMIT and len(manifest["files"]) == 6, "source manifest identity")
for path, expected in manifest["files"].items():
    data = (src / path).read_bytes()
    git_blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    require(git_blob == expected["git_blob"] and hashlib.sha256(data).hexdigest() == expected["sha256"], path)
store = (src / "trillionnium/crates/trnm-pon-node/src/store.rs").read_text().splitlines()
control = (ROOT / "count_prefix.rs").read_text()
require("\n".join(store[130:132]) in control, "table declarations")
require("const COUNT: &str = " + store[369].strip().removesuffix(",") + ";" in control, "COUNT query")
print("PASS. Six source blobs, table declarations and prefix query match.")
