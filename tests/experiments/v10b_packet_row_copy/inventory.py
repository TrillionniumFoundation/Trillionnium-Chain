"""List exact role-specific artifacts for the paired replay, separate from other Rust tests."""
import json

import prepare
from compare import HERE, OLD, checked, decode, digest, packed, study


def item(base,name):
    b=(base/name).read_bytes()
    return dict(file=name,bytes=len(b),sha256=digest(b))


def inventory():
    result=checked(HERE/"observations")
    receipt=packed(HERE/"observations/receipt.json")
    prepare.check(result==json.loads((HERE/"summary.json").read_bytes()),"identical paired summary")
    samples=[]
    for index,run in enumerate(receipt["runs"]):
        name=f"observations/sample-{index}.z64"
        raw=decode((HERE/name).read_bytes())
        samples.append(dict(**item(HERE,name),batch=run["batch"],pair=run["pair"],arm=run["arm"],
                            original_bytes=len(raw),original_sha256=digest(raw),stdout_sha256=run["stdout"]))
    histories=[]
    for n in sorted(study.INPUTS):
        name=f"history-{n}.z64"
        raw=decode((OLD/name).read_bytes())
        prepare.check(digest(raw)==study.INPUTS[n],"history")
        histories.append(dict(**item(OLD,name),original_bytes=len(raw),original_sha256=digest(raw)))
    return dict(scope="paired-replay-only",revision=prepare.REV,modified_path=prepare.PATH,
                reader_sha256=dict(base=prepare.ORIGINAL,copy=prepare.PATCHED),
                sources=[item(HERE,name) for name in ("prepare.py","measure.py","compare.py","test_rows.py",
                                                      "inventory.py","observations/receipt.json","summary.json")],
                sibling_directory="../v10b_history_scaling/observations",histories=histories,samples=samples)


if __name__=="__main__":
    print(json.dumps(inventory(),indent=1,sort_keys=True))
