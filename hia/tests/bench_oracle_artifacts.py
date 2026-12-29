"""Bind corrected Bench oracles to Cargo's locked direct dependency identities.

An explicit native target gives build dependencies and runtime dependencies
different output directories even when their crate name, features and profile
are identical. Only the runtime directory supplies the observer's externs.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import tomllib


ORACLE_TARGET = "x86_64-unknown-linux-gnu"
WANTED = frozenset({"sha2", "clap", "trnm_executor", "trnm_types"})
TARGET_FIELDS = ("name", "kind", "crate_types", "src_path", "edition")


def need(ok, detail):
    if not ok:
        raise ValueError(detail)


def owned_file(path, parent, *, library=True):
    path, parent = Path(path), Path(parent)
    need(path.is_absolute() and path.parent == parent and path.resolve(strict=True) == path
         and parent.resolve(strict=True) == parent, "Unowned corrected-oracle artifact path")
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_mode, x.st_nlink, x.st_size,
                       x.st_mtime_ns, x.st_ctime_ns)
    before = path.stat()
    # Cargo publishes its CLI with a hard link to debug/deps. The rlibs used
    # as observer externs have a single owner in their explicit domain.
    need(stat.S_ISREG(before.st_mode) and (not library or before.st_nlink == 1)
         and 0 < before.st_size <= 128 << 20, "Invalid corrected-oracle artifact file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "Oracle artifact replaced before read")
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "Oracle artifact changed during read")
    need(stamp(path.stat()) == stamp(before), "Oracle artifact replaced after read")
    return {"bytes": before.st_size, "sha256": digest}


def locked_packages(metadata, anchor):
    """Resolve the exact Bench normal/build edges, including source and version."""
    anchor = Path(anchor)
    need(anchor.is_absolute() and anchor.resolve(strict=True) == anchor
         and metadata["workspace_root"] == str(anchor), "Unowned oracle metadata workspace")
    packages = {p["id"]: p for p in metadata["packages"]}
    need(len(packages) == len(metadata["packages"]), "Duplicate oracle metadata package")
    rows = tomllib.loads((anchor / "Cargo.lock").read_text())["package"]

    def checked(package):
        name, version, source = package["name"], package["version"], package.get("source")
        matches = [row for row in rows if (row["name"], row["version"], row.get("source"))
                   == (name, version, source)]
        need(len(matches) == 1, "Oracle package differs from the exact Cargo lock")
        if source is None:
            owner = anchor / "crates" / name
            need(package["manifest_path"] == str(owner / "Cargo.toml")
                 and package["id"] == "path+" + owner.as_uri() + "#" + version,
                 "Unowned oracle workspace package")
        else:
            need(package["id"] == source + "#" + name + "@" + version,
                 "Oracle registry package identity differs")
        return package

    benches = [checked(p) for p in packages.values() if p["name"] == "trnm-bench"]
    need(len(benches) == 1, "Expected one locked Bench package")
    bench = benches[0]
    nodes = [n for n in metadata["resolve"]["nodes"] if n["id"] == bench["id"]]
    need(len(nodes) == 1, "Expected one resolved Bench dependency owner")
    normal, build = {}, {}
    for dep in nodes[0]["deps"]:
        kinds = {entry["kind"] for entry in dep["dep_kinds"]}
        for kind, selected in ((None, normal), ("build", build)):
            if kind in kinds:
                need(dep["name"] not in selected, "Ambiguous resolved Bench dependency")
                selected[dep["name"]] = checked(packages[dep["pkg"]])
    need(set(normal) == WANTED and set(build) == {"sha2"}
         and build["sha2"]["id"] == normal["sha2"]["id"],
         "Changed locked Bench normal/build dependency graph")
    return packages, bench, normal


def oracle_artifacts(stdout, target, anchor, metadata):
    """Select one exact rlib per runtime dependency; retain the host sha2 too."""
    packages, bench, expected = locked_packages(metadata, anchor)
    target = Path(target)
    need(target.is_absolute() and target.resolve(strict=True) == target,
         "Noncanonical corrected-oracle target root")
    roots = {"target": target / ORACLE_TARGET / "debug/deps", "host": target / "debug/deps"}
    dependencies, records, cli = {"target": {}, "host": {}}, {"target": {}, "host": {}}, []

    def check_target(entry, package, kind):
        candidates = [t for t in package["targets"] if t["name"] == entry["target"]["name"]
                      and t["kind"] == [kind] and t["crate_types"] == [kind]]
        need(len(candidates) == 1 and all(entry["target"].get(k) == candidates[0].get(k)
             for k in TARGET_FIELDS) and entry["profile"]["test"] is False,
             "Oracle artifact source/target differs from locked metadata")
        need(entry["manifest_path"] == package["manifest_path"], "Oracle artifact manifest differs")

    for line in stdout.splitlines():
        entry = json.loads(line)
        if entry.get("reason") != "compiler-artifact":
            continue
        name = entry["target"]["name"]
        if name == "trnm-bench" and "bin" in entry["target"]["kind"]:
            need(entry["package_id"] == bench["id"], "Unowned corrected-oracle CLI package")
            check_target(entry, bench, "bin")
            executable = target / ORACLE_TARGET / "debug/trnm-bench"
            need(entry.get("executable") == str(executable)
                 and entry["filenames"] == [str(executable)], "Unowned corrected-oracle executable")
            owned_file(executable, executable.parent, library=False)
            cli.append(executable)
        if name not in WANTED:
            continue
        need(entry["package_id"] in packages, "Unknown corrected-oracle package")
        package = expected[name]
        if entry["package_id"] != package["id"]:
            # A transitive sha2 0.11 is in the same locked graph. Its crate name
            # cannot replace the direct sha2 0.10 edge used by the Bench source.
            continue
        check_target(entry, package, "lib")
        libs = [Path(value) for value in entry["filenames"] if value.endswith(".rlib")]
        need(len(libs) == 1, "Ambiguous corrected-oracle dependency libraries")
        domains = [domain for domain, root in roots.items() if libs[0].parent == root]
        need(len(domains) == 1, "Unowned corrected-oracle dependency domain")
        domain = domains[0]
        need(domain != "host" or name == "sha2", "Unexpected corrected-oracle host dependency")
        need(name not in dependencies[domain], "Duplicate corrected-oracle dependency in one domain")
        path = libs[0]
        prefix = "lib" + name + "-"
        suffix = path.name.removeprefix(prefix).removesuffix(".rlib")
        need(path.name.startswith(prefix) and len(suffix) == 16
             and all(c in "0123456789abcdef" for c in suffix), "Noncanonical oracle library name")
        identity = owned_file(path, roots[domain])
        dependencies[domain][name] = path
        records[domain][name] = {"path": str(path), "package_id": entry["package_id"],
                                "target": entry["target"], "features": entry["features"],
                                "profile": entry["profile"], **identity}
    need(len(cli) == 1 and set(dependencies["target"]) == WANTED
         and set(dependencies["host"]) == {"sha2"}, "Incomplete corrected-oracle host/target artifacts")
    return cli[0], dependencies["target"], records
