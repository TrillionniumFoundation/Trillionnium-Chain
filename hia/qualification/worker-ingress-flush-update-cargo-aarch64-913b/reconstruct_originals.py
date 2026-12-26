"""Verify or reconstruct the complete original AArch64 Flush Cargo and retained x64 qualification files.

Run without --output to verify all retained objects. --output requires a new
directory and restores only regular original files. Deliberately malformed
negative-test symlinks/hardlinks remain inside their topology archives.
"""
from pathlib import Path, PurePosixPath
import argparse, hashlib, json, os, stat, zlib

def need(ok, message):
    if not ok:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def safe_relative(value):
    p = PurePosixPath(value)
    need(isinstance(value, str) and value and not p.is_absolute()
         and p.as_posix() == value and all(x not in ("", ".", "..") for x in p.parts),
         "noncanonical manifest path")
    return p

def read_file(root, relative):
    p = root.joinpath(*safe_relative(relative).parts)
    need(p.resolve(strict=True).is_relative_to(root)
         and not any(parent.is_symlink() for parent in (p, *p.parents)),
         "linked or escaping evidence path")
    a = p.lstat()
    need(stat.S_ISREG(a.st_mode), "evidence must be a regular file")
    raw = p.read_bytes()
    b = p.lstat()
    need((a.st_dev, a.st_ino, a.st_mode, a.st_nlink, a.st_size,
          a.st_mtime_ns, a.st_ctime_ns) ==
         (b.st_dev, b.st_ino, b.st_mode, b.st_nlink, b.st_size,
          b.st_mtime_ns, b.st_ctime_ns), "evidence changed while reading")
    return raw

def read_pinned(root, row):
    raw = read_file(root, row["path"])
    need(identity(raw) == row["identity"], "manifest or chunk identity mismatch")
    return raw

def inflate(encoded, size):
    inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
    raw = inflater.decompress(encoded, size + 1)
    need(len(raw) <= size and not inflater.unconsumed_tail, "inflated size exceeds original")
    raw += inflater.flush()
    need(inflater.eof and not inflater.unused_data and len(raw) == size,
         "incomplete or concatenated gzip object")
    return raw

def load_manifest(root):
    manifest = json.loads(read_file(root, "artifact-manifest.json"))
    need(manifest["schema"] == "trnm.worker-ingress-flush-update.complete-original-artifacts.v1",
         "unsupported evidence schema")
    tables = {}
    for kind in ("files", "objects"):
        table = {}
        for row in manifest[kind + "_shards"]:
            part = json.loads(read_pinned(root, row))
            need(part["schema"] == "trnm.worker-ingress-flush-update.artifact-" + kind + ".v1",
                 "unsupported shard schema")
            for key, value in part["entries"].items():
                need(key not in table, "duplicate manifest entry")
                table[key] = value
        need(len(table) == manifest[kind + "_count"], "incomplete manifest table")
        tables[kind] = table
    return manifest, tables["files"], tables["objects"]

def reconstruct_object(root, key, row):
    expected = row["original_identity"]
    need(key == expected["sha256"], "object name does not bind original identity")
    chunks = []
    offset = 0
    for part in row["parts"]:
        need(part["offset"] == offset and part["identity"]["bytes"] <= 8 * 1024 * 1024,
             "noncontiguous or oversized chunk")
        raw = read_pinned(root, part)
        chunks.append(raw)
        offset += len(raw)
    encoded = b"".join(chunks)
    need(identity(encoded) == row["encoded_identity"], "encoded original differs")
    codec = row["encoding"]
    need(codec in ("identity", "gzip"), "unsupported object encoding")
    original = inflate(encoded, expected["bytes"]) if codec == "gzip" else encoded
    need(identity(original) == expected, "complete original reconstruction differs")
    return original

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new directory for restored regular originals")
    parser.add_argument("--select", action="append", default=[], help="restore or verify one exact logical label")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest, files, objects = load_manifest(root)
    selected = args.select or sorted(files)
    need(len(set(selected)) == len(selected) and all(label in files for label in selected),
         "unknown or duplicate selected original")
    by_object = {}
    for label in selected:
        safe_relative(label)
        row = files[label]
        need(row["object"] in objects and row["identity"] == objects[row["object"]]["original_identity"],
             "file does not bind a complete original object")
        need(type(row["physical_mode"]) is int and 0 <= row["physical_mode"] <= 0o777,
             "invalid original physical mode")
        by_object.setdefault(row["object"], []).append(label)
    output = None
    if args.output is not None:
        output = args.output.absolute()
        need(not output.exists() and not output.is_symlink() and output.parent.resolve() == output.parent,
             "output must be new and below a canonical directory")
        output.mkdir(mode=0o700)
    total_bytes = 0
    for key, labels in sorted(by_object.items()):
        original = reconstruct_object(root, key, objects[key])
        total_bytes += len(original)
        if output is not None:
            for label in labels:
                path = output.joinpath(*safe_relative(label).parts)
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                need(path.parent.resolve().is_relative_to(output), "output parent escapes destination")
                with path.open("xb") as stream:
                    stream.write(original)
                    stream.flush()
                    os.fsync(stream.fileno())
                path.chmod(files[label]["physical_mode"])
                need(path.read_bytes() == original, "restored original differs")
    print(json.dumps({"status": "COMPLETE_ORIGINALS_VERIFIED",
                      "objects_verified": len(by_object), "files_verified": len(selected),
                      "unique_original_bytes_verified": total_bytes,
                      "files_restored": len(selected) if output is not None else 0,
                      "source_and_qualification_claims_not_reexecuted": True}, sort_keys=True))

if __name__ == "__main__":
    main()
