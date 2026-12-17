"""Read back a fresh original observer and compare actual Cargo objects with it.

The caller admits the complete original/current producer sources, environments,
registry trees and each raw object's source/Core receipt. This helper does not
replace those gates: it binds retained original execution, real raw-object bytes,
fresh linked machine text, sealed executed images, and all 58 typed comparisons.
"""
from __future__ import annotations

import argparse
import _ctypes
import ctypes
import fcntl
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
import tomllib

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
PROFILE = "hia/platform/generation_streaming_local_mutation_v33"
OBSERVER_PACKAGE = "trnm-v33-original-observer"
DEPENDENCIES = (
    "hia.platform.generation_streaming_local_mutation_v33.qualify_original",
    "hia.platform.generation_streaming_local_mutation_v33.qualify_local",
    "hia.platform.generation_streaming_local_mutation_v33.run_original",
    "hia.platform.generation_streaming_prepare_v32.qualify_prepare",
    "hia.platform.generation_streaming_prepare_v32.fold_fixtures",
    "hia.platform.generation_streaming_prepare_v32.error_abi",
    "hia.platform.generation_witness_constructor_v17.link_readback",
    "hia.platform.generation_sqlite_owner_v2.link_readback",
    "hia.platform.task_kernel.readback_provider",
    "hia.platform.generation_optimized_native_mutation_v31.elf_exports",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}


def regular(path):
    path = Path(path)
    require(stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink(),
            "Expected a regular retained file: " + str(path))
    raw = path.read_bytes()
    return raw, identity(raw)


def unique_pairs(rows):
    value = {}
    for key, item in rows:
        require(key not in value, "Duplicate JSON field: " + key)
        value[key] = item
    return value


def json_file(path):
    raw, record = regular(path)
    return json.loads(raw, object_pairs_hook=unique_pairs), record


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def imported():
    modules, captured = {}, {str(Path(__file__).resolve()): regular(__file__)[1]}
    for name in DEPENDENCIES:
        module = importlib.import_module(name)
        path = ROOT / (name.replace(".", "/") + ".py")
        require(Path(module.__file__).resolve(strict=True) == path,
                "A reader belongs to another producer root: " + name)
        captured[str(path)] = regular(path)[1]
        modules[name.rsplit(".", 1)[-1] if name not in (
            "hia.platform.generation_witness_constructor_v17.link_readback",
            "hia.platform.generation_sqlite_owner_v2.link_readback") else name] = module
    return modules, captured


def unchanged(captured):
    for path, expected in captured.items():
        require(regular(path)[1] == expected, "An admitted file changed: " + path)


def git(root, env, *args):
    executable = shutil.which("git", path=env.get("PATH"))
    require(executable is not None, "No explicit Git executable in the admitted PATH")
    result = subprocess.run([executable, "--no-replace-objects", "-C", str(root), *args],
                            env=env, capture_output=True, check=False, timeout=60)
    require(result.returncode == 0, "Original Git readback failed: " + " ".join(args))
    return result.stdout


def tracked(root, head, paths, env):
    names = sorted(set(paths))
    require(names and all(not Path(name).is_absolute() and ".." not in Path(name).parts
                         and Path(name).as_posix() == name for name in names),
            "Noncanonical original tracked-input roster")
    entries = git(root, env, "ls-tree", "-rz", head, "--", *names)
    result = {}
    for line in entries.split(b"\0"):
        if not line:
            continue
        header, encoded = line.split(b"\t", 1)
        mode, kind, blob = header.decode().split()
        name = encoded.decode()
        require(name in names and name not in result and kind == "blob"
                and mode in ("100644", "100755"), "Original Git blob roster differs")
        raw, record = regular(root / name)
        actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                              usedforsecurity=False).hexdigest()
        require(actual == blob and bool((root / name).stat().st_mode & 0o111) == (mode == "100755"),
                "Original compiled bytes or mode differ from Git: " + name)
        result[name] = {**record, "blob": blob, "mode": mode}
    require(set(result) == set(names), "An original compiled input is not tracked")
    return result


def package_key(row):
    return row["name"], row["version"], row.get("source")


def original_metadata(metadata, manifest, harness, reference, generated_lock, original_lock, cargo_home):
    cargo_home = Path(cargo_home).resolve(strict=True)
    require(cargo_home.is_dir(), "The caller's admitted Cargo home is absent")
    original_rows = {package_key(row): row for row in original_lock["package"]}
    generated_rows = {package_key(row): row for row in generated_lock["package"]}
    require(len(original_rows) == len(original_lock["package"])
            and len(generated_rows) == len(generated_lock["package"]), "Repeated Cargo lock package")
    observer_key = (OBSERVER_PACKAGE, "0.0.0", None)
    require(observer_key in generated_rows, "Generated lock omitted the actual observer")
    for key, row in generated_rows.items():
        if key == observer_key:
            continue
        require(key in original_rows and row.get("checksum") == original_rows[key].get("checksum"),
                "Observer introduced or altered an original locked package: " + repr(key))
        require(not row.get("source") or row["source"].startswith("registry+"),
                "Observer introduced a Git or alternative package source")
    packages = {row["id"]: row for row in metadata["packages"]}
    nodes = {row["id"]: row for row in metadata["resolve"]["nodes"]}
    require(len(packages) == len(metadata["packages"]) and len(nodes) == len(packages)
            and set(nodes) == set(packages), "Cargo metadata has an incomplete resolved graph")
    roots = [row for row in packages.values()
             if Path(row["manifest_path"]).resolve(strict=True) == harness / "Cargo.toml"]
    require(len(roots) == 1 and roots[0]["name"] == OBSERVER_PACKAGE
            and roots[0]["version"] == "0.0.0", "Actual Cargo root is not the retained observer")
    root = roots[0]
    require(metadata["resolve"]["root"] == root["id"]
            and metadata["workspace_members"] == [root["id"]]
            and metadata["workspace_default_members"] == [root["id"]]
            and Path(metadata["workspace_root"]).resolve(strict=True) == harness
            and Path(metadata["target_directory"]).resolve(strict=True) == harness.parent / "target"
            and nodes[root["id"]]["features"] == [], "Observer workspace/features/target differ")
    require(len(root["targets"]) == 1 and root["targets"][0]["kind"] == ["bin"]
            and root["targets"][0]["name"] == OBSERVER_PACKAGE
            and Path(root["targets"][0]["src_path"]).resolve(strict=True) == harness / "src/main.rs",
            "Observer compiled an alternative target or build script")
    service_path = reference / "trillionnium/crates/trnm-service-settlement/Cargo.toml"
    services = [row for row in packages.values()
                if Path(row["manifest_path"]).resolve(strict=True) == service_path]
    require(len(services) == 1 and nodes[services[0]["id"]]["features"] == [],
            "Original M12 is absent, substituted, or has enabled features")
    registry_roots, local_manifests, captured = {}, [], {}
    for package in packages.values():
        key = package_key(package)
        require(key in generated_rows, "Metadata package is absent from the generated lock")
        path = Path(package["manifest_path"]).resolve(strict=True)
        raw, record = regular(path)
        captured[str(path)] = record
        if package["id"] == root["id"]:
            require(tomllib.loads(raw.decode()) == manifest, "Metadata root manifest differs")
        elif package.get("source"):
            require(key in original_rows
                    and generated_rows[key]["checksum"] == original_rows[key]["checksum"],
                    "Metadata registry identity is not from the original lock")
            expected_path = (cargo_home / "registry/src/index.crates.io-1949cf8c6b5b557f"
                             / (package["name"] + "-" + package["version"]) / "Cargo.toml")
            require(path == expected_path,
                    "Registry package was loaded outside the caller's admitted Cargo source tree")
            registry_roots[str(path.parent)] = {"package": list(key),
                                                "checksum": original_rows[key]["checksum"]}
        else:
            require(path.is_relative_to(reference / "trillionnium"),
                    "Metadata substituted a non-original local dependency")
            local_manifests.append(path.relative_to(reference).as_posix())
        dependencies = nodes[package["id"]]["dependencies"]
        require(len(dependencies) == len(set(dependencies)) and set(dependencies) <= set(nodes),
                "Metadata resolve graph has duplicate or missing dependency nodes")
        detailed = {row["pkg"] for row in nodes[package["id"]]["deps"]}
        require(detailed == set(dependencies), "Metadata dependency representations differ")
    locked_packages = {package_key(row) for row in metadata["packages"]}
    require(locked_packages == set(generated_rows), "Generated lock and actual metadata package sets differ")
    return {"original_locked_registry_packages": sum(bool(k[2]) for k in original_rows),
            "observer_locked_registry_packages": sum(bool(k[2]) for k in generated_rows),
            "actual_packages": len(packages), "actual_service_features": [],
            "admitted_cargo_home": str(cargo_home),
            "registry_roots": registry_roots, "local_manifests": sorted(local_manifests)}, captured


def dep_info(original, reference, metadata, head, env):
    target, harness = original / "target", original / "observer"
    registry = {Path(path): value for path, value in metadata["registry_roots"].items()}
    tracked_names, observed, records = set(), {}, []
    harness_seen = False
    for path in sorted(target.rglob("*.d")):
        raw, record = regular(path)
        names = []
        for line in raw.decode().replace("\\\n", " ").splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            split = re.search(r"(?<!\\):(?:\s|$)", line)
            require(split is not None, "Malformed actual compiler dep-info rule")
            for token in shlex.split(line[split.end():], comments=False, posix=True):
                dependency = Path(token)
                if not dependency.is_absolute():
                    dependency = harness / dependency
                dependency = Path(os.path.normpath(dependency))
                require(not dependency.is_symlink(), "Symlinked actual compiler source")
                source, source_record = regular(dependency)
                if dependency == harness / "src/main.rs":
                    category = "exact-generated-observer"
                    harness_seen = True
                elif dependency.is_relative_to(reference):
                    category = "original-git-source"
                    tracked_names.add(dependency.relative_to(reference).as_posix())
                elif any(dependency.is_relative_to(folder) for folder in registry):
                    category = "caller-admitted-original-registry-source"
                elif dependency.is_relative_to(target / "debug/build"):
                    category = "actual-cargo-generated-build-output"
                else:
                    raise ValueError("Actual observer compiled an unadmitted source path: " + str(dependency))
                key = str(dependency)
                item = {**source_record, "category": category}
                require(key not in observed or observed[key] == item,
                        "Actual compiled source changed during dep-info readback")
                observed[key] = item
                names.append(key)
        records.append({"path": str(path), **record, "source_inputs": sorted(set(names))})
    require(records and harness_seen, "Actual observer has no compiled main source dep-info")
    required = {
        "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs",
        "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs",
        "trillionnium/crates/trnm-service-settlement/src/native_budget.rs",
    }
    require(required <= tracked_names, "The actual compiled original M12 input roster is incomplete")
    git_inputs = tracked(reference, head, tracked_names, env)
    for name, row in git_inputs.items():
        require({key: row[key] for key in ("bytes", "sha256")} ==
                {key: observed[str(reference / name)][key] for key in ("bytes", "sha256")},
                "Actual compiled input differs from its original Git bytes")
    return {"dep_infos": records, "compiled_inputs": observed, "original_git_inputs": git_inputs,
            "original_registry_source_interval_admission": "required from caller"}


def admit_original(original_dir, modules, env):
    original = Path(original_dir).resolve(strict=True)
    runner = modules["run_original"]
    comparator = modules["qualify_original"]
    receipt, receipt_identity = json_file(original / "result.json")
    require(receipt.get("schema") == "trnm.generation-streaming-local-mutation-v33.original-execution.v1"
            and receipt.get("status") == "ORIGINAL_PUBLIC_METHODS_EXECUTED_NOT_COMPARED",
            "Expected an actual original execution receipt, without comparison qualification")
    harness = original / "observer"
    actual_files = []
    for path in harness.rglob("*"):
        require(not path.is_symlink(), "Observer harness contains a symlink")
        if path.is_file():
            actual_files.append(path.relative_to(harness).as_posix())
        else:
            require(path.is_dir(), "Observer harness contains a special entry")
    require(sorted(actual_files) == ["Cargo.lock", "Cargo.toml", "src/main.rs"],
            "Observer harness contains an alternative configuration/source/build script")
    manifest_raw, manifest_identity = regular(harness / "Cargo.toml")
    manifest = tomllib.loads(manifest_raw.decode())
    dependency = manifest.get("dependencies", {}).get("trnm-service-settlement", {})
    require(isinstance(dependency, dict) and set(dependency) == {"path", "default-features"}
            and dependency["default-features"] is False, "Original service dependency differs")
    service = Path(dependency["path"]).resolve(strict=True)
    reference = service.parents[2]
    require(service == reference / "trillionnium/crates/trnm-service-settlement",
            "Original dependency is outside the admitted repository layout")
    expected_manifest = {
        "package": {"name": OBSERVER_PACKAGE, "version": "0.0.0", "edition": "2021", "publish": False},
        "workspace": {},
        "dependencies": {"trnm-service-settlement": {"path": str(service), "default-features": False},
                         "rusqlite": {"version": "=0.41.1", "features": ["bundled", "fallible_uint"]},
                         "serde_json": "=1.0.149", "sha2": "=0.10.9"},
    }
    require(manifest == expected_manifest and receipt["manifest"] == manifest_identity,
            "Generated original observer Cargo manifest changed")
    cargo_tools = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
    cargo_tools_path = ROOT / "hia/platform/auth_delta_candidate/run_signed_h1.py"
    require(Path(cargo_tools.__file__).resolve(strict=True) == cargo_tools_path,
            "Original Cargo-context admission belongs to another producer")
    cargo_context_source = regular(cargo_tools_path)[1]
    cargo_tools.check_cargo_context(harness, env)
    head = git(reference, env, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    require(head == runner.REFERENCE and not git(reference, env, "status", "--porcelain=v1", "-z",
                                               "--untracked-files=all"),
            "Original reference is not the clean immutable a78 checkout")
    source_hashes = {name: regular(reference / name)[1]["sha256"] for name in runner.SOURCES}
    require(source_hashes == runner.SOURCES, "Original public source hashes differ")
    lock_raw, lock_identity = regular(reference / "trillionnium/Cargo.lock")
    before = {"head": head, "clean": True, "source_sha256": source_hashes, "lock": lock_identity}
    require(receipt["reference_before"] == receipt["reference_after"] == before,
            "Original source interval differs from the actual retained source")
    original_sources = tracked(reference, head, [*runner.SOURCES, "trillionnium/Cargo.lock"], env)
    raw_input, input_identity = regular(original / "input.jsonl")
    require(raw_input == comparator.inputs() and receipt["input"] == input_identity,
            "Original input differs from the exact complete 58 typed fixtures")
    observer_raw, observer_identity = regular(ROOT / PROFILE / "local_original_observer.rs")
    require(regular(harness / "src/main.rs")[0] == observer_raw
            and receipt["observer_source"] == observer_identity,
            "Actually compiled observer source differs from this producer")
    commands, command_identity = json_file(original / "commands.json")
    require(commands == receipt["commands"] and [row["label"] for row in commands] ==
            ["metadata", "build", "run"], "Original command roster differs")
    executable = original / "target/debug" / OBSERVER_PACKAGE
    expected_argv = [
        ["cargo", "metadata", "--offline", "--format-version=1"],
        ["cargo", "build", "--offline", "--locked"],
        [str(executable), str(original / "original.sqlite")],
    ]
    captured = {str(original / "result.json"): receipt_identity,
                str(original / "commands.json"): command_identity,
                str(original / "input.jsonl"): input_identity,
                str(harness / "Cargo.toml"): manifest_identity,
                str(harness / "src/main.rs"): observer_identity,
                str(cargo_tools_path): cargo_context_source}
    for row, argv in zip(commands, expected_argv, strict=True):
        require(row["argv"] == argv and type(row["exit_code"]) is int and row["exit_code"] == 0
                and type(row["elapsed_ns"]) is int and row["elapsed_ns"] > 0,
                "Original command was substituted, failed, or lacks an actual duration")
        for stream in ("stdout", "stderr"):
            path = original / (row["label"] + "." + stream + ".raw")
            _, observed = regular(path)
            require(observed == row[stream], "Actual original command stream changed")
            captured[str(path)] = observed
    stdout, stdout_identity = regular(original / "run.stdout.raw")
    require(receipt["stdout"] == stdout_identity, "Original runtime stdout identity differs")
    actual_elf, executable_identity = regular(executable)
    require(receipt["executable"] == executable_identity and len(actual_elf) >= 64
            and actual_elf[:7] == b"\x7fELF\x02\x01\x01"
            and struct.unpack_from("<H", actual_elf, 16)[0] in (2, 3)
            and struct.unpack_from("<H", actual_elf, 18)[0] == 62,
            "Original observed executable is not its retained x86-64 ELF")
    image_reader = modules["hia.platform.generation_sqlite_owner_v2.link_readback"]
    original_image = image_reader.Image(actual_elf, struct.unpack_from("<H", actual_elf, 16)[0])
    require(original_image.function("main")[2] > 0, "Original observer ELF lacks its real main entry")
    captured[str(executable)] = executable_identity
    generated_raw, generated_identity = regular(harness / "Cargo.lock")
    require(generated_identity == receipt["generated_lock"], "Generated original Cargo lock changed")
    captured[str(harness / "Cargo.lock")] = generated_identity
    metadata, _ = json_file(original / "metadata.stdout.raw")
    require(env.get("CARGO_HOME"), "Original metadata needs the caller's explicit admitted Cargo home")
    generated_lock, original_lock = tomllib.loads(generated_raw.decode()), tomllib.loads(lock_raw.decode())
    graph, graph_captured = original_metadata(metadata, manifest, harness, reference,
                                             generated_lock, original_lock, env["CARGO_HOME"])
    foreign_root_control = rejected(lambda: original_metadata(metadata, manifest, harness, reference,
        generated_lock, original_lock, original / "target"), "foreign_shaped_registry_root")
    require(graph["original_locked_registry_packages"] == receipt["original_registry_packages"] == 162
            and graph["observer_locked_registry_packages"] == receipt["observer_registry_packages"]
            and receipt["registry_entries_unchanged"] is True
            and receipt["original_service_features"] == [], "Original package/feature evidence differs")
    captured.update(graph_captured)
    manifest_blobs = tracked(reference, head, graph["local_manifests"], env)
    compiled = dep_info(original, reference, graph, head, env)
    for row in compiled["dep_infos"]:
        captured[row["path"]] = {key: row[key] for key in ("bytes", "sha256")}
    for path, row in compiled["compiled_inputs"].items():
        captured[path] = {key: row[key] for key in ("bytes", "sha256")}
    for name, row in {**original_sources, **manifest_blobs}.items():
        captured[str(reference / name)] = {key: row[key] for key in ("bytes", "sha256")}
    rows = [json.loads(line, object_pairs_hook=unique_pairs) for line in stdout.splitlines()]
    names = [case.name for case in modules["qualify_local"].cases()]
    require(len(rows) == len(names) == 58 and [row["name"] for row in rows] == receipt["cases"] == names,
            "Original public observer skipped or replaced a typed fixture")
    return {"reference_root": str(reference), "reference_head": head,
            "receipt": receipt_identity, "commands": commands, "executable": executable_identity,
            "input": input_identity, "stdout": stdout_identity, "observer_source": observer_identity,
            "manifest": manifest_identity, "generated_lock": generated_identity,
            "graph": graph, "compiled": compiled,
            "rejected_data_controls": [foreign_root_control],
            "actual_observer_cargo_context_checked": True,
            "complete_source_and_environment_admission": "required from the fresh outer CI interval"}, rows, raw_input, captured


def rejected(function, label):
    try:
        function()
    except (ValueError, IndexError, struct.error):
        return {"name": label, "rejected": True, "mutated_image_executed": False}
    raise ValueError("Changed machine data was accepted: " + label)


def object_exports(image):
    tables = [index for index, row in enumerate(image.sections) if row[1] == 2]
    require(len(tables) == 1, "Raw object needs one actual static symbol table")
    names = [name for name, info, section, _, _ in image.tables[tables[0]] if name and section and info >> 4]
    require(names and len(names) == len(set(names)) and "f0" in names,
            "Raw native object public function roster differs")
    return sorted(names)


def link_images(objects, expected_objects, backend, output, modules, env):
    require(backend in ("direct", "selfhost") and set(objects) == set(expected_objects) == {"fold", "mutation"},
            "Explicit backend and exactly two actual raw native objects are required")
    checker = modules["hia.platform.generation_witness_constructor_v17.link_readback"]
    public_exports = modules["elf_exports"].public_exports
    cc = shutil.which("cc", path=env.get("PATH"))
    require(cc is not None, "No explicit native linker in the admitted PATH")
    cc = Path(cc).resolve(strict=True)
    cc_before = regular(cc)[1]
    images, captured = {}, {str(cc): cc_before}
    for role in ("fold", "mutation"):
        path = Path(objects[role]).resolve(strict=True)
        raw, raw_identity = regular(path)
        expected = expected_objects[role]
        require(set(expected) == {"bytes", "sha256"} and type(expected["bytes"]) is int
                and expected["bytes"] > 0 and isinstance(expected["sha256"], str)
                and re.fullmatch(r"[0-9a-f]{64}", expected["sha256"])
                and raw_identity == expected, "Actual raw native object identity differs: " + role)
        captured[str(path)] = raw_identity
        obj = checker.Image(raw, 1)
        exports = object_exports(obj)
        retained, image = output / (role + "-raw.o"), output / (role + ".so")
        retained.write_bytes(raw)
        argv = [str(cc), "-shared", "-Wl,-z,defs", "-Wl,-Bsymbolic", "-o", str(image), str(retained)]
        began = time.monotonic_ns()
        process = subprocess.run(argv, cwd=output, env=env, capture_output=True, timeout=120, check=False)
        (output / (role + "-link.stdout.raw")).write_bytes(process.stdout)
        (output / (role + "-link.stderr.raw")).write_bytes(process.stderr)
        command = {"argv": argv, "cwd": str(output), "exit_code": process.returncode,
                   "elapsed_ns": time.monotonic_ns() - began, "stdout": identity(process.stdout),
                   "stderr": identity(process.stderr), "linker_before": cc_before,
                   "linker_after": regular(cc)[1]}
        save(output / (role + "-link.command.json"), command)
        require(process.returncode == 0 and command["linker_after"] == cc_before,
                "Fresh native image link failed or its tool changed")
        linked, image_identity = regular(image)
        machine = checker.check_object(linked, raw, "f0", set(exports))
        public_exports(linked, exports)
        obj_section, obj_offset, _, _ = obj.function("f0")
        parsed = checker.Image(linked, 3)
        image_section, address, _, _ = parsed.function("f0")
        section = parsed.sections[image_section]
        start = address - obj_offset
        controls = []
        changed = bytearray(linked)
        changed[section[4] + address - section[3]] ^= 1
        controls.append(rejected(lambda: checker.check_object(bytes(changed), raw, "f0", set(exports)),
                                 role + "_linked_entry_byte"))
        changed_raw = bytearray(raw)
        changed_raw[obj.sections[obj_section][4] + obj_offset] ^= 1
        controls.append(rejected(lambda: checker.check_object(linked, bytes(changed_raw), "f0", set(exports)),
                                 role + "_object_text_even_with_updated_claimed_hash"))
        relocation = next((row for row in obj.sections if row[1] == 4 and row[7] == obj_section and row[5]), None)
        require(relocation is not None, "Native object has no call relocation for its rejection control")
        location, info, addend = struct.unpack_from("<QQq", raw, relocation[4])
        require(info & 0xffffffff == 4 and addend == -4, "Native control relocation shape differs")
        changed = bytearray(linked)
        changed[section[4] + start - section[3] + location] ^= 1
        controls.append(rejected(lambda: checker.check_object(bytes(changed), raw, "f0", set(exports)),
                                 role + "_linked_call_retargeted"))
        changed = bytearray(linked)
        dynamic_changes = 0
        for index, symbols in parsed.tables.items():
            table = parsed.sections[index]
            if table[1] != 11:
                continue
            for position, symbol in enumerate(symbols):
                name, symbol_info, target_section, value, _ = symbol
                if name == "f0" and target_section:
                    at = table[4] + 24 * position
                    changed[at + 4] = symbol_info & 0xf0
                    struct.pack_into("<Q", changed, at + 8, value + 1)
                    dynamic_changes += 1
        require(dynamic_changes == 1, "Native dynamic entry control did not select exactly f0")
        controls.append(rejected(lambda: public_exports(bytes(changed), exports),
                                 role + "_dynamic_notype_entry_retargeted"))
        require(regular(retained)[1] == raw_identity and regular(path)[1] == raw_identity
                and regular(image)[1] == image_identity, "Actual native bytes changed during readback")
        images[role] = {"path": str(image), **image_identity, "raw_object": {"path": str(path), **raw_identity},
                        "retained_raw_object": str(retained), "backend_from_caller": backend,
                        "public_exports": exports, "machine_readback": machine,
                        "link_command": command, "rejected_data_controls": controls}
        captured[str(image)] = image_identity
        captured[str(retained)] = raw_identity
    return images, captured


class SealedImage:
    def __init__(self, role, image):
        raw, actual = regular(image["path"])
        require(actual == {key: image[key] for key in ("bytes", "sha256")}, "Native image changed before capture")
        self.fd = os.memfd_create("trnm-v33-" + role, os.MFD_ALLOW_SEALING)
        try:
            position = 0
            while position < len(raw):
                written = os.write(self.fd, raw[position:])
                require(written > 0, "Short actual native image capture")
                position += written
            os.fchmod(self.fd, 0o500)
            fcntl.fcntl(self.fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
            require(fcntl.fcntl(self.fd, getattr(fcntl, "F_GET_SEALS", 1034)) == 15
                    and identity(os.pread(self.fd, len(raw), 0)) == actual,
                    "Actual executed native image capture is not complete and sealed")
            self.library = ctypes.CDLL("/proc/self/fd/" + str(self.fd), mode=os.RTLD_NOW | os.RTLD_LOCAL)
            self.entry = self.library.f0
            self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
            self.entry.restype = ctypes.c_uint64
            self.record = {**actual, "seals": 15, "loader": "RTLD_NOW|RTLD_LOCAL", "entry": "f0"}
        except BaseException:
            os.close(self.fd)
            raise

    def close(self):
        # Do not leave a dlopen name cached while /proc/self/fd/N can be reused
        # by the next backend in the same CI process. No entry is invoked after
        # compare's finally block; all observer executions have completed.
        handle = self.library._handle
        self.entry = None
        self.library = None
        try:
            _ctypes.dlclose(handle)
        finally:
            os.close(self.fd)


def compare(original_rows, input_raw, images, modules, output):
    local, original = modules["qualify_local"], modules["qualify_original"]
    error_abi = modules["error_abi"]
    loaded = {}
    try:
        for role in ("fold", "mutation"):
            loaded[role] = SealedImage(role, images[role])

        class CapturedLocalObserver(local.LocalObserver):
            """Use the unchanged observer state machine with immutable captured libraries."""
            def __init__(self, connection):
                self.connection = connection
                self.prepare_lib, self.prepare = loaded["mutation"].library, loaded["mutation"].entry
                self.fold_lib, self.fold = loaded["fold"].library, loaded["fold"].entry
                self.prepare_sha, self.fold_sha = images["mutation"]["sha256"], images["fold"]["sha256"]
                self.coordinate = (ctypes.c_ubyte * 1048576)()
                self.state = (ctypes.c_ubyte * 1048576)()
                self.banks = [(ctypes.c_ubyte * 1048576)() for _ in range(46)]
                self.slots, self.column, self.observation = {}, b"", None
                self.owner_calls, self.actions, self.commands, self.native_calls = [], {}, [], 0
                self.closed, self.expired, self.fault, self.committed = False, False, None, None
                self.codec_errors = []

        observations, native_calls = [], 0
        fixtures = list(local.cases())
        require(len(fixtures) == len(original_rows) == len(input_raw.splitlines()) == 58,
                "The complete typed original/native fixture roster differs")
        with tempfile.TemporaryDirectory(prefix="actual-native-databases-", dir=output) as folder:
            for index, (case, observed, line) in enumerate(zip(fixtures, original_rows, input_raw.splitlines(), strict=True)):
                require(observed["name"] == case.name and observed["input_sha256"] == digest(line),
                        "Original typed input identity changed")
                connection = local.database(Path(folder) / (str(index) + ".sqlite"), case.history)
                try:
                    before = original.physical(connection)
                    require(before == observed["before"], case.name + ": original/native physical input differs")
                    point = local.expected_fence(case, (before["sequence"], bytes.fromhex(before["root_hex"])))
                    require(original.checkpoint_wire(point) == observed["expected"],
                            case.name + ": original recovery fence differs")
                    observer = CapturedLocalObserver(connection)
                    status, result = observer.run_local(case.request(point))
                    require(status in (0, 1), "Native comparison has an unknown terminal state")
                    if status == 0:
                        actual = {"class": "Ok"}
                        require(result[:32] == case.record and observer.committed == result[32:],
                                case.name + ": native success omitted the selected record or actual COMMIT")
                        require(observer.commands == ["BEGIN IMMEDIATE", "COMMIT", "BEGIN DEFERRED", "COMMIT"],
                                case.name + ": native success skipped a required transaction/readback")
                    else:
                        error = error_abi.decode_error(result)
                        require(error.kind == error_abi.Kind.INVALID
                                and error.commit_phase == error_abi.CommitPhase.NOT_ATTEMPTED
                                and observer.committed is None,
                                case.name + ": an unexpected physical or postcommit failure occurred")
                        actual = {"class": "Invalid", "reason": error_abi.INVALID_REASONS[error.detail]}
                    require(actual == observed["observed"], case.name + ": exact original Result differs")
                    after = original.physical(connection)
                    require(after == observed["after"], case.name + ": actual event bytes/root/metadata differ")
                    if status == 0:
                        require(result[32:] == local.u64(after["sequence"]) + bytes.fromhex(after["root_hex"]),
                                case.name + ": returned success differs from this invocation physical head")
                    if case.fence_mode == "current" and status == 0:
                        committed = local.expected_fence(case, (after["sequence"], bytes.fromhex(after["root_hex"])))
                        require(original.checkpoint_wire(committed) == observed["committed"],
                                case.name + ": original committed recovery checkpoint differs")
                    else:
                        require(observed["committed"] is None, case.name + ": failed/unfenced original published a checkpoint")
                    require(not observer.owner_calls and observer.prepare_sha == images["mutation"]["sha256"]
                            and observer.fold_sha == images["fold"]["sha256"],
                            "Native local mutation used an unrelated owner or substituted an image")
                    observations.append({"name": case.name, "observed": actual,
                                         "history_events": before["sequence"], "physical_rows_compared": len(after["rows"]),
                                         "result_event_count": after["sequence"], "native_calls": observer.native_calls,
                                         "original_job_utf8_bytes": len(case.argument.original.get("job_id", "").encode()),
                                         "owner_calls": []})
                    native_calls += observer.native_calls
                finally:
                    connection.close()
        return observations, native_calls, {role: value.record for role, value in loaded.items()}
    finally:
        for value in loaded.values():
            value.close()


def qualify(original_dir, fold_raw_object, mutation_raw_object, expected_objects, backend, output, env):
    began = time.monotonic_ns()
    output = Path(output).resolve()
    original = Path(original_dir).resolve(strict=True)
    require(not output.exists() and not output.is_relative_to(ROOT) and not output.is_relative_to(original)
            and not ROOT.is_relative_to(output) and not original.is_relative_to(output),
            "Comparison requires a fresh independent output directory")
    require(isinstance(env, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in env.items())
            and env.get("PATH"), "Pass the caller's explicit admitted build/runtime environment")
    output.mkdir(parents=True)
    result = {"schema": "trnm.generation-streaming-local-mutation-original-ci.v33", "status": "FAIL",
              "backend": backend, "original_rust_compared": False, "producer_closure_qualified": False,
              "public_node_qualified": False, "production_activation": False}
    try:
        modules, readers = imported()
        admitted, rows, input_raw, original_inputs = admit_original(original, modules, env)
        save(output / "original-readback.json", admitted)
        images, native_inputs = link_images({"fold": fold_raw_object, "mutation": mutation_raw_object},
                                             expected_objects, backend, output, modules, env)
        save(output / "native-linked-readback.json", images)
        observations, native_calls, captures = compare(rows, input_raw, images, modules, output)
        unchanged({**readers, **original_inputs, **native_inputs})
        reference = Path(admitted["reference_root"])
        require(git(reference, env, "rev-parse", "--verify", "HEAD^{commit}").decode().strip() ==
                admitted["reference_head"] and not git(reference, env, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
                "Original source checkout changed across comparison")
        result.update(status="ORIGINAL_PUBLIC_METHODS_AND_NATIVE_LOCAL_MUTATIONS_MATCH",
                      original_rust_compared=True, original=admitted, images=images,
                      actual_captured_images=captures, cases=observations, native_calls=native_calls,
                      reader_sources=readers, source_intervals_unchanged=True,
                      actual_raw_objects_unchanged=True, complete_linked_text_and_relocations_checked=True,
                      native_source_core_admission="required from the caller's actual Cargo object readback",
                      native_backend_admission="explicit caller backend, never inferred from a development receipt",
                      environment_scope={"link_environment_keys": sorted(env),
                                         "link_environment_sha256": digest(json.dumps(env, sort_keys=True).encode()),
                                         "link_ld_library_path": env.get("LD_LIBRARY_PATH"),
                                         "python_ld_library_path": os.environ.get("LD_LIBRARY_PATH"),
                                         "original_complete_environment_admitted_by_caller": True},
                      mutated_native_images_executed=False)
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        result["elapsed_ns"] = time.monotonic_ns() - began
        save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-dir", type=Path, required=True)
    parser.add_argument("--fold-raw-object", type=Path, required=True)
    parser.add_argument("--mutation-raw-object", type=Path, required=True)
    parser.add_argument("--expected-objects-json", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    expected, _ = json_file(args.expected_objects_json)
    result = qualify(args.original_dir, args.fold_raw_object, args.mutation_raw_object,
                     expected, args.backend, args.output, dict(os.environ))
    print(json.dumps({key: result[key] for key in ("schema", "status", "backend", "native_calls",
          "original_rust_compared", "producer_closure_qualified", "public_node_qualified")}
          | {"cases": len(result["cases"])}, sort_keys=True))


if __name__ == "__main__":
    main()
