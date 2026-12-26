"""Compose or verify two isolated Chain main-source profiles for the same Hepta port."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tomllib

import public_bridge_candidate as b
from public_bridge_verify import check_repo, passed, require

MAIN = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
CELL = "trillionnium/crates/trnm-data-availability/src/cell"
MODULES = ("bep52_peer", "bep52_storage", "version_content")
ORIGINAL = "integrations/hepta-selected-cell-source-v1"
LOCK = "74c886c1ae10312f31f8113669fc9c7707d8deae63015c0a91c8e79550906378"
BRIDGE_LOCK = b.PROFILE + "/Cargo.lock"
VECTORS = tuple("formal/pon-nakamoto-v1/vectors/cell-" + key + ".json" for key in (
    "complete-version-v1", "dependency-closure-v1", "discovery-epoch-v3", "model-root-v1",
    "storage-owner-vectors-v1", "version-content-v2", "version-retention-v3"))
AUXILIARY = (*VECTORS, "tests/fixtures/cell-content-graph-v3/vectors.json",
             "scripts/cell_sealed_bootstrap_v1.py", "scripts/llm_cell_sealed_worker_v1.py",
             "evidence/cell-capacity-release-dc0357-20261109/model/index.json",
             "evidence/cell-capacity-release-dc0357-20261109/model/source-inputs.v2.json")


def blobs(repo, rev, paths):
    """Copy only ordinary Git blobs under named trees. Never run external hooks."""
    tree = b.git(repo, "ls-tree", "-rz", rev, "--", *paths)
    names = {}
    for row in tree.split(b"\0")[:-1]:
        desc, name = row.split(b"\t", 1)
        mode, kind, oid = desc.split()
        name = name.decode()
        require(mode == b"100644" and kind == b"blob" and not name.startswith("/")
                and ".." not in Path(name).parts and name not in names, "regular source files")
        names[name] = oid
    request = b"".join(value + b"\n" for value in names.values())
    data = BytesIO(b.git(repo, "cat-file", "--batch", data=request))
    out = {}
    for path, oid in names.items():
        actual, kind, length = data.readline().split()
        require(actual == oid and kind == b"blob", "source object")
        out[path] = data.read(int(length))
        require(len(out[path]) == int(length) and data.read(1) == b"\n", "blob size")
    require(out and not data.read(1), "git output extent")
    return out


def overlay(main, donor):
    # Export the complete V3 peer, storage and content paths. Leave the opt-in
    # quantized decoder and all unrelated main components on their own revisions.
    merged = dict(main)
    for key, value in donor.items():
        if key == CELL + ".rs":
            opt_in = (b"/// Opt-in research decoder with selected-guard verified encoded-byte memo.\n"
                      b"pub mod quantized_window_selected_memo_v1;\n")
            require(value.count(opt_in) == 1, "decoder scope")
            merged[key] = value.replace(opt_in, b"")
        elif any(key == f"{CELL}/{name}.rs" or key.startswith(f"{CELL}/{name}/")
                 for name in MODULES):
            require(key.endswith(".rs"), "only Cell Rust modules")
            merged[key] = value
        else:
            raise ValueError("unrelated source")
    return merged


def source_files(folder):
    files = {}
    for path in folder.rglob("*"):
        require(not path.is_symlink(), "unexpected source link")
        if path.is_file():
            files[str(path.relative_to(folder))] = path.read_bytes()
    return files


def build(main, bridge, hepta):
    for folder, revision in ((main, MAIN), (bridge, b.CHAIN)):
        check_repo(folder, revision)
        subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=folder, check=True,
                       stdout=subprocess.PIPE)
    hepta_files = source_files(hepta)
    prior = json.loads((b.HERE / "public_bridge_results.json").read_bytes())
    require(b.stamp(hepta_files) == prior["source"]["candidate_sha256"], "wrong owner candidate")
    base = blobs(main, MAIN, ("trillionnium", "config", *AUXILIARY))
    profiles = blobs(bridge, b.CHAIN, (b.PROFILE, ORIGINAL))
    require(sha256(profiles[BRIDGE_LOCK]).hexdigest() == prior["source"]["profile_lock_sha256"],
            "original bridge lock")
    profiles[BRIDGE_LOCK] = (b.HERE / "public_bridge_chain.lock").read_bytes()
    require(sha256(profiles[BRIDGE_LOCK]).hexdigest() == LOCK, "changed qualification lock")
    selected = [CELL + ".rs"] + [CELL + "/" + name + ext for name in MODULES for ext in ("", ".rs")]
    merged = overlay(base, blobs(bridge, b.CHAIN, selected))
    changed = {p:v for p,v in merged.items() if base.get(p) != v}
    require(len(changed) == 33 and len(merged) == len(base)+20, "unexpected Cell delta")
    folders = {"hepta-private-ci":hepta_files, "independent":dict(base, **profiles),
               "qualified":dict(merged, **profiles)}
    info = dict(chain_main=MAIN, bridge=b.CHAIN, main_source=b.stamp(base),
                candidate_source=b.stamp(merged), changed=b.manifest(changed),
                workspace_lock=sha256(base["trillionnium/Cargo.lock"]).hexdigest(),
                bridge_candidate_lock=LOCK, directory_stamps={k:b.stamp(v) for k,v in folders.items()})
    return folders,info


def materialize(output, folders):
    output.mkdir(mode=0o700, exist_ok=False)
    for folder, files in folders.items():
        for name, data in files.items():
            path = output / folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(data)


def verify_tree(output, folders):
    for name, files in folders.items():
        actual = {}
        for root in {p.split("/",1)[0] for p in files}:
            for path, data in source_files(output / name / root).items():
                actual[root + "/" + path] = data
        require(actual == files, f"source drift in {name}")


def dependency_check(folder, metadata, cache):
    packages = json.loads(metadata.read_bytes())["packages"]
    lock = tomllib.loads((folder / BRIDGE_LOCK).read_text())["package"]
    known = {(item["name"], item["version"]): item["checksum"]
             for item in lock if "checksum" in item}
    deps, paths = {}, {}
    for item in packages:
        name, version = item["name"], item["version"]
        if item["source"] is None:
            paths[name] = str(Path(item["manifest_path"]).relative_to(folder.parent)).replace(
                folder.name + "/", "profile/", 1)
        else:
            key = f"{name}-{version}.crate"
            deps[key] = sha256((cache / key).read_bytes()).hexdigest()
            require(deps[key] == known[name, version], "changed archive")
    require(len(packages)==97 and len(paths)==7 and len(deps)==90 and len(lock)==144, "graph shape")
    return dict(packages=len(packages), paths=paths, records=len(lock), archives=len(deps),
                archive_stamps=sha256(json.dumps(deps, sort_keys=True).encode()).hexdigest())


def verify_bridge(output, folders, cache):
    verify_tree(output, folders)
    after = output / "qualified"
    dependencies = dependency_check(output/"independent", output/"meta.json", cache)
    require(dependencies == dependency_check(after, after/"meta.json", cache), "graph drift")
    original = (output / "test.log").read_text()
    require(re.findall(r"^error\[(E\d+)\]", original, re.MULTILINE) == ["E0432"]*3,
            "expected missing V3 imports")
    missing = sorted(set(re.findall(r"trnm_data_availability::cell::(\w+)`", original)))
    require(len(missing)==8 and "CellBep52ReleaseContentPlanV3" in missing, "diagnostic coverage")
    actual = passed((after / "test.log").read_text(), 24)
    prior = json.loads((b.HERE / "public_bridge_results.json").read_bytes())
    require(sorted(actual) == prior["bridge_tests"], "unmatched test set")
    return dict(dependencies=dependencies, unchanged_main_missing=missing, bridge_passed=len(actual))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("main", "bridge", "hepta", "output"):
        parser.add_argument(arg, type=lambda path: Path(path).resolve())
    parser.add_argument("--verify", type=Path, metavar="REGISTRY_CACHE")
    args = parser.parse_args()
    payloads, info = build(args.main, args.bridge, args.hepta)
    if args.verify:
        info["observed"] = verify_bridge(args.output, payloads, args.verify)
    else:
        materialize(args.output, payloads)
    print(json.dumps(info, sort_keys=True, indent=2))
