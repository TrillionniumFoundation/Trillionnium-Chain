"""Generate the isolated adjacent-parent experiment from three pinned original functions."""
import argparse
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
PATH="trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs"
ORIGINAL="276a4aa30c511d2556f16e0c1aad34de3b7359b44cb6080b62d744596dc40340"


def check(value,reason):
    if not value:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def once(src,old,new):
    check(src.count(old)==1,old)
    return src.replace(old,new)


def render(raw):
    check(digest(raw)==ORIGINAL,"V10b reader")
    src=raw.decode()
    def function(name):
        i=src.index(name)
        return src[i:src.index("\n}",i)+2]
    load=function("fn load_observed(")
    record=function("fn verify_record(")
    walk=function("pub(super) fn verify_history_with_readback(")
    copied=once(load,"fn load_observed(","fn adjacent_load(")
    copied=once(copied,") -> Result<Record> {","    offered: Option<Record>,\n    mode: u8,\n) -> Result<Record> {")
    old="""        let record: Record = serde_json::from_slice(&bytes)?;
        ensure(
            canonical(&record)? == bytes
                && record.schema == RECORD_SCHEMA"""
    copied=once(copied,old,(HERE/"codec.rs.in").read_text().rstrip())
    parent=once(record,"fn verify_record(","fn adjacent_parent(")
    parent=once(parent,") -> Result<()> {",") -> Result<Option<Record>> {")
    parent=once(parent,'    "NATIVE_STATE_GENESIS",\n        )),','    "NATIVE_STATE_GENESIS",\n        )).map(|()| None),')
    parent=once(parent,'    "NATIVE_STATE_PARENT",\n            ))','    "NATIVE_STATE_PARENT",\n            ))?;\n            Ok(Some(parent))')
    branch=once(walk,"pub(super) fn verify_history_with_readback(","fn adjacent_history(")
    branch=once(branch,") -> Result<()> {","    mode: u8,\n) -> Result<()> {")
    branch=once(branch,"    let mut current = block;","""    observe_once(0);
    let mut offered = None;
    let mut current = block;""")
    branch=once(branch,"""        let record = load_observed(db, current, cache.map(|cache| (settings, cache)))?;
        verify_record(db, settings, &record, progress, cache)?;""","""        if offered.is_some() {
            observe_once(1);
        }
        let record = adjacent_load(db, current, cache.map(|cache| (settings, cache)), offered.take(), mode)?;
        offered = adjacent_parent(db, settings, &record, progress, cache)?;""")
    route=once(walk,") -> Result<()> {",""") -> Result<()> {
    let mode = OBSERVE_MODE.get();
    if mode != 0 && cache.is_some() && !db.is_autocommit() {
        return adjacent_history(db, settings, block, progress, cache, readback, mode);
    }""")
    out=once(src,walk,route)
    return (out+"\n"+(HERE/"counters.rs.in").read_text()+"\n"+copied+"\n\n"+parent+"\n\n"+branch+"\n").encode()


def audit(root,patched):
    git=lambda *args:subprocess.check_output(["git",*args],cwd=root)
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    check(git("rev-parse","HEAD").decode().strip()==REV and not git("branch","--show-current").strip(),"detached")
    check(not git("diff","--cached","--name-only"),"unchanged index")
    check(git("diff","--name-only").decode().splitlines()==([PATH] if patched else []),"selected input only")
    check(not git("ls-files","--others","--exclude-standard","--","trillionnium","config"),"no extras")
    p=root/PATH
    check(p.resolve()==p and p.stat().st_nlink==1,"ordinary file")
    raw=git("show","HEAD:"+PATH)
    changed=render(raw)
    check(p.read_bytes()==(changed if patched else raw),"exact reader")
    return raw,changed


def pins(root,patched):
    return {PATH:digest(audit(root,patched)[1])}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--apply-to-copy",action="store_true")
    args=parser.parse_args()
    root=args.root.resolve()
    old,new=audit(root,False)
    if args.apply_to_copy:
        (root/PATH).write_bytes(new)
        print(pins(root,True))
    else:
        print("".join(unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),
                                  "a/"+PATH,"b/"+PATH)),end="")
