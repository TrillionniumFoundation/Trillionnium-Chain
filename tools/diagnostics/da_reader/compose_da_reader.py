"""Prepare or compare an isolated Linux M09 reader projection.

Requires a local Git object store containing the two pinned Chain revisions
and referenced blobs. Run the project preflight before preparation. Output
must be an unrelated new directory outside the checkout. Only the M09 crate
is produced. Its previous sibling dependencies are needed at build time.
No repository changes, network fetch, compilation, release or deployment.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tomllib

BASE = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
READER = "4951454836c9330acec7e2984802baefb2d41f34"
CRATE = "trillionnium/crates/trnm-data-availability/"
FAMILIES = (
    "src/cell/bep52_peer",
    "src/cell/bep52_storage",
    "src/cell/version_content",
    "src/normal_phase_observer",
    "src/ready_batch_observer",
)


def need(condition, msg):
    if not condition:
        raise ValueError(msg)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def git(repo, *args, data=None):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    return subprocess.run(["git", "-C", repo, *args], env=env, input=data,
                          capture_output=True, check=True).stdout


def tree(repo, ref):
    raw = git(repo, "ls-tree", "-r", "-z", ref, "--", CRATE)
    result = {}
    for line in raw.rstrip(b"\0").split(b"\0"):
        header, path = line.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        name = path.decode().removeprefix(CRATE)
        need(kind == "blob" and mode in ("100644", "100755")
             and not Path(name).is_absolute() and ".." not in Path(name).parts, "crate entry")
        result[name] = (mode, oid)
    return result


def read_blobs(repo, ids):
    ids = sorted(set(ids))
    data = git(repo, "cat-file", "--batch", data=("\n".join(ids) + "\n").encode())
    pos = 0
    content = {}
    for oid in ids:
        end = data.index(b"\n", pos)
        fields = data[pos:end].split()
        need(len(fields) == 3 and fields[:2] == [oid.encode(), b"blob"], "local blob required")
        pos = end + 1
        length = int(fields[2])
        content[oid] = data[pos:pos + length]
        need(len(content[oid]) == length and data[pos + length:pos + length + 1] == b"\n",
             "blob size")
        pos += length + 1
    need(pos == len(data), "batch length")
    return content


def family(path):
    return any(path == p + ".rs" or path.startswith(p + "/") for p in FAMILIES)


def exports(base, reader):
    """Replace precisely the peer and storage re-exports, retaining other modules."""
    start = b"pub use bep52_peer::{"
    marker = b'#[cfg(target_os = "linux")]\npub use bep52_peer::VerifiedCellBep52ReleaseSealedContentV3;'
    stop = b"pub use cache_budget::"
    need(base.count(stop) == reader.count(stop) == reader.count(marker) == 1, "export anchors")
    left = base.index(start)
    right = base.index(stop)
    need(left < right and reader.index(marker) < reader.index(stop), "export order")
    return base[:left] + reader[reader.index(marker):reader.index(stop)] + base[right:]


def manifest(base, reader):
    """The reader declares one non-default feature. Preserve every pinned dependency."""
    a, b = map(lambda x: tomllib.loads(x.decode()), (base, reader))
    need(a["features"] == {"default": []}, "base features")
    need(b["features"] == {"default": [], "normal-phase-observer": []}, "reader features")
    a["features"] = b["features"]
    start, end = b"[features]", b"[dependencies]"
    result = base[:base.index(start)] + reader[reader.index(start):reader.index(end)] + base[base.index(end):]
    need(a == tomllib.loads(result.decode()), "unchanged manifest outside features")
    return result


def reader_macros(base, reader):
    """Preserve the reader's helper where it is referenced by Linux observer tests.

    The base store has no use sites for this macro. The two observer test
    modules and all their calls remain byte-identical to the reader revision.
    """
    definition = b"macro_rules! normal_publication_measure {"
    need(reader.count(definition) == 1, "store observer")
    cfg = b'#[cfg(all(test, target_os = "linux", feature = "normal-phase-observer"))]\n'
    result = reader.replace(definition, cfg + definition)
    need(all(line in result.splitlines() for line in base.splitlines()), "base module entries")
    return result


def observer_sites(items):
    sites = {path: data for path, (_, data) in items.items()
             if path.endswith(".rs") and b"normal_publication_measure!" in data}
    need(set(sites) == {"src/normal_phase_observer/" + name + ".rs"
                        for name in ("batch_publication", "publication_subphases")},
         "observer call modules")
    for data in sites.values():
        guard = b'#[cfg(all(test, target_os = "linux"))]\nmod tests {'
        need(data.count(guard) == 1 and data.index(guard) < data.index(b"normal_publication_measure!"),
             "test-only observer use sites")


def assemble(repo):
    base, reader = tree(repo, BASE), tree(repo, READER)
    changed = {name: entry for name, entry in reader.items()
               if family(name) and base.get(name) != entry}
    need(all(name in reader for name in base if family(name)), "reader retains base paths")
    chosen = base | changed
    merged = {"Cargo.toml": manifest, "src/cell.rs": exports, "src/lib.rs": reader_macros}
    blobs = read_blobs(repo, [v[1] for v in chosen.values()] + [reader[k][1] for k in merged])
    out = {k: (mode, blobs[oid]) for k, (mode, oid) in chosen.items()}
    for path, transform in merged.items():
        mode, data = out[path]
        out[path] = (mode, transform(data, blobs[reader[path][1]]))
    observer_sites(out)
    index = {k: [mode, digest(data)] for k, (mode, data) in out.items()}
    return out, dict(base=BASE, reader=READER, files=len(out), added=len(out) - len(base),
                     replaced=len(changed) - (len(out) - len(base)), merged=sorted(merged),
                     bytes=sum(len(data) for mode, data in out.values()),
                     changes={k: index[k] for k in sorted(set(changed) | set(merged))},
                     sha256=digest(canonical(index)), production_activation=False)


def run(repo, dest, check):
    repo = repo.resolve()
    dest = dest.absolute()
    need(not dest.is_symlink() and not dest.resolve().is_relative_to(repo)
         and not repo.is_relative_to(dest.resolve()), "independent output")
    items, proof = assemble(repo)
    if not check:
        dest.mkdir(mode=0o700)
        for name, (mode, data) in items.items():
            file = dest / name
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("xb") as f:
                f.write(data)
            file.chmod(int(mode[-3:], 8))
    need({str(f.relative_to(dest)) for f in dest.rglob("*") if not f.is_dir()} == set(items),
         "output inventory")
    for name, (mode, data) in items.items():
        file = dest / name
        need(file.is_file() and not file.is_symlink() and file.read_bytes() == data and
             file.stat().st_mode & 0o777 == int(mode[-3:], 8), "output contents")
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--check", action="store_true")
    opt = parser.parse_args()
    print(json.dumps(run(opt.repo, opt.dest, opt.check), sort_keys=True, indent=2))
