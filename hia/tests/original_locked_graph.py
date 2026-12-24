"""Project an authenticated Cargo lock without consulting a mutable registry.

An original differential fixture must keep the original dependency versions,
including versions subsequently yanked. Cargo accepts those versions from an
existing lock, but generating a new lock resolves again and refuses them. This
helper copies only the exact transitive registry graph and adds the inert fixture
root. It does not grant the retained dependencies current supply-chain approval.
"""
from hashlib import sha256
import json
import re
import tomllib


REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"


def project_original_lock(raw, expected_sha256, package, dependencies, *, inactive_edges=()):
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Original Cargo.lock hash differs")
    if not isinstance(package, str) or not re.fullmatch(r"[a-z][a-z0-9_-]*", package):
        raise ValueError("Invalid original fixture package")
    workspace = tomllib.loads(raw.decode("utf-8"))
    if workspace.get("version") != 4:
        raise ValueError("Unsupported original Cargo.lock format")
    packages = workspace.get("package")
    if not isinstance(packages, list) or not packages:
        raise ValueError("Missing original Cargo.lock packages")
    by_name = {}
    for row in packages:
        if not isinstance(row, dict) or not isinstance(row.get("name"), str):
            raise ValueError("Invalid original Cargo.lock package")
        by_name.setdefault(row["name"], []).append(row)

    def resolve(edge):
        if not isinstance(edge, str):
            raise ValueError("Invalid original locked dependency edge")
        parts = edge.split()
        if len(parts) not in (1, 2):
            raise ValueError("Unsupported original locked dependency edge")
        name = parts[0]
        matches = [row for row in by_name.get(name, [])
                   if len(parts) == 1 or row.get("version") == parts[1]]
        if len(matches) != 1:
            raise ValueError("Ambiguous or missing original locked dependency: " + edge)
        row, = matches
        if (set(row) - {"name", "version", "source", "checksum", "dependencies"}
                or not isinstance(row.get("version"), str)
                or row.get("source") != REGISTRY
                or not isinstance(row.get("checksum"), str)
                or re.fullmatch(r"[0-9a-f]{64}", row["checksum"]) is None):
            raise ValueError("Original dependency is not an exact registry package: " + name)
        return row

    # Workspace feature unification may retain optional edges that the inert
    # fixture does not enable. Exclusions must name both exact revisions, exist
    # in the selected original graph and be consumed; Cargo --locked then checks
    # the projected graph against the fixture manifest and registry manifests.
    if not isinstance(inactive_edges, (tuple, list)):
        raise ValueError("Invalid inactive original dependency edges")
    inactive = set()
    for pair in inactive_edges:
        if (not isinstance(pair, (tuple, list)) or len(pair) != 2
                or any(not isinstance(edge, str) or len(edge.split()) != 2 for edge in pair)):
            raise ValueError("Inactive original dependency requires exact revisions")
        key = tuple(tuple(edge.split()) for edge in pair)
        if key in inactive:
            raise ValueError("Duplicate inactive original dependency edge")
        inactive.add(key)
    consumed = set()
    selected, retained_edges = {}, {}

    def visit(edge):
        row = resolve(edge)
        name = row["name"]
        identity = (name, row["version"])
        if identity in selected:
            return
        selected[identity] = row
        retained_edges[identity] = []
        edges = row.get("dependencies", [])
        if (not isinstance(edges, list) or any(not isinstance(child, str) for child in edges)
                or len(edges) != len(set(edges))):
            raise ValueError("Invalid original dependency list: " + name)
        for child in edges:
            child_row = resolve(child)
            key = (identity, (child_row["name"], child_row["version"]))
            if key in inactive:
                consumed.add(key)
                continue
            retained_edges[identity].append(child)
            visit(child)

    if not isinstance(dependencies, (tuple, list)) or not dependencies:
        raise ValueError("Missing original fixture dependencies")
    roots = []
    for edge in dependencies:
        # Callers pin each direct dependency as well as authenticating the lock.
        if not isinstance(edge, str) or len(edge.split()) != 2:
            raise ValueError("Original fixture dependency requires an exact version")
        visit(edge)
        roots.append(edge)
    root_names = [edge.split()[0] for edge in roots]
    if package in by_name or len(root_names) != len(set(root_names)):
        raise ValueError("Original fixture root is not distinct")
    if consumed != inactive:
        raise ValueError("Inactive original dependency edge is absent from the selected graph")
    counts = {}
    for name, _ in selected:
        counts[name] = counts.get(name, 0) + 1

    def normalized_edge(edge):
        row = resolve(edge)
        name = row["name"]
        # Cargo needs the revision suffix when this projection keeps multiple
        # revisions. Resolve using the original graph before removing any suffix.
        return name if counts[name] == 1 else name + " " + row["version"]

    rows = {key: {**row, "dependencies": retained_edges[key]} for key, row in selected.items()}
    rows[(package, "0.0.0")] = {"name": package, "version": "0.0.0", "dependencies": roots}
    text = ["version = 4", ""]
    for _, row in sorted(rows.items()):
        text.append("[[package]]")
        text.extend(f"{key} = {json.dumps(row[key])}"
                    for key in ("name", "version", "source", "checksum") if key in row)
        if row.get("dependencies"):
            text.append("dependencies = [")
            text.extend(f" {json.dumps(normalized_edge(edge))}," for edge in row["dependencies"])
            text.append("]")
        text.append("")
    return "\n".join(text).encode("ascii")
