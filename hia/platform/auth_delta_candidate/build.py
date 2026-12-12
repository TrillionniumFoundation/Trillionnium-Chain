"""Build or independently verify the exact privately qualified Auth pair."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from hia.tools import toolchain

ROOT = Path(__file__).resolve().parents[3]
ABI = Path(__file__).with_name("abi.json")
ABI_SHA = "e5a0920c20675ac2f5960e4c3bfdb5ef00c1c7c06139356d672c3c35a3720f77"
PARTS = ("adf", "dtr2")
STOCKS = ("direct", "selfhost")
RECEIPT = "receipt.json"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    out = dict(pairs)
    need(len(out)==len(pairs), "duplicate JSON field")
    return out


def read(path,limit):
    need(path.is_absolute() and all(not p.is_symlink() for p in (path,*path.parents))
         and path.is_file() and 0<path.stat().st_size<=limit,"unexpected file identity or extent")
    raw=path.read_bytes()
    need(0<len(raw)<=limit,"unexpected raw extent")
    return raw


def parse(raw):
    return json.loads(raw,object_pairs_hook=unique)


def git(*args):
    return subprocess.check_output(["git","--no-replace-objects",*args],cwd=ROOT,timeout=15)


def binding():
    raw=read(ABI,16384)
    need(toolchain.sha256(raw)==ABI_SHA,"unrecognized exact Auth package policy")
    return parse(raw)


def clean(pin):
    need(not git("status","--porcelain=v1","--untracked-files=all"),"build/readback needs clean exact tree")
    head=git("rev-parse","HEAD").decode().strip()
    tree=git("rev-parse","HEAD^{tree}").decode().strip()
    need(git("rev-parse","HEAD:trillionnium").decode().strip()==pin["rust_tree"],
         "frozen original Rust tree differs")
    git("merge-base","--is-ancestor",pin["original_qualification"],head)
    return head,tree


def image_name(piece,stock):
    return f"{piece}-{stock}.so"


def source_receipt(pin):
    head,tree=clean(pin)
    _,upstream=toolchain.pinned_toolchain()
    need((upstream["revision"],upstream["target"])==(pin["toolchain"],pin["target"]),
         "unexpected exact stock toolchain identity")
    structure={}
    for piece in PARTS:
        spec=pin["pieces"][piece]
        path=ROOT/spec["source"]
        need(toolchain.sha256(read(path,262144))==spec["source_sha256"],"wrong exact piece source")
        composed,actual=toolchain.compose_source(path)
        rows=[{"path":p.relative_to(toolchain.HIA_ROOT).as_posix(),"sha256":toolchain.sha256(b)}
              for p,b in actual]
        manifest=[r for r in rows if r["path"]=="components.json"]
        need(manifest==[{"path":"components.json","sha256":toolchain.sha256(git("show",f"{head}:hia/components.json"))}],
             "component include manifest differs from exact tree")
        need([r for r in rows if r["path"]!="components.json"]==spec["inputs"]
             and toolchain.sha256(composed)==spec["composed_sha256"],"wrong piece closure")
        for r in spec["inputs"]+manifest:
            need(toolchain.sha256(git("show",f"{head}:hia/{r['path']}"))==r["sha256"],
                 "working input differs from exact tree")
        structure[piece]=rows
    need(clean(pin)==(head,tree),"source changed during admission")
    return {"schema":"trnm.auth-delta-candidate-receipt.v1","head":head,"tree":tree,
            "rust_tree":pin["rust_tree"],"original_qualification":pin["original_qualification"],
            "target":pin["target"],"toolchain":pin["toolchain"],"policy_sha256":ABI_SHA,
            "entry":pin["entry"],"inputs":structure,
            "artifact_scope":"fixed link-testable pair; not loaded or integrated into Node",
            "node_integration":False,"sqlite_authority":False,"production":False}


def verify_images(directory,pin):
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    results={}
    for piece in PARTS:
        for stock in STOCKS:
            want=pin["pieces"][piece][stock]
            name=image_name(piece,stock)
            raw=read(directory/name,want["bytes"])
            need(len(raw)==want["bytes"] and toolchain.sha256(raw)==want["sha256"],"wrong Auth image digest or size")
            layout=inspect_owned_shared_elf(raw,tuple(want["exports"]))
            need((layout["machine"],layout["kind"],layout["unresolved_imports"])==(62,"ET_DYN",want["imports"]),
                 "wrong image target, layout or imports")
            results[name]=want
    return results


def verify(directory):
    pin=binding()
    expected=source_receipt(pin)
    need(directory.is_absolute() and ".." not in directory.parts and directory.is_dir()
         and all(not p.is_symlink() for p in (directory,*directory.parents)),"noncanonical package directory")
    names={image_name(p,s) for p in PARTS for s in STOCKS}|{RECEIPT}
    need({p.name for p in directory.iterdir()}==names,"unexpected or missing package piece")
    observed=parse(read(directory/RECEIPT,32768))
    need(observed=={**expected,"images":verify_images(directory,pin)},
         "wrong Auth package receipt, layout descriptor or source binding")
    need(clean(pin)==(expected["head"],expected["tree"]),"source changed during verification")
    return observed


def build(directory):
    pin=binding()
    expected=source_receipt(pin)
    need(os.environ.get("HIA_NATIVE_COMPILER_SHA256")==pin["selfhost_compiler_sha256"],
         "missing exact qualified Selfhost compiler")
    # A new private directory only; never replace any existing entry.
    need(directory.is_absolute() and ".." not in directory.parts and directory.parent.is_dir()
         and all(not p.is_symlink() for p in directory.parents)
         and not directory.is_relative_to(ROOT),"package destination must be outside the source checkout")
    directory.mkdir(mode=0o700)
    generated=[]
    try:
        with tempfile.TemporaryDirectory(prefix="auth-delta-candidate-",dir=directory) as t:
            stage=Path(t)
            for piece in PARTS:
                for stock in STOCKS:
                    opts={} if stock=="direct" else {"compiler":os.environ["HIA_NATIVE_COMPILER"],
                                                       "compiler_sha256":pin["selfhost_compiler_sha256"]}
                    path=stage/image_name(piece,stock)
                    rec,_=toolchain.build_native(ROOT/pin["pieces"][piece]["source"],path,
                        backend=stock,byte_exports=("f0",),**opts)
                    need(rec["chain_migration"]["inputs"]==expected["inputs"][piece]
                         and rec["claims"]["fallback_used"] is False,"wrong compiler source closure")
            images=verify_images(stage,pin)
            need(source_receipt(pin)==expected,"source binding changed during emission")
            for name in sorted(images):
                os.link(stage/name,directory/name)
                generated.append(directory/name)
        # Final receipt seals the complete set; absence never verifies.
        with (directory/RECEIPT).open("x") as out:
            generated.append(directory/RECEIPT)
            json.dump({**expected,"images":images},out,sort_keys=True,indent=2)
            out.write("\n")
        return verify(directory)
    except BaseException:
        for item in reversed(generated):
            item.unlink()
        directory.rmdir()
        raise


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("mode",choices=("build","verify"))
    args.add_argument("directory",type=Path)
    config=args.parse_args()
    directory=config.directory.absolute()
    print(json.dumps((build if config.mode=="build" else verify)(directory),sort_keys=True))


if __name__=="__main__":
    main()
