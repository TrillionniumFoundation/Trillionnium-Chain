"""Normalize four selected-consumer Cargo graphs without erasing the consumer."""
from __future__ import annotations
import copy
from pathlib import Path
from hia_exact_ci_graph_v49 import canonical, graph_package_id
ROLES = {
    "executor-profile-only": ("trnm-executor", False),
    "executor-native-both": ("trnm-executor", True),
    "bench-profile-only": ("trnm-bench", False),
    "bench-native-both": ("trnm-bench", True),
}
def need(ok, reason):
    if not ok:
        raise ValueError("V63 selected consumer: " + reason)
def normalize_selected_consumer(metadata, workspace, cargo_home, role, *, target_directory=None):
    """Keep the actual resolve root and single selected workspace default member.

    The expected target directory comes from the caller's recorded environment.
    The legacy eight workspace/fuzz graphs retain their original reader.
    This transformation does not qualify native behavior or source provenance.
    """
    need(type(role) is str and role in ROLES, "unknown selected role")
    consumer, co_selected = ROLES[role]
    workspace, cargo_home = Path(workspace), Path(cargo_home)
    target_directory = workspace / "target" if target_directory is None else Path(target_directory)
    need(workspace.is_absolute() and cargo_home.is_absolute() and target_directory.is_absolute(),
         "absolute declared environment paths required")
    fields = {"packages", "workspace_members", "workspace_default_members", "resolve",
              "target_directory", "build_directory", "version", "workspace_root", "metadata"}
    need(type(metadata) is dict and set(metadata) == fields, "metadata top-level shape differs")
    need(type(metadata["version"]) is int and metadata["version"] == 1
         and metadata["workspace_root"] == str(workspace)
         and metadata["target_directory"] == str(target_directory)
         and metadata["build_directory"] == str(target_directory), "declared metadata environment differs")
    packages = metadata["packages"]
    need(type(packages) is list and packages and all(type(p) is dict for p in packages),
         "metadata packages absent")
    ids = {p["id"]: graph_package_id(p, workspace) for p in packages}
    need(len(ids) == len(packages) == len(set(ids.values())), "duplicate package identity")
    local = {str(Path(p["manifest_path"]).parent): ids[p["id"]]
             for p in packages if p["source"] is None}
    local_ids = {p["id"] for p in packages if p["source"] is None}
    members = metadata["workspace_members"]
    need(type(members) is list and len(members) == len(set(members))
         and set(members) == local_ids, "complete workspace member roster differs")
    wanted_manifest = str(workspace / "crates" / consumer / "Cargo.toml")
    selected = [p for p in packages if p["source"] is None
                and p["name"] == consumer and p["manifest_path"] == wanted_manifest]
    need(len(selected) == 1, "unique genuine selected consumer required")
    selected_id = selected[0]["id"]
    resolution = copy.deepcopy(metadata["resolve"])
    need(type(resolution) is dict and set(resolution) == {"nodes", "root"}
         and type(resolution["root"]) is str and resolution["root"] == selected_id,
         "actual resolve root differs from the selected consumer")
    defaults = metadata["workspace_default_members"]
    need(type(defaults) is list and defaults == [selected_id],
         "actual selected default-member roster differs")
    nodes = resolution["nodes"]
    need(type(nodes) is list and len(nodes) == len(ids)
         and all(type(n) is dict for n in nodes)
         and {n["id"] for n in nodes} == set(ids), "resolve node roster differs")
    executor_manifest = str(workspace / "crates/trnm-executor/Cargo.toml")
    executor = [p for p in packages if p["source"] is None
                and p["name"] == "trnm-executor" and p["manifest_path"] == executor_manifest]
    need(len(executor) == 1, "unique actual Executor dependency required")
    executor_nodes = [n for n in nodes if n["id"] == executor[0]["id"]]
    need(len(executor_nodes) == 1, "unique actual Executor resolve node required")
    expected_features = ["hia-profile-native"] + (["hia-schedule-native"] if co_selected else [])
    actual_features = executor_nodes[0]["features"]
    need(type(actual_features) is list and all(type(f) is str for f in actual_features)
         and sorted(actual_features) == expected_features, "actual Executor feature selection differs")
    rows = []
    for package in packages:
        row = copy.deepcopy(package)
        base = Path(package["manifest_path"]).parent
        if package["source"] is None:
            prefix = "@workspace/" + base.relative_to(workspace).as_posix()
        else:
            need(base.name == package["name"] + "-" + package["version"]
                 and base.parent.parent == cargo_home / "registry/src",
                 "registry manifest path differs")
            prefix = "@registry/" + package["name"] + "-" + package["version"]
        need(Path(package["manifest_path"]).name == "Cargo.toml", "noncanonical manifest filename")
        def package_path(value):
            path = Path(value)
            need(path.is_absolute() and path.is_relative_to(base), "package path escapes owner")
            return prefix + "/" + path.relative_to(base).as_posix()
        row["id"] = ids[package["id"]]
        row["manifest_path"] = prefix + "/Cargo.toml"
        for field in ("readme", "license_file"):
            value = row[field]
            if value is not None and Path(value).is_absolute():
                row[field] = package_path(value)
        for target in row["targets"]:
            target["src_path"] = package_path(target["src_path"])
        row["targets"].sort(key=canonical)
        for dependency in row["dependencies"]:
            if "path" in dependency:
                need(dependency["path"] in local, "local dependency path outside roster")
                dependency["path"] = local[dependency["path"]]
        row["dependencies"].sort(key=canonical)
        rows.append(row)
    rows.sort(key=lambda row: row["id"])
    for node in nodes:
        node["id"] = ids[node["id"]]
        node["dependencies"] = sorted(ids[key] for key in node["dependencies"])
        for dependency in node["deps"]:
            dependency["pkg"] = ids[dependency["pkg"]]
            dependency["dep_kinds"].sort(key=canonical)
        node["deps"].sort(key=canonical)
        node["features"].sort()
    nodes.sort(key=lambda node: node["id"])
    resolution["root"] = ids[selected_id]
    return {
        "packages": rows,
        "resolve": resolution,
        "workspace_members": [ids[value] for value in members],
        "workspace_default_members": [ids[value] for value in defaults],
        "workspace_root": "@workspace",
        "target_directory": "@workspace/target",
        "build_directory": "@workspace/target",
        "version": metadata["version"],
        "metadata": copy.deepcopy(metadata["metadata"]),
    }
