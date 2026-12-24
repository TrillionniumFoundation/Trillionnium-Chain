"""Versioned current locked TensorHeader visitor: no native or model owner changes.

The historical serde 1.0.149 original_reference body remains exact. This
successor accepts only the named current lock and public registry row, then
builds the original ordinary DA package once in this process. No prebuilt
artifact or alternate dependency/version is accepted.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tarfile
import tempfile
import threading
import tomllib

from hia.tests.native_support import unlinked_path
from hia.tests.test_da_protocol_context import _run

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / "trillionnium/Cargo.lock"
PROFILE = Path(__file__).with_name("fixtures") / "tensor_header_json_original_serde157_v1.json"
PROFILE_SHA = "0966a7610e90036080d2c6c1b7be0a3924495cfb8736fcc7492d50f81ab8ea52"
CURRENT_LOCK_SHA = "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
SINK = "HIA_M09_TENSOR_CURRENT_ORACLE_OBSERVATIONS"
OLD_TEST = ROOT / "hia/tests/test_da_cell_tensor_header_json.py"
DELEGATION = b'''    # Explicit versioned current registry profile; historical route below is unchanged.
    if digest(MANIFEST.with_name("Cargo.lock").read_bytes()) == "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae":
        from hia.tests.tensor_header_json_original_serde157 import current_reference
        return current_reference(directory, stream)
'''
_GATE = threading.Lock()
_CURRENT = None


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def sha(data):
    return identity(data)["sha256"]


def need(test, message):
    if not test:
        raise ValueError(message)


def direct(path):
    return unlinked_path(Path(path)).read_bytes()


def decode_profile(profile_raw, lock_raw):
    need(sha(profile_raw) == PROFILE_SHA, "current TensorHeader profile fixture changed")
    profile = json.loads(profile_raw)
    need(profile["schema"] == "trnm.m09.tensor-header.original-registry-profile.serde157.v1",
         "wrong current TensorHeader registry schema")
    need(sha(lock_raw) == CURRENT_LOCK_SHA and identity(lock_raw) == profile["current_candidate_lock"],
         "unqualified current TensorHeader workspace lock")
    rows = tomllib.loads(lock_raw.decode())["package"]
    for name, item in profile["packages"].items():
        expected = item["current_lock_row"]
        [actual] = [x for x in rows if x["name"] == name and x["version"] == expected["version"]]
        need(actual == expected and actual["source"] == REGISTRY,
             "current TensorHeader registry row changed: " + name)
    need(profile["packages"]["serde_json"]["historical_lock_row"]["version"] == "1.0.149"
         and profile["packages"]["serde_json"]["current_lock_row"]["version"] == "1.0.157",
         "historical/current registry versions differ")
    return profile


def source_inputs(profile):
    for name, expected in profile["exact_original_inputs"].items():
        need(identity(direct(ROOT / name)) == expected,
             "current TensorHeader original source changed: " + name)
    old = direct(OLD_TEST)
    need(old.count(DELEGATION) == 1
         and identity(old.replace(DELEGATION, b"", 1)) == profile["historical_original_test_source"],
         "historical TensorHeader oracle code drift")
    need(sha(old[old.index(b"def packet("):]) == profile["historical_fixture_and_test_tail_sha256"],
         "historical TensorHeader fixtures or assertions drift")
    source = direct(ROOT / "trillionnium/crates/trnm-data-availability/src/cell/tensor.rs")
    parts = []
    for begin, end, pin in profile["original_visitor_parts"]:
        i = source.index(begin.encode())
        part = source[i:None if end is None else source.index(end.encode(), i)]
        need(sha(part) == pin, "original private TensorHeader visitor part changed")
        parts.append(part)
    return b"".join(parts)


def bind_file(path, bound):
    path = unlinked_path(path)
    value = identity(path.read_bytes())
    if path in bound:
        need(bound[path] == value, "original compiled input changed")
    bound[path] = value
    return value


def registry_tree(archive, extracted, row, expected_lib, bound):
    archive_id = bind_file(archive, bound)
    need(archive_id["sha256"] == row["checksum"], "current public registry archive changed")
    extracted = unlinked_path(extracted, directory=True)
    package = row["name"] + "-" + row["version"]
    files = {}
    with tarfile.open(archive, "r:gz") as stream:
        for member in stream:
            parts = PurePosixPath(member.name).parts
            need(parts and parts[0] == package and ".." not in parts,
                 "invalid registry tar member path")
            if member.isdir():
                continue
            need(member.isfile() and len(parts) > 1, "nonregular registry tar member")
            relative = PurePosixPath(*parts[1:]).as_posix()
            need(relative not in files, "duplicate registry tar member")
            file = stream.extractfile(member)
            need(file is not None, "missing registry tar member")
            expected = identity(file.read())
            actual = bind_file(extracted / relative, bound)
            need(expected == actual, "materialized registry file differs from archive")
            files[relative] = expected
    actual_files = set()
    for p in extracted.rglob("*"):
        need(not p.is_symlink(), "linked registry source")
        if p.is_file():
            actual_files.add(p.relative_to(extracted).as_posix())
    need(actual_files == set(files) | {".cargo-ok"}, "unexpected materialized registry source roster")
    need(files["src/lib.rs"] == expected_lib, "current registry lib source pin changed")
    return {"registry_archive": archive_id, "registry_file_count": len(files),
            "registry_tree_sha256": sha(json.dumps(files,sort_keys=True,separators=(",",":")).encode()),
            "registry_lib": files["src/lib.rs"]}, extracted, frozenset(actual_files)


def select_artifacts(events, target, profile, bound):
    need(events and events[-1] == {"reason": "build-finished", "success": True},
         "no actual successful current ordinary Cargo build")
    packages = {}
    artifacts = {}
    fingerprints = {}
    trees = []
    for name, item in profile["packages"].items():
        row = item["current_lock_row"]
        package = f"{REGISTRY}#{name}@{row['version']}"
        library = name.replace("-", "_")
        [event] = [r for r in events if r.get("reason") == "compiler-artifact"
                   and r["package_id"] == package and r["target"]["name"] == library
                   and not r["profile"]["test"]]
        expected_kind = ["proc-macro"] if name == "serde_derive" else ["lib"]
        need(event["target"]["kind"] == expected_kind and
             sorted(event["features"]) == item["current_expected_features"],
             "current TensorHeader feature or target profile changed: " + name)
        extension = ".so" if name == "serde_derive" else ".rlib"
        [artifact] = [unlinked_path(p) for p in event["filenames"] if p.endswith(extension)]
        need(artifact.parent == target / "debug/deps" and
             re.fullmatch(rf"lib{library}-[0-9a-f]{{16}}{re.escape(extension)}",artifact.name),
             "current TensorHeader artifact outside private ordinary target")
        artifact_id = bind_file(artifact, bound)
        suffix = artifact.stem.rsplit("-",1)[-1]
        fp = target / "debug/.fingerprint" / f"{name}-{suffix}" / f"lib-{library}.json"
        fingerprint_id = bind_file(fp, bound)
        fingerprint = json.loads(direct(fp))
        need(fingerprint["compile_kind"] == 0 and not fingerprint["rustflags"] and
             sorted(json.loads(fingerprint["features"])) == item["current_expected_features"],
             "wrong actual ordinary Cargo fingerprint: " + name)
        edges = fingerprint["deps"]
        need(sorted(edge[1] for edge in edges) == item["current_expected_fingerprint_edges"],
             "changed actual compiled TensorHeader linkage: " + name)
        dep = artifact.parent / f"{library}-{suffix}.d"
        dep_id = bind_file(dep, bound)
        source = unlinked_path(event["target"]["src_path"])
        need(source.parent.name == "src" and source.name == "lib.rs"
             and source.parents[1].name == f"{name}-{row['version']}"
             and source.parents[3].name == "src" and source.parents[4].name == "registry"
             and str(source) in direct(dep).decode().splitlines()[0],
             "wrong actual registry dependency source: " + name)
        archive = source.parents[4] / "cache" / source.parents[2].name / f"{name}-{row['version']}.crate"
        registry, extracted, files = registry_tree(archive,source.parents[1],row,
                                                  item["current_registry_lib"],bound)
        trees.append((extracted, files))
        artifacts[name] = artifact
        fingerprints[name] = (fp.parent, edges)
        packages[name] = {"package_id": package, "features": sorted(event["features"]),
                          "target_kind": expected_kind, "artifact": artifact_id,
                          "dep_info": dep_id, "fingerprint": fingerprint_id,
                          **registry}
    fp_root = target / "debug/.fingerprint"
    for name, (_, edges) in fingerprints.items():
        observed = []
        for _, edge, host, code in edges:
            need(type(host) is bool and type(code) is int and 0 <= code < 2**64,
                 "invalid actual dependency marker")
            expected = code.to_bytes(8, "little").hex().encode()
            if edge == "build_script_build":
                candidates = list(fp_root.glob(f"{name}-*/run-build-script-build-script-build"))
            elif edge in fingerprints:
                candidates = [fingerprints[edge][0] / f"lib-{edge}"]
            else:
                candidates = list(fp_root.glob(f"{edge.replace('_','-')}-*/lib-{edge}"))
            [marker] = [p for p in candidates if p.is_file() and direct(p).strip() == expected]
            observed.append({"edge": edge, "host": host, "marker": bind_file(marker,bound)})
            if edge == "build_script_build":
                observed[-1]["fingerprint"] = bind_file(marker.with_suffix(".json"),bound)
        packages[name]["actual_link_edges"] = observed
    return artifacts, packages, trees


class CurrentOracle:
    def __init__(self):
        self.profile = decode_profile(direct(PROFILE),direct(LOCK))
        original = source_inputs(self.profile)
        configured = os.environ.get(SINK)
        self.temp = None
        if configured:
            directory = Path(configured)
            need(directory.is_absolute() and directory.parent.resolve(strict=True) == directory.parent
                 and directory != ROOT and ROOT not in directory.parents and not directory.exists(),
                 "current TensorHeader observation directory must be new and outside source")
            directory.mkdir(mode=0o700)
        else:
            self.temp = tempfile.TemporaryDirectory(prefix="trnm-m09-tensor-serde157-")
            directory = Path(self.temp.name)
        self.directory = directory
        self.bound = {}
        self.trees = []
        self.calls = []
        rustc = os.environ.get("TRNM_HIA_RUSTC","rustc")
        cargo = os.environ.get("TRNM_HIA_CARGO","cargo")
        rust = tomllib.loads(direct(ROOT/"rust-toolchain.toml").decode())["toolchain"]["channel"]
        rust_version = _run([rustc,"-vV"],timeout=10).stdout.decode()
        cargo_version = _run([cargo,"-V"],timeout=10).stdout.decode()
        need(rust_version.split()[:2] == ["rustc",rust] and cargo_version.split()[:2] == ["cargo",rust]
             and "\nhost: x86_64-unknown-linux-gnu\n" in rust_version,
             "wrong current TensorHeader pinned Rust")
        target = directory / "target"
        manifest = ROOT / "trillionnium/Cargo.toml"
        build = _run([cargo,"build","--manifest-path",str(manifest),"--locked","--offline",
                      "--package","trnm-data-availability","--lib","--target-dir",str(target),
                      "--message-format=json"],env={**os.environ,"RUSTC":rustc,"CARGO_INCREMENTAL":"0"})
        # Raw process bytes are retained only in this external local observation directory.
        (directory/"cargo.stdout.jsonl").write_bytes(build.stdout)
        (directory/"cargo.stderr").write_bytes(build.stderr)
        events = [json.loads(line) for line in build.stdout.splitlines()]
        artifacts, self.packages, self.trees = select_artifacts(events,target,self.profile,self.bound)
        (directory/"original_tensor_header.rs").write_bytes(original)
        adapter = directory/"observe.rs"
        adapter.write_bytes(direct(ROOT/"hia/tests/rust_cell_tensor_header_json_reference.rs"))
        self.binary = directory/"probe"
        args = []
        for name in ("serde","serde_json"):
            args.extend(("--extern",name+"="+str(artifacts[name])))
        _run([rustc,"--edition=2021",*args,"-L",f"dependency={target/'debug/deps'}",
              str(adapter),"-o",str(self.binary)],timeout=60)
        self.receipt = {"schema":"trnm.m09.tensor-header.original-serde157.actual.v1",
                        "profile":identity(direct(PROFILE)),"workspace_lock":identity(direct(LOCK)),
                        "rustc":rust_version,"cargo":cargo_version.strip(),
                        "original_visitor_extract":bind_file(directory/"original_tensor_header.rs",self.bound),
                        "exact_adapter":bind_file(adapter,self.bound),
                        "original_probe":bind_file(self.binary,self.bound),
                        "cargo_stdout":identity(build.stdout),"cargo_stderr":identity(build.stderr),
                        "actual_registry_and_compiled_artifacts":self.packages,
                        "historical_original_code_unchanged":True,"production_activation":False}
        self.verify()
        self.publish()

    def verify(self):
        need(decode_profile(direct(PROFILE),direct(LOCK)) == self.profile,
             "current TensorHeader profile changed")
        source_inputs(self.profile)
        for path, expected in self.bound.items():
            need(identity(direct(path)) == expected, "current compiled original input changed")
        for root, expected in self.trees:
            present = set()
            for p in root.rglob("*"):
                need(not p.is_symlink(), "linked registry source in repeated observation")
                if p.is_file():
                    present.add(p.relative_to(root).as_posix())
            need(present == expected, "registry source roster changed during observation")

    def publish(self):
        (self.directory/"receipt.json").write_text(json.dumps(
            {**self.receipt,"calls":self.calls},indent=2,sort_keys=True)+"\n")

    def observe(self, stream):
        self.verify()
        result = _run([str(self.binary)],stream,timeout=30)
        need(not result.stderr, "current exact original TensorHeader reference stderr")
        self.verify()
        self.calls.append({"input":identity(stream),"output":identity(result.stdout)})
        self.publish()
        return result.stdout


def current_reference(directory, stream):
    """Reuse only this process's verified fresh original Cargo build and probe."""
    del directory  # historical caller's request workspace is not a prebuilt trust path
    global _CURRENT
    with _GATE:
        if _CURRENT is None:
            _CURRENT = CurrentOracle()
        return _CURRENT.observe(stream)
