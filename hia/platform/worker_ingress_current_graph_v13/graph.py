"""Bind actual V49 defaults and the separately selected Worker Cargo graph.

The selected Worker metadata is never passed to an old/default admission reader.
Its complete JSON is compared with a separately executed current-default command;
only known path fields and the complete retained V9 Worker manifest delta may
change. The candidate output is never relabelled as a default observation.
"""
from __future__ import annotations

import copy
import hashlib
import importlib
import json
from pathlib import Path
import subprocess
import tomllib

AUTHORITY = "scripts/ci/hia_exact_ci_graph_v49.py"
AUTHORITY_FILES = tuple("scripts/ci/hia_exact_ci_graph_v" + str(n) + ".py"
                        for n in (32, 33, 37, 39, 40, 41, 42, 49))
SCHEMA = "trnm.worker-current-v49-metadata-pair.v13"
WORKER = "trnm-worker-agent"
MANIFEST = "trillionnium/crates/" + WORKER + "/Cargo.toml"
FEATURE = "worker-composed-native-v9-candidate"
PRIVATE_FEATURE = "worker-private-submission-candidate"
LOCK = "trillionnium/Cargo.lock"


def require(value, message):
    if not value:
        raise ValueError("V13 Worker metadata: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def same_json(left, right):
    return json.dumps(left, sort_keys=True, separators=(",", ":"), allow_nan=False) == json.dumps(
        right, sort_keys=True, separators=(",", ":"), allow_nan=False)


def file_identity(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path
            and path.is_file() and not path.is_symlink(), "nonregular input")
    return identity(path.read_bytes())


def authority(root):
    module = importlib.import_module("scripts.ci.hia_exact_ci_graph_v49")
    require(Path(module.__file__).resolve(strict=True) == Path(root) / AUTHORITY,
            "current graph authority came from another producer")
    require(module.SCHEMA == "trnm.worker-decisions-producer-graph.v49",
            "current graph authority has another schema")
    return module


def admit_reference(root, *, module_root=None):
    root = Path(root).resolve(strict=True)
    module = authority(root if module_root is None else module_root)
    observed = module.admit(root)
    require(type(observed) is dict and observed.get("schema") == module.SCHEMA
            and type(observed.get("workspace_members")) is int
            and observed["workspace_members"] == 29
            and type(observed.get("registry_packages")) is int
            and observed["registry_packages"] == 162
            and observed.get("native_feature_default_enabled") is False
            and observed.get("worker_candidate_features_enabled") is False,
            "complete actual V49 graph was not admitted")
    return observed


def git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), *args],
                                   stderr=subprocess.PIPE, timeout=30)


def require_producer(root, context):
    root = Path(root).resolve(strict=True)
    require(type(context) is dict and context.get("root") == str(root),
            "producer root/context mismatch")
    require(git(root, "rev-parse", "HEAD").decode().strip() == context["head"]
            and git(root, "rev-parse", "HEAD^{tree}").decode().strip() == context["tree"]
            and git(root, "status", "--porcelain", "--untracked-files=all") == b"",
            "producer is not its genuine clean committed context")


def selected_manifest(original, selected):
    """Check all TOML fields against the actual retained two-marker/lib/build delta."""
    require(type(original) is bytes and type(selected) is bytes,
            "actual original/selected Worker manifest bytes are absent")
    try:
        before, after = tomllib.loads(original.decode("utf-8")), tomllib.loads(selected.decode("utf-8"))
    except (UnicodeError, tomllib.TOMLDecodeError) as error:
        raise ValueError("V13 Worker metadata: malformed actual Worker manifest") from error
    features = before.get("features")
    require(type(features) is dict and not {FEATURE, PRIVATE_FEATURE} & set(features)
            and "lib" not in before and "build-dependencies" not in before,
            "the actual producer already contains a candidate-only Worker declaration")
    expected = copy.deepcopy(before)
    expected["features"].update({PRIVATE_FEATURE: [], FEATURE: []})
    expected["lib"] = {"name": "trnm_worker_private_submission_v6",
                       "path": "src/private_submission_v6.rs", "test": False, "doctest": False}
    expected["build-dependencies"] = {"hex": "0.4", "sha2": "0.10"}
    require(same_json(after, expected),
            "selected manifest differs beyond the retained two markers, library and build dependencies")
    return True


def document_pair(producer, candidate, graph, expected_worker):
    """Bind every actual Cargo manifest and lock; only the genuine Worker payload differs."""
    producer, candidate = Path(producer), Path(candidate)
    original = (producer / MANIFEST).read_bytes()
    selected_manifest(original, expected_worker)
    require(graph.get("schema") == "trnm.worker-decisions-producer-graph.v49"
            and type(graph.get("producer_manifests")) is dict
            and len(graph["producer_manifests"]) == 31
            and MANIFEST in graph["producer_manifests"]
            and LOCK in graph["producer_manifests"]
            and type(graph.get("producer_lock")) is dict
            and same_json(graph["producer_manifests"][LOCK], graph["producer_lock"]),
            "complete actual graph omitted its Worker manifest or lock identity")
    actual = {}
    for name, expected in graph["producer_manifests"].items():
        require(type(name) is str and name and not name.startswith("/")
                and all(part not in ("", ".", "..") for part in name.split("/")),
                "actual Cargo document escaped its source root")
        require(same_json(file_identity(producer / name), expected),
                "admitted producer Cargo source changed: " + name)
        wanted = expected_worker if name == MANIFEST else (producer / name).read_bytes()
        actual[name] = file_identity(candidate / name)
        require((candidate / name).read_bytes() == wanted,
                "candidate Cargo source changed beyond the genuine donor transform: " + name)
    return actual


def normalized_metadata(metadata, root):
    """Retain every JSON field, normalizing only enumerated Cargo path fields."""
    root = Path(root)
    workspace = root / "trillionnium"
    require(root.is_absolute() and root.resolve(strict=True) == root,
            "noncanonical actual metadata root")
    require(type(metadata) is dict and type(metadata.get("version")) is int
            and metadata["version"] == 1
            and metadata.get("workspace_root") == str(workspace),
            "metadata belongs to another root or version")
    result = copy.deepcopy(metadata)
    packages = result.get("packages")
    resolve = result.get("resolve")
    require(type(packages) is list and type(resolve) is dict
            and type(resolve.get("nodes")) is list, "complete metadata collections absent")
    ids = {}
    for row in packages:
        require(type(row) is dict and type(row.get("id")) is str
                and row["id"] not in ids, "duplicate or malformed package identity")
        name, version = row.get("name"), row.get("version")
        require(type(name) is str and type(version) is str, "package identity is incomplete")
        if row.get("source") is None:
            directory = workspace / "crates" / name
            require(row["id"] == "path+" + directory.as_uri() + "#" + version
                    and row.get("manifest_path") == str(directory / "Cargo.toml"),
                    "local package source escaped its actual checkout")
            ids[row["id"]] = "workspace+" + name + "@" + version
        else:
            ids[row["id"]] = row["id"]

    def relative(value, directory, prefix):
        require(type(value) is str, "metadata path is not a string")
        path = Path(value)
        require(path.is_absolute() and str(path) == value and ".." not in path.parts,
                "metadata path is not canonical")
        try:
            return prefix + path.relative_to(directory).as_posix()
        except ValueError as error:
            raise ValueError("V13 Worker metadata: source path escaped its package") from error

    def known_id(value):
        require(type(value) is str and value in ids, "metadata references an absent package")
        return ids[value]

    for row in packages:
        local = row.get("source") is None
        directory = Path(row["manifest_path"]).parent
        prefix = "@workspace/crates/" + row["name"] + "/" if local else (
            "@registry/" + row["name"] + "-" + row["version"] + "/")
        row["id"] = known_id(row["id"])
        row["manifest_path"] = relative(row["manifest_path"], directory, prefix)
        require(type(row.get("targets")) is list and type(row.get("dependencies")) is list,
                "package target/dependency roster absent")
        for target in row["targets"]:
            require(type(target) is dict, "malformed target")
            target["src_path"] = relative(target["src_path"], directory, prefix)
        for dependency in row["dependencies"]:
            require(type(dependency) is dict, "malformed dependency")
            if "path" in dependency:
                dependency["path"] = relative(dependency["path"], workspace, "@workspace/")
        for field in ("license_file", "readme"):
            if type(row.get(field)) is str and Path(row[field]).is_absolute():
                row[field] = relative(row[field], directory, prefix)
    for field in ("workspace_members", "workspace_default_members"):
        values = result.get(field)
        require(type(values) is list and all(type(x) is str for x in values)
                and len(values) == len(set(values)), "duplicate or absent workspace members")
        result[field] = [known_id(value) for value in values]
    seen = set()
    for row in resolve["nodes"]:
        require(type(row) is dict and type(row.get("id")) is str and row["id"] not in seen,
                "duplicate or malformed resolve node")
        seen.add(row["id"])
        row["id"] = known_id(row["id"])
        require(type(row.get("dependencies")) is list and type(row.get("deps")) is list
                and type(row.get("features")) is list
                and all(type(x) is str for x in row["features"])
                and len(row["features"]) == len(set(row["features"])),
                "malformed or duplicate resolved feature")
        row["dependencies"] = [known_id(value) for value in row["dependencies"]]
        for dependency in row["deps"]:
            require(type(dependency) is dict, "malformed named resolve dependency")
            dependency["pkg"] = known_id(dependency["pkg"])
    require(seen == set(ids), "package and resolve-node rosters differ")
    if resolve.get("root") is not None:
        resolve["root"] = known_id(resolve["root"])
    result["workspace_root"] = "@workspace"
    return result


def _compare_metadata(default, selected, producer, candidate):
    """Compare two actual outputs, removing only fully checked selected differences."""
    left = normalized_metadata(default, producer)
    right = normalized_metadata(selected, candidate)
    left_rows = [row for row in left["packages"] if row.get("name") == WORKER and row.get("source") is None]
    right_rows = [row for row in right["packages"] if row.get("name") == WORKER and row.get("source") is None]
    require(len(left_rows) == len(right_rows) == 1, "actual Worker metadata is ambiguous")
    original, actual = left_rows[0], right_rows[0]
    markers = {FEATURE, PRIVATE_FEATURE}
    require(type(original.get("features")) is dict and type(actual.get("features")) is dict
            and not markers & set(original["features"])
            and set(actual["features"]) == set(original["features"]) | markers
            and all(same_json(actual["features"][name], []) for name in markers),
            "candidate declarations are not the two retained empty features")
    for name in markers:
        actual["features"].pop(name)

    def remove_exact(rows, expected, label):
        require(type(rows) is list, "missing selected " + label)
        matches = [index for index, row in enumerate(rows) if same_json(row, expected)]
        require(len(matches) == 1, "missing, duplicate or typed-different selected " + label)
        rows.pop(matches[0])

    target = {"kind": ["lib"], "crate_types": ["lib"], "name": "trnm_worker_private_submission_v6",
              "src_path": "@workspace/crates/trnm-worker-agent/src/private_submission_v6.rs",
              "edition": "2021", "doc": True, "doctest": False, "test": False}
    remove_exact(actual["targets"], target, "Worker library target")
    for name in ("hex", "sha2"):
        regular = [row for row in original["dependencies"]
                   if row.get("name") == name and row.get("kind") is None]
        require(len(regular) == 1, "original Worker dependency is ambiguous: " + name)
        remove_exact(actual["dependencies"], {**regular[0], "kind": "build"},
                     "build dependency: " + name)
    nodes = [row for row in right["resolve"]["nodes"] if row["id"] == actual["id"]]
    old_nodes = [row for row in left["resolve"]["nodes"] if row["id"] == original["id"]]
    require(len(nodes) == len(old_nodes) == 1
            and same_json(old_nodes[0]["features"], [])
            and same_json(nodes[0]["features"], [FEATURE]),
            "actual candidate did not select exactly the retained composed Worker feature")
    nodes[0]["features"] = []
    for name in ("hex", "sha2"):
        edges = [row for row in nodes[0]["deps"] if row.get("name") == name]
        require(len(edges) == 1, "actual selected dependency edge is ambiguous: " + name)
        remove_exact(edges[0]["dep_kinds"], {"kind": "build", "target": None},
                     "resolved build edge: " + name)
    require(same_json(left, right), "actual complete candidate graph has an additional metadata difference")
    return {"schema": "trnm.worker-current-v49-selected-metadata-comparison.v13",
            "complete_json_equal_after_checked_worker_and_path_differences": True,
            "empty_declared_features": sorted(markers), "added_library_target": target,
            "added_build_dependencies": ["hex", "sha2"], "selected_worker_feature": FEATURE,
            "candidate_metadata_relabelled_as_default": False,
            "candidate_metadata_passed_to_default_reader": False}


def compare_metadata(default, selected, producer, candidate):
    try:
        return _compare_metadata(default, selected, producer, candidate)
    except (KeyError, TypeError, IndexError) as error:
        raise ValueError("V13 Worker metadata: malformed complete metadata pair") from error


def command_snapshot(commands, name, argv, cwd):
    rows = [row for row in commands.records if row["name"] == name]
    require(len(rows) == 1, "actual metadata command is absent or duplicated")
    row = rows[0]
    expected = list(map(str, argv))
    expected[0] = str(Path(expected[0]).resolve(strict=True))
    require(row["argv"] == expected and row["cwd"] == str(cwd)
            and type(row["exit_code"]) is int and row["exit_code"] == 0
            and row["timed_out"] is False and type(row["timeout_seconds"]) is int
            and row["timeout_seconds"] == 60
            and row["tool_before"] == row["tool_after"], "actual metadata command changed")
    directory = commands.output / row["directory"]
    files = {str(directory / name): file_identity(directory / name)
             for name in ("command.json", "stdout.raw", "stderr.raw")}
    require(files[str(directory / "stdout.raw")] == row["stdout"]
            and files[str(directory / "stderr.raw")] == row["stderr"],
            "metadata raw streams differ from their actual command receipt")
    return {"files": files, "stdout": str(directory / "stdout.raw"),
            "command": str(directory / "command.json")}


def begin(root, role, admission, actual, cargo, env, commands, contract):
    root = Path(root).resolve(strict=True)
    require(role in ("reference", "candidate"), "unknown phase role")
    producer_context = (admission["actual_context"] if role == "reference"
                        else admission["current_v49_producer"])
    producer = Path(producer_context["root"]).resolve(strict=True)
    require_producer(producer, producer_context)
    current = admit_reference(producer, module_root=contract.ROOT)
    require(same_json(current, admission["current_v49_producer_graph"]),
            "phase changed its admitted current producer graph")
    argv = [cargo, "metadata", "--locked", "--offline", "--format-version=1",
            "--manifest-path", root / "trillionnium/Cargo.toml"]
    if role == "candidate":
        argv += ["--features", WORKER + "/" + FEATURE]
    phase_command = command_snapshot(commands, "locked-workspace-metadata", argv, root / "trillionnium")
    require(same_json(actual, json.loads(Path(phase_command["stdout"]).read_bytes())),
            "phase metadata is not its complete retained Cargo output")
    if role == "candidate":
        transformed = contract.selected_worker_manifest(root, producer)
        actual_manifests = document_pair(producer, root, current, transformed)
        default_argv = [cargo, "metadata", "--locked", "--offline", "--format-version=1",
                        "--manifest-path", producer / "trillionnium/Cargo.toml"]
        raw = commands.run("current-v13-default-workspace-admission", default_argv,
                           env=env, cwd=producer / "trillionnium", timeout=60).stdout
        default = json.loads(raw)
        default_command = command_snapshot(commands, "current-v13-default-workspace-admission",
                                           default_argv, producer / "trillionnium")
        pair = compare_metadata(default, actual, producer, root)
    else:
        require(producer == root, "reference default belongs to another checkout")
        default, default_command, pair = actual, phase_command, None
        actual_manifests = {**current["producer_manifests"], LOCK: current["producer_lock"]}
    require(type(default.get("version")) is int and default["version"] == 1,
            "actual default metadata version is not an integer")
    observation = authority(contract.ROOT).validate_metadata(producer, current, default, env["CARGO_HOME"])
    require(observation["schema"] == "trnm.worker-decisions-default-metadata.v49"
            and type(observation["workspace_members"]) is int
            and observation["workspace_members"] == 29
            and observation["native_feature_default_enabled"] is False
            and observation["worker_candidate_features_enabled"] is False,
            "genuine current default metadata was not admitted")
    source_inputs = {}
    for source_root in set((root, producer, Path(contract.ROOT))):
        for name in (*AUTHORITY_FILES, *current["producer_manifests"], LOCK):
            source_inputs[str(source_root / name)] = file_identity(source_root / name)
    require(all(file_identity(root / name) == file_identity(producer / name)
                == file_identity(Path(contract.ROOT) / name) for name in AUTHORITY_FILES),
            "default and selected phase use different current graph authorities")
    return {"schema": SCHEMA, "role": role, "workspace_members": 29,
            "actual_phase_context": admission["actual_context"],
            "producer_context": producer_context, "current_producer_graph": current,
            "actual_default_metadata": observation, "actual_phase_manifests": actual_manifests,
            "actual_phase_metadata_command": phase_command,
            "actual_default_metadata_command": default_command, "selected_comparison": pair,
            "source_inputs": source_inputs, "cargo_home": env["CARGO_HOME"],
            "candidate_metadata_relabelled_as_default": False,
            "through_end_verified": False}


def close(root, role, report, contract):
    require(type(report) is dict and report.get("schema") == SCHEMA
            and report.get("role") == role and report.get("through_end_verified") is False,
            "missing original metadata interval")
    root = Path(root).resolve(strict=True)
    producer = Path(report["producer_context"]["root"]).resolve(strict=True)
    require_producer(producer, report["producer_context"])
    require_producer(root, report["actual_phase_context"])
    require(same_json(admit_reference(producer, module_root=contract.ROOT), report["current_producer_graph"]),
            "current graph changed through Worker execution")
    for path, expected in report["source_inputs"].items():
        require(file_identity(path) == expected, "metadata source changed through execution: " + path)
    for name in ("actual_phase_metadata_command", "actual_default_metadata_command"):
        for path, expected in report[name]["files"].items():
            require(file_identity(path) == expected, "metadata command changed through execution: " + path)
    actual = json.loads(Path(report["actual_phase_metadata_command"]["stdout"]).read_bytes())
    default = json.loads(Path(report["actual_default_metadata_command"]["stdout"]).read_bytes())
    observed = authority(contract.ROOT).validate_metadata(
        producer, report["current_producer_graph"], default, report["cargo_home"])
    require(same_json(observed, report["actual_default_metadata"]),
            "actual default admission changed through execution")
    if role == "candidate":
        require(same_json(compare_metadata(default, actual, producer, root), report["selected_comparison"]),
                "selected metadata comparison changed through execution")
        manifests = document_pair(producer, root, report["current_producer_graph"],
                                  contract.selected_worker_manifest(root, producer))
        require(same_json(manifests, report["actual_phase_manifests"]), "candidate manifest interval changed")
    result = copy.deepcopy(report)
    result["through_end_verified"] = True
    return result
