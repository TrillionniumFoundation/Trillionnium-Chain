"""Admit the exact retained seven-owner peer artifacts and source intervals."""
from importlib import import_module
from pathlib import Path
import json
from hia.platform.worker_journal_ack_append_static_v2 import build as ack_static
from . import build

require, identity = build.require, build.identity
PEERS = {
    "private": "hia.platform.worker_private_submission_static_v6.build",
    "ingress": "hia.platform.worker_journal_ingress_snapshot_static_v1.build",
    "replace": "hia.platform.worker_journal_replace_static_v2.build",
    "flush": "hia.platform.worker_ingress_flush_update_static_v1.build",
    "task_lock": "hia.platform.worker_task_lock_static_v2.build",
    "ack": "hia.platform.worker_journal_ack_append_static_v2.build",
    "log": "hia.platform.worker_journal_log_append_static_v2.build",
}


def peer_inputs(directories):
    if directories is None:
        return {}, {}, {}
    require(isinstance(directories, dict) and set(directories) == set(PEERS),
            "Coexistence requires exactly seven existing complete owners")
    records, modules, artifacts = {}, {}, {}
    for role, module_name in PEERS.items():
        directory = Path(directories[role]).resolve(strict=True)
        require(not directory.is_relative_to(build.ROOT), "Peer artifacts must be outside source")
        modules[role] = import_module(module_name)
        manifest_path = directory / "static-owner.json"
        manifest = json.loads(manifest_path.read_bytes())
        before = json.loads((directory / "source-before.json").read_bytes())
        after = json.loads((directory / "source-after.json").read_bytes())
        require(manifest["status"] == "PASS" and before == after == manifest["sources"]
                and manifest["defined_globals"] == sorted(set(manifest["defined_globals"]))
                and manifest["member_order"] and len(manifest["member_order"]) == len(set(manifest["member_order"]))
                and set(manifest["members"]) == set(manifest["member_order"]), "Peer ownership roster differs: " + role)
        paths = {"manifest": manifest_path, "archive": directory / "owner.a", "linker_script": directory / "owner_sections.ld",
                 "source_before": directory / "source-before.json", "source_after": directory / "source-after.json"}
        require(identity(paths["archive"]) == manifest["archive"] and identity(paths["linker_script"])
                == {key: manifest["linker_script"][key] for key in ("bytes", "sha256")}, "Peer archive/script differs: " + role)
        for name, expected in manifest["members"].items():
            require(Path(name).name == name and set(expected) == {"bytes", "sha256"}, "Peer member identity shape differs")
            for kind in ("objects", "recovered"):
                path = directory / kind / name
                require(identity(path) == expected, "Actual retained peer member differs: " + role + "/" + name)
                artifacts[str(path)] = expected
        for path in paths.values():
            artifacts[str(path)] = identity(path)
        records[role] = {"directory": str(directory),
            **{name: {"path": str(path), **identity(path)} for name, path in paths.items()},
            "defined_globals": manifest["defined_globals"], "public": manifest["public"],
            "runtime_imports": manifest["runtime_imports"], "member_order": manifest["member_order"], "members": manifest["members"]}
    log = json.loads(Path(records["log"]["manifest"]["path"]).read_bytes())
    ack = json.loads(Path(records["ack"]["manifest"]["path"]).read_bytes())
    require(log["shared_ack_archive"] == ack["archive"] and log["shared_ack_members"] == ack["members"]
            and log["shared_ack_globals"] == ack["defined_globals"], "Log does not share the admitted actual Ack image")
    legacy = Path(records["ack"]["directory"]) / "frozen-ack.a"
    require(identity(legacy) == ack_static.frozen_ack()["archive"], "Retained old Ack probe archive changed")
    artifacts[str(legacy)] = identity(legacy)
    return records, modules, artifacts


def peer_sources(modules):
    result = {}
    for module in modules.values():
        for name, value in module.sources().items():
            require(name not in result or result[name] == value, "Peer source identities disagree")
            result[name] = value
    return result
