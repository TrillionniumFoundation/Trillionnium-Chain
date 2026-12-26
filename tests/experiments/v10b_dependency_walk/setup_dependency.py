"""Generate a local post-recovery reader alongside the pinned native functions."""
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
    def copy(name):
        i=src.index("fn "+name+"(")
        a=src[i:src.index("\n}",i)+2]
        a=once(a,"fn "+name+"(","fn dep_"+name+"(\n    plans: &mut DepPlans<'_>,")
        return "#[allow(unused_variables)]\n"+a
    load=once(copy("load_observed"),"Vec<u8> = db","Vec<u8> = plans")
    block=once(copy("native_block_with_cache"),"StoredBlockRow = db","StoredBlockRow = plans")
    block=once(block,"(u64, Vec<u8>) = db","(u64, Vec<u8>) = plans")
    delta=once(copy("visit_deltas"),"db.prepare_cached(","plans.prepare_cached(")
    root=once(copy("stored_delta_root_observed"),"visit_deltas(db","dep_visit_deltas(plans, db")
    record=once(copy("verify_record"),"native_block_with_cache(db","dep_native_block_with_cache(plans, db")
    record=once(record,"stored_delta_root_observed(\n","dep_stored_delta_root_observed(plans,\n")
    record=once(record,"load_observed(db","dep_load_observed(plans, db")
    history=once(copy("verify_history_with_readback"),"load_observed(db","dep_load_observed(plans, db")
    history=once(history,"verify_record(db","dep_verify_record(plans, db")
    history=once(history,"        match record.parent {","""        if plans.probe {
            plans.steps.push([record.height, record.delta_count, plans.progress.get(),
                              plans.calls[0], plans.calls[1], plans.calls[2], plans.calls[3]]);
        }
        match record.parent {""")
    return (src+"\n"+(HERE/"plans.rs.in").read_text()+"\n"+
            "\n\n".join((load,block,delta,root,record,history))+"\n").encode()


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
