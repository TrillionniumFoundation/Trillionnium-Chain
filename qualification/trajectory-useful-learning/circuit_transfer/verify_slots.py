"""Rebuild the classified paths from pinned Git tree objects. No candidate bodies."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys

SOURCE = "8089632b9307882fdade69e20d951bcdcf6d3d15"
ROOT = "60a252910fc22841509b3d8796042ee73ea687c4"
CLASSES = ("M00", "M04", "M10")
PROFILES = "config/portability-inventory-v1.json"
MANIFEST = Path(__file__).with_name("observed_roots.json")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def git_id(kind, raw):
    return sha1(kind+b" %d\0" % len(raw)+raw).hexdigest()


def check_tree(rows, expected):
    members = defaultdict(list)
    dirs = {"": expected}
    names = set()
    for path, mode, oid in rows:
        require(path not in names and not path.startswith("/") and all(
            p not in ("", ".", "..") for p in path.split("/")), "name")
        names.add(path)
        require(mode in ("100644", "100755", "040000", "120000", "160000"), "mode")
        if mode == "040000":
            dirs[path] = oid
        parent, _, name = path.rpartition("/")
        raw = name.encode()
        payload = mode.lstrip("0").encode()+b" "+raw+b"\0"+bytes.fromhex(oid)
        members[parent].append((raw+(b"/" if mode == "040000" else b""), payload))
    require(members.keys() <= dirs.keys(), "parent")
    for p, lines in members.items():
        require(git_id(b"tree", b"".join(z for _, z in sorted(lines))) == dirs[p], "tree identity")
    require("" in members, "empty root")


class Reader:
    def __init__(self, mode, location):
        require(mode in ("--cache", "--git"), "mode")
        self.git = mode == "--git"
        self.folder = location
        self.tables = {}
        if not self.git:
            for f in (location/"rootset").glob("*.json"):
                for oid, rows in json.loads(f.read_bytes()).items():
                    self.tables[oid, f.name.startswith("sub")] = rows

    def run(self, *args):
        return subprocess.check_output(["git", "--no-lazy-fetch", "-C",
                                        str(self.folder), *args], timeout=90)

    @lru_cache(None)
    def tree(self, oid, deep=False):
        if self.git:
            args = ["-r", "-t"] if deep else []
            records = self.run("ls-tree", "-z", *args, oid).split(b"\0")[:-1]
            rows = []
            for item in records:
                meta, path = item.split(b"\t", 1)
                mode, _, key = meta.decode().split()
                rows.append([path.decode(), mode, key])
        elif oid == ROOT and deep:
            rows = [row[:3] for row in json.loads((self.folder/"firstsource1.json").read_bytes())]
        else:
            rows = self.tables[oid, deep]
        check_tree(rows, oid)
        return {p: (mode, sha) for p, mode, sha in rows}

    @lru_cache(None)
    def inventory(self, oid):
        raw = (self.run("cat-file", "blob", oid) if self.git else
               (self.folder/"invs"/oid).read_bytes())
        require(git_id(b"blob", raw) == oid, "profile identity")
        roots = {x["path"]: x["module"] for x in json.loads(raw)["packages"] if x["module"] in CLASSES}
        require(set(roots.values()) == set(CLASSES), "owners")
        return roots

    def lookup(self, root, path):
        for k in path.split("/"):
            root = self.tree(root)[k][1]
        return root

    def files(self, roots):
        packages, configs, rows = set(), set(), set()
        for root in roots:
            config = self.lookup(root, PROFILES)
            crate = self.lookup(root, "trillionnium/crates")
            packages.add(crate)
            configs.add(config)
            for base, label in self.inventory(config).items():
                require(base.startswith("trillionnium/crates/"), "root scope")
                node = self.lookup(root, base)
                for p, (mode, sha) in self.tree(node, True).items():
                    name = base+"/"+p
                    if mode in ("100644", "100755") and eligible(p):
                        rows.add((name, sha, label))
        return rows, len(packages), len(configs)


def eligible(p):
    return (p.startswith("src/") and p.endswith(".rs") and "/tests/" not in p
            and not p.endswith("/tests.rs"))


def certificate(edges):
    """Find a matching and a vertex cover of equal size, certifying maximal cardinality."""
    adj = defaultdict(set)
    for p, b in edges:
        adj[p].add(b)
    owner = {}

    def visit(p, seen):
        for b in sorted(adj[p]-seen):
            if b in seen:
                continue
            seen.add(b)
            if b not in owner or visit(owner[b], seen):
                owner[b] = p
                return True
        return False

    for p in sorted(adj):
        visit(p, set())
    pairs = {(p, b) for b, p in owner.items()}
    require(pairs <= edges and len(pairs) == len(set(owner.values())), "matching")
    left = set(adj)-set(owner.values())
    right, stack = set(), list(left)
    while stack:
        p = stack.pop()
        for b in adj[p]:
            if (p, b) in pairs or b in right:
                continue
            right.add(b)
            require(b in owner, "augmentable")
            if owner[b] not in left:
                left.add(owner[b])
                stack.append(owner[b])
    cover = set(adj)-left
    require(all(p in cover or b in right for p, b in edges), "uncovered edge")
    require(len(cover)+len(right) == len(pairs), "uncertified")
    return dict(matching=len(pairs), cover_paths=len(cover), cover_blobs=len(right))


def report(reader):
    obs = json.loads(MANIFEST.read_bytes())
    now = set(obs["427"]["trees"])
    prev = (now - set(obs["403"]["exclude"])) | set(obs["403"]["restore"])
    require(len(now) == 423 and len(prev) == 399, "snapshot dimensions")
    base = reader.tree(ROOT, True)
    official = reader.inventory(base[PROFILES][1])
    paths = {p for p, (mode, _) in base.items() if mode in ("100644", "100755") and
             any(p.startswith(k+"/") and eligible(p[len(k)+1:]) for k in official)}
    base_paths = {p for p, (mode, sha) in base.items() if mode not in ("040000", "160000")}
    denied = {base[p][1] for p in base_paths}
    out = dict(source=SOURCE, source_root=ROOT, source_files=len(base_paths), authority=False,
               access="metadata_and_four_inventory_blobs")
    results = []
    for tag, roots in (("403", prev), ("427", now)):
        rows, count, profiles = reader.files(roots)
        proposals = {(p, b) for p, b, label in rows if p not in paths}
        possible = {(p, b) for p, b in proposals if p not in base_paths and b not in denied}
        results.append((proposals, possible))
        proof = certificate(possible)
        out[tag] = dict(roots=len(roots), crate_trees=count, profiles=profiles,
                        paths=len({p for p, b in proposals}), pairs=len(proposals),
                        eligible=len(possible), witness=proof, minimum_deficit=60-proof["matching"])
    before, after = results
    known_path = {p for p, _ in before[0]}
    known_blob = {b for _, b in before[0]}
    fresh = {(p, b) for p, b in after[1] if p not in known_path and b not in known_blob}
    out["relative_to_403"] = dict(added=len(after[0]-before[0]), removed=len(before[0]-after[0]),
                                  new_path_and_content_upper=certificate(fresh))
    return out


if __name__ == "__main__":
    print(json.dumps(report(Reader(sys.argv[1], Path(sys.argv[2]))), indent=2, sort_keys=True))
