"""A read-only cross-snapshot location graph. Candidate file bodies remain unopened."""
import argparse
from collections import Counter, defaultdict
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess

from public_fit_overlap_inventory import index, mapping, OWNER, refs, SOURCE
from public_native_fit import HERE, CLASSES, require, identity


def entries(data):
    start = 0
    while start < len(data):
        end = data.index(b"\0", start)
        mode, name = data[start:end].split(b" ", 1)
        require(name and b"/" not in name and name not in (b".", b".."), "tree name")
        require(end + 21 <= len(data), "truncated tree")
        yield mode, name, data[end+1:end+21].hex()
        start = end + 21


def read_trees(folder, ids):
    # Only request IDs known to be directories, starting at the branch root trees.
    keys = sorted(ids)
    for i in range(0, len(keys), 256):
        chunk = keys[i:i+256]
        request = "".join(key + "\n" for key in chunk).encode()
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
        env.pop("GIT_ALTERNATE_OBJECT_DIRECTORIES", None)
        data = BytesIO(subprocess.check_output(
            ["git", "--no-lazy-fetch", "-C", folder, "cat-file", "--batch"],
            env=env, input=request, timeout=60))
        for key in chunk:
            oid, kind, length = data.readline().split()
            require(oid.decode() == key and kind == b"tree", "not a directory")
            raw = data.read(int(length))
            require(len(raw) == int(length) and data.read(1) == b"\n", "tree size")
            yield key, tuple(entries(raw))
        require(not data.read(1), "extra tree result")


def tree_index(folder, roots):
    pending = set(roots)
    trees = {}
    while pending:
        more = set()
        for key, items in read_trees(folder, pending):
            trees[key] = items
            more.update(oid for mode, _, oid in items if mode == b"40000")
        pending = more - trees.keys()
    return trees


def walk(trees, roots):
    visited = set()
    stack = [(b"", key) for key in roots]
    while stack:
        item = stack.pop()
        if item in visited:
            continue
        visited.add(item)
        prefix, key = item
        for mode, name, oid in trees[key]:
            if mode == b"40000":
                stack.append((prefix + name + b"/", oid))
            elif mode in (b"100644", b"100755", b"120000"):
                yield prefix + name, oid, mode
            else:
                require(mode == b"160000", "unexpected entry")


def lookup(trees, key, path):
    for name in path.encode().split(b"/"):
        [key] = [oid for _, raw, oid in trees[key] if raw == name]
    return key


def load(folder, manifests, count):
    expected = json.loads((HERE / f"public_fit_heads_{count}.json").read_bytes())
    head_list = index(folder, "refs/heads")
    require(identity(head_list) == expected["heads_digest"], "need original branch state")
    branches = {name: (commit, key) for name, commit, key in
                (line.split() for line in head_list.decode().splitlines())}
    roots = {key for _, key in branches.values()}
    # A repeated branch count can describe different observed sets.
    refs_count = int(str(count).rstrip("abcdefghijklmnopqrstuvwxyz"))
    require(len(roots) == expected["trees"] and len(branches) == expected["refs"] == refs_count, "scope")
    trees = tree_index(folder, roots)
    # These include non-Rust names, test files and symlinks. No blob is read.
    all_pairs = {(path, oid) for path, oid, mode in walk(trees, roots)}
    owners = {oid: mapping(manifests, oid) for oid in expected["inventory_versions"]}
    masks = {}
    classified = {}
    shards = {}
    for name, (_, key) in branches.items():
        config = lookup(trees, key, OWNER)
        crate = lookup(trees, key, "trillionnium/crates")
        if crate not in shards:
            shards[crate] = [("trillionnium/crates/" + path.decode(), oid)
                             for path, oid, mode in walk(trees, {crate})
                             if mode != b"120000" and path.endswith(b".rs")]
        if (config, crate) not in masks:
            masks[config, crate] = refs.classify(owners[config], shards[crate])
        classified[name] = masks[config, crate]
    require(len(shards) == expected["crate_trees"] and index(folder, "refs/heads") == head_list,
            "snapshot moved")
    return branches, all_pairs, classified, expected


def matching(edges):
    left = defaultdict(set)
    for path, oid in edges:
        left[path].add(oid)
    assigned = {}

    def augment(path, seen):
        for oid in sorted(left[path]):
            if oid in seen:
                continue
            seen.add(oid)
            if oid not in assigned or augment(assigned[oid], seen):
                assigned[oid] = path
                return True
        return False

    for path in sorted(left):
        augment(path, set())
    return len(assigned)


def measure(proposals, blocked, all_pairs):
    require(proposals <= all_pairs and blocked <= all_pairs, "scope loss")
    old_path = {p for p, _ in blocked}
    old_oid = {oid for _, oid in blocked}
    unseen = {(p, oid) for p, oid in proposals if p not in old_path and oid not in old_oid}
    # Only connected components touching proposed edges are needed.
    reachable_paths = {p for p, _ in proposals}
    reachable_oids = {oid for _, oid in proposals}
    while True:
        before = (len(reachable_paths), len(reachable_oids))
        for path, oid in all_pairs:
            if path in reachable_paths or oid in reachable_oids:
                reachable_paths.add(path)
                reachable_oids.add(oid)
        if before == (len(reachable_paths), len(reachable_oids)):
            break
    neighbours = defaultdict(set)
    for path, oid in all_pairs:
        if path in reachable_paths:
            neighbours[path].add(oid)
            neighbours[oid].add(path)
    # Paths are bytes, object identifiers are str. Distinct namespaces by type.
    remaining = {p for p, _ in proposals}
    blocked_groups = independent = 0
    while remaining:
        visited = set()
        frontier = {next(iter(remaining))}
        while frontier:
            node = frontier.pop()
            visited.add(node)
            frontier.update(neighbours[node] - visited)
        remaining.difference_update(visited)
        if visited & old_path or visited & old_oid:
            blocked_groups += 1
        else:
            independent += 1
    return dict(pairs=len(proposals), new_paths=len({p for p, oid in proposals} - old_path),
                new_blobs=len({oid for p, oid in proposals} - old_oid),
                eligible_pairs=len(unseen), matching=matching(unseen),
                components_touching_prior=blocked_groups, components_clear=independent)


SNAPSHOTS = (293, 311, 331, 345, 354, 367, 387, 403, 421, 427, '427b', 428, '428b', 429, '429b', 431, '431b', '431c', '431d', 432, '432b', '432c', 434, '434b', '434c', '434d', '434e', '434f', '434g', '434h', '434i', '434j', '434k', '434l', '434m', '434n', '434o', '434p', '434q', '434r', '434s', '434t', '434u', '434v', '434w', '434x', '434y', '434z', '434aa')
WINDOWS = tuple(zip(SNAPSHOTS, SNAPSHOTS[1:]))


def run(previous, current, manifests, *, counts=(293, 311)):
    require(counts in WINDOWS, "snapshot pair")
    old = refs.snapshot(*refs.trees(SOURCE))
    base = set()
    for row in refs.read("ls-tree", "-rz", SOURCE).split(b"\0")[:-1]:
        meta, path = row.split(b"\t", 1)
        _, kind, oid = meta.split()
        if kind == b"blob":
            base.add((path, oid.decode()))
    earlier, history, before, prior = load(previous, manifests, counts[0])
    later, latest, after, recorded = load(current, manifests, counts[1])
    require(earlier["main"] == later["main"], "main moved")
    proposals = {(p.encode(), oid) for files in after.values() for p, (oid, _) in files.items()
                 if p not in old}
    labels = {p.encode(): label for files in after.values() for p, (_, label) in files.items()}
    require(len(proposals) == recorded["union"]["new_pairs"], "new path set")
    per_class = Counter(labels[p] for p in {p for p, _ in proposals})
    require(per_class == recorded["union"]["new_paths_by_class"], "class totals")
    per_head = Counter()
    denied_paths = {p for p, _ in history | base}
    denied_oids = {oid for _, oid in history | base}
    fresh = {(p, oid) for p, oid in proposals if p not in denied_paths and oid not in denied_oids}
    for files in after.values():
        per_head[matching({(p.encode(), oid) for p, (oid, _) in files.items()} & fresh)] += 1
    old_pairs = {(p.encode(), oid) for files in before.values() for p, (oid, _) in files.items()
                 if p not in old}
    return dict(schema="branch-cross-snapshot-aliases-v1", source=SOURCE,
                older=prior["heads_digest"], newer=recorded["heads_digest"],
                main=earlier["main"][0], pairs_by_snapshot=[len(base), len(history), len(latest)],
                branches_added=len(later.keys()-earlier.keys()), branches_removed=len(earlier.keys()-later.keys()),
                branches_changed=sum(earlier[b] != later[b] for b in earlier.keys() & later.keys()),
                classified_added=len(proposals-old_pairs), classified_removed=len(old_pairs-proposals),
                against_source=measure(proposals, base, base | latest),
                **{f"against_source_and_{counts[0]}": measure(proposals, base | history, base | history | latest)},
                counts_by_class={k: len({p for p, _ in fresh if labels[p] == k}) for k in CLASSES},
                branch_matching_distribution=dict(per_head), opened_candidate_bodies=False,
                verified_independent_files=0, authority=False, payment=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("previous", "current", "manifests"):
        parser.add_argument(key, type=Path)
    window = parser.add_mutually_exclusive_group()
    for pair in WINDOWS:
        window.add_argument(f"--through-{pair[1]}", dest="counts", action="store_const", const=pair)
    parser.set_defaults(counts=WINDOWS[0])
    args = parser.parse_args()
    print(json.dumps(run(args.previous, args.current, args.manifests, counts=args.counts),
                     indent=2, sort_keys=True))
