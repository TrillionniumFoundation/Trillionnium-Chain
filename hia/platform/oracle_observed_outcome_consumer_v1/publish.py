"""Publish source-bound HIA result classification for the ordinary Oracle report."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
import subprocess
import tempfile

from hia.platform.oracle_observed_outcome_callable_v1 import static_build as native
from hia.platform.oracle_id_consumer_v1 import publish as retained_id

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/oracle_observed_outcome_consumer_v1/"
CRATE = "trillionnium/crates/trnm-oracle/"
LOADER = CRATE + "observed_outcome_build.rs"
CALLER = CRATE + "src/lib.rs"
ADAPTER = CRATE + "src/observed_outcome_hia.rs"
NATIVE = CRATE + "native/"
MANIFEST = "oracle_observed_outcome_selfhost.manifest"
HEX = "oracle_observed_outcome_selfhost.hex"
OUTPUTS = (MANIFEST, HEX)
COMPILER = {"bytes": 673903, "sha256": native.COMPILER_SHA256}
ARCHIVE = {'bytes': 3896, 'sha256': 'd98cf1a8fb2f9b30a941e8af57c67b91ca9699189f3b5a3767351b63ec5b17c3'}
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
ORIGINAL_CRATE = {"bytes": 137263, "sha256": "44a3913d7cbf682912147ef41e7f8be53e6130c1219a65ff9e1440ac697621ad"}
ADAPTER_SHA256 = "defeb4a729f09529a2a4c585cc7be1a828bbab949773c0b2a7d4219ec033af80"
SOURCES = (
    "config/hia-migration-additions-v2.json",
    "hia/components.json",
    "hia/platform/oracle_deviation_callable_v1/CONTRACT.md",
    "hia/platform/oracle_deviation_callable_v1/entry.hepta",
    "hia/platform/oracle_deviation_callable_v1/static_build.py",
    "hia/platform/oracle_deviation_consumer_v1/CONTRACT.md",
    "hia/platform/oracle_deviation_consumer_v1/publish.py",
    "hia/platform/oracle_deviation_consumer_v1/qualify.py",
    "hia/platform/oracle_id_callable_v1/static_build.py",
    "hia/platform/oracle_id_consumer_v1/publish.py",
    "hia/platform/oracle_id_consumer_v1/qualify.py",
    "hia/platform/oracle_observed_outcome_callable_v1/CONTRACT.md",
    "hia/platform/oracle_observed_outcome_callable_v1/entry.hepta",
    "hia/platform/oracle_observed_outcome_callable_v1/static_build.py",
    "hia/platform/oracle_observed_outcome_consumer_v1/CONTRACT.md",
    "hia/platform/oracle_observed_outcome_consumer_v1/publish.py",
    "hia/platform/oracle_observed_outcome_consumer_v1/qualify.py",
    "hia/platform/oracle_policy_callable_v1/static_build.py",
    "hia/platform/oracle_policy_consumer_v1/publish.py",
    "hia/platform/oracle_policy_consumer_v1/qualify.py",
    "hia/platform/oracle_snapshot_guards_callable_v1/static_build.py",
    "hia/platform/oracle_snapshot_guards_consumer_v1/publish.py",
    "hia/platform/oracle_snapshot_guards_consumer_v1/qualify.py",
    "hia/tests/rust_oracle_deviation_callable.rs",
    "hia/tests/rust_oracle_observed_outcome_callable.rs",
    "hia/tests/test_migration_external_oracle_deviation_witness_paths.py",
    "hia/tests/test_migration_external_oracle_observed_outcome_witness_paths.py",
    "hia/tests/test_oracle_deviation_callable.py",
    "hia/tests/test_oracle_deviation_consumer.py",
    "hia/tests/test_oracle_observed_outcome_callable.py",
    "hia/tests/test_oracle_observed_outcome_consumer.py",
    "hia/toolchain.lock.json",
    "hia/tools/check_migration.py",
    "hia/tools/toolchain.py",
    "rust-toolchain.toml",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-oracle/Cargo.toml",
    "trillionnium/crates/trnm-oracle/build.rs",
    "trillionnium/crates/trnm-oracle/deviation_build.rs",
    "trillionnium/crates/trnm-oracle/observed_outcome_build.rs",
    "trillionnium/crates/trnm-oracle/policy_build.rs",
    "trillionnium/crates/trnm-oracle/snapshot_build.rs",
    "trillionnium/crates/trnm-oracle/src/deviation_hia.rs",
    "trillionnium/crates/trnm-oracle/src/id_hia.rs",
    "trillionnium/crates/trnm-oracle/src/lib.rs",
    "trillionnium/crates/trnm-oracle/src/observed_outcome_hia.rs",
    "trillionnium/crates/trnm-oracle/src/observed_outcome_reference_method.rs",
    "trillionnium/crates/trnm-oracle/src/observed_outcome_reference_result.rs",
    "trillionnium/crates/trnm-oracle/src/policy_hia.rs",
    "trillionnium/crates/trnm-oracle/src/snapshot_hia.rs",
)


def require(ok, message):
    if not ok:
        raise ValueError("Oracle observed outcome publication: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def relative(name):
    require(type(name) is str and name and PurePosixPath(name).as_posix() == name
            and not PurePosixPath(name).is_absolute() and ".." not in name.split("/")
            and not any(char in name for char in "\\\r\n\0 \t"), "noncanonical relative input")
    return name


def file_state(info):
    return tuple(getattr(info, key) for key in ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid",
                                               "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def read_file(path, limit=16 << 20):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "noncanonical or linked input")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
            "bounded single regular file required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "input changed before read")
        raw = stream.read(limit + 1)
        require(len(raw) == before.st_size and len(raw) <= limit, "input extent changed")
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "input changed during read")
    require(file_state(path.lstat()) == file_state(before), "input path changed during read")
    return raw


def loader_sources(raw):
    matches = re.findall(rb"\bconst\s+SOURCES\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];", raw, re.S)
    require(len(matches) == 1, "one literal loader source roster required")
    text = matches[0].decode("utf-8")
    require(re.fullmatch(r'(?:\s*"[a-zA-Z0-9_./-]+"\s*,)*\s*', text) is not None,
            "loader source roster contains nonliteral tokens")
    names = tuple(relative(name) for name in re.findall(r'"([^"]+)"', text))
    require(names == SOURCES and len(names) == 51, "exact sorted 51-input loader roster required")
    require(not set(names).intersection(NATIVE + name for name in OUTPUTS), "publication cannot bind itself")
    return names


REFERENCE_SOURCES = {
    "trillionnium/crates/trnm-oracle/src/observed_outcome_reference_result.rs": {
        "bytes": 2022,
        "sha256": "da8743f66e033d615adc774b84cb8c73f09aa5a08e46410d165715cf4032c7c5"
    },
    "trillionnium/crates/trnm-oracle/src/observed_outcome_reference_method.rs": {
        "bytes": 2634,
        "sha256": "75a68a4012cd82fb0907f2915ea481bd5a2bc9bc899ad583f73ca5c2a239bac9"
    }
}


def source_names(root=ROOT):
    root = Path(root)
    names = loader_sources(read_file(root / LOADER))
    require(set(native.source_map(root)) <= set(names), "retained callable input was omitted")
    caller_contract(read_file(root / CALLER))
    require(identity(read_file(root / ADAPTER))["sha256"] == ADAPTER_SHA256,
            "reviewed ordinary Oracle adapter changed")
    for name, expected in REFERENCE_SOURCES.items():
        require(identity(read_file(root / name)) == expected,
                "unchanged complete original observed reference required: " + name)
    return names


def caller_contract(raw):
    """Retain the whole original crate through all exact selection inverses."""
    require(raw.count(b"mod observed_outcome_hia;") == 1, "one ordinary native deviation module required")
    return retained_id.caller_contract(raw)


def capture(root, names):
    return {name: identity(read_file(Path(root) / relative(name))) for name in names}


def source_modes(root, names):
    modes = {name: stat.S_IMODE((Path(root) / name).lstat().st_mode) for name in names}
    require(set(modes.values()) <= {0o644, 0o755}, "source mode is not a Git regular-file mode")
    return modes


def archive_member(raw):
    return native.archive_object(raw)


def inspect_archive(raw):
    require(identity(raw) == ARCHIVE, "qualified native archive bytes differ")
    obj = archive_member(raw)
    code = native.elf_object(obj, native.SYMBOL)
    return {"archive": identity(raw), "object": identity(obj), "text": identity(code),
            "symbol": native.SYMBOL, "member": native.MEMBER, "undefined_imports": [], "relocations": 0}


def manifest_bytes(sources, archive):
    require(tuple(sources) == SOURCES, "manifest source roster or order differs")
    for value in sources.values():
        require(set(value) == {"bytes", "sha256"} and type(value["bytes"]) is int
                and 0 <= value["bytes"] <= 16 << 20
                and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None,
                "manifest source identity is malformed")
    observed = inspect_archive(archive)["archive"]
    rows = ["trnm-oracle-observed-outcome-selfhost-v1", "compiler " + COMPILER["sha256"],
            f"archive {observed['bytes']} {observed['sha256']}"]
    rows.extend(f"source {value['bytes']} {value['sha256']} {name}" for name, value in sources.items())
    return ("\n".join(rows) + "\n").encode()


def verify_existing(root=ROOT):
    root = Path(root); names = source_names(root)
    sources = capture(root, names); modes = source_modes(root, names)
    raw = read_file(root / NATIVE / HEX)
    require(len(raw) == ARCHIVE["bytes"] * 2 and re.fullmatch(rb"[0-9a-f]+", raw) is not None,
            "noncanonical archive hex")
    archive = bytes.fromhex(raw.decode("ascii"))
    require(read_file(root / NATIVE / MANIFEST) == manifest_bytes(sources, archive),
            "published source/archive manifest differs")
    require(capture(root, names) == sources and source_modes(root, names) == modes,
            "source changed during publication readback")
    return {"sources": sources, "source_modes": modes, "native": inspect_archive(archive),
            "outputs": {NATIVE + name: identity(read_file(root / NATIVE / name)) for name in OUTPUTS}}


def previous_files(root, names):
    result = {}
    for name in names:
        path = Path(root) / relative(name)
        if path.exists() or path.is_symlink():
            raw = read_file(path)
            require(stat.S_IMODE(path.lstat().st_mode) == 0o644,
                    "publication output mode must be 0644")
            result[name] = raw
        else:
            result[name] = None
    return result


def install_files(root, files, baseline, validate):
    require(set(files) == set(baseline) == {NATIVE + name for name in OUTPUTS},
            "publication output roster differs")
    require(callable(validate), "transactional publication validator required")
    root = Path(root)
    require(root.resolve(strict=True) == root and root.is_dir(), "canonical repository root required")
    crate = root / CRATE
    require(crate.resolve(strict=True) == crate and crate.is_dir(), "canonical existing crate required")
    parent = root / NATIVE
    staged, staged_states, installed, created_parent, succeeded = {}, {}, {}, None, False
    primary_error, cleanup_notes = None, []

    def observe(name):
        path = root / name
        if not path.exists() and not path.is_symlink():
            return None, None
        state = file_state(path.lstat())
        raw = previous_files(root, [name])[name]
        require(file_state(path.lstat()) == state, "publication changed during ownership capture")
        return raw, state

    def discard_temporary(path, raw, owner):
        try:
            if not path.exists() and not path.is_symlink():
                return
            require(owner is not None, "temporary publication owner was not captured")
            require(file_state(path.lstat()) == owner and read_file(path) == raw
                    and file_state(path.lstat()) == owner, "temporary publication ownership changed")
            path.unlink()
        except BaseException as cleanup_error:
            cleanup_notes.append("temporary cleanup refused for " + str(path) + ": " + repr(cleanup_error))

    try:
        baseline_states = {name: observe(name) for name in files}
        require({name: value[0] for name, value in baseline_states.items()} == baseline,
                "publication changed before installation")
        if not parent.exists() and not parent.is_symlink():
            parent.mkdir(mode=0o755)
            parent.chmod(0o755)
            observed = parent.lstat()
            created_parent = (observed.st_dev, observed.st_ino)
        require(parent.resolve(strict=True) == parent and parent.is_dir(),
                "noncanonical publication parent")
        for name, raw in files.items():
            path = root / name
            require(path.parent == parent, "publication leaves its declared native directory")
            descriptor, temporary = tempfile.mkstemp(prefix=".oracle-deviation-", dir=parent)
            staged[name] = Path(temporary)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
                prepared_state = file_state(os.fstat(stream.fileno()))
            require(read_file(staged[name]) == raw and file_state(staged[name].lstat()) == prepared_state,
                    "staged publication ownership changed")
            staged_states[name] = prepared_state
        require({name: observe(name) for name in files} == baseline_states,
                "publication changed while staging")
        for name in files:
            require(observe(name) == baseline_states[name],
                    "publication changed during installation")
            require(read_file(staged[name]) == files[name]
                    and file_state(staged[name].lstat()) == staged_states[name],
                    "staged publication ownership changed")
            os.replace(staged[name], root / name)
            installed[name] = None
            observed = observe(name)
            require(observed[0] == files[name] and observed[1][:-1] == staged_states[name][:-1],
                    "installed publication ownership differs")
            installed[name] = observed
        require(all(observe(name) == state for name, state in installed.items()),
                "installed publication readback differs")
        require(validate() is True, "complete transactional publication validation refused")
        require(all(observe(name) == state for name, state in installed.items()),
                "publication changed during complete validation")
        succeeded = True
    except BaseException as error:
        primary_error = error
        conflicts = []
        for name in reversed(installed):
            path = root / name
            try:
                if installed[name] is None or observe(name) != installed[name]:
                    conflicts.append(name)
                    continue
                if baseline[name] is None:
                    path.unlink()
                else:
                    descriptor, temporary = tempfile.mkstemp(
                        prefix=".oracle-deviation-rollback-", dir=parent)
                    temporary = Path(temporary)
                    temporary_state = None
                    try:
                        with os.fdopen(descriptor, "wb") as stream:
                            stream.write(baseline[name]); stream.flush()
                            os.fchmod(stream.fileno(), 0o644); os.fsync(stream.fileno())
                            prepared_state = file_state(os.fstat(stream.fileno()))
                        require(read_file(temporary) == baseline[name]
                                and file_state(temporary.lstat()) == prepared_state,
                                "rollback temporary publication ownership changed")
                        temporary_state = prepared_state
                        if observe(name) != installed[name]:
                            conflicts.append(name)
                            continue
                        require(read_file(temporary) == baseline[name]
                                and file_state(temporary.lstat()) == temporary_state,
                                "rollback temporary publication ownership changed")
                        os.replace(temporary, path)
                        restored = observe(name)
                        require(restored[0] == baseline[name] and restored[1][:-1] == temporary_state[:-1],
                                "restored publication ownership differs")
                    finally:
                        discard_temporary(temporary, baseline[name], temporary_state)
            except BaseException as rollback_error:
                error.add_note("deviation rollback refused for " + name + ": " + repr(rollback_error))
        if conflicts:
            error.add_note("refusing rollback over concurrent publication change: " + ", ".join(conflicts))
        raise
    finally:
        for name, path in staged.items():
            discard_temporary(path, files[name], staged_states.get(name))
        try:
            if not succeeded and created_parent is not None and parent.exists() and not parent.is_symlink():
                observed = parent.lstat()
                if ((observed.st_dev, observed.st_ino) == created_parent and parent.is_dir()
                        and not any(parent.iterdir())):
                    parent.rmdir()
        except BaseException as cleanup_error:
            cleanup_notes.append("publication directory cleanup refused: " + repr(cleanup_error))
        if cleanup_notes:
            if primary_error is None:
                raise ValueError("publication temporary cleanup refused: " + "; ".join(cleanup_notes))
            for note in cleanup_notes:
                primary_error.add_note(note)


def toolchain_identity():
    root = Path(os.environ["HIA_TOOLCHAIN_ROOT"]).absolute()
    require(root.resolve(strict=True) == root, "canonical pinned toolchain root required")
    head = subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "--no-replace-objects", "-C", str(root), "status", "--porcelain=v1", "--untracked-files=no"])
    require(head == TOOLCHAIN and not dirty, "clean pinned f33d toolchain required")
    return {"path": str(root), "commit": head, "tracked_clean": True}


def build(output, compiler=None, *, install=False):
    out = Path(output).absolute()
    require(out.resolve() == out and not out.exists() and not out.is_symlink()
            and not out.is_relative_to(ROOT), "fresh canonical external publication output required")
    out.mkdir(parents=True)
    result = {"schema": "trnm.oracle-observed-outcome-consumer.publication.v1", "status": "FAIL",
              "profile": "selfhost", "installed": False, "ordinary_oracle_selected": False,
              "whole_oracle_qualified": False, "production_activation": False}
    try:
        require(platform.system() == "Linux" and platform.machine() == "x86_64", "native Linux x86_64 producer required")
        require(native.ROOT == ROOT, "callable producer belongs to another checkout")
        preflight = subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT,
                                   capture_output=True, timeout=120)
        for label in ("stdout", "stderr"):
            (out / ("preflight." + label + ".raw")).write_bytes(getattr(preflight, label))
        result["preflight"] = {"returncode": preflight.returncode}
        require(preflight.returncode == 0, "project preflight refused")
        names = source_names(); sources = capture(ROOT, names); modes = source_modes(ROOT, names)
        result.update(source_before=sources, source_modes_before=modes)
        compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).absolute()
        compiler_raw = read_file(compiler)
        require(identity(compiler_raw) == COMPILER, "sealed native compiler identity differs")
        toolchain = toolchain_identity()
        result.update(compiler={"path": str(compiler), **COMPILER}, toolchain=toolchain)
        baseline = previous_files(ROOT, (NATIVE + name for name in OUTPUTS))
        built = native.build(out / "native", compiler=compiler, root=ROOT)
        require(built["status"] == "PASS_STATIC_BUILD" and built["original_declarations"] == native.ORIGINAL_DECLARATIONS
                and built["ordinary_oracle_selected"] is False, "retained callable emission differs")
        require(built["source_map"] == {name: sources[name] for name in native.ROSTER}, "callable source interval differs")
        archive = read_file(out / "native" / native.ARCHIVE)
        result["native"] = inspect_archive(archive)
        files = {NATIVE + MANIFEST: manifest_bytes(sources, archive), NATIVE + HEX: archive.hex().encode()}
        publication = out / "publication"; publication.mkdir()
        for name, raw in files.items():
            path = publication / Path(name).name; path.write_bytes(raw); path.chmod(0o644)
            require(read_file(path) == raw, "generated publication readback differs")
        result["original_builder_receipt"] = {"path": "native/result.json", **identity(read_file(out / "native/result.json"))}
        require(read_file(compiler) == compiler_raw and toolchain_identity() == toolchain, "compiler/toolchain interval changed")
        result.update(source_after=capture(ROOT, names), source_modes_after=source_modes(ROOT, names))
        require(result["source_after"] == sources and result["source_modes_after"] == modes, "source interval changed during emission")
        if install:
            def validate_installed():
                observed = verify_existing()
                require(observed["sources"] == sources and observed["source_modes"] == modes,
                        "installed source binding or modes differ")
                return True
            install_files(ROOT, files, baseline, validate_installed)
            result["installed"] = True
        result.update(status="EMITTED_AND_VALIDATED_ORACLE_OBSERVED_OUTCOME_ARCHIVE", outputs={name: identity(raw) for name, raw in files.items()})
        return result
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "notes": list(getattr(error, "__notes__", ()))}
        raise
    finally:
        (out / "result.json").write_bytes(encoded(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.output, args.compiler, install=args.install)
    print(json.dumps({"status": result["status"], "installed": result["installed"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
