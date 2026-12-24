"""Publish both ordinary Node initialization archives against one actual source map.

Historical source bytes are inverse proofs only. Both builders use the actual
merged checkout, and installation requires its verified incoming808 Git parent.
Emission and installation do not execute Node, Cargo, or a native entry.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import threading
import traceback

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_initialization_current_v1/"
HISTORY = "hia/platform/node_init_schema_validation_v1/"
DIRECTORY = "hia/platform/node_directory_sync_v1/"
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
SCHEMA = "trnm.node-initialization-current.dual-source-bound-installation.v1"
BASE_COMMIT = "8089632b9307882fdade69e20d951bcdcf6d3d15"
COMPILER = {"bytes": 673903, "sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
TOOLCHAIN_COMMIT = "f33d8da316de8fdf27b504371f1a5310997ff548"
INIT_NAMES = ("node_init_io_selfhost.hex", "node_init_io_selfhost.manifest.json", "node_init_io_binding.rs")
DIRECTORY_NAMES = ("node_directory_sync_selfhost.hex", "node_directory_sync_selfhost.manifest.json",
                   "node_directory_sync_binding.rs")
PUBLICATION_NAMES = INIT_NAMES + DIRECTORY_NAMES
GENERATED = tuple(NATIVE + name for name in PUBLICATION_NAMES)
PROJECTION_PATH = PREFIX + "merged_projection.py"
PROJECTION_PIN = {"bytes": 11133, "sha256": "bcf42fcce13355cbcb49a6dd2e231888a0cb290049abd23a8848ade9667e2193"}
SUPPORT_PINS = {
    HISTORY + "install_publication.py": {"bytes": 32627, "sha256": "a50792f4c3ae74866d877422e591da1d7aaafc03f206b1e6be718b30487487fc"},
    HISTORY + "static_build.py": {"bytes": 12266, "sha256": "517dd61e20a30189b4f980b90697ed06bc597ab3e053ed38afca6477bcbe3d37"},
    DIRECTORY + "static_build.py": {"bytes": 8797, "sha256": "22abafe9b00e7b89728a54fa44c66b30be9c87b4c86f5b150beb170d1368b3fb"},
    PREFIX + "node_init_elf.py": {"bytes": 41799, "sha256": "2daa9f63cfc0b3f075cc5d3f6ed7148837118c6dd187b57659a92f498be4fa80"},
    PREFIX + "directory_archive.py": {"bytes": 16395, "sha256": "04e3c576b550343d2c3b28c9d384393650508e6c23cf134b3b985db06101f2b6"},
    PROJECTION_PATH: PROJECTION_PIN,
}
# These are the actual six Git publications in808, not a manufactured Node19 receipt.
BASE_PUBLICATION = {
    INIT_NAMES[0]: {"bytes": 94853, "sha256": "2c25852b9f2c6115f80a984b3e646a0b77c9766e59584fa87fee78aedb6d6237", "blob": "ffa9f6a6c77aef66c0e81513f5f5e8935608bef1"},
    INIT_NAMES[1]: {"bytes": 214002, "sha256": "c07dfd06c88a75c079a284e7d65c71b60aa3905726d9852126c593b52d8d523b", "blob": "5595a094c914395a7e5b68ad033fe9e8d4dc5657"},
    INIT_NAMES[2]: {"bytes": 91799, "sha256": "8ad4292ab5093e6ea9b64812449f7c5d588be613e18fbc15a375c9cb062fc07a", "blob": "75731a77e4b7a361fdd14fd0b8ff659ec4eac827"},
    DIRECTORY_NAMES[0]: {"bytes": 55697, "sha256": "1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa", "blob": "4c2e0f401070b84751364cc191b9ee62a96f16f0"},
    DIRECTORY_NAMES[1]: {"bytes": 8911, "sha256": "fc80f83a2db93807ffe246fcdb2b4d2ae4a639516041c9659de454fd88bd77f4", "blob": "f099149794887b584fb71937da0563df7213b175"},
    DIRECTORY_NAMES[2]: {"bytes": 5076, "sha256": "74f2f8f3a7208fd07e9e270f644938846aa950468ac2a0ea586b9d1f4e0b2e5c", "blob": "09205f27c150c944aa322552db18dbb3bb1cac31"},
}
_MODULE_LOCK = threading.RLock()

def require(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def canonical_json(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")

def _frame(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)

def root_path(path):
    path = Path(path).absolute()
    require(path.resolve() == path and path.is_dir(), "canonical existing directory required")
    return path

def relative_name(name):
    require(isinstance(name, str) and name and not Path(name).is_absolute()
            and Path(name).as_posix() == name and ".." not in Path(name).parts,
            "canonical relative source path required")
    return name

def read_regular(root, name, expected=None):
    path = root_path(root) / relative_name(name)
    require(path.resolve() == path, "linked publication input")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "publication input must be one regular file")
    raw = path.read_bytes()
    require(_frame(before) == _frame(path.lstat()), "publication input changed while reading")
    if expected is not None:
        require(identity(raw) == expected, "fixed publication input differs: " + name)
    return raw

def _capture(root, names):
    result = {}
    for name in names:
        path = root / relative_name(name)
        before = path.lstat()
        raw = read_regular(root, name)
        require(_frame(before) == _frame(path.lstat()), "capture interval changed")
        result[name] = (raw, _frame(before))
    return result

def _module(root, name, expected):
    raw = read_regular(root, name, expected)
    spec = importlib.util.spec_from_file_location("_current_dual_" + Path(name).stem, root / name)
    module = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(root / name), "exec"), module.__dict__)
    require(read_regular(root, name, expected) == raw, "support source changed during import")
    return module

def _modules(root):
    root = root_path(root)
    before = _capture(root, SUPPORT_PINS)
    for name, row in before.items():
        require(identity(row[0]) == SUPPORT_PINS[name], "dual support identity differs")
    projection = _module(root, PROJECTION_PATH, PROJECTION_PIN)
    historical = _module(root, HISTORY + "install_publication.py",
                         SUPPORT_PINS[HISTORY + "install_publication.py"])
    with _MODULE_LOCK:
        missing = object()
        saved = sys.modules.get("node_init_elf", missing)
        try:
            elf = _module(root, PREFIX + "node_init_elf.py", SUPPORT_PINS[PREFIX + "node_init_elf.py"])
            sys.modules["node_init_elf"] = elf
            directory = _module(root, PREFIX + "directory_archive.py",
                                SUPPORT_PINS[PREFIX + "directory_archive.py"])
        finally:
            if saved is missing:
                sys.modules.pop("node_init_elf", None)
            else:
                sys.modules["node_init_elf"] = saved
    require(_capture(root, SUPPORT_PINS) == before, "dual support source interval changed")
    return projection, historical, elf, directory

def _source_map(value):
    require(isinstance(value, dict) and value, "complete source map required")
    for name, row in value.items():
        relative_name(name)
        require(isinstance(row, dict) and set(row) == {"bytes", "sha256"}
                and type(row["bytes"]) is int and row["bytes"] >= 0
                and isinstance(row["sha256"], str)
                and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None,
                "source identity shape differs")
    require(not set(value).intersection(GENERATED), "generated publication source cycle")
    return value

def current_binding(root=ROOT):
    executed = Path(__file__).absolute()
    require(read_regular(executed.parent, executed.name)
            == read_regular(root, PREFIX + "install_publication.py"),
            "executing dual publisher differs from the actual captured source")
    projection, _, _, _ = _modules(root)
    binding = projection.current_binding(root_path(root))
    _source_map(binding["sources"])
    require(binding.get("schema") == "trnm.node-initialization-current.merged-source-binding.v1"
            and binding.get("actual_parent", {}).get("commit") == BASE_COMMIT
            and binding.get("source_interval_unchanged") is True
            and set(binding.get("source_modes", {})) == set(binding["sources"]),
            "actual merged source binding differs")
    require(set(SUPPORT_PINS) | {PREFIX + "install_publication.py", PREFIX + "PUBLICATION.md"}
            <= set(binding["sources"]), "actual map omits dual publication support")
    return binding

def caller_sources(root, additional=()):
    # Do not re-seed already expanded include_str/include_bytes data as Rust code.
    binding = current_binding(root)
    names = tuple(sorted(binding["sources"]))
    require(all(relative_name(name) in binding["sources"] for name in additional),
            "additional caller is outside the explicit actual census")
    return names

def capture_sources(root, callers):
    binding = current_binding(root)
    require(tuple(callers) == tuple(sorted(binding["sources"])),
            "complete dual caller roster differs")
    return binding["sources"], binding

def _json(raw, label):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, label + " contains a duplicate key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)

def render_directory_binding(manifest_raw, source_map, directory):
    _source_map(source_map)
    lines = [
        "// Generated by hia/platform/node_initialization_current_v1/install_publication.py.",
        "// Source/archive binding only; emission is not Node qualification.",
        'pub const COMPILER_SHA256: &str = "' + COMPILER["sha256"] + '";',
    ]
    for name, value in (
        ("MANIFEST", identity(manifest_raw)),
        ("ARCHIVE", {"bytes": directory.DIRECTORY_ARCHIVE[0], "sha256": directory.DIRECTORY_ARCHIVE[1]}),
        ("ARCHIVE_HEX", {"bytes": directory.DIRECTORY_HEX[0], "sha256": directory.DIRECTORY_HEX[1]}),
    ):
        lines.extend(("pub const " + name + "_BYTES: usize = " + str(value["bytes"]) + ";",
                      'pub const ' + name + '_SHA256: &str = "' + value["sha256"] + '";'))
    lines.append("pub const SOURCES: &[(&str, usize, &str)] = &[")
    for name, value in sorted(source_map.items()):
        lines.extend(("    (", "        " + json.dumps(name, ensure_ascii=False) + ",",
                      "        " + str(value["bytes"]) + ",",
                      '        "' + value["sha256"] + '",', "    ),"))
    lines.extend(("];", ""))
    return re.sub(
        r'(?m)^(pub const [A-Z0-9_]+: &str =) ("[0-9a-f]{64}";)$',
        lambda match: match[1] + "\n    " + match[2] if len(match[0]) > 100 else match[0],
        "\n".join(lines)).encode("utf-8")

def validate_publications(root, init_build, directory_build, actual_map):
    """Validate actual builder files and receipts; never substitute historical sources."""
    root, init_build, directory_build = map(root_path, (root, init_build, directory_build))
    require(init_build != directory_build and root not in init_build.parents
            and root not in directory_build.parents and init_build not in root.parents
            and directory_build not in root.parents and init_build not in directory_build.parents
            and directory_build not in init_build.parents, "separate external builder outputs required")
    _source_map(actual_map)
    projection, historical, elf, directory = _modules(root)
    binding = projection.current_binding(root)
    require(binding["sources"] == actual_map, "builder map differs from actual merged sources")
    callers = tuple(sorted(actual_map))
    inputs = {}
    def take(build, name):
        key = str(build / name)
        before = _capture(build, (name,))[name]
        require(key not in inputs or inputs[key] == before, "build input interval differs")
        inputs[key] = before
        return before[0]
    init_manifest_raw = take(init_build, INIT_NAMES[1])
    init_manifest = _json(init_manifest_raw, "initialization manifest")
    historical.validate_static_manifest(init_manifest, actual_map, callers)
    init_hex = take(init_build, INIT_NAMES[0])
    init_archive = take(init_build, "libtrnm_node_init_io_hia.a")
    init_members = historical.validate_archive(init_archive, init_hex)
    decoded_init, parsed_init = elf.validate_archive(init_hex, init_manifest)
    require(decoded_init == init_archive and parsed_init == init_members
            and len(init_members) == 9, "full initialization archive validation differs")
    emitted = {}
    for stem, expected in historical.ORIGINALS.items():
        original_name, receipt_name = stem + ".original.o", stem + ".receipt.json"
        original = take(init_build, original_name)
        receipt_raw = take(init_build, receipt_name)
        require(identity(original) == expected, "actual initialization original object differs")
        require(_json(receipt_raw, "initialization build receipt")
                == init_manifest["build_records"][stem]["receipt"],
                "actual initialization receipt differs from manifest")
        emitted[original_name] = identity(original)
        emitted[receipt_name] = identity(receipt_raw)
    for name, raw in init_members.items():
        require(take(init_build, name) == raw, "actual initialization member differs from archive")
    directory_manifest_raw = take(directory_build, DIRECTORY_NAMES[1])
    directory_manifest = _json(directory_manifest_raw, "directory manifest")
    fields = {
        "schema", "status", "target", "profile", "compiler", "sources", "archive", "archive_hex",
        "member_order", "archive_members", "public_symbol", "private_step_symbol", "transport_call",
        "step_receipt", "original_step", "minimum_caller_binding_present", "source_interval_unchanged",
        "native_io_executed_by_this_build", "whole_node_qualified", "production_activation",
    }
    require(set(directory_manifest) == fields and directory_manifest["sources"] == actual_map,
            "directory manifest does not share the complete actual source map")
    directory_hex = take(directory_build, DIRECTORY_NAMES[0])
    directory_raw = take(directory_build, "libtrnm_node_directory_sync_hia.a")
    decoded_directory, directory_members = directory.validate_directory_archive(
        directory_hex, directory_manifest)
    require(decoded_directory == directory_raw and len(directory_members) == 2,
            "separate directory archive readback differs")
    for name, raw in directory_members.items():
        require(take(directory_build, name) == raw, "actual directory member differs from archive")
    directory_original = take(directory_build, "node_directory_sync_step.original.o")
    directory_receipt_raw = take(directory_build, "node_directory_sync_step.receipt.json")
    require(identity(directory_original) == directory.DIRECTORY_ORIGINAL
            and _json(directory_receipt_raw, "directory build receipt") == directory_manifest["step_receipt"],
            "actual directory emission object or receipt differs")
    init_binding = historical.render_binding(init_manifest_raw, actual_map)
    old_header = b"// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py."
    require(init_binding.count(old_header) == 1, "retained initialization renderer header differs")
    init_binding = init_binding.replace(
        old_header, b"// Generated by hia/platform/node_initialization_current_v1/install_publication.py.", 1)
    files = dict(zip(INIT_NAMES, (init_hex, init_manifest_raw, init_binding)))
    files.update(zip(DIRECTORY_NAMES, (directory_hex, directory_manifest_raw,
                 render_directory_binding(directory_manifest_raw, actual_map, directory))))
    require(set(files) == set(PUBLICATION_NAMES), "complete six-file publication group differs")
    for path, before in inputs.items():
        path = Path(path)
        require(_capture(path.parent, (path.name,))[path.name] == before,
                "actual builder files changed during validation")
    require(projection.current_binding(root) == binding, "actual source interval changed during validation")
    evidence = {
        "schema": "trnm.node-initialization-current.dual-static-validation.v1",
        "status": "VALIDATED_NOT_EXECUTED",
        "initialization": {
            "archive": identity(init_archive), "archive_hex": identity(init_hex),
            "member_order": list(init_members), "archive_members": init_manifest["archive_members"],
            "emitted_originals_and_receipts": emitted,
            "prior_eight_members_unchanged": True,
        },
        "directory": {
            "archive": identity(directory_raw), "archive_hex": identity(directory_hex),
            "member_order": list(directory_members), "archive_members": directory_manifest["archive_members"],
            "original": identity(directory_original), "receipt": identity(directory_receipt_raw),
        },
        "same_actual_source_map": True, "source_count": len(actual_map),
        "source_interval_unchanged": True, "archives_combined": False,
        "node_executed": False, "cargo_executed": False, "native_entry_executed": False,
        "build_inputs": {path: identity(row[0]) for path, row in sorted(inputs.items())},
    }
    return files, evidence

def write_new(path, raw, mode=0o600):
    path = Path(path).absolute()
    require(path.parent.resolve() == path.parent and path.parent.is_dir()
            and not path.exists() and not path.is_symlink(), "fresh canonical output file required")
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    os.chmod(path, mode)
    require(read_regular(path.parent, path.name) == raw, "output readback differs")
    return {"path": str(path), **identity(raw), "mode": mode}

def _run(root, output, label, argv, timeout, environment=None):
    require(re.fullmatch(r"[a-z0-9-]+", label) is not None, "command log label differs")
    record = {"argv": [str(x) for x in argv], "cwd": str(root), "returncode": None}
    try:
        completed = subprocess.run(record["argv"], cwd=root, env=environment,
                                   capture_output=True, timeout=timeout)
        stdout, stderr = completed.stdout, completed.stderr
        record["returncode"] = completed.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        record["timed_out"] = True
        write_new(output / (label + ".stdout.raw"), stdout)
        write_new(output / (label + ".stderr.raw"), stderr)
        record.update(stdout=identity(stdout), stderr=identity(stderr))
        write_new(output / (label + ".command.json"), canonical_json(record))
        raise
    write_new(output / (label + ".stdout.raw"), stdout)
    write_new(output / (label + ".stderr.raw"), stderr)
    record.update(stdout=identity(stdout), stderr=identity(stderr))
    write_new(output / (label + ".command.json"), canonical_json(record))
    require(completed.returncode == 0 and not stderr, "command failed; original streams retained: " + label)
    return stdout, record

def build_commands(root, output, compiler, callers):
    projection, historical, _, _ = _modules(root)
    require(projection.current_binding(root)["sources"].keys() == set(callers),
            "build command source roster differs")
    return {
        "initialization": historical.build_command(root, output / "initialization-static", compiler, callers),
        "directory": [sys.executable, str(root / (DIRECTORY + "static_build.py")),
                      "--source-root", str(root), "--output-dir", str(output / "directory-static"),
                      "--compiler", str(compiler),
                      *[word for name in callers for word in ("--caller-source", name)]],
    }

def _base_publication(root):
    captured = _capture(root, GENERATED)
    for name, row in BASE_PUBLICATION.items():
        value = captured[NATIVE + name]
        require(identity(value[0]) == {key: row[key] for key in ("bytes", "sha256")}
                and not stat.S_IMODE(value[1][2]) & 0o111,
                "incoming808 publication bytes or executable mode differ: " + name)
        blob = hashlib.sha1(b"blob " + str(len(value[0])).encode() + b"\0" + value[0]).hexdigest()
        require(blob == row["blob"], "incoming808 publication Git blob differs")
    return captured

def _git_parent(root, output, label, binding):
    require(binding["actual_parent"]["commit"] == BASE_COMMIT, "projection actual parent differs")
    environment = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    head, first = _run(root, output, label + "-head",
                       ["git", "-c", "gc.auto=0", "rev-parse", "--verify", "HEAD"], 30, environment)
    require(head == (BASE_COMMIT + "\n").encode(), "actual checkout HEAD is not incoming808")
    expected = {
        name: {"blob": row["blob"], "git_mode": row["git_mode"]}
        for name, row in binding["actual_parent"]["source_git_blobs"].items()
    }
    expected.update({NATIVE + name: {"blob": row["blob"], "git_mode": "100644"}
                     for name, row in BASE_PUBLICATION.items()})
    raw, second = _run(root, output, label + "-tree",
                       ["git", "-c", "gc.auto=0", "ls-tree", "-z", BASE_COMMIT, "--", *sorted(expected)],
                       30, environment)
    entries = {}
    for line in raw.split(b"\0"):
        if not line:
            continue
        header, path = line.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        name = path.decode("utf-8")
        require(kind == "blob" and name not in entries, "actual parent tree entry differs")
        entries[name] = {"blob": oid, "git_mode": mode}
    require(entries == expected, "actual parent five sources or six publication blobs differ")
    return {"commit": BASE_COMMIT, "tree": binding["actual_parent"]["tree"],
            "actual_parent_bound": True, "git_entries": entries,
            "commands": [first, second]}

def _install_group(root, files, baseline, output):
    require(set(files) == set(PUBLICATION_NAMES) and set(baseline) == set(GENERATED),
            "complete dual installation roster required")
    native = root_path(root / NATIVE)
    require(_capture(root, GENERATED) == baseline, "incoming six-file interval changed before installation")
    temporary, applied, current = {}, [], dict(baseline)
    try:
        # Every target is staged and read back before the first replacement.
        for name in PUBLICATION_NAMES:
            fd, raw_path = tempfile.mkstemp(prefix=".node-current-", dir=native)
            path = Path(raw_path)
            temporary[name] = path
            with os.fdopen(fd, "wb") as out:
                out.write(files[name])
                out.flush()
                os.fsync(out.fileno())
            os.chmod(path, stat.S_IMODE(baseline[NATIVE + name][1][2]))
            require(read_regular(native, path.name) == files[name], "staged dual publication differs")
        require(_capture(root, GENERATED) == baseline, "six-file interval changed during staging")
        for index, name in enumerate(PUBLICATION_NAMES):
            require(_capture(root, GENERATED) == current, "publication changed during six-file installation")
            os.replace(temporary.pop(name), native / name)
            actual = _capture(root, (NATIVE + name,))[NATIVE + name]
            require(actual[0] == files[name], "installed dual publication readback differs")
            current[NATIVE + name] = actual
            applied.append(name)
            write_new(output / ("installation-" + str(index + 1).zfill(2) + ".json"),
                      canonical_json({"status": "FILE_INSTALLED_NOT_EXECUTED", "file": name,
                                      "identity": identity(actual[0]), "applied": list(applied),
                                      "six_file_transaction_atomic": False}))
        directory_fd = os.open(native, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        require(_capture(root, GENERATED) == current, "installed group interval changed")
        return {"status": "INSTALLED_NOT_EXECUTED", "files": {
                    name: {"path": str(native / name), **identity(files[name]),
                           "mode": stat.S_IMODE(current[NATIVE + name][1][2])}
                    for name in PUBLICATION_NAMES},
                "all_six_validated_before_first_replacement": True,
                "each_file_replaced_atomically": True, "six_file_transaction_atomic": False}
    except BaseException as error:
        state = {}
        for name in PUBLICATION_NAMES:
            try:
                raw = read_regular(native, name)
                state[name] = identity(raw)
            except BaseException as observed:
                state[name] = {"read_error": type(observed).__name__ + ": " + str(observed)}
        write_new(output / "installation-failure.json", canonical_json({
            "status": "FAIL", "applied": applied, "observed_publication": state,
            "error": type(error).__name__ + ": " + str(error), "automatic_rollback": False,
            "six_file_transaction_atomic": False}))
        raise
    finally:
        for path in temporary.values():
            if path.exists():
                path.unlink()

def prepare(root, output, compiler, additional=(), install=False, expected_parent=None):
    root = root_path(root)
    output = Path(output).absolute()
    require(not output.exists() and not output.is_symlink()
            and root != output and root not in output.parents and output not in root.parents,
            "publication output must be new and disjoint from the source root")
    root_path(output.parent)
    require((install and expected_parent == BASE_COMMIT)
            or (not install and expected_parent is None),
            "installation requires the explicit incoming808 parent")
    compiler = Path(compiler).absolute()
    compiler_before = _capture(compiler.parent, (compiler.name,))[compiler.name]
    require(identity(compiler_before[0]) == COMPILER, "pinned native compiler differs")
    binding = current_binding(root)
    source_map = binding["sources"]
    callers = tuple(sorted(source_map))
    require(all(relative_name(name) in source_map for name in additional),
            "additional caller is outside the explicit actual census")
    source_before = _capture(root, callers)
    require({name: identity(row[0]) for name, row in source_before.items()} == source_map
            and {name: stat.S_IMODE(row[1][2]) for name, row in source_before.items()}
                == binding["source_modes"], "actual source map or mode capture differs")
    baseline = _base_publication(root)
    output.mkdir(mode=0o700)
    result = {"schema": SCHEMA, "status": "FAIL", "source_root": str(root),
              "actual_parent": binding["actual_parent"],
              "accepted_node19_parent": None, "source_map": source_map,
              "source_modes": binding["source_modes"], "source_count": len(source_map),
              "node_executed": False, "cargo_executed": False, "native_entry_executed": False,
              "whole_node_qualified": False, "whole_chain_native": False,
              "production_activation": False, "retirement_accepted": False}
    try:
        parent_before = (_git_parent(root, output, "parent-before", binding) if install else {
            "commit": BASE_COMMIT, "actual_parent_bound": False,
            "reason": "source-only preparation does not establish an installed Git cohort"})
        commands = build_commands(root, output, compiler, callers)
        records = []
        for label in ("initialization", "directory"):
            require(_capture(root, callers) == source_before
                    and current_binding(root) == binding, "actual source interval changed before builder")
            environment = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
            _, record = _run(root, output, label + "-static", commands[label], 900, environment)
            records.append(record)
            require(_capture(root, callers) == source_before
                    and _capture(compiler.parent, (compiler.name,))[compiler.name] == compiler_before,
                    "actual source or compiler interval changed after builder")
        files, validation = validate_publications(
            root, output / "initialization-static", output / "directory-static", source_map)
        _, historical, _, _ = _modules(root)
        old_five = historical.archive_members(bytes.fromhex(baseline[NATIVE + INIT_NAMES[0]][0][:-1].decode("ascii")))
        new_nine = historical.archive_members(bytes.fromhex(files[INIT_NAMES[0]][:-1].decode("ascii")))
        require(tuple(old_five) == tuple(new_nine)[:5]
                and all(new_nine[name] == raw for name, raw in old_five.items()),
                "incoming initialization five members changed")
        require(files[DIRECTORY_NAMES[0]] == baseline[NATIVE + DIRECTORY_NAMES[0]][0],
                "incoming separate directory archive changed")
        prepared = output / "prepared" / NATIVE
        prepared.mkdir(parents=True, mode=0o700)
        prepared_refs = {}
        for name in PUBLICATION_NAMES:
            prepared_refs[name] = write_new(prepared / name, files[name], mode=0o644)
        require(_capture(root, callers) == source_before and current_binding(root) == binding,
                "actual source interval changed before installation")
        require(_capture(root, GENERATED) == baseline, "incoming publication interval changed before installation")
        parent_preinstall = (_git_parent(root, output, "parent-preinstall", binding) if install else parent_before)
        installation = _install_group(root, files, baseline, output) if install else None
        parent_after = (_git_parent(root, output, "parent-after", binding) if install else parent_before)
        require(_capture(root, callers) == source_before and current_binding(root) == binding,
                "actual source interval changed after publication")
        require(_capture(compiler.parent, (compiler.name,))[compiler.name] == compiler_before,
                "compiler interval changed after publication")
        if not install:
            require(_capture(root, GENERATED) == baseline, "preparation changed existing publication")
        else:
            require({name: read_regular(root, NATIVE + name) for name in PUBLICATION_NAMES} == files,
                    "complete installed publication differs")
        require({name: read_regular(prepared, name) for name in PUBLICATION_NAMES} == files,
                "prepared publication interval changed")
        result.update(
            status="INSTALLED_NOT_EXECUTED" if install else "PREPARED_NOT_EXECUTED",
            source_binding=binding, caller_sources=list(callers), commands=records,
            parent_git_intervals={"before": parent_before, "preinstall": parent_preinstall, "after": parent_after},
            incoming_publication={name: {key: row[key] for key in ("bytes", "sha256", "blob")}
                                  for name, row in BASE_PUBLICATION.items()},
            publication={name: identity(raw) for name, raw in files.items()},
            publication_paths={NATIVE + name: identity(raw) for name, raw in files.items()},
            prepared_files=prepared_refs, initialization=validation["initialization"],
            directory=validation["directory"], validation=validation, installation=installation,
            initialization_member_count=9, directory_member_count=2, total_native_members=11,
            archives_combined=False, incoming_five_initialization_members_unchanged=True,
            incoming_directory_archive_unchanged=True, same_actual_source_map=True,
            six_generated_inputs_excluded=True, source_interval_unchanged=True,
            compiler_interval_unchanged=True, actual_parent_bound=install)
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
        write_new(output / "result.json", canonical_json(result))
        raise
    write_new(output / "result.json", canonical_json(result))
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, default=os.environ.get("HIA_NATIVE_COMPILER"))
    parser.add_argument("--compiler-sha256", default=os.environ.get("HIA_NATIVE_COMPILER_SHA256", COMPILER["sha256"]))
    parser.add_argument("--caller-source", action="append", default=[])
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--expected-parent")
    args = parser.parse_args()
    if args.compiler is None or args.compiler_sha256 != COMPILER["sha256"]:
        parser.error("the fixed native compiler path and complete SHA256 are required")
    if args.install and args.expected_parent != BASE_COMMIT:
        parser.error("--install requires --expected-parent " + BASE_COMMIT)
    if not args.install and args.expected_parent is not None:
        parser.error("--expected-parent is only used with --install")
    result = prepare(args.root, args.output_dir, args.compiler, args.caller_source,
                     args.install, args.expected_parent)
    print(json.dumps({"schema": result["schema"], "status": result["status"],
                      "source_count": result["source_count"], "publication": result["publication"],
                      "initialization_member_count": 9, "directory_member_count": 2}, sort_keys=True))

if __name__ == "__main__":
    main()
