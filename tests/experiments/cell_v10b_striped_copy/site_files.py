"""One non-listening site, explicit file handoff for a public sample."""
import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zlib


def require(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def validate(slot, text, inventory):
    text = text.encode("ascii")
    packed = base64.b64decode(text, validate=True)
    raw = zlib.decompress(packed)
    row = [len(raw), sha(raw), len(packed), sha(packed), len(text), sha(text)]
    require(inventory[slot] == row, "pinned object")
    return raw


def items(site):
    require(site in range(3), "site")
    return ["s"+str(i) for i in [2*site, 2*site+1]]


def put(site, parcel, inventory, temp=None):
    names = items(site)
    require(sorted(parcel) == names, "two slots")
    folder = Path(tempfile.mkdtemp(prefix="cell-copy-", dir=temp))
    for name in names:
        validate(name, parcel[name], inventory)
        with (folder/name).open("xb") as f:
            f.write(parcel[name].encode("ascii"))
            f.flush()
            os.fsync(f.fileno())
    handle = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(handle)
    finally:
        os.close(handle)
    return folder


def read(site, folder, requested, inventory):
    names = items(site)
    require(sorted(p.name for p in folder.iterdir()) == names, "dedicated directory")
    require(requested and sorted(set(requested)) == requested and set(requested) <= set(names), "selection")
    data = {}
    for name in requested:
        text = (folder/name).read_bytes().decode("ascii")
        validate(name, text, inventory)
        data[name] = text
    return dict(site=site, stored=names, requested=requested, data=data)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=int)
    parser.add_argument("manifest", type=Path)
    request = parser.add_mutually_exclusive_group(required=True)
    request.add_argument("--install", type=Path)
    request.add_argument("--read", type=Path)
    parser.add_argument("--slots", nargs="+")
    a = parser.parse_args()
    inventory = json.loads(a.manifest.read_bytes())["inventory"]
    if a.install:
        parcel = {n:(a.install/(n+".txt")).read_bytes().decode("ascii") for n in items(a.site)}
        print(put(a.site, parcel, inventory))
    else:
        print(json.dumps(read(a.site, a.read, a.slots, inventory), sort_keys=True, separators=(",",":")))
