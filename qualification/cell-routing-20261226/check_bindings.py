"""Check all declared mainline module references in a source checkout."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

REGISTRY = "config/pon/module-maturity-v1.json"


def measure(root):
    doc = json.loads((root / REGISTRY).read_bytes())
    output = []
    texts, files = {}, {}
    for m in doc["modules"]:
        rows = m["responsibilities"]
        refs = [s for r in rows for s in r["runtime_symbols"]]
        missing = []
        for ref in refs:
            p = ref["path"]
            source = (root / p).resolve()
            if not source.is_relative_to(root.resolve()):
                raise ValueError("file outside project")
            if p not in texts:
                raw = source.read_bytes()
                texts[p] = raw.decode("utf-8")
                files[p] = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
            final = re.split(r"::|\.", ref["symbol"])[-1]
            if not re.search(r"\b(?:fn|def|class|struct|enum|mod)\s+" + re.escape(final) + r"\b",
                             texts[p]):
                missing.append(ref)
        output.append(dict(module=m["id"], operations=[r["operation"] for r in rows],
                           references=len(refs), unresolved_leaf_names=missing,
                           component=m["has_native_component"],
                           contract=m["has_executable_contract"],
                           product=m["native_product_integrated"],
                           independent=m["independent_accepted"]))
    if Counter(row["module"] for row in output) != Counter(f"M{i:02}" for i in range(18)):
        raise ValueError("module set")
    return {"registry_sha256": hashlib.sha256((root/REGISTRY).read_bytes()).hexdigest(),
            "modules": output, "paths": files}


if __name__ == "__main__":
    print(json.dumps(measure(Path(sys.argv[1])), sort_keys=True, indent=2))
