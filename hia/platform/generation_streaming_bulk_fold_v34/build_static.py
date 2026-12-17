"""Emit a separately named, checked-copy streaming fold as one native archive."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import types

HERE = Path(__file__).resolve().parent
PROFILE = "hia/platform/generation_streaming_bulk_fold_v34"
COPY_PROFILE = "hia/platform/checked_bulk_copy_v34"
SOURCE = PROFILE + "/fold.hepta"
ORIGINAL = "hia/platform/generation_streaming_prepare_v32/fold.hepta"
PUBLIC = "trnm_g34_fold_step"
COMPOSED_SHA256 = "6ff351f260fcc97f2ad119718e8b4390500d9b71e05a2bb58b92d60db0860a45"
CORE_SHA256 = "4791b1aad06eb4e9c7dc495a911e91b50bc07e8edb21002b6c039aba98597b63"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ordinary(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected an ordinary source file: " + str(path))
    return path.read_bytes()


def run(argv):
    result = subprocess.run(argv, capture_output=True, timeout=120, check=False)
    if result.returncode:
        raise RuntimeError("Native archive command failed: " + repr({
            "argv": argv, "exit_code": result.returncode,
            "stdout": result.stdout.decode(errors="replace"),
            "stderr": result.stderr.decode(errors="replace")}))
    return result.stdout


def public_symbols(path):
    rows = run(["nm", "-g", "--defined-only", "--format=posix", str(path)]).decode().splitlines()
    names = []
    for row in rows:
        fields = row.split()
        if len(fields) != 4 or fields[1] != "T":
            raise ValueError("Unexpected native object public symbol: " + row)
        names.append(fields[0])
    if len(names) != len(set(names)):
        raise ValueError("Duplicate native object public symbol")
    return names


def source_module(name, path, raw):
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    return module


def admit(root):
    if root / PROFILE != HERE:
        raise ValueError("The V34 producer must belong to the selected repository root")
    names = (
        PROFILE + "/build_static.py", PROFILE + "/fold.hepta",
        PROFILE + "/component-fragment.json", PROFILE + "/derivation.json",
        PROFILE + "/authoring/generate.py", COPY_PROFILE + "/copy.hepta",
        COPY_PROFILE + "/authoring/generate.py", ORIGINAL,
        "hia/components.json", "hia/src/control_plane/core.hepta",
        "hia/platform/generation_streaming_prepare_v32/authoring/unique_ssa.py",
    )
    captured = {root / name: ordinary(root / name) for name in names}
    copier_path = root / COPY_PROFILE / "authoring/generate.py"
    copier = source_module("g34_copy_derivation", copier_path, captured[copier_path])
    if copier.derive(root).encode() != captured[root / COPY_PROFILE / "copy.hepta"]:
        raise ValueError("The checked-copy source differs from its pinned derivation")
    fold_path = root / PROFILE / "authoring/generate.py"
    fold = source_module("g34_fold_derivation", fold_path, captured[fold_path])
    for name, content in fold.derive(root).items():
        if content.encode() != captured[root / PROFILE / name]:
            raise ValueError("The V34 fold differs from its pinned derivation: " + name)
    registered = json.loads(captured[root / "hia/components.json"])["includes"]
    fragment = json.loads(captured[root / PROFILE / "component-fragment.json"])
    if any(registered.get(name) != imports for name, imports in fragment.items()):
        raise ValueError("The registered V34 component composition differs")
    return captured


def build(root, output, backend, compiler=None, compiler_sha256=None):
    root = root.resolve(strict=True)
    output = output.resolve(strict=True)
    if not output.is_dir() or any(output.iterdir()):
        raise ValueError("A fresh empty native object output directory is required")
    if backend not in ("direct", "selfhost"):
        raise ValueError("Unknown native backend")
    if backend == "selfhost":
        if compiler is None or compiler_sha256 is None:
            raise ValueError("Selfhost requires its actual compiler path and SHA256")
        kwargs = {"compiler": str(compiler.resolve(strict=True)),
                  "compiler_sha256": compiler_sha256}
    else:
        if compiler is not None or compiler_sha256 is not None:
            raise ValueError("Compiler arguments cannot silently select another backend")
        kwargs = {}
    captured = admit(root)
    sys.path.insert(0, str(root))
    from hia.tools import toolchain
    if Path(toolchain.__file__).resolve(strict=True) != root / "hia/tools/toolchain.py":
        raise ValueError("The native toolchain was imported from another source root")
    toolchain.pinned_toolchain()
    composed_source, composed = toolchain.compose_source(root / SOURCE)
    if sha(composed_source) != COMPOSED_SHA256:
        raise ValueError("The complete V34 composition differs from its admitted reducer closure")
    for path, raw in composed:
        if path in captured and captured[path] != raw:
            raise ValueError("A composed source changed before compilation")
        captured[path] = raw
    report = {
        "schema": "trnm.hia.generation-streaming-bulk-fold-static.v34",
        "status": "RUNNING", "backend": backend, "public": PUBLIC,
        "original_sources_modified": False, "imported_reducers_modified": False,
        "same_owner_overlap_qualified": False, "native_consumer_integrated": False,
        "public_node_qualified": False, "production_activation": False,
    }
    try:
        raw_path, final_path = output / "fold-raw.o", output / "fold.o"
        receipt, core = toolchain.build_native(root / SOURCE, raw_path, kind="object",
                                               byte_exports=("f0",), backend=backend, **kwargs)
        migration = receipt["chain_migration"]
        if (migration["composed_source_sha256"] != COMPOSED_SHA256
                or migration["core_sha256"] != CORE_SHA256):
            raise ValueError("The actual V34 native build changed its admitted composition or Core")
        exports = public_symbols(raw_path)
        if "f0" not in exports:
            raise ValueError("V34 omitted its synchronous byte entry")
        command = ["objcopy", "--redefine-sym=f0=" + PUBLIC]
        command += ["--localize-symbol=" + name for name in exports if name != "f0"]
        command += [str(raw_path), str(final_path)]
        run(command)
        if public_symbols(final_path) != [PUBLIC]:
            raise ValueError("The V34 static object exposed an unexpected symbol")
        archive = output / "libtrnm_generation_bulk_fold_v34.a"
        archive_command = ["ar", "rcsD", str(archive), str(final_path)]
        run(archive_command)
        if run(["ar", "t", str(archive)]).decode().splitlines() != ["fold.o"]:
            raise ValueError("The V34 archive member roster differs")
        if run(["ar", "p", str(archive), "fold.o"]) != ordinary(final_path):
            raise ValueError("The V34 archive member differs from the admitted object")
        for path, raw in captured.items():
            if ordinary(path) != raw:
                raise ValueError("A captured V34 source changed during emission")
        report.update(
            status="NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED",
            compiler_receipt=receipt, emitted=core,
            raw_sha256=sha(ordinary(raw_path)), object_sha256=sha(ordinary(final_path)),
            archive_sha256=sha(ordinary(archive)),
            normalization_argv=command, archive_argv=archive_command,
            source_sha256={path.relative_to(root).as_posix(): sha(raw)
                           for path, raw in captured.items()},
            original_fold={"path": ORIGINAL, "sha256": sha(captured[root / ORIGINAL]),
                           "entry": "trnm_g32_fold_step"},
            sqlite_objects_in_archive=0,
        )
        return report
    except BaseException as error:
        report.update(status="FAIL", failure=repr(error))
        raise
    finally:
        (output / "v34-native-build.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--compiler-sha256")
    args = parser.parse_args()
    report = build(args.repository_root, args.output, args.backend, args.compiler, args.compiler_sha256)
    print(json.dumps({key: report[key] for key in ("schema", "status", "backend", "public",
        "object_sha256", "archive_sha256", "native_consumer_integrated", "production_activation")},
        sort_keys=True))


if __name__ == "__main__":
    main()
