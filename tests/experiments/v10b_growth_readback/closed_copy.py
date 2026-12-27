"""Replay a complete native export after a separate current-root read.

Preserve the original directory. Require the exact database and manifest
identity and zero bytes in any SQLite WAL. The closed-file reader remains
unchanged and operates only on a fresh isolated copy.
"""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import walk
from walk import check,sha,HERE


def snapshot(folder,medium):
    root=HERE.parent/"v10b_growth_metering"/f"root_{medium}.json"
    reading=json.loads(root.read_bytes())
    db=reading["database_files"]
    check(reading["result"]=="PASS" and set(db)=={"native.sqlite"},"current root")
    meta=folder/"native.json"
    store=folder/"store"
    data=store/"native.sqlite"
    def footprint():
        check(store.is_dir()and not store.is_symlink(),"store directory")
        files=sorted(store.iterdir())
        check(all(p.is_file()and not p.is_symlink()for p in files+[meta]),"regular files")
        sizes={p.name:p.stat().st_size for p in files}
        check(set(sizes)<=set(("native.sqlite","native.sqlite-wal","native.sqlite-shm","owner.lock"))
              and sizes.get("owner.lock",0)==0 and sizes.get("native.sqlite-wal",0)==0,"closed input with no WAL content")
        check(sizes[data.name]==db[data.name]["bytes"]and sha(data)==db[data.name]["sha256"],"database digest")
        check(sha(meta)==reading["native_json_sha256"],"manifest digest")
        return sizes
    before=footprint()
    with tempfile.TemporaryDirectory()as tmp:
        out=Path(tmp)
        (out/"store").mkdir()
        copied=out/"store"/data.name
        shutil.copyfile(data,copied)
        shutil.copyfile(meta,out/meta.name)
        check(sha(copied)==db[data.name]["sha256"]and sha(out/meta.name)==reading["native_json_sha256"],"identical copy")
        result=walk.capture(out)
        check(result["native_root"]==reading["state_root"]and result["db_sha256"]==db[data.name]["sha256"],"readback")
    check(footprint()==before,"original files retained")
    return result,before


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("medium",choices=("tmpfs","disk"))
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    r,s=snapshot(a.folder,a.medium)
    print(json.dumps({"result":r,"input_sizes":s},sort_keys=True,separators=(",",":")))
