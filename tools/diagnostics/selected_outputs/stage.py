"""Build a new read-only-test input set from local Git objects and a pinned base."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
M09 = "trillionnium/crates/trnm-data-availability/"
PROFILES = ("integrations/hepta-selected-cell-source-v1/",
            "integrations/hepta-selected-cell-current-source-v1/")
DONOR = "4951454836c9330acec7e2984802baefb2d41f34"
BASE_SHA = "807b2d43504739da9833d37d415a204a111efc24621ce0732f5c1184151a388b"
OUT_SHA = "95ba62ee1bfbc39a74eaf211df0814b54f7d7764ec188a2352716486bcf6f589"


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def change(data, recipe):
    before, after, edits = recipe
    need(digest(data) == before, "unexpected input")
    lines = data.decode("utf-8").splitlines(keepends=True)
    parts, pos = [], 0
    for first, last, value in edits:
        need(pos <= first <= last <= len(lines), "edit range")
        parts.extend(lines[pos:first])
        parts.append(value)
        pos = last
    parts.extend(lines[pos:])
    output = "".join(parts).encode()
    need(digest(output) == after, "unexpected transformation")
    return output


def identity(files):
    records = {p: [mode, digest(body)] for p, (mode, body) in files.items()}
    return digest(json.dumps(records, sort_keys=True, separators=(",", ":")).encode())


def inventory(root):
    result = {}
    for file in root.rglob("*"):
        need(not file.is_symlink(), "symlink in input tree")
        if file.is_file():
            mode = "100755" if file.stat().st_mode & 0o111 else "100644"
            result[file.relative_to(root).as_posix()] = (mode, file.read_bytes())
    return result


def build(base, donor):
    source = inventory(base / M09)
    need(len(source) == 219 and identity(source) == BASE_SHA, "base reader")
    reader = json.loads((HERE / "reader.json").read_bytes())
    integration = json.loads((HERE / "integration.json").read_bytes())
    need(len(reader) == 34 and len(integration) == 5, "recipe count")
    need(all(k.startswith(M09) for k in reader), "reader path")
    need(all(k.startswith(PROFILES) for k in integration), "profile path")

    def git(*args):
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
        return subprocess.check_output(
            ["git", "--no-replace-objects", "-c", "protocol.allow=never", *args],
            env=env, cwd=donor)

    tree = git("ls-tree", "-rz", DONOR, "--", M09, *PROFILES)
    entries = {}
    for row in tree.rstrip(b"\0").split(b"\0"):
        header, name = row.split(b"\t", 1)
        mode, kind, blob = header.decode().split()
        if kind == "blob" and mode in ("100644", "100755"):
            entries[name.decode()] = (mode, blob)
    profiles = {p for p in entries if p.startswith(PROFILES)}
    need(len(profiles) == 19 and integration.keys() <= profiles, "integration sources")
    need(reader.keys() <= entries.keys(), "missing donor reader")
    output = {M09 + k: v for k, v in source.items()}
    changes = reader | integration
    for name in sorted(profiles | reader.keys()):
        mode, blob = entries[name]
        payload = git("cat-file", "blob", blob)
        if name in changes:
            payload = change(payload, changes[name])
        output[name] = mode, payload
    final = {p[len(M09):]: v for p, v in output.items() if p.startswith(M09)}
    need(len(final) == 245 and identity(final) == OUT_SHA, "projected reader")
    need(len(output) == 264, "source count")
    need(identity(output) == "8652c418ea466b063575987627444fa668c944a6df9c2053b419363dda1576fc",
         "complete input set")
    return output


def stage(base, donor, dest):
    need(not dest.exists() and not dest.is_symlink(), "fresh output directory required")
    parts = build(base, donor)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        root = Path(scratch) / "tree"
        for name, (mode, body) in parts.items():
            need(not Path(name).is_absolute() and ".." not in Path(name).parts, "path")
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as file:
                file.write(body)
            target.chmod(0o755 if mode == "100755" else 0o644)
        need(inventory(root) == parts, "readback")
        dest.mkdir(mode=0o700)
        root.replace(dest)
    return {"files": len(parts), "reader_sha256": OUT_SHA, "input_set_sha256": identity(parts)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("donor", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(stage(args.base, args.donor, args.output), sort_keys=True))
