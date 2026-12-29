"""Read-only replay of an unpublished candidate's tested file tree.

Run from this repository with the four existing commit objects present.
No checkout, fetch, index, ref or qualification state is modified.
"""
from hashlib import sha1
import json
from pathlib import Path
import subprocess


BASE = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
UPSTREAM = "b5a8c4b0008c5edbda7e9388089b24716eccae2d"
REPLAY = "e0c6c872cb6df02d8bac149368ddd343f0c365f5"
RESEARCH = "0750f1db755c52c047071fa2d7f10fd63c759df0"
TREES = {
    BASE: "2cf04cbc100c84c59eb8c834532816dcbf116673",
    UPSTREAM: "f4f4d12b13faa9698953b95c698399f69a49e226",
    REPLAY: "8a3aa40c86522629cf06c4d367e0d48e08b48a44",
    RESEARCH: "791f06327e0823c3c739508ed58e7aa4c9eac69a",
}
MIXED = "bd469156e7a028235eed0161c3648facf6c6da04"
MATCHER = b"scripts/ci/report_module_evidence.py"
HERE = Path(__file__).resolve().parent


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def oid(tree):
    """Compute the canonical Git tree ID from relative byte paths."""
    node = {}
    for name,(mode,obj) in tree.items():
        prefix = node
        parts = name.split(b"/")
        for part in parts[:-1]:
            prefix = prefix.setdefault(part,{})
        require(parts[-1] not in prefix,"path collision")
        prefix[parts[-1]] = (mode,bytes.fromhex(obj))

    def emit(branch):
        items = []
        for name,entry in branch.items():
            if isinstance(entry,dict):
                items.append((name+b"/",b"40000 "+name+b"\0"+emit(entry)))
            else:
                mode,raw = entry
                items.append((name,mode+b" "+name+b"\0"+raw))
        content = b"".join(record for key,record in sorted(items))
        return sha1(b"tree "+str(len(content)).encode()+b"\0"+content).digest()
    return emit(node).hex()


def read(ref):
    raw = subprocess.check_output(
        ["git","--no-replace-objects","ls-tree","-r","--full-tree","-z",ref],cwd=HERE)
    values = {}
    for record in raw.split(b"\0")[:-1]:
        header,name = record.split(b"\t",1)
        mode,kind,sha = header.split()
        require(name not in values and kind in (b"commit",b"blob"),"tree entry")
        values[name] = mode,sha.decode("ascii")
    require(oid(values)==TREES[ref],"pinned tree")
    return values


def changes(a,b):
    return {k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}


def join(base,pr,replay,research):
    a,b = changes(base,research),changes(base,replay)
    require((len(a),len(b),len(changes(base,pr)))==(251,1525,1511),"baseline")
    same = {p for p in a&b if research.get(p)==replay.get(p)}
    require(len(same)==14 and (a&b)-same=={MATCHER},"overlap")
    require(changes(pr,replay)==a&b,"repair roster")
    require(replay[MATCHER][1]=="bdc9b9f378fffa7b92f317f5c0836f608d08dfce","review matcher")
    only = a-b
    require(len(only)==236 and all(p in research for p in only),"addition scope")
    require({p for p in only if not p.startswith(b"qualification/cell-routing-20261226/")}=={
        b"trillionnium/crates/trnm-checkpoint-store/src/lib.rs",
        b"trillionnium/crates/trnm-state-import/src/lib.rs"},"paired source files")
    new = {**replay,**{p:research[p] for p in only}}
    require(oid(new)==MIXED,"integrated file tree")
    return new


def main():
    merged = join(*(read(k) for k in (BASE,UPSTREAM,REPLAY,RESEARCH)))
    result = dict(schema="candidate-1120-overlay-check-v1",tree=MIXED,
                  files=len(merged),inputs=TREES,review_changes=15,
                  equal_on_both=14,replayed_matcher=True,added_or_changed=236,
                  runtime_repeated=False,source_publication_qualified=False,
                  independent_market_observed=False,production_activation=False)
    print(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
