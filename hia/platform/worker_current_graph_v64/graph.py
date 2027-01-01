"""Bind actual V64 defaults and the separately selected Worker Cargo graph.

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
import sys
import tomllib

SELF = "hia/platform/worker_current_graph_v64/graph.py"
GRAPH_SCHEMA = "trnm.generation-current-producer-graph.v48-v64"
AUTHORITY = "scripts/ci/hia_current_cargo_graph_v48_v64.py"
AUTHORITY_FILES = tuple("scripts/ci/hia_exact_ci_graph_v" + str(n) + ".py"
                        for n in (32, 33, 37, 39, 40, 41, 42, 63)) + (
    AUTHORITY, "scripts/ci/hia_exact_ci_inputs_current_v48_v64.py",
    "scripts/ci/hia_current_graph_compat_current_v48_v64.py", SELF,
    "scripts/ci/hia_current_source_successor_v64.py",
    "config/pon/hia-current-source-successor-v64.json",
    "scripts/ci/hia_current_cargo_graph_v48_v63.py",
    "scripts/ci/hia_exact_ci_inputs_current_v48_v63.py",
    "scripts/ci/hia_current_graph_compat_current_v48_v63.py")
SCHEMA = "trnm.worker-current-v64-metadata-pair.v48-v64"
WORKER = "trnm-worker-agent"
MANIFEST = "trillionnium/crates/" + WORKER + "/Cargo.toml"
FEATURE = "worker-composed-native-v9-candidate"
PRIVATE_FEATURE = "worker-private-submission-candidate"
LOCK = "trillionnium/Cargo.lock"


def require(value, message):
    if not value:
        raise ValueError("V64 Worker metadata: " + message)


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


SOURCE_AUTHORITY_PROGRAM = '''from pathlib import Path
import json
import sys
root = Path.cwd().resolve(strict=True)
sys.path[:0] = [str(root / "scripts/ci"), str(root)]
from hia.platform.worker_current_graph_v64 import graph as bridge
from scripts.ci import hia_current_graph_compat_current_v48_v64 as compat
request = json.loads(sys.stdin.buffer.read())
bridge.require(set(request) == {"schema", "action", "root", "expected_head", "bridge",
    "producer_graph", "metadata", "cargo_home"}, "source authority request fields differ")
bridge.require(request["schema"] == "trnm.worker-current-v64-authority-request.v1"
    and request["action"] in ("admit", "metadata") and request["root"] == str(root)
    and Path(bridge.__file__).resolve(strict=True) == root / bridge.SELF
    and bridge.file_identity(root / bridge.SELF) == request["bridge"],
    "source authority came from another genuine producer")
head = bridge.git(root, "rev-parse", "HEAD").decode().strip()
bridge.require(head == request["expected_head"], "source authority head changed")
reader = compat.load_reader(root, head)
admitted, authority = reader.producer_graph(root, head)
compat.require_authority(root, admitted, authority)
if request["action"] == "admit":
    bridge.require(request["producer_graph"] is request["metadata"] is request["cargo_home"] is None,
                   "source admission request contains a metadata substitution")
    value = admitted
else:
    bridge.require(bridge.same_json(admitted, request["producer_graph"]),
                   "metadata request has another complete producer graph")
    value = authority.validate_metadata(root, admitted, request["metadata"], request["cargo_home"])
    compat.metadata_profile(admitted, value)
bridge.require(bridge.git(root, "rev-parse", "HEAD").decode().strip() == head
    and bridge.file_identity(root / bridge.SELF) == request["bridge"],
    "source authority interval changed")
print(json.dumps({"schema": "trnm.worker-current-v64-authority-response.v1",
    "root": str(root), "head": head, "action": request["action"], "value": value},
    sort_keys=True, separators=(",", ":"), allow_nan=False))
'''


def source_identity(raw):
    require(type(raw) is bytes, "complete admitted source bytes are absent")
    return {**identity(raw), "git_blob": hashlib.sha1(
        b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
        usedforsecurity=False).hexdigest()}


def source_file_identity(path):
    path = Path(path)
    ordinary = file_identity(path)
    raw = path.read_bytes()
    require(identity(raw) == ordinary and file_identity(path) == ordinary,
            "complete source changed during Git-blob identity observation")
    return source_identity(raw)


def source_authority_call(root, module_root, action, *, graph=None, metadata=None, cargo_home=None):
    """Execute the unchanged current reader in its genuine producer process."""
    root, module_root = (Path(path).resolve(strict=True) for path in (root, module_root))
    require(action in ("admit", "metadata")
            and Path(__file__).resolve(strict=True) == module_root / SELF,
            "source authority caller belongs to another module root")
    bridge = file_identity(module_root / SELF)
    require(file_identity(root / SELF) == bridge,
            "producer and selected phase have different source authority bridges")
    context = {"root": str(root),
               "head": git(root, "rev-parse", "HEAD").decode().strip(),
               "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip()}
    require_producer(root, context)
    request = {"schema": "trnm.worker-current-v64-authority-request.v1", "action": action,
        "root": str(root), "expected_head": context["head"], "bridge": bridge,
        "producer_graph": graph, "metadata": metadata,
        "cargo_home": None if cargo_home is None else str(cargo_home)}
    raw = json.dumps(request, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    argv = [str(Path(sys.executable).resolve(strict=True)), "-B", "-c", SOURCE_AUTHORITY_PROGRAM]
    env = {"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C", "PYTHONNOUSERSITE": "1",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
           "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    timed_out = False
    try:
        process = subprocess.run(argv, input=raw, cwd=root, env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        code, stdout, stderr = process.returncode, process.stdout, process.stderr
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    observation = {"schema": "trnm.worker-current-v64-authority-command.v1", "argv": argv,
        "cwd": str(root), "environment": env, "context": context, "action": action,
        "request": {**identity(raw), "raw_hex": raw.hex()},
        "stdout": {**identity(stdout), "raw_hex": stdout.hex()},
        "stderr": {**identity(stderr), "raw_hex": stderr.hex()},
        "exit_code": code, "timed_out": timed_out, "timeout_seconds": 60,
        "bridge": bridge, "module_root": str(module_root),
        "native_execution_qualified": False, "module_root_rewritten": False}
    require(code == 0 and not timed_out and stderr == b"",
            "actual producer source authority refused: " + json.dumps(observation, sort_keys=True))
    response = json.loads(stdout)
    require(type(response) is dict
            and set(response) == {"schema", "root", "head", "action", "value"}
            and response["schema"] == "trnm.worker-current-v64-authority-response.v1"
            and response["root"] == str(root) and response["head"] == context["head"]
            and response["action"] == action, "source authority response belongs to another call")
    require_producer(root, context)
    require(file_identity(root / SELF) == file_identity(module_root / SELF) == bridge,
            "source authority bridge changed through its actual call")
    return response["value"], observation


def admit_reference_observation(root, *, module_root=None):
    root = Path(root).resolve(strict=True)
    observed, command = source_authority_call(root, root if module_root is None else module_root, "admit")
    require(type(observed) is dict and observed.get("schema") == GRAPH_SCHEMA
            and type(observed.get("workspace_members")) is int and observed["workspace_members"] == 30
            and type(observed.get("registry_packages")) is int and observed["registry_packages"] == 162
            and observed.get("production_activation") is False
            and observed.get("native_execution_qualified") is False
            and observed.get("runtime_equivalence_claimed") is False,
            "complete actual V64 graph was not admitted")
    summary = observed.get("current_graph_summaries", {}).get("workspace_default", {})
    require(all(type(summary.get(name)) is int for name in
                ("workspace_members", "packages", "active_registry_packages", "local_targets"))
            and tuple(summary[name] for name in
                ("workspace_members", "packages", "active_registry_packages", "local_targets"))
                == (30, 187, 157, 481), "complete actual V64 default graph roster differs")
    return observed, command


def validate_metadata_observation(root, graph, metadata, cargo_home, *, module_root):
    return source_authority_call(root, module_root, "metadata", graph=graph,
                                 metadata=metadata, cargo_home=cargo_home)


def authority(root):
    module = importlib.import_module("scripts.ci.hia_current_cargo_graph_v48_v64")
    require(Path(module.__file__).resolve(strict=True) == Path(root) / AUTHORITY,
            "current graph authority came from another producer")
    require(module.SCHEMA == "trnm.generation-current-producer-graph.v48-v64",
            "current graph authority has another schema")
    return module


def admit_reference(root, *, module_root=None):
    return admit_reference_observation(root, module_root=module_root)[0]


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
        raise ValueError("V64 Worker metadata: malformed actual Worker manifest") from error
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
    require(type(graph.get("producer_manifests")) is dict
            and MANIFEST in graph["producer_manifests"]
            and LOCK in graph["producer_manifests"]
            and type(graph.get("producer_lock")) is dict
            and same_json(graph["producer_manifests"][LOCK], graph["producer_lock"]),
            "complete actual graph omitted its Worker manifest or lock identity")
    actual = {}
    for name, expected in {**graph["producer_manifests"], LOCK: graph["producer_lock"]}.items():
        require(type(name) is str and name and not name.startswith("/")
                and all(part not in ("", ".", "..") for part in name.split("/")),
                "actual Cargo document escaped its source root")
        require(same_json(source_file_identity(producer / name), expected),
                "admitted producer Cargo source changed: " + name)
        wanted = expected_worker if name == MANIFEST else (producer / name).read_bytes()
        actual[name] = source_file_identity(candidate / name)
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
            raise ValueError("V64 Worker metadata: source path escaped its package") from error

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
    return {"schema": "trnm.worker-current-v64-selected-metadata-comparison.v48-v64",
            "complete_json_equal_after_checked_worker_and_path_differences": True,
            "empty_declared_features": sorted(markers), "added_library_target": target,
            "added_build_dependencies": ["hex", "sha2"], "selected_worker_feature": FEATURE,
            "candidate_metadata_relabelled_as_default": False,
            "candidate_metadata_passed_to_default_reader": False}


def compare_metadata(default, selected, producer, candidate):
    try:
        return _compare_metadata(default, selected, producer, candidate)
    except (KeyError, TypeError, IndexError) as error:
        raise ValueError("V64 Worker metadata: malformed complete metadata pair") from error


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
                        else admission["current_v64_producer"])
    producer = Path(producer_context["root"]).resolve(strict=True)
    require_producer(producer, producer_context)
    current, current_authority_command = admit_reference_observation(producer, module_root=contract.ROOT)
    require(same_json(current, admission["current_v64_producer_graph"]),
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
        raw = commands.run("current-v12-default-workspace-admission", default_argv,
                           env=env, cwd=producer / "trillionnium", timeout=60).stdout
        default = json.loads(raw)
        default_command = command_snapshot(commands, "current-v12-default-workspace-admission",
                                           default_argv, producer / "trillionnium")
        pair = compare_metadata(default, actual, producer, root)
    else:
        require(producer == root, "reference default belongs to another checkout")
        default, default_command, pair = actual, phase_command, None
        actual_manifests = {**current["producer_manifests"], LOCK: current["producer_lock"]}
    require(type(default.get("version")) is int and default["version"] == 1,
            "actual default metadata version is not an integer")
    observation, default_authority_command = validate_metadata_observation(
        producer, current, default, env["CARGO_HOME"], module_root=contract.ROOT)
    require(observation["schema"] == "trnm.generation-current-default-metadata.v48-v64"
            and type(observation["workspace_members"]) is int
            and observation["workspace_members"] == 30
            and observation["native_feature_default_enabled"] is False
            and type(observation.get("packages")) is int and observation["packages"] == 187
            and type(observation.get("active_registry_packages")) is int
            and observation["active_registry_packages"] == 157
            and type(observation.get("local_targets")) is int and observation["local_targets"] == 481,
            "genuine current default metadata was not admitted")
    source_inputs = {}
    authority_names = sorted(set(AUTHORITY_FILES) | set(current["authority_sources"]))
    for source_root in set((root, producer, Path(contract.ROOT))):
        for name in (*authority_names, *current["producer_manifests"], LOCK):
            source_inputs[str(source_root / name)] = file_identity(source_root / name)
    require(all(file_identity(root / name) == file_identity(producer / name)
                == file_identity(Path(contract.ROOT) / name) for name in authority_names),
            "default and selected phase use different current graph authorities")
    return {"schema": SCHEMA, "role": role, "workspace_members": 30,
            "current_authority_command": current_authority_command,
            "default_authority_command": default_authority_command,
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
    closing_current, closing_current_command = admit_reference_observation(producer, module_root=contract.ROOT)
    require(same_json(closing_current, report["current_producer_graph"]),
            "current graph changed through Worker execution")
    for path, expected in report["source_inputs"].items():
        require(file_identity(path) == expected, "metadata source changed through execution: " + path)
    for name in ("actual_phase_metadata_command", "actual_default_metadata_command"):
        for path, expected in report[name]["files"].items():
            require(file_identity(path) == expected, "metadata command changed through execution: " + path)
    actual = json.loads(Path(report["actual_phase_metadata_command"]["stdout"]).read_bytes())
    default = json.loads(Path(report["actual_default_metadata_command"]["stdout"]).read_bytes())
    observed, closing_default_command = validate_metadata_observation(
        producer, report["current_producer_graph"], default, report["cargo_home"],
        module_root=contract.ROOT)
    require(same_json(observed, report["actual_default_metadata"]),
            "actual default admission changed through execution")
    if role == "candidate":
        require(same_json(compare_metadata(default, actual, producer, root), report["selected_comparison"]),
                "selected metadata comparison changed through execution")
        manifests = document_pair(producer, root, report["current_producer_graph"],
                                  contract.selected_worker_manifest(root, producer))
        require(same_json(manifests, report["actual_phase_manifests"]), "candidate manifest interval changed")
    result = copy.deepcopy(report)
    result["closing_current_authority_command"] = closing_current_command
    result["closing_default_authority_command"] = closing_default_command
    result["through_end_verified"] = True
    return result
