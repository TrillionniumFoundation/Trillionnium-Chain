"""Prepare or compare an isolated Linux M09 reader projection.

Requires a local Git object store containing the two pinned Chain revisions
and referenced blobs. Run the project preflight before preparation. Output
must be an unrelated new directory outside the checkout. By default the full M09 crate
is produced. Use --delta for just the changed files. Its previous sibling dependencies are needed at build time.
No repository changes, network fetch, compilation, release or deployment.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import re

BASE = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
READER = "4951454836c9330acec7e2984802baefb2d41f34"
CRATE = "trillionnium/crates/trnm-data-availability/"
FAMILIES = (
    "src/cell/bep52_peer",
    "src/cell/bep52_storage",
    "src/cell/version_content",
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


HOOK = re.compile(r"\b(normal_phase_scope|normal_phase_measure|normal_phase_io|"
                  r"normal_batch_publication_measure|ready_batch_measure)!\(")
MODULE = re.compile(rb"^(?:pub\(super\) )?mod (\w+);$", re.M)
SITE_COUNTS = {
    "src/cell/bep52_peer.rs": 2,
    "src/cell/bep52_peer/nonblocking.rs": 2,
    "src/cell/bep52_storage/peer.rs": 5,
    "src/cell/bep52_storage/peer/parallel.rs": 5,
    "src/cell/bep52_storage/peer/parallel/round_robin.rs": 1,
    "src/cell/bep52_storage/peer/parallel/setup.rs": 1,
}


def split_hook(source, match):
    """Restricted to the fixed, literal-free expression list at these sites."""
    depth = 1
    start = match.end()
    fields = []
    for i in range(start, len(source)):
        ch = source[i]
        need(ch not in "\"'{};/", "pinned argument syntax")
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if (depth == 1 and ch == ",") or depth == 0:
            fields.append(source[start:i].strip())
            start = i + 1
        if depth == 0:
            return fields, i + 1
    raise ValueError("unterminated hook")


def operation_key(expression):
    return re.sub(r",\)", ")", "".join(expression.split()))


def plain_operations(source):
    """Specialize the pinned reader's default operations, keeping all actual calls.

    Two scope declarations have no default expansion. The nested batch spans
    delimit a single batch operation. No expression is used twice or guessed.
    """
    text = source.decode()
    log = []
    while hits := list(HOOK.finditer(text)):
        hit = hits[-1]
        name = hit[1]
        fields, end = split_hook(text, hit)
        begin = hit.start()
        if name == "normal_phase_scope":
            need(fields in (["ReceiverStartup"], ["ReceiverReadback"]) and text[end:end + 2] == ";\n",
                 "scope statement")
            begin = text.rfind("\n", 0, begin) + 1
            need(not text[begin:hit.start()].strip(), "scope occupies one line")
            end += 2
            replacement = ""
            key = None
        else:
            if name == "ready_batch_measure":
                need(fields[:-1] == ["session.operation_id()", "binding.manifest_id()", "&chunks"],
                     "batch annotations")
            elif name == "normal_batch_publication_measure":
                need(fields[:-1] == ["chunks.len()"], "batch size annotation")
            else:
                need(len(fields) == 2 and fields[0].isidentifier(), "phase")
            op = fields[-1]
            key = operation_key(op)
            need(key.endswith(")") and key, "call")
            parts = op.splitlines()
            if len(parts) > 1:
                # The outer formatting layer indents a multiline argument once.
                parts[1:] = [line.removeprefix("    ") for line in parts[1:]]
                if parts[-1].strip() == ")" and not parts[-2].endswith(","):
                    parts[-2] += ","
            replacement = "\n".join(parts)
            need(operation_key(replacement) == key, "unchanged operation")
        log.append([name, fields[:1], key])
        text = text[:begin] + replacement + text[end:]
    actual = [key for n, _, key in reversed(log) if key and n != "normal_batch_publication_measure"]
    cursor = 0
    result = operation_key(text)
    for key in actual:
        cursor = result.index(key, cursor) + len(key)
    return text.encode(), dict(sites=len(log), calls=len(actual), call_sha256=digest(canonical(actual)))


def dependencies(path, data):
    """Out-of-line Rust modules of these fixed files, including their unit tests."""
    return [path[:-3] + "/" + child.decode() + ".rs" for child in MODULE.findall(data)]


def existing_test(path):
    return "tests" in Path(path).parts or path.endswith("/tests.rs")


def test_helper(data):
    """Preserve the baseline three-argument, test-only private helper.

    The donor uses the optional ledger explicitly in its unit call. Keep
    that argument at the caller boundary inside this test-only adapter.
    No change to StorageSourceView or the production method signature.
    """
    start = b"    #[cfg(test)]\n    fn load_chunk<'b>("
    ledger = b"        work: &mut Option<&mut SourceWorkBudget>,\n"
    call = b"self.source_view().load_chunk(index, source, deadline, work)"
    need(data.count(start) == 1, "test helper")
    a = data.index(start)
    b = data.index(b"\n    }", a)
    body = data[a:b]
    need(body.count(ledger) == body.count(call) == 1, "test helper signature and call")
    adapter = body.replace(ledger, b"").replace(call, b"self.source_view()\n            .load_chunk(index, source, deadline, &mut None)")
    return data[:a] + adapter + data[b:]


def assemble(repo):
    base, reader = tree(repo, BASE), tree(repo, READER)
    need(reader["src/lib.rs"][1] == "1db34c53d8393ac6d2855fd3d097084b8644eb08", "reader defaults")
    blobs = read_blobs(repo, [v[1] for v in base.values()] + [reader["src/cell.rs"][1]])
    original = {k: (mode, blobs[oid]) for k, (mode, oid) in base.items()}
    out = dict(original)
    out["src/cell.rs"] = (base["src/cell.rs"][0],
                          exports(out["src/cell.rs"][1], blobs[reader["src/cell.rs"][1]]))
    todo = {prefix + ".rs" for prefix in FAMILIES}
    included, audit = {}, {}
    while todo:
        level = sorted(todo)
        todo = set()
        items = {p: reader[p] for p in level if reader[p] != base.get(p)
                 and not (p in base and existing_test(p))}
        if not items:
            continue
        blobs = read_blobs(repo, [v[1] for v in items.values()])
        for path, (mode, oid) in items.items():
            need(family(path), "limited source family")
            raw = blobs[oid]
            children = dependencies(path, raw)
            todo.update(children)
            included[path] = children
            content, proof = plain_operations(raw)
            need(b"normal-phase-observer" not in content and b"crate::ready_batch_observer" not in content,
                 "ordinary reader only")
            if proof["sites"]:
                audit[path] = proof
            if path == "src/cell/bep52_storage/peer.rs":
                content = test_helper(content)
            out[path] = (mode, content)
    need({p: x["sites"] for p, x in audit.items()} == SITE_COUNTS and
         sum(s["calls"] for s in audit.values()) == 13, "expected operations")
    need(all(out[p] == original[p] for p in base if existing_test(p) or p in ("Cargo.toml", "src/lib.rs")),
         "base test modules and crate definitions retained")
    index = {k: [mode, digest(data)] for k, (mode, data) in out.items()}
    changes = {k: index[k] for k in sorted(out) if out[k] != original.get(k)}
    added = sorted(set(out) - set(original))
    replaced = sorted(set(changes) - set(added))
    return out, dict(base=BASE, reader=READER, files=len(out), added=added, replaced=replaced,
                     bytes=sum(len(data) for mode, data in out.values()),
                     delta_bytes=sum(len(out[p][1]) for p in changes),
                     changes=changes, children=included, operations=audit,
                     sha256=digest(canonical(index)), delta_sha256=digest(canonical(changes)),
                     production_activation=False)


def run(repo, dest, check, delta=False):
    repo = repo.resolve()
    dest = dest.absolute()
    need(not dest.is_symlink() and not dest.resolve().is_relative_to(repo)
         and not repo.is_relative_to(dest.resolve()), "independent output")
    items, proof = assemble(repo)
    if delta:
        items = {k: items[k] for k in proof["changes"]}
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
    parser.add_argument("--delta", action="store_true")
    opt = parser.parse_args()
    print(json.dumps(run(opt.repo, opt.dest, opt.check, opt.delta), sort_keys=True, indent=2))
