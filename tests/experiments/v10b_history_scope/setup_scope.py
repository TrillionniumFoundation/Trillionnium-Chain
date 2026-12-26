"""Add a scoped observation and post-recovery read-only extraction comparison."""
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


SCOPE=PATH[:-3]+"/post_write_readback.rs"
SCOPE_ORIGINAL="742352b5c56d46bd345bee670b55c07acb742b97122c6e17780c9cf78abf5414"


def render(before):
    check(digest(before[PATH])==ORIGINAL and digest(before[SCOPE])==SCOPE_ORIGINAL,"exact original readers")
    source=before[PATH].decode()
    scope=before[SCOPE].decode()
    def insert(fn,changes):
        nonlocal source
        start=source.index(fn)
        original=source[start:source.index("\n}",start)+2]
        active=original
        for anchor,extra in changes:
            active=once(active,anchor,anchor+extra)
        source=once(source,original,active)
    marker="\n        experiment_event(||ScopeEvent::"
    insert("fn native_block_with_cache(",[
        ("            })?;"+'\n', "        experiment_event(||ScopeEvent::Block(id,(parent.clone(),height,work.clone(),packet.clone(),state.clone())));\n"),
        ("row.get(1)?)))?;",marker+"Parent(h.parent,parent_height,parent_work.clone()));")])
    insert("fn load_observed(",[
        ('ensure(bytes.len() <= MAX_RECORD_BYTES, "NATIVE_STATE_RECORD_LIMIT")?;',marker+"Record(id,bytes.clone()));")])
    insert("fn visit_deltas(",[
        ("    progress: &mut dyn FnMut() -> Result<()>,\n    mut visit: impl FnMut(Delta) -> Result<()>,\n) -> Result<usize> {","\n    experiment_event(||ScopeEvent::Callback(1));"),
        ("        })())?;",marker+"Delta(id,row.clone()));"),
        ("        if count.is_multiple_of(256) {","\n            experiment_event(||ScopeEvent::Callback(2));"),
        ])
    source=once(source,"    }\n    progress()?;\n    Ok(count)\n}",
                "    }\n    experiment_event(||ScopeEvent::Callback(3));\n    progress()?;\n    Ok(count)\n}")
    insert("fn stored_delta_root_observed(",[
        ("    let root = tree.finish();","\n    experiment_event(||ScopeEvent::Callback(4));")])
    insert("pub(super) fn verify_history_with_readback(",[
        (") -> Result<()> {","\n    experiment_open(block,readback.as_deref());"),
        ("    loop {",marker+"Step(current));"+marker+"Callback(0));"),
        ('                    "NATIVE_STATE_GENESIS",\n                ))?;',
         "\n                experiment_event(||ScopeEvent::Genesis(current,bytes.clone()));\n                experiment_close();")])
    source+="\n"+(HERE/"observe.rs.in").read_text()+"\n"+(HERE/"batch.rs.in").read_text()
    scope=once(scope,"    metadata_insert_seeded: bool,","    metadata_insert_seeded: bool,\n    experiment_serial: u64,")
    scope=once(scope,"            metadata_insert_seeded: false,",
               "            metadata_insert_seeded: false,\n            experiment_serial: super::experiment_serial(),")
    scope=once(scope,"        Ok(self.enabled)\n    }",
               "        super::experiment_gate(self.experiment_serial,same,self.enabled,self.consumed);\n"
               "        Ok(self.enabled)\n    }\n"+(HERE/"stamp.rs.in").read_text())
    return {PATH:source.encode(),SCOPE:scope.encode()}


def audit(root,patched):
    git=lambda *args:subprocess.check_output(["git",*args],cwd=root)
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    check(git("rev-parse","HEAD").decode().strip()==REV and not git("branch","--show-current").strip(),"detached")
    check(not git("diff","--cached","--name-only"),"unchanged index")
    check(git("diff","--name-only").decode().splitlines()==(sorted([PATH,SCOPE]) if patched else []),"selected inputs")
    check(not git("ls-files","--others","--exclude-standard","--","trillionnium","config"),"no extras")
    old={name:git("show","HEAD:"+name) for name in (PATH,SCOPE)}
    changed=render(old)
    for name in old:
        p=root/name
        check(p.resolve()==p and p.stat().st_nlink==1,"ordinary file")
        check(p.read_bytes()==(changed if patched else old)[name],"exact reader")
    return old,changed


def pins(root,patched):
    return {k:digest(v) for k,v in audit(root,patched)[1].items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--apply-to-copy",action="store_true")
    args=parser.parse_args()
    root=args.root.resolve()
    old,new=audit(root,False)
    if args.apply_to_copy:
        for k in old:
            (root/k).write_bytes(new[k])
        print(pins(root,True))
    else:
        for name in old:
            print("".join(unified_diff(old[name].decode().splitlines(True),new[name].decode().splitlines(True),
                                      "a/"+name,"b/"+name)),end="")
