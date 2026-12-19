"""Emit the checked-copy fold and original prepare as one exact native archive."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
PROFILE = "hia/platform/generation_bulk_consumer_v37"
ARCHIVE = "libtrnm_generation_bulk_prepare_v37.a"
SCHEMA = "trnm.hia.generation-bulk-prepare-static.v37"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
V34_BUILDER_SHA256 = "159343db4fdcfe477ed2bd5895096e109e7595887720b3d6194dad6053f68f17"
PROGRAMS = {
    "fold": {
        "source": "hia/platform/generation_streaming_bulk_fold_v34/fold.hepta",
        "public": "trnm_g34_fold_step", "raw_file": "g34-fold-raw.o", "object_file": "g34-fold.o",
        "composed_source_sha256": "6ff351f260fcc97f2ad119718e8b4390500d9b71e05a2bb58b92d60db0860a45",
        "core_sha256": "4791b1aad06eb4e9c7dc495a911e91b50bc07e8edb21002b6c039aba98597b63",
    },
    "prepare": {
        "source": "hia/platform/generation_streaming_prepare_v32/prepare.hepta",
        "public": "trnm_g32_prepare_step", "raw_file": "g32-prepare-raw.o", "object_file": "g32-prepare.o",
        "composed_source_sha256": "10e8ea46c4f8abbe4f4bfc7caada005bd59a8ad2e36013830cd5d27641ba2a76",
        "core_sha256": "cd2de9dfbd41ce948c6d819210bdc722875cbeb9acdafd420dc217c227f18a9c",
    },
}
ENVIRONMENT_KEYS = (
    "HIA_TOOLCHAIN_ROOT", "TRNM_HIA_PREPARE_BACKEND", "TRNM_HIA_PREPARE_COMPILER",
    "TRNM_HIA_PREPARE_COMPILER_SHA256", "TRNM_HIA_PYTHON", "PATH",
)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ordinary(path):
    path = Path(path)
    item = path.lstat()
    need(stat.S_ISREG(item.st_mode) and item.st_nlink == 1
         and path.resolve(strict=True) == path, "Expected one canonical ordinary file: " + str(path))
    return path.read_bytes()


def identity(path):
    raw = ordinary(path)
    return {"bytes": len(raw), "sha256": sha(raw)}


def environment():
    return {key: os.environ.get(key) for key in ENVIRONMENT_KEYS}


def tools():
    result = {}
    for name in ("cc", "ld", "objcopy", "ar", "nm"):
        found = shutil.which(name)
        need(found is not None, "Missing native tool: " + name)
        path = Path(found).resolve(strict=True)
        result[name] = {"path": str(path), **identity(path)}
    return result


def run(argv, output=None, label=None, *, env=None):
    argv = [str(value) for value in argv]
    started = time.monotonic_ns()
    if output is None:
        result = subprocess.run(argv, capture_output=True, timeout=120, check=False, env=env)
        stdout, stderr = result.stdout, result.stderr
    else:
        directory = output / "commands" / label
        directory.mkdir(parents=True)
        with (directory / "stdout.raw").open("wb") as stdout_file, (directory / "stderr.raw").open("wb") as stderr_file:
            try:
                result = subprocess.run(argv, stdout=stdout_file, stderr=stderr_file, timeout=120, check=False, env=env)
            except BaseException as error:
                (directory / "command.json").write_text(json.dumps({
                    "argv": argv, "failure": repr(error), "elapsed_ns": time.monotonic_ns() - started,
                }, indent=2, sort_keys=True) + "\n")
                raise
        stdout, stderr = ordinary(directory / "stdout.raw"), ordinary(directory / "stderr.raw")
        (directory / "command.json").write_text(json.dumps({
            "argv": argv, "exit_code": result.returncode, "elapsed_ns": time.monotonic_ns() - started,
            "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
        }, indent=2, sort_keys=True) + "\n")
    need(result.returncode == 0, "Native command failed: " + repr({
        "argv": argv, "exit_code": result.returncode, "stderr": stderr.decode(errors="replace"),
    }))
    return stdout


def public_symbols(path, tool="nm", output=None, label=None):
    rows = run([tool, "-g", "--defined-only", "--format=posix", path], output, label).decode().splitlines()
    names = []
    for row in rows:
        fields = row.split()
        need(len(fields) == 4 and fields[1] == "T", "Unexpected object public symbol: " + row)
        names.append(fields[0])
    need(len(names) == len(set(names)), "Duplicate object public symbol")
    return names


def archive_members(raw, expected):
    """Parse the actual small GNU ar container, including its public-symbol index."""
    need(raw.startswith(b"!<arch>\n"), "Native archive magic differs")
    position, members, offsets, index = 8, [], [], None
    while position < len(raw):
        start = position
        need(position + 60 <= len(raw), "Truncated native archive header")
        header = raw[position:position + 60]
        need(header[58:] == b"`\n", "Native archive header terminator differs")
        size_field = header[48:58].strip()
        need(re.fullmatch(rb"[0-9]+", size_field) is not None, "Native archive member size differs")
        count = int(size_field)
        position += 60
        need(count <= len(raw) - position, "Truncated native archive member")
        payload = raw[position:position + count]
        name = header[:16].rstrip(b" ")
        for begin, end in ((16, 28), (28, 34), (34, 40)):
            need(header[begin:end].strip() == b"0", "Native archive contains nondeterministic ownership/time")
        if name == b"/":
            need(index is None and not members and start == 8, "Unexpected archive symbol-index placement")
            index = payload
        else:
            need(name.endswith(b"/") and not name.startswith((b"/", b"#")), "Unsupported native archive member name")
            decoded = name[:-1].decode("ascii")
            need(re.fullmatch(r"[A-Za-z0-9_-]+\.o", decoded) is not None, "Noncanonical native archive member")
            offsets.append(start)
            members.append((decoded, payload))
        position += count
        if count & 1:
            need(position < len(raw) and raw[position:position + 1] == b"\n", "Native archive padding differs")
            position += 1
    need(position == len(raw) and [name for name, _ in members] == [row[0] for row in expected],
         "Native archive member roster/order differs")
    need(index is not None and len(index) >= 4, "Native archive public-symbol index is missing")
    count = struct.unpack_from(">I", index)[0]
    need(count == len(expected) and len(index) >= 4 + 4 * count, "Native archive public-symbol count differs")
    addresses = list(struct.unpack_from(">" + "I" * count, index, 4))
    symbols = b"".join(row[1].encode("ascii") + b"\0" for row in expected)
    if (4 + 4 * count + len(symbols)) & 1:
        symbols += b"\0"
    need(index[4 + 4 * count:] == symbols and addresses == offsets,
         "Native archive public symbols do not select the exact two members")
    return members


def select_compiler(backend, compiler=None, compiler_sha256=None):
    need(backend in ("direct", "selfhost"), "Unknown native backend")
    selected = os.environ.get("TRNM_HIA_PREPARE_BACKEND")
    need(selected in (None, "", backend), "Ambient native backend disagrees with the explicit backend")
    if backend == "direct":
        need(compiler is None and compiler_sha256 is None, "Direct does not accept compiler selectors")
        return {}, None
    if compiler is None and compiler_sha256 is None:
        compiler = os.environ.get("TRNM_HIA_PREPARE_COMPILER")
        compiler_sha256 = os.environ.get("TRNM_HIA_PREPARE_COMPILER_SHA256")
    need(compiler is not None and compiler_sha256 == COMPILER_SHA256, "Selfhost requires the exact ordinary E3 compiler")
    path = Path(compiler).resolve(strict=True)
    observed = identity(path)
    need(observed == {"bytes": 673903, "sha256": COMPILER_SHA256}, "Actual selfhost compiler identity differs")
    return {"compiler": str(path), "compiler_sha256": compiler_sha256}, {"path": str(path), **observed}


def admit(root):
    root = root.resolve(strict=True)
    need(root / PROFILE == HERE, "V37 producer belongs to another source root")
    sys.path.insert(0, str(root))
    old = importlib.import_module("hia.platform.generation_streaming_bulk_fold_v34.build_static")
    old_path = root / "hia/platform/generation_streaming_bulk_fold_v34/build_static.py"
    need(Path(old.__file__).resolve(strict=True) == old_path and sha(ordinary(old_path)) == V34_BUILDER_SHA256,
         "The original published V34 source-admission helper differs")
    captured = old.admit(root)
    for name in (PROFILE + "/build_static.py", "hia/tools/toolchain.py", "hia/toolchain.lock.json"):
        captured[root / name] = ordinary(root / name)
    toolchain = importlib.import_module("hia.tools.toolchain")
    need(Path(toolchain.__file__).resolve(strict=True) == root / "hia/tools/toolchain.py", "Foreign native compiler helper")
    toolchain.pinned_toolchain()
    for role, program in PROGRAMS.items():
        checked, composed, _, _, rows = toolchain.checked_source(root / program["source"])
        need(sha(composed) == program["composed_source_sha256"] and checked.sha256 == program["core_sha256"],
             "Complete source composition/Core changed: " + role)
        for path, raw in rows:
            need(path not in captured or captured[path] == raw, "A source changed during V37 admission")
            captured[path] = raw
    for path, raw in captured.items():
        need(ordinary(path) == raw, "A captured native source changed")
    return captured, toolchain


def build(root, output, backend, compiler=None, compiler_sha256=None):
    root, output = root.resolve(strict=True), output.resolve(strict=True)
    need(output.is_dir() and not any(output.iterdir()) and not output.is_relative_to(root / "hia"),
         "A fresh empty object output outside the HIA source tree is required")
    report = {"schema": SCHEMA, "status": "RUNNING", "backend": backend, "objects": {},
              "archive_file": ARCHIVE, "sqlite_objects_in_archive": 0, "native_consumer_integrated": False,
              "public_node_qualified": False, "production_activation": False}
    captured, selected_tools, selected_environment = {}, {}, environment()
    compiler_identity = None
    try:
        kwargs, compiler_identity = select_compiler(backend, compiler, compiler_sha256)
        report["compiler"] = compiler_identity
        selected_tools = tools()
        captured, toolchain = admit(root)
        report["environment"] = selected_environment
        report["tools"] = selected_tools
        for role, program in PROGRAMS.items():
            raw, normalized = output / program["raw_file"], output / program["object_file"]
            receipt, emitted = toolchain.build_native(root / program["source"], raw, kind="object",
                                                       byte_exports=("f0",), backend=backend, **kwargs)
            migration = receipt["chain_migration"]
            need(all(migration[key] == program[key] for key in ("composed_source_sha256", "core_sha256")),
                 "Actual native emission changed its complete source/Core: " + role)
            names = public_symbols(raw, selected_tools["nm"]["path"], output, role + "-raw-symbols")
            need("f0" in names, "Native object omitted the synchronous byte entry")
            normalize = [selected_tools["objcopy"]["path"], "--redefine-sym=f0=" + program["public"]]
            normalize += ["--localize-symbol=" + name for name in names if name != "f0"]
            normalize += [str(raw), str(normalized)]
            run(normalize, output, role + "-normalize")
            need(public_symbols(normalized, selected_tools["nm"]["path"], output, role + "-symbols") == [program["public"]],
                 "The consumer object exposes an unexpected public entry")
            core_path = output / (role + "-core.json")
            core_path.write_text(json.dumps(emitted, sort_keys=True, separators=(",", ":")) + "\n")
            report["objects"][role] = {
                **program, "compiler_receipt": receipt, "normalization_argv": normalize,
                "raw_sha256": sha(ordinary(raw)), "object_sha256": sha(ordinary(normalized)),
                "raw": identity(raw), "object": identity(normalized), "emitted_core": identity(core_path),
                "emitted_core_file": core_path.name,
            }
        archive = output / ARCHIVE
        argv = [selected_tools["ar"]["path"], "rcsD", str(archive)]
        argv += [str(output / program["object_file"]) for program in PROGRAMS.values()]
        run(argv, output, "archive")
        expected = [(program["object_file"], program["public"]) for program in PROGRAMS.values()]
        members = archive_members(ordinary(archive), expected)
        for name, raw in members:
            need(raw == ordinary(output / name), "The archive does not contain the actual normalized object")
        report.update(status="NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED", archive=identity(archive),
            archive_sha256=sha(ordinary(archive)), archive_argv=argv,
            archive_members=[{"name": name, "bytes": len(raw), "sha256": sha(raw)} for name, raw in members],
            source_sha256={path.relative_to(root).as_posix(): sha(raw) for path, raw in captured.items()})
    except BaseException as error:
        report.update(status="FAIL", failure=repr(error))
        raise
    finally:
        failures = []
        for path, raw in captured.items():
            try:
                need(ordinary(path) == raw, "Source bytes changed")
            except (OSError, ValueError) as error:
                failures.append({"path": str(path), "failure": repr(error)})
        for entry in [*selected_tools.values(), *([compiler_identity] if compiler_identity else [])]:
            try:
                need(identity(Path(entry["path"])) == {key: entry[key] for key in ("bytes", "sha256")}, "Native tool changed")
            except (OSError, ValueError) as error:
                failures.append({"path": entry["path"], "failure": repr(error)})
        if environment() != selected_environment:
            failures.append({"failure": "Native build selector environment changed"})
        report["source_interval_unchanged"] = bool(captured) and not failures
        if failures:
            report.update(status="FAIL", interval_failures=failures)
        (output / "v37-native-build.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        need(not failures, "V37 native build inputs changed during emission")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--compiler-sha256")
    args = parser.parse_args()
    need(not args.output.resolve().is_relative_to(args.repository_root.resolve(strict=True) / "hia"),
         "Native output cannot be inside the HIA source tree")
    if not args.output.exists() and not args.output.is_symlink():
        args.output.mkdir(parents=True)
    report = build(args.repository_root, args.output, args.backend, args.compiler, args.compiler_sha256)
    print(json.dumps({key: report[key] for key in ("schema", "status", "backend", "archive_file", "archive_sha256",
        "archive_members", "source_interval_unchanged", "native_consumer_integrated", "production_activation")}, sort_keys=True))


if __name__ == "__main__":
    main()
