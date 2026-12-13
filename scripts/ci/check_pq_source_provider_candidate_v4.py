#!/usr/bin/env python3
"""Git-object-bound ML-DSA 0.1.3 V4 metadata; qualification stays HOLD.

This namespace preserves V1/V2 and the original V3 observation without rewriting them.
The mandatory supplemental-inputs V1 domain adds the actual protocol manifest;
the historical 2,676-path source domain remains intact.
No Cargo command, target program, package build script or network request is run.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import tomllib

BASE_COMMIT = "948770dc3cc30e242afe8981d6940780ee961784"
BASE_TREE = "320ee2bc1aa9806e132313943be7848a879c8ce2"
CONFIG = "config/pon/pq-source-provider-candidate-v4.json"
SELF = "scripts/ci/check_pq_source_provider_candidate_v4.py"
FROZEN = "config/pon/pq-cross-branch-corpus-v1.json"
CURRENT = "config/pon/pq-corpus-current-source-v2.json"
PRESERVED = (
    FROZEN, "scripts/ci/check_pq_research_integration.py",
    "scripts/ci/test_pq_research_integration.py", "scripts/ci/pq_source_reader.py",
    CURRENT, "scripts/ci/pq_corpus_current_v2.py",
    "scripts/ci/test_pq_corpus_current_v2.py",
)
QUALIFICATION = {
    "frozen_source_accepted": False, "native_cryptography_qualified": False,
    "whole_chain_pq_qualified": False, "production_activation": False,
    "complete_dependency_coverage_proved": False, "theorem_applicability_verified": False,
    "old_campaign_qualification_transferred": False, "actual_lifetime_failure_bound": None,
}
CRATES = "trillionnium/crates/"
DIRECT = {
    CRATES + "trnm-crypto-primitives/Cargo.toml": "dependencies",
    CRATES + "trnm-protocol/Cargo.toml": "dev-dependencies",
    CRATES + "trnm-data-availability/Cargo.toml": "dev-dependencies",
    CRATES + "trnm-mvcc-fee/Cargo.toml": "dev-dependencies",
}
PROVIDER_CHANGES = frozenset((*DIRECT, "trillionnium/Cargo.toml", "trillionnium/Cargo.lock"))
SUPPLEMENTAL_SCHEMA = "trnm-pq-provider-supplemental-inputs-v1"
SUPPLEMENTAL_PATHS = frozenset((CRATES + "trnm-protocol/Cargo.toml",))
OWNER_ROOTS = (
    CRATES + "trnm-service-settlement", CRATES + "trnm-release-bundle",
    CRATES + "trnm-checkpoint-store", CRATES + "trnm-pon-node/src/root_recovery_v3",
)
COMPLETE_OWNERS = OWNER_ROOTS[1:]
PQ_ROOTS = (
    "formal/pon-nakamoto-v1", CRATES + "trnm-protocol/src",
    CRATES + "trnm-crypto-primitives/src", CRATES + "trnm-crypto-primitives/tests",
    CRATES + "trnm-crypto-primitives/examples", CRATES + "trnm-data-availability/src",
    CRATES + "trnm-data-availability/tests", CRATES + "trnm-data-availability/examples",
    CRATES + "trnm-mvcc-fee/src", CRATES + "trnm-mvcc-fee/tests",
    CRATES + "trnm-pon-node/src", CRATES + "trnm-pon-node/tests",
    CRATES + "trnm-research-protocol/src", CRATES + "trnm-research-protocol/tests",
    *OWNER_ROOTS,
)
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
MLDSA_SHA256 = "38e28827319205698f363692c269e81a627ed8a4817b0e2e94e26a062c39614f"
UPSTREAM_FILES = {
    "Cargo.toml": "f39cd019718151ae729f1dad57dacc33c5f019d334090a042f883de32f507ad9",
    "src/signing.rs": "eeee8d3e8e918c022a307ca8d217858af30b18acfab9cc1321b68636ad1bfde9",
    "src/lib.rs": "4f602007ee0029254bbaa271ae7bd53a8c7a145d571b4fac7500e3393bb1c8c1",
}
MAX_BLOB = 4 * 1024 * 1024
MAX_BATCH = 128 * 1024 * 1024
MAX_METADATA = 32 * 1024 * 1024


class CandidateError(ValueError):
    pass


def require(ok: bool, message: str) -> None:
    if not ok:
        raise CandidateError(message)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def json_value(data: bytes) -> object:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=unique)


def path_name(value: str) -> str:
    require(isinstance(value, str) and bool(value), "empty/non-string source path")
    p = PurePosixPath(value)
    require(not p.is_absolute() and all(x not in ("", ".", "..") for x in value.split("/")),
            f"non-canonical source path: {value}")
    return value


class GitSource:
    """Read actual tree entries and their observed objects, never fill from pins."""

    def __init__(self, root: Path, revision: str = "HEAD"):
        require(revision == "HEAD" or re.fullmatch(r"[0-9a-f]{40}", revision) is not None,
                "revision must be HEAD or a complete commit id")
        self.root = root.resolve()
        self.env = os.environ.copy()
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                    "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
            self.env.pop(key, None)
        self.env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
        self.observed_head = self.run("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
        self.commit = self.run("rev-parse", "--verify", revision + "^{commit}").decode().strip()
        self.tree = self.run("rev-parse", "--verify", self.commit + "^{tree}").decode().strip()
        self.entries = {}
        for record in self.run("ls-tree", "-r", "-z", "--full-tree", self.commit).split(b"\0"):
            if record:
                meta, name = record.split(b"\t", 1)
                mode, kind, oid = meta.decode("ascii").split()
                name = path_name(name.decode("utf-8"))
                require(name not in self.entries, f"duplicate tree path: {name}")
                self.entries[name] = {"mode": mode, "kind": kind, "git_blob": oid}
        self.cache: dict[str, bytes] = {}

    def run(self, *args: str, data: bytes | None = None, cap: int = MAX_BATCH) -> bytes:
        p = subprocess.run(["git", "--no-replace-objects", "-C", str(self.root), *args],
                           env=self.env, input=data, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=120, check=False)
        require(p.returncode == 0, "Git object read failed: " + p.stderr.decode("utf-8", "replace")[:1000])
        require(len(p.stdout) <= cap, "Git read exceeds declared byte cap")
        return p.stdout

    def read_many(self, paths) -> None:
        pending = set()
        for name in paths:
            path_name(name)
            require(name in self.entries, f"missing committed path: {name}")
            entry = self.entries[name]
            require(entry["kind"] == "blob" and entry["mode"] in ("100644", "100755"),
                    f"non-regular committed path: {name}")
            if entry["git_blob"] not in self.cache:
                pending.add(entry["git_blob"])
        ids = sorted(pending)
        if not ids:
            return
        request = ("\n".join(ids) + "\n").encode("ascii")
        headers = self.run("cat-file", "--batch-check", data=request, cap=1024 * 1024).splitlines()
        require(len(headers) == len(ids), "incomplete Git object inventory")
        sizes = []
        for oid, header in zip(ids, headers):
            parts = header.decode("ascii").split()
            require(len(parts) == 3 and parts[0] == oid and parts[1] == "blob",
                    f"missing/non-blob Git object: {oid}")
            size = int(parts[2])
            require(0 <= size <= MAX_BLOB, f"source object exceeds byte cap: {oid}")
            sizes.append(size)
        batches = []
        batch = []
        batch_bytes = 0
        for oid, size in zip(ids, sizes):
            if batch and batch_bytes + size + 128 > MAX_BATCH:
                batches.append(batch)
                batch, batch_bytes = [], 0
            batch.append((oid, size))
            batch_bytes += size + 128
        if batch:
            batches.append(batch)
        for batch in batches:
            request = ("\n".join(oid for oid, _ in batch) + "\n").encode("ascii")
            raw = self.run("cat-file", "--batch", data=request)
            offset = 0
            for oid, size in batch:
                end = raw.find(b"\n", offset)
                require(end >= offset, "incomplete Git batch header")
                require(raw[offset:end] == f"{oid} blob {size}".encode(), "Git batch identity changed")
                start = end + 1
                value = raw[start:start + size]
                require(len(value) == size and raw[start + size:start + size + 1] == b"\n",
                        "incomplete Git batch payload")
                actual_oid = hashlib.sha1(f"blob {len(value)}\0".encode() + value).hexdigest()
                require(actual_oid == oid, "Git content identity mismatch")
                self.cache[oid] = value
                offset = start + size + 1
            require(offset == len(raw), "extra Git batch payload")

    def read(self, path: str) -> bytes:
        self.read_many((path,))
        return self.cache[self.entries[path]["git_blob"]]

    def identity(self, path: str) -> dict:
        value = self.read(path)
        return {"git_blob": self.entries[path]["git_blob"], "mode": self.entries[path]["mode"],
                "sha256": digest(value), "bytes": len(value)}

    def unchanged_head(self) -> None:
        require(self.run("rev-parse", "HEAD^{commit}").decode().strip() == self.observed_head,
                "HEAD changed during read; retain observation and rerun on a fixed commit")


def previous_map(base: GitSource) -> dict[str, str]:
    frozen = json_value(base.read(FROZEN))
    current = json_value(base.read(CURRENT))
    require(frozen["schema"] == "trnm-pq-cross-branch-corpus-v1", "frozen schema mismatch")
    require(current["schema"] == "trnm-pq-corpus-current-source-v2", "V2 schema mismatch")
    require(current["qualification"] == QUALIFICATION and current["status"] == "HOLD",
            "preserved V2 qualification changed")
    pins = dict(frozen["pinned_blobs"])
    require(len(pins) == 2613 and len(current["additions"]) == 63, "preserved source roster changed")
    for path, item in current["replacements"].items():
        require(pins.get(path) == item["frozen_git_blob"], f"V2 replacement basis mismatch: {path}")
        pins[path] = item["current_git_blob"]
    for path, item in current["additions"].items():
        require(path not in pins, f"overlapping V2 addition: {path}")
        pins[path] = item["current_git_blob"]
    require(len(pins) == 2676 and digest(canonical(pins)) == current["current_git_blob_map_sha256"],
            "preserved complete V2 map identity mismatch")
    for path, expected in current["frozen_inputs_sha256"].items():
        require(digest(base.read(path)) == expected, f"frozen input differs: {path}")
    return pins


def check_coverage(entries: dict, declared: set[str], roots=PQ_ROOTS) -> int:
    covered = set()
    for root in roots:
        children = {path: row for path, row in entries.items() if path.startswith(root + "/")}
        require(root not in entries and bool(children), f"missing committed PQ source directory: {root}")
        visited = set()
        for path, entry in children.items():
            require(entry["mode"] in ("100644", "100755") and entry["kind"] == "blob",
                    f"non-regular entry under preserved PQ coverage: {path}")
            parts = PurePosixPath(path[len(root) + 1:]).parts
            visited.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
            require(len(visited) <= 10000, f"preserved PQ traversal budget exhausted: {root}")
            pq_name = any(part.startswith(("pq_", "pqg_", "pql")) or
                          re.search(r"(?:^|_)pq(?:[0-9]+)?(?:_|$)", PurePosixPath(part).stem)
                          for part in parts)
            if PurePosixPath(path).suffix in (".py", ".c", ".rs") and (root in COMPLETE_OWNERS or pq_name):
                require(path in declared, f"current PQ source omitted from preserved scope: {path}")
                covered.add(path)
    return len(covered)


def check_supplemental_inputs(base: GitSource, source: GitSource, record: dict,
                              historical_pins: dict) -> dict:
    """An exact mandatory domain, separate from the unchanged 2,676-path map."""
    require(isinstance(record, dict) and set(record) == {
        "schema", "baseline_commit", "baseline_tree", "inputs",
        "baseline_content_map_sha256", "candidate_content_map_sha256"},
        "supplemental provider domain fields differ")
    require(record["schema"] == SUPPLEMENTAL_SCHEMA and
            record["baseline_commit"] == base.commit and record["baseline_tree"] == base.tree,
            "supplemental provider baseline/domain identity differs")
    inputs = record["inputs"]
    require(isinstance(inputs, dict) and set(inputs) == SUPPLEMENTAL_PATHS,
            "mandatory supplemental provider paths differ")
    require(not (set(inputs) & set(historical_pins)),
            "supplemental provider paths overlap historical source domain")
    for path in inputs:
        path_name(path)
    base.read_many(inputs)
    source.read_many(inputs)
    observed = {}
    for path, row in inputs.items():
        require(isinstance(row, dict) and set(row) == {"baseline", "candidate", "reason"} and
                isinstance(row["reason"], str) and bool(row["reason"].strip()),
                f"unreviewed supplemental provider input: {path}")
        actual = {"baseline": base.identity(path), "candidate": source.identity(path)}
        for label in ("baseline", "candidate"):
            expected = row[label]
            require(isinstance(expected, dict) and set(expected) == {
                "git_blob", "mode", "sha256", "bytes"} and type(expected["bytes"]) is int,
                f"incomplete supplemental provider identity: {path} {label}")
            require(expected == actual[label],
                    f"supplemental provider actual bytes/mode differ: {path} {label}")
        observed[path] = actual
    maps = {label: {path: row[label] for path, row in observed.items()}
            for label in ("baseline", "candidate")}
    for label, values in maps.items():
        require(digest(canonical(values)) == record[label + "_content_map_sha256"],
                f"complete supplemental provider {label} map identity mismatch")
    return {"schema": SUPPLEMENTAL_SCHEMA, "paths": len(observed), "inputs": observed,
            "baseline_content_map_sha256": digest(canonical(maps["baseline"])),
            "candidate_content_map_sha256": digest(canonical(maps["candidate"])),
            "historical_domain_rewritten": False}


def check_correspondence(base: GitSource, source: GitSource, config: dict) -> dict:
    require(base.commit == BASE_COMMIT and base.tree == BASE_TREE, "fixed baseline identity mismatch")
    pins = previous_map(base)
    base.read_many((*pins, *PRESERVED))
    source.read_many((*pins, *PRESERVED))
    for path in PRESERVED:
        require(base.read(path) == source.read(path), f"historical V1/V2 input changed: {path}")
    for path, oid in pins.items():
        require(base.entries[path]["git_blob"] == oid, f"V2 map differs from actual baseline tree: {path}")
    supplemental = check_supplemental_inputs(
        base, source, config["supplemental_provider_inputs"], pins)
    complete_pins = {**pins, **{path: row["baseline"]["git_blob"]
                               for path, row in supplemental["inputs"].items()}}
    changes = config["reviewed_changes"]
    require(PROVIDER_CHANGES <= set(changes), "one of six provider input changes is missing")
    require(set(changes) <= set(complete_pins), "new source path needs an explicit coverage-version review")
    expected = dict(complete_pins)
    for path, row in changes.items():
        require(row["baseline_git_blob"] == complete_pins[path], f"candidate baseline mismatch: {path}")
        require(row["candidate_git_blob"] != complete_pins[path] and bool(row["reason"].strip()),
                f"unreviewed/non-change delta: {path}")
        expected[path] = row["candidate_git_blob"]
        require(digest(source.read(path)) == row["candidate_sha256"], f"candidate SHA mismatch: {path}")
    for path, oid in expected.items():
        require(source.entries[path]["git_blob"] == oid, f"actual committed source differs: {path}")
    content_map = {path: source.identity(path) for path in sorted(pins)}
    require(digest(canonical(content_map)) == config["candidate_content_map_sha256"],
            "complete candidate content-map identity mismatch")
    covered = check_coverage(source.entries, set(pins))
    return {"preserved_paths": len(PRESERVED), "declared_source_paths": len(pins),
            "supplemental_provider_inputs": supplemental,
            "total_declared_and_supplemental_paths": len(expected),
            "pq_source_paths_checked": covered, "reviewed_changes": len(changes),
            "declared_source_bytes": sum(row["bytes"] for row in content_map.values()),
            "unique_source_blobs": len({row["git_blob"] for row in content_map.values()}),
            "unique_source_blob_bytes": sum(len(source.cache[oid]) for oid in
                                             {row["git_blob"] for row in content_map.values()}),
            "per_blob_byte_cap": MAX_BLOB, "per_batch_byte_cap": MAX_BATCH,
            "content_map_sha256": digest(canonical(content_map)),
            "scope": "all-2676-preserved-declared-paths-plus-mandatory-supplemental-v1-and-current-pq-coverage",
            "whole_tree_reviewed": False, "working_tree_or_untracked_files_certified": False}


def package_id(package: dict) -> str:
    return f"{package['name']} {package['version']} ({package.get('source', 'path')})"


def lock_graph(raw: bytes) -> tuple[dict, dict]:
    document = tomllib.loads(raw.decode("utf-8"))
    require(document.get("version") in (3, 4), "unsupported Cargo.lock format")
    packages = {}
    for package in document["package"]:
        ident = package_id(package)
        require(ident not in packages, f"duplicate locked package: {ident}")
        if package.get("source", "").startswith("registry+"):
            require(re.fullmatch(r"[0-9a-f]{64}", package.get("checksum", "")) is not None,
                    f"missing registry checksum: {ident}")
        packages[ident] = package
    rows = {}
    for ident, package in packages.items():
        edges = []
        for dep in package.get("dependencies", []):
            match = re.fullmatch(r"([^ ()]+)(?: ([^ ()]+))?(?: \(([^)]+)\))?", dep)
            require(match is not None, f"unsupported Cargo.lock dependency: {dep}")
            name, version, source = match.groups()
            found = [key for key, p in packages.items() if p["name"] == name and
                     (version is None or p["version"] == version) and
                     (source is None or p.get("source") == source)]
            require(len(found) == 1, f"unresolved/ambiguous Cargo.lock edge: {ident} -> {dep}")
            edges.append(found[0])
        require(len(edges) == len(set(edges)), f"duplicate Cargo.lock edge: {ident}")
        rows[ident] = {"checksum": package.get("checksum"), "dependencies": sorted(edges)}
    return packages, rows


def check_manifests(source: GitSource, packages: dict) -> dict:
    observations = {}
    for path, section in DIRECT.items():
        manifest = tomllib.loads(source.read(path).decode())
        spec = manifest.get(section, {}).get("ml-dsa")
        if path in (CRATES + "trnm-crypto-primitives/Cargo.toml", CRATES + "trnm-data-availability/Cargo.toml"):
            expected = {"version": "=0.1.3", "default-features": False, "features": ["alloc", "zeroize"]}
        else:
            expected = "=0.1.3"
        require(spec == expected, f"direct provider declaration differs: {path} [{section}]")
        observations[path] = {"section": section, "declaration": spec, **source.identity(path)}
    for name in ("trnm-crypto-primitives", "trnm-mvcc-fee", "trnm-pon-node"):
        path = CRATES + name + "/Cargo.toml"
        manifest = tomllib.loads(source.read(path).decode())
        features = manifest.get("features", {})
        require(features.get("default") == [] and "pq-native-openssl" in features,
                f"portable provider selection changed: {path}")
        require(manifest["dependencies"]["openssl"].get("optional") is True,
                f"OpenSSL became mandatory: {path}")
        trnm = manifest["package"]["metadata"]["trnm"]
        require(trnm.get("production_activation") is False and trnm.get("consensus_authority") is False,
                f"qualification metadata changed: {path}")
    root = tomllib.loads(source.read("trillionnium/Cargo.toml").decode())
    selectors = root["profile"]["test"]["package"]
    for name in ("ml-dsa", "module-lattice"):
        versions = {p["version"] for p in packages.values() if p["name"] == name}
        require(len(versions) == 1, f"multiple candidate provider versions: {name}")
        wanted = name + ":" + next(iter(versions))
        require({key for key in selectors if key.startswith(name + ":")} == {wanted},
                f"test profile selector does not name actual locked version: {name}")
        require(selectors[wanted] == {"opt-level": 3, "debug-assertions": True, "overflow-checks": True},
                f"test safety checks changed: {wanted}")
    return observations


def check_upstream(archive: bytes) -> dict:
    require(len(archive) == 56523 and digest(archive) == MLDSA_SHA256, "official 0.1.3 archive identity mismatch")
    contents = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for name, expected in UPSTREAM_FILES.items():
            members = [m for m in tar.getmembers() if m.name == "ml-dsa-0.1.3/" + name]
            require(len(members) == 1 and members[0].isfile() and members[0].size <= MAX_BLOB,
                    f"missing/irregular upstream member: {name}")
            value = tar.extractfile(members[0]).read(MAX_BLOB + 1)
            require(digest(value) == expected, f"upstream member identity mismatch: {name}")
            contents[name] = value
    manifest = tomllib.loads(contents["Cargo.toml"].decode())
    require(manifest["package"]["name"] == "ml-dsa" and manifest["package"]["version"] == "0.1.3",
            "upstream provider package mismatch")
    require(manifest["package"]["rust-version"] == "1.87", "upstream MSRV changed")
    zeroize = ["dep:zeroize", "hybrid-array/zeroize", "module-lattice/zeroize", "shake/zeroize"]
    require(manifest["features"]["zeroize"] == zeroize, "upstream zeroize wiring differs")
    deps = manifest["dependencies"]
    require(deps["ctutils"]["version"] == "0.4.7" and deps["module-lattice"]["version"] == "0.2.6",
            "upstream dependency requirements differ")
    require(b"fn try_sign(&self, msg: &[u8]) -> Result<Signature<P>, Error>" in contents["src/signing.rs"],
            "reviewed fallible Signer API is absent")
    return {"archive_sha256": MLDSA_SHA256, "member_sha256": UPSTREAM_FILES,
            "declared_zeroize_wiring": zeroize, "fallible_signer_api_read": True,
            "package_code_executed": False, "msrv": "1.87"}


def check_production_api(base: GitSource, source: GitSource) -> dict:
    checks = {
        CRATES + "trnm-crypto-primitives/src/pq_auth.rs": (
            ".try_sign(message)\n                    .map_err(|_| PqNativeError::SignatureRejected)?;",
            "self.verifier.verify_exact_message(message, &result)?;"),
        CRATES + "trnm-crypto-primitives/src/pq_candidate.rs": (
            ".try_sign(message)\n                    .map_err(|_| CandidateError::SigningFailed)?;",
            "self.verifier.verify(message, &signature)?;"),
    }
    result = {}
    for path, snippets in checks.items():
        value = source.read(path)
        require(value == base.read(path), f"fallible provider caller needs a new review: {path}")
        require(all(snippet.encode() in value for snippet in snippets), f"reviewed API correspondence absent: {path}")
        result[path] = {**source.identity(path), "unchanged_from_fixed_reviewed_base": True,
                        "fallible_error_mapping_and_post_sign_verification_read": True}
    return result


def check_metadata(raw: bytes, packages: dict, graph: dict) -> dict:
    metadata = json_value(raw)
    require(metadata.get("version") == 1 and metadata.get("resolve") is not None,
            "full Cargo metadata v1 resolve graph required")
    ids = {}
    package_rows = {}
    for package in metadata["packages"]:
        ident = package_id({k: v for k, v in package.items() if k != "source" or v is not None})
        require(ident in packages, f"metadata package absent from complete lock: {ident}")
        require(package["id"] not in ids, "duplicate metadata package id")
        require(ident not in package_rows, "different metadata ids collapse to one locked identity")
        ids[package["id"]] = ident
        package_rows[ident] = package
    nodes = {}
    for node in metadata["resolve"]["nodes"]:
        require(node["id"] in ids, "resolve node has no package identity")
        ident = ids[node["id"]]
        require(ident not in nodes, "duplicate resolve node")
        require(all(dep in ids for dep in node["dependencies"]), f"unknown metadata dependency: {ident}")
        edges = {ids[dep] for dep in node["dependencies"]}
        require(edges <= set(graph[ident]["dependencies"]), f"metadata edge is not locked: {ident}")
        require({dep["pkg"] for dep in node["deps"]} == set(node["dependencies"]),
                f"metadata dependency representations disagree: {ident}")
        features = node["features"]
        require(all(isinstance(f, str) for f in features) and len(features) == len(set(features)),
                f"invalid resolved feature list: {ident}")
        require(set(features) <= set(package_rows[ident]["features"]),
                f"resolved feature lacks a declaration: {ident}")
        nodes[ident] = {"dependencies": sorted(edges), "features": sorted(features)}
    require(all(dep in nodes for node in nodes.values() for dep in node["dependencies"]),
            "resolved dependency lacks a node")
    provider = f"ml-dsa 0.1.3 ({REGISTRY})"
    require(provider in nodes and packages[provider]["checksum"] == MLDSA_SHA256,
            "actual resolved provider is not the official 0.1.3 package")
    require({"alloc", "zeroize"} <= set(nodes[provider]["features"]), "provider alloc/zeroize not resolved")
    features = {provider: nodes[provider]["features"]}
    for name in ("hybrid-array", "module-lattice", "shake"):
        matches = [dep for dep in nodes[provider]["dependencies"] if packages[dep]["name"] == name]
        require(len(matches) == 1 and "zeroize" in nodes[matches[0]]["features"],
                f"provider dependency zeroize not resolved: {name}")
        features[matches[0]] = nodes[matches[0]]["features"]
    require(package_rows[provider]["features"]["zeroize"] ==
            ["dep:zeroize", "hybrid-array/zeroize", "module-lattice/zeroize", "shake/zeroize"],
            "metadata provider declarations differ from the verified release")
    return {"package_count": len(ids), "resolve_node_count": len(nodes),
            "resolved_graph_sha256": digest(canonical(nodes)), "resolved_zeroize_features": features,
            "scope": "recorded-target-filtered-Cargo-resolver-metadata-not-compiler-unit-features",
            "all_lock_packages_required_in_filtered_metadata": False,
            "native_execution_or_memory_erasure_proved": False}


def check_direct_metadata(raw: bytes, source: GitSource) -> dict:
    """Bind all four actual consumers to the official resolved provider node."""
    metadata = json_value(raw)
    packages = {row["id"]: row for row in metadata["packages"]}
    nodes = {row["id"]: row for row in metadata["resolve"]["nodes"]}
    providers = [row["id"] for row in packages.values() if row["name"] == "ml-dsa" and
                 row["version"] == "0.1.3" and row["source"] == REGISTRY]
    require(len(providers) == 1, "metadata must identify one official provider package")
    provider = providers[0]
    root = PurePosixPath(metadata["workspace_root"])
    require(root.is_absolute(), "metadata workspace root must be explicit")
    root_manifest = tomllib.loads(source.read("trillionnium/Cargo.toml").decode())
    expected_members = {"trillionnium/" + name + "/Cargo.toml"
                        for name in root_manifest["workspace"]["members"]}
    require(len(metadata["workspace_members"]) == len(set(metadata["workspace_members"])),
            "duplicate workspace member id")
    require(all(member in packages for member in metadata["workspace_members"]),
            "workspace member missing package metadata")
    actual_members = {"trillionnium/" + PurePosixPath(packages[member]["manifest_path"]).relative_to(root).as_posix()
                      for member in metadata["workspace_members"]}
    require(actual_members == expected_members and len(actual_members) == len(metadata["workspace_members"]),
            "metadata workspace roster differs from the complete committed workspace manifest")
    observed = {}
    for member in metadata["workspace_members"]:
        require(member in packages and member in nodes, "workspace member missing metadata/resolve node")
        package = packages[member]
        for dependency in package["dependencies"]:
            if dependency["name"] != "ml-dsa":
                continue
            relative = PurePosixPath(package["manifest_path"]).relative_to(root).as_posix()
            path = "trillionnium/" + relative
            require(path in DIRECT and path not in observed, f"unexpected/duplicate provider consumer: {path}")
            manifest = tomllib.loads(source.read(path).decode())
            require(package["source"] is None and package["name"] == manifest["package"]["name"],
                    f"workspace consumer identity differs: {path}")
            expected_kind = None if DIRECT[path] == "dependencies" else "dev"
            spec = manifest[DIRECT[path]]["ml-dsa"]
            expected_features = spec.get("features", []) if isinstance(spec, dict) else []
            expected_default = spec.get("default-features", True) if isinstance(spec, dict) else True
            require(dependency["req"] == "=0.1.3" and dependency["source"] == REGISTRY and
                    dependency["kind"] == expected_kind and dependency["target"] is None and
                    dependency["optional"] is False and dependency["rename"] is None and
                    dependency["uses_default_features"] == expected_default and
                    set(dependency["features"]) == set(expected_features),
                    f"resolved consumer declaration differs: {path}")
            require(provider in nodes[member]["dependencies"],
                    f"consumer does not resolve to official provider: {path}")
            observed[path] = {"consumer_package_id": member, "provider_package_id": provider,
                              "dependency_kind": expected_kind, "uses_default_features": expected_default,
                              "declared_features": expected_features}
    require(set(observed) == set(DIRECT), "metadata omits one of the four provider consumers")
    return observed


def original_value(source: GitSource, binding: dict):
    """Read a precise field of retained original JSON, without rewriting it."""
    raw = source.read(binding["path"])
    require(digest(raw) == binding["sha256"], "original execution receipt identity differs")
    value = json_value(raw)
    pointer = binding["json_pointer"]
    require(pointer == "" or pointer.startswith("/"), "invalid original receipt JSON pointer")
    for part in pointer.split("/")[1:] if pointer else ():
        part = part.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def metadata_options(argv: list) -> dict:
    require(len(argv) >= 2 and PurePosixPath(argv[0]).is_absolute() and argv[1] == "metadata",
            "actual absolute Cargo executable and metadata command are required")
    options = {}
    index = 2
    while index < len(argv):
        flag, equals, inline = argv[index].partition("=")
        require(flag not in options, f"duplicate metadata option: {flag}")
        if flag in ("--locked", "--offline"):
            require(not equals, f"unexpected option value: {flag}")
            options[flag] = True
        else:
            require(flag in ("--manifest-path", "--format-version", "--filter-platform"),
                    f"unreviewed metadata option: {flag}")
            if equals:
                options[flag] = inline
            else:
                index += 1
                require(index < len(argv), f"missing metadata option value: {flag}")
                options[flag] = argv[index]
        index += 1
    require(set(options) == {"--locked", "--offline", "--manifest-path", "--format-version", "--filter-platform"}
            and options["--format-version"] == "1", "complete locked/offline metadata v1 argv required")
    return options


def check_execution_receipt(source: GitSource, record: dict, raw_metadata: bytes) -> dict:
    raw = source.read(record["receipt_path"])
    require(digest(raw) == record["receipt_sha256"], "metadata correspondence receipt changed")
    receipt = json_value(raw)
    require(receipt["schema"] == "trnm-pq-source-provider-metadata-receipt-v3" and
            receipt["metadata_sha256"] == digest(raw_metadata), "metadata receipt mismatch")
    fields = {"argv", "cwd", "exit_code", "source_root", "source_commit", "source_tree",
              "platform", "job_id", "metadata_sha256"}
    require(set(receipt["original_bindings"]) == fields, "original execution provenance is incomplete")
    for key in fields:
        require(original_value(source, receipt["original_bindings"][key]) == receipt[key],
                f"metadata receipt differs from original execution field: {key}")
    options = metadata_options(receipt["argv"])
    require(record["target"] in ("x86_64-unknown-linux-gnu", "aarch64-apple-darwin") and
            options["--filter-platform"] == record["target"], "actual metadata target differs from fixed config")
    require(isinstance(receipt["platform"], (str, dict)) and bool(receipt["platform"]) and
            receipt["platform"] == record["platform"], "original execution platform differs from fixed config")
    require(type(receipt["exit_code"]) is int and receipt["exit_code"] == 0 and
            isinstance(receipt["job_id"], str) and bool(receipt["job_id"]),
            "successful metadata command and original task identity are required")
    cwd, source_root = PurePosixPath(receipt["cwd"]), PurePosixPath(receipt["source_root"])
    require(cwd.is_absolute() and source_root.is_absolute(), "original execution directories must be absolute")
    manifest = PurePosixPath(options["--manifest-path"])
    manifest = manifest if manifest.is_absolute() else cwd / manifest
    require(manifest == source_root / "trillionnium/Cargo.toml", "original manifest is outside recorded Git source")
    metadata = json_value(raw_metadata)
    require(metadata["workspace_root"] == str(source_root / "trillionnium"),
            "metadata belongs to a different execution root, including historical projections")
    executed = GitSource(source.root, receipt["source_commit"])
    executed.cache = source.cache
    require(executed.tree == receipt["source_tree"], "original execution Git tree differs")
    root_manifest = tomllib.loads(source.read("trillionnium/Cargo.toml").decode())
    inputs = {"trillionnium/Cargo.toml", "trillionnium/Cargo.lock"}
    inputs.update("trillionnium/" + path + "/Cargo.toml" for path in root_manifest["workspace"]["members"])
    require(set(receipt["input_sha256"]) == inputs, "receipt omits workspace manifest/lock inputs")
    source.read_many(inputs)
    executed.read_many(inputs)
    for path, expected in receipt["input_sha256"].items():
        require(digest(source.read(path)) == expected and digest(executed.read(path)) == expected,
                f"metadata input differs from actual current/executed Git objects: {path}")
    executed.unchanged_head()
    return {"source_commit": executed.commit, "source_tree": executed.tree, "source_root": str(source_root),
            "argv": receipt["argv"], "cwd": str(cwd), "target": record["target"], "platform": receipt["platform"],
            "metadata_command_exit_code": receipt["exit_code"], "original_job_id": receipt["job_id"],
            "receipt_sha256": digest(raw), "workspace_manifest_and_lock_inputs_checked": len(inputs),
            "whole_native_job_success_inferred": False}


def inspect(root: Path) -> dict:
    source = GitSource(root)
    base = GitSource(root, BASE_COMMIT)
    base.cache = source.cache
    require(source.read(SELF) == Path(__file__).read_bytes(), "executed reader differs from actual committed reader")
    config = json_value(source.read(CONFIG))
    require(config["schema"] == "trnm-pq-source-provider-candidate-v4" and config["status"] == "HOLD",
            "candidate namespace/status mismatch")
    require(config["qualification"] == QUALIFICATION, "candidate qualification must remain unchanged HOLD")
    correspondence = check_correspondence(base, source, config)
    raw_lock = source.read("trillionnium/Cargo.lock")
    packages, graph = lock_graph(raw_lock)
    require(digest(raw_lock) == config["lock"]["sha256"] and len(packages) == config["lock"]["packages"] and
            digest(canonical(graph)) == config["lock"]["graph_sha256"], "complete lock graph identity mismatch")
    direct = check_manifests(source, packages)
    upstream = check_upstream(source.read(config["upstream_archive"]))
    api = check_production_api(base, source)
    record = config["metadata"]
    packed = source.read(record["gzip_path"])
    require(digest(packed) == record["gzip_sha256"], "metadata retained archive changed")
    with gzip.GzipFile(fileobj=io.BytesIO(packed)) as stream:
        raw_metadata = stream.read(MAX_METADATA + 1)
    require(len(raw_metadata) <= MAX_METADATA and len(raw_metadata) == record["raw_bytes"] and
            digest(raw_metadata) == record["raw_sha256"], "recorded Cargo metadata identity mismatch")
    execution = check_execution_receipt(source, record, raw_metadata)
    resolved = check_metadata(raw_metadata, packages, graph)
    resolved["direct_consumers"] = check_direct_metadata(raw_metadata, source)
    resolved["recorded_execution"] = execution
    source.unchanged_head()
    base.unchanged_head()
    return {"schema": "trnm-pq-source-provider-candidate-result-v4", "result": "PASS", "status": "HOLD",
            "source_commit": source.commit, "source_tree": source.tree,
            "baseline_commit": base.commit, "baseline_tree": base.tree,
            "reader": source.identity(SELF), "config": source.identity(CONFIG),
            "git_lazy_fetch_disabled": True, "target_code_executed": False,
            "source_correspondence": correspondence, "direct_manifests": direct,
            "lock": {"sha256": digest(raw_lock), "packages": len(packages),
                     "graph_sha256": digest(canonical(graph)), "all_entries_and_edges_read": True,
                     "all_dependency_source_code_audited": False},
            "upstream": upstream, "production_api": api, "metadata": resolved,
            "qualification": dict(QUALIFICATION)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    try:
        result = inspect(args.repo)
    except (CandidateError, OSError, ValueError, KeyError, IndexError, TypeError,
            EOFError, tarfile.TarError, subprocess.TimeoutExpired) as exc:
        result = {"schema": "trnm-pq-source-provider-candidate-result-v4", "result": "FAIL", "status": "HOLD",
                  "error": str(exc), "qualification": dict(QUALIFICATION)}
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
