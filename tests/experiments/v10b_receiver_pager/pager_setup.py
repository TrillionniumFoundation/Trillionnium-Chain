"""One isolated development patch for selecting and reading a connection-local page cache."""
import argparse
from difflib import unified_diff
from hashlib import sha256
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
REV="7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
PINS={
    "trillionnium/crates/trnm-pon-node/src/store.rs":
    ("a3fc532afc98ca0e95d3a48da43e261350e1b2f120d7780b252be74e448ce7a4","pager.rs.in"),
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs":
    ("0c22cb266104ec5ebc972e3fd22f0cc1eadd41d1b062416058b08e2d263a0113","counters.rs.in"),
}


def check(value,reason):
    if not value:
        raise ValueError(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def audit(root,patched):
    git=lambda *args:subprocess.check_output(["git",*args],cwd=root)
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,check=True)
    check(git("rev-parse","HEAD").decode().strip()==REV and not git("branch","--show-current").strip(),
          "clean detached V10b")
    check(not git("diff","--cached","--name-only"),"unchanged index")
    check(set(git("diff","--name-only").decode().splitlines())==(set(PINS) if patched else set()),"only patch")
    check(not git("ls-files","--others","--exclude-standard","--","trillionnium","config"),"no extra sources")
    result={}
    for path,(stamp,fragment) in PINS.items():
        src=root/path
        check(src.resolve()==src and src.stat().st_nlink==1,"ordinary independent copy")
        raw=git("show","HEAD:"+path)
        check(digest(raw)==stamp,"pinned original")
        new=raw+b"\n"+(HERE/fragment).read_bytes()
        check(src.read_bytes()==(new if patched else raw),"source bytes")
        result[path]=(raw,new)
    return result


def pins(root,patched):
    return {path:digest(new) for path,(raw,new) in audit(root,patched).items()}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--apply-to-copy",action="store_true")
    args=parser.parse_args()
    root=args.root.resolve()
    for path,(before,after) in audit(root,False).items():
        if args.apply_to_copy:
            (root/path).write_bytes(after)
        else:
            print("".join(unified_diff(before.decode().splitlines(True),after.decode().splitlines(True),
                                      "a/"+path,"b/"+path)),end="")
    if args.apply_to_copy:
        print(pins(root,True))
