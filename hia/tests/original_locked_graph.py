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


def project_original_lock(raw, expected_sha256, package, dependencies):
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
    selected = {}

    def visit(edge):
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
        if name in selected:
            if row != selected[name]:
                raise ValueError("Multiple original revisions required: " + name)
            return
        selected[name] = row
        edges = row.get("dependencies", [])
        if (not isinstance(edges, list) or any(not isinstance(child, str) for child in edges)
                or len(edges) != len(set(edges))):
            raise ValueError("Invalid original dependency list: " + name)
        for child in edges:
            visit(child)

    if not isinstance(dependencies, (tuple, list)) or not dependencies:
        raise ValueError("Missing original fixture dependencies")
    roots = []
    for edge in dependencies:
        # Callers pin each direct dependency as well as authenticating the lock.
        if not isinstance(edge, str) or len(edge.split()) != 2:
            raise ValueError("Original fixture dependency requires an exact version")
        visit(edge)
        roots.append(edge.split()[0])
    if package in by_name or len(roots) != len(set(roots)):
        raise ValueError("Original fixture root is not distinct")
    rows = {**selected, package: {"name": package, "version": "0.0.0",
                                  "dependencies": roots}}
    text = ["version = 4", ""]
    for _, row in sorted(rows.items()):
        text.append("[[package]]")
        text.extend(f"{key} = {json.dumps(row[key])}"
                    for key in ("name", "version", "source", "checksum") if key in row)
        if row.get("dependencies"):
            # Exactly one selected revision exists for every name, so qualifiers
            # used only to disambiguate the larger workspace can be removed.
            text.append("dependencies = [")
            text.extend(f" {json.dumps(edge.split()[0])}," for edge in row["dependencies"])
            text.append("]")
        text.append("")
    return "\n".join(text).encode("ascii")
