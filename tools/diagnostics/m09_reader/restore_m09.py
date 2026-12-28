"""Expand a pinned sparse ordinary reader into an isolated source tree, without Git.

The first two directories contain the unmodified M09 crate of the pinned
baseline and the separate changed-file set, respectively. The third must
be a new unrelated directory. Run the project's preflight before use.
No network, build, checkout changes or authority decisions are performed.
"""
import argparse
import hashlib
import json
from pathlib import Path

BASE = "807b2d43504739da9833d37d415a204a111efc24621ce0732f5c1184151a388b"
DELTA = "2e552d9c1a9f630b8f72c071c7057cafcac589512b0edc452bae2695cfe4b6ea"
READER = "95ba62ee1bfbc39a74eaf211df0814b54f7d7764ec188a2352716486bcf6f589"


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(root):
    need(root.is_dir() and not root.is_symlink(), "ordinary input directory")
    files = {}
    for path in root.rglob("*"):
        need(not path.is_symlink(), "ordinary entries")
        if path.is_dir():
            continue
        need(path.is_file(), "ordinary files")
        mode = path.stat().st_mode & 0o777
        need(mode in (0o644, 0o755, 0o600, 0o700), "ordinary file mode")
        files[path.relative_to(root).as_posix()] = (mode | 0o044 | (0o011 if mode & 0o100 else 0),
                                                   path.read_bytes())
    return files


def summary(files):
    idx = {name: [f"100{mode:o}", digest(content)] for name, (mode, content) in files.items()}
    data = json.dumps(idx, sort_keys=True, separators=(",", ":")).encode()
    return dict(sha256=digest(data), files=len(files), bytes=sum(len(entry[1]) for entry in files.values()))


def materialize(items, dest):
    dest.mkdir(mode=0o700)
    for name, (mode, content) in items.items():
        path = dest / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as out:
            out.write(content)
        path.chmod(mode)


def restore(base, delta, dest, check=False):
    for source in (base, delta):
        need(not dest.resolve().is_relative_to(source.resolve())
             and not source.resolve().is_relative_to(dest.resolve()), "separate directories")
    old, changed = read(base), read(delta)
    proof = {"base": summary(old), "delta": summary(changed)}
    need(proof["base"]["sha256"] == BASE and proof["delta"]["sha256"] == DELTA, "input identities")
    result = old | changed
    proof.update(reader=summary(result), preserved=len(old.keys() - changed.keys()),
                 replacements=len(old.keys() & changed.keys()), additions=len(changed.keys() - old.keys()))
    need(proof["reader"]["sha256"] == READER, "composed identity")
    if not check:
        materialize(result, dest)
    need(read(dest) == result and read(base) == old and read(delta) == changed, "byte-for-byte identity")
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("base", "delta", "dest"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    print(json.dumps(restore(args.base, args.delta, args.dest, args.check), sort_keys=True, indent=2))
