"""Exact current Worker reference inputs and pure retained-build readback.

The commitment projection selects only hex/SHA2.  The replay projection also
selects serde.  A current workspace lock is not an artifact feature claim.
Nothing here executes a retained original or native product.
"""
from hashlib import sha256
from pathlib import Path
import io
import json
import os
import shutil
import tarfile
import tomllib

from hia.platform.worker_journal_next_task import dependency_profile
from hia.tests.original_locked_graph import project_original_lock
from hia.tools.ml_dsa_original import check_environment


SELF = "hia/tests/worker_original_current_graph.py"
PROFILE = "hia/platform/worker_journal_next_task/dependency_profile.py"
LOCK_SHA256 = dependency_profile.LOCKS["trillionnium/Cargo.lock"]["sha256"]
PROFILES = {
    "commitment": {
        "roots": ("hex 0.4.3", "sha2 0.10.9"),
        "features": {"hex": ["alloc", "default", "std"],
                     "sha2": ["asm", "default", "sha2-asm", "std"]},
    },
    "automatic-replay": {
        "roots": ("anyhow 1.0.103", "hex 0.4.3", "serde 1.0.230",
                  "serde_json 1.0.157", "sha2 0.10.9"),
        "features": {"hex": ["alloc", "default", "std"],
                     "sha2": ["asm", "default", "sha2-asm", "std"],
                     "serde": ["alloc", "default", "derive", "serde_derive", "std"],
                     "serde_json": ["default", "std"]},
    },
}


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": digest(raw)}


def require(value, message):
    if not value:
        raise ValueError("Current Worker original: " + message)


def capture(root, profile, readers):
    root = Path(root).absolute()
    require(root.resolve(strict=True) == root and root.is_dir(), "direct repository required")
    require(profile in PROFILES, "unknown dependency projection")
    require(Path(__file__).resolve(strict=True) == root / SELF
            and Path(dependency_profile.__file__).resolve(strict=True) == root / PROFILE,
            "helper imported from another source")
    graph = dependency_profile.require_current_locks(root)
    names = {SELF, PROFILE, *dependency_profile.LOCKS,
             "hia/tests/original_locked_graph.py", "hia/tools/ml_dsa_original.py"}
    require(isinstance(readers, tuple) and readers, "exact reader roster required")
    for reader in readers:
        path = Path(reader).absolute()
        require(path.resolve(strict=True) == path and path.is_relative_to(root),
                "reader is outside direct repository")
        names.add(path.relative_to(root).as_posix())
    inputs = {}
    for name in sorted(names):
        path = root / name
        require(path.resolve(strict=True) == path and path.is_file(), "missing or linked source: " + name)
        inputs[name] = identity(path)
    require(all(inputs[name] == expected for name, expected in dependency_profile.LOCKS.items()),
            "current lock changed during capture")
    return {"schema": "trnm.worker-original-current-projection.v1", "projection": profile,
            "workspace_lock_profile": {k: v for k, v in graph.items() if k != "serde_json_features"},
            "selected_roots": list(PROFILES[profile]["roots"]),
            "selected_feature_requirements": PROFILES[profile]["features"], "source_inputs": inputs}


def retain_sources(directory, root, record):
    for name, expected in record["source_inputs"].items():
        source = Path(root) / name
        require(identity(source) == expected, "source changed before retention: " + name)
        target = Path(directory) / "current-source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(source.read_bytes())
        require(identity(target) == expected, "source changed during retention: " + name)


def projected_lock(root, name, profile):
    dependency_profile.require_current_locks(root)
    return project_original_lock((Path(root) / "trillionnium/Cargo.lock").read_bytes(),
                                 LOCK_SHA256, name, PROFILES[profile]["roots"])


def check_metadata(raw, lock, profile):
    metadata = json.loads(raw)
    locked = {(p["name"], p["version"]): p for p in tomllib.loads(lock.decode())["package"]}
    packages = {p["id"]: p for p in metadata["packages"]}
    nodes = metadata["resolve"]["nodes"]
    features = {packages[n["id"]]["name"]: n["features"] for n in nodes}
    require(len(packages) == len(metadata["packages"]) == len(locked)
            and {(p["name"], p["version"]) for p in packages.values()} == set(locked)
            and all(p["source"] == locked[(p["name"], p["version"])].get("source")
                    for p in packages.values())
            and len(nodes) == len(packages) and {n["id"] for n in nodes} == set(packages)
            and all(set(n["dependencies"]) <= set(packages) for n in nodes)
            and all(features.get(name) == expected
                    for name, expected in PROFILES[profile]["features"].items()),
            "exact dependency graph/features differ")
    return metadata, features


def retain_tools(directory, tools):
    result = {}
    for name in ("rustc", "cargo"):
        path = tools[name]
        result[name] = {"path": str(path), **identity(path)}
        shutil.copy2(path, Path(directory) / (name + "-retained"))
        require(identity(Path(directory) / (name + "-retained")) == identity(path),
                "compiler changed during retention")
    return result


def command_records(directory):
    return {label: json.loads((Path(directory) / (label + ".command.json")).read_bytes())
            for label in ("rustc-version", "metadata", "build")}


def verify_registry(directory, metadata, lock, claimed):
    locked = {(p["name"], p["version"]): p for p in tomllib.loads(lock.decode())["package"]}
    observed = {}
    for package in metadata["packages"]:
        if package["source"] is None:
            continue
        row = locked[(package["name"], package["version"])]
        label = package["name"] + "-" + package["version"]
        require("/" not in label and "\\" not in label and label not in (".", ".."),
                "unsafe retained crate label")
        archive = Path(directory) / "registry" / (label + ".crate")
        require(archive.resolve(strict=True) == archive.absolute(), "linked retained crate")
        raw = archive.read_bytes()
        require(digest(raw) == row["checksum"], "retained crate differs: " + label)
        files = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as stream:
            for member in stream:
                if member.isdir():
                    continue
                require(member.isfile() and member.name.startswith(label + "/"), "invalid retained crate member")
                name = member.name[len(label) + 1:]
                require(name and not Path(name).is_absolute() and ".." not in Path(name).parts
                        and name not in files, "invalid or duplicate retained crate path")
                files[name] = digest(stream.extractfile(member).read())
        observed[label] = {"archive_sha256": digest(raw), "files": files}
    require(observed == claimed, "retained exact registry roster differs")


def verify_build(directory, proof, *, root, profile, readers, schema, manifest, driver, name):
    directory = Path(directory).absolute()
    require(proof.get("schema") == schema and proof.get("status") == "PASS", "current receipt namespace required")
    current = capture(root, profile, readers)
    require(canonical(proof.get("current_reference")) == canonical(current), "current source/profile differs")
    for relative, expected in current["source_inputs"].items():
        retained = directory / "current-source" / relative
        require(retained.resolve(strict=True) == retained and identity(retained) == expected,
                "retained current source differs: " + relative)
    project = directory / "project"
    lock = projected_lock(root, name, profile)
    require((project / "Cargo.toml").read_bytes() == manifest.encode()
            and proof.get("manifest") == identity(project / "Cargo.toml")
            and (project / "Cargo.lock").read_bytes() == lock
            and proof.get("projected_lock") == identity(project / "Cargo.lock")
            and proof["projected_lock_sha256"] == digest(lock)
            and proof["full_lock_sha256"] == LOCK_SHA256
            and (project / "src/main.rs").read_bytes() == driver
            and proof["driver_sha256"] == digest(driver), "manifest, driver or exact projected lock differs")
    tools = proof.get("tools", {})
    require(set(tools) == {"rustc", "cargo"}, "complete actual tool family required")
    paths = {tool: Path(value["path"]) for tool, value in tools.items()}
    require(paths["rustc"].parent == paths["cargo"].parent, "toolchain families differ")
    for tool, path in paths.items():
        expected = {key: tools[tool][key] for key in ("bytes", "sha256")}
        require(path.is_absolute() and path.resolve(strict=True) == path
                and identity(path) == expected and identity(directory / (tool + "-retained")) == expected
                and proof["tool_sha256"][tool] == expected["sha256"], "actual or retained compiler differs")
    records = command_records(directory)
    require(canonical(proof.get("commands")) == canonical(records), "retained command receipt differs")
    expected_commands = {
        "rustc-version": ([paths["rustc"], "--version", "--verbose"], 15),
        "metadata": ([paths["cargo"], "metadata", "--offline", "--locked", "--format-version=1",
                      "--manifest-path", project / "Cargo.toml"], 60),
        "build": ([paths["cargo"], "rustc", "--offline", "--locked", "--release", "--manifest-path",
                   project / "Cargo.toml", "--", "-Dwarnings"], 120),
    }
    for label, (argv, timeout) in expected_commands.items():
        row = records[label]
        require(row["argv"] == list(map(str, argv)) and type(row["exit_code"]) is int
                and row["exit_code"] == 0 and row["timed_out"] is False
                and type(row["timeout_seconds"]) is int and row["timeout_seconds"] == timeout
                and row["stdin_sha256"] is None, "failed or changed actual command: " + label)
        for stream in ("stdout", "stderr"):
            require(digest((directory / (label + "." + stream + ".raw")).read_bytes())
                    == row[stream + "_sha256"], "retained command stream differs")
    version = (directory / "rustc-version.stdout.raw").read_bytes()
    require(version.startswith(b"rustc 1.95.0 ") and b"host: x86_64-unknown-linux-gnu\n" in version
            and not (directory / "rustc-version.stderr.raw").read_bytes(), "pinned Rust 1.95 GNU version required")
    metadata, features = check_metadata((directory / "metadata.stdout.raw").read_bytes(), lock, profile)
    require(features == proof["features"], "retained complete feature roster differs")
    verify_registry(directory, metadata, lock, proof["registry"])
    artifact = project / "target/release" / name
    require(artifact.read_bytes().startswith(b"\x7fELF\x02\x01")
            and proof["artifact_sha256"] == digest(artifact.read_bytes()), "retained actual original artifact differs")
    require(proof["environment_guard"] == check_environment(root, os.environ), "original environment guard differs")
    return {"schema": schema.replace("original.v2", "original-readback.v2"), "status": "PASS",
            "current_reference": current, "artifact": identity(artifact),
            "native_code_executed_by_readback": False, "whole_original_workspace_tested": False}
