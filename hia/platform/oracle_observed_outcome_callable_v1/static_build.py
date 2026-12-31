"""Build the source-bound pure HIA Oracle observed result classifier."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/oracle_observed_outcome_callable_v1/"
SOURCE = PREFIX + "entry.hepta"
ORIGINAL = "trillionnium/crates/trnm-oracle/src/lib.rs"
ORIGINAL_DECLARATIONS = {'bytes': 6019, 'sha256': 'b9a1ccfa16673b1f311deabff6ba60cea92299ba379c7302b639bb56b2ca6159'}
SYMBOL = "trnm_oracle_observed_outcome_v1"
ARCHIVE = "libtrnm_oracle_observed_outcome_hia.a"
MEMBER = "oracle_observed_outcome.o"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
PINS = {
    "hia/platform/oracle_observed_outcome_callable_v1/entry.hepta": "c7b4e19fe666270938400b255c5c22740ec3fb18e300292fd63fc96a557146ba",
    "hia/tools/toolchain.py": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    "hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
    "hia/tests/rust_oracle_observed_outcome_callable.rs": "42db1307960283be1e79767ad51c127d99e04d3d8de2181570b5729533bf004d"
}
INCLUDES = []
FUNCTIONS = (SYMBOL,)
RUST_WITNESSES = tuple('trillionnium/crates/trnm-oracle/' + name for name in (
    "Cargo.toml", "build.rs", "observed_outcome_build.rs", "src/observed_outcome_hia.rs", "src/lib.rs"))
ROSTER = (
    "config/hia-migration-additions-v2.json",
    "hia/components.json",
    "hia/platform/oracle_id_callable_v1/static_build.py",
    "hia/platform/oracle_observed_outcome_callable_v1/CONTRACT.md",
    "hia/platform/oracle_observed_outcome_callable_v1/entry.hepta",
    "hia/platform/oracle_observed_outcome_callable_v1/static_build.py",
    "hia/tests/rust_oracle_observed_outcome_callable.rs",
    "hia/tests/test_migration_external_oracle_observed_outcome_witness_paths.py",
    "hia/tests/test_oracle_observed_outcome_callable.py",
    "hia/toolchain.lock.json",
    "hia/tools/check_migration.py",
    "hia/tools/toolchain.py",
    "rust-toolchain.toml",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-oracle/Cargo.toml",
    "trillionnium/crates/trnm-oracle/build.rs",
    "trillionnium/crates/trnm-oracle/observed_outcome_build.rs",
    "trillionnium/crates/trnm-oracle/src/lib.rs",
    "trillionnium/crates/trnm-oracle/src/observed_outcome_hia.rs",
)

OBJECT_IDENTITY = {'bytes': 3640, 'sha256': 'd795ec104c15311b9d67b89e9a11082af363f71e28669dad5fafa40d30c108e7'}
CODE_IDENTITY = {'bytes': 2957, 'sha256': '3154cd1c5d1295bdb2a923df6056bdd219977a276b13f60f1271847964400b4b'}


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, *, unique=True):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "noncanonical source path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and (not unique or before.st_nlink == 1),
            "source must be a single regular file")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, field) == getattr(after, field) for field in fields),
            "source changed while reading")
    return raw


def original_declarations(root=ROOT):
    """Verify full retained method, typed errors, counters and cardinality helper."""
    raw = read(Path(root) / ORIGINAL)
    selectors = ((b'(?ms)^#\\[cfg\\(not\\(oracle_observed_outcome_hia\\)\\)\\]\\n(pub fn validate_snapshot_observed\\(.*?^}\\n)', {'bytes': 2543, 'sha256': '79f1e582949b08139d5e5f51ae8ad92c866e110d7018561ed3168ab8fe85670d'}), (b'(?ms)^#\\[derive\\(Debug, Error, Clone, PartialEq, Eq\\)\\]\\npub enum OracleError \\{.*?^}\\n', {'bytes': 2864, 'sha256': '72f68be26390b08991064675365a4bcdadf77aa38e05ccfa8f9fca94d2708dcd'}), (b'(?ms)^#\\[derive\\(Debug, Clone, PartialEq, Eq, Serialize, Deserialize\\)\\]\\n#\\[serde\\(deny_unknown_fields\\)\\]\\npub struct OracleValidationObservation \\{.*?^}\\n', {'bytes': 265, 'sha256': '0fb9fa1e85574276cdd6ca092219a45fda5e5f15cfc81a0d5c3cb22d51ee0c89'}), (b'(?ms)^fn canonical_source_cardinality\\(.*?^}\\n', {'bytes': 344, 'sha256': '00eb9f32a694853d1b8e249b200c9f13d9a8d1852dabc739223e31e8e542e95d'}))
    parts = []
    for pattern, expected in selectors:
        matches = re.findall(pattern, raw)
        require(len(matches) == 1 and identity(matches[0]) == expected,
                "unchanged original observed declaration required")
        parts.append(matches[0])
    require(identity(b"\n".join(parts)) == ORIGINAL_DECLARATIONS,
            "complete retained observed declarations changed")
    return dict(ORIGINAL_DECLARATIONS)

def registered_owner(root):
    extra = json.loads(read(Path(root) / "config/hia-migration-additions-v2.json"))
    rows = [row for row in extra["native_foundations"]
            if row["id"] == "oracle/observed-outcome-callable-v1"]
    require(len(rows) == 1 and rows[0]["sources"] == [SOURCE]
            and rows[0]["node_integration_complete"] is False
            and rows[0]["retirement_accepted"] is False
            and extra["whole_chain_native"] is False and extra["production_activation"] is False,
            "deviation migration owner or completion flags differ")
    spec = importlib.util.spec_from_file_location(
        "deviation_migration_owner", Path(root) / "hia/tools/check_migration.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    expected = frozenset(RUST_WITNESSES)
    require(module.external_test_witnesses(rows) == expected,
            "exact deviation Rust caller witnesses differ")
    return rows[0]


def source_map(root=ROOT):
    require(all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in PINS.values()),
            "Oracle observed outcome immutable callable pins are malformed")
    root = Path(root)
    sources = {name: identity(read(root / name)) for name in ROSTER}
    for name, digest in PINS.items():
        require(sources[name]["sha256"] == digest, "retained Oracle observed outcome input changed: " + name)
    components = json.loads(read(root / "hia/components.json"))
    require(set(components) == {"schema", "includes"} and
            components["schema"] == "trnm.hia.component-includes.v1",
            "Oracle observed outcome component schema changed")
    require(components["includes"].get(SOURCE.removeprefix("hia/")) == INCLUDES,
            "Oracle observed outcome include roster changed")
    original_declarations(root)
    registered_owner(root)
    return sources


from hia.platform.oracle_id_callable_v1.static_build import elf_object


def archive_object(raw):
    """Read the actual GNU archive independently of ar's member listings."""
    require(raw.startswith(b"!<arch>\n"), "Oracle observed outcome archive magic differs")
    offset, members, strings, index = 8, [], None, None
    while offset < len(raw):
        start = offset
        require(offset + 60 <= len(raw), "truncated Oracle observed outcome archive header")
        header = raw[offset:offset + 60]
        require(header[58:] == b"`\n", "Oracle observed outcome archive header differs")
        size_text = header[48:58].strip()
        require(size_text.isdigit(), "invalid Oracle observed outcome archive member size")
        size = int(size_text)
        offset += 60
        require(offset + size <= len(raw), "truncated Oracle observed outcome archive member")
        payload = raw[offset:offset + size]
        offset += size
        if size & 1:
            require(raw[offset:offset + 1] == b"\n", "invalid Oracle observed outcome archive padding")
            offset += 1
        name = header[:16].rstrip()
        if name == b"/":
            require(index is None and not members, "ambiguous Oracle observed outcome archive symbol index")
            index = payload
        elif name == b"//":
            require(strings is None and not members, "ambiguous Oracle observed outcome archive names")
            strings = payload
        else:
            if name.startswith(b"/"):
                require(name[1:].isdigit() and strings is not None,
                        "invalid Oracle observed outcome archive name reference")
                at = int(name[1:])
                require(at < len(strings), "invalid Oracle observed outcome archive name offset")
                end = strings.find(b"/\n", at)
                require(end >= at, "unterminated Oracle observed outcome archive name")
                name = strings[at:end]
            else:
                require(name.endswith(b"/"), "invalid Oracle observed outcome archive short name")
                name = name[:-1]
            members.append((name, start, payload))
    require(offset == len(raw) and len(members) == 1 and members[0][0] == MEMBER.encode(),
            "Oracle observed outcome archive member roster differs")
    require(index is not None and len(index) >= 8, "Oracle observed outcome archive has no symbol index")
    count, member_offset = struct.unpack_from(">II", index)
    expected_index = struct.pack(">II", 1, members[0][1]) + SYMBOL.encode() + b"\0"
    if len(expected_index) & 1:
        expected_index += b"\0"  # GNU ar includes the symbol-table alignment byte.
    require(count == 1 and member_offset == members[0][1] and index == expected_index,
            "Oracle observed outcome archive symbol index differs")
    elf_object(members[0][2], SYMBOL)
    return members[0][2]


def put(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    require(read(Path(path)) == raw, "Oracle observed outcome publication readback differs")


def build(output, *, compiler=None, root=ROOT):
    root = Path(root)
    output = Path(output).absolute()
    require(output.resolve() == output and not output.is_relative_to(root), "fresh external output required")
    require(not output.exists() and not output.is_symlink(), "Oracle observed outcome output already exists")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=root, check=True)
    before = source_map(root)
    compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    compiler_raw = read(compiler)
    require(identity(compiler_raw) == {"bytes": 673903, "sha256": COMPILER_SHA256}, "Oracle observed outcome compiler pin differs")
    tools = {name: Path(subprocess.check_output(["which", name], text=True).strip()).resolve(strict=True)
             for name in ("ar",)}
    tool_pins = {name: identity(read(path, unique=False)) for name, path in tools.items()}
    output.mkdir(parents=True, mode=0o700)
    commands = []
    def run(argv):
        argv = [str(item) for item in argv]
        result = subprocess.run(argv, cwd=root, capture_output=True, timeout=60,
                                env=dict(os.environ, LC_ALL="C"))
        index = len(commands)
        put(output / f"command-{index}.stdout", result.stdout)
        put(output / f"command-{index}.stderr", result.stderr)
        commands.append({"argv": argv, "returncode": result.returncode,
                         "stdout": identity(result.stdout), "stderr": identity(result.stderr)})
        require(result.returncode == 0, "Oracle observed outcome archive tool failed")
        return result.stdout
    spec = importlib.util.spec_from_file_location("oracle_observed_outcome_callable_toolchain", root / "hia/tools/toolchain.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    renamed = output / MEMBER
    emission, core = module.build_native(root / SOURCE, renamed, kind="object",
                                         backend="selfhost", compiler=compiler, compiler_sha256=COMPILER_SHA256)
    claims = emission["claims"]
    require(claims["self_hosted"] and not claims["fallback_used"] and not claims["python_emitter_used"]
            and not claims["external_linker_used"], "Oracle observed outcome object requires actual selfhost emission")
    require(tuple(function["name"] for function in core["functions"]) == FUNCTIONS, "Oracle observed outcome HIA function roster differs")
    expected_inputs = {"components.json", *(name.removeprefix("hia/") for name in PINS if name.endswith(".hepta"))}
    actual_inputs = emission["chain_migration"]["inputs"]
    require({row["path"] for row in actual_inputs} == expected_inputs and len(actual_inputs) == len(expected_inputs),
            "Oracle observed outcome emission source closure differs")
    for row in actual_inputs:
        require(before["hia/" + row["path"]]["sha256"] == row["sha256"], "Oracle observed outcome emission source digest differs")
    require(identity(read(renamed)) == OBJECT_IDENTITY,
            "qualified deviation object bytes differ")
    code = elf_object(read(renamed), SYMBOL)
    require(identity(code) == CODE_IDENTITY,
            "qualified deviation instruction bytes differ")
    archive = output / ARCHIVE
    run([tools["ar"], "crsD", archive, renamed])
    require(run([tools["ar"], "t", archive]) == (MEMBER + "\n").encode(), "Oracle observed outcome archive member roster differs")
    require(run([tools["ar"], "p", archive, MEMBER]) == read(renamed), "Oracle observed outcome archive member bytes differ")
    require(identity(read(archive)) == {'bytes': 3896, 'sha256': 'd98cf1a8fb2f9b30a941e8af57c67b91ca9699189f3b5a3767351b63ec5b17c3'},
            "qualified deviation archive bytes differ")
    require(archive_object(read(archive)) == read(renamed), "independent Oracle observed outcome archive bytes differ")
    require(before == source_map(root) and compiler_raw == read(compiler), "Oracle observed outcome source or compiler changed during build")
    require(tool_pins == {name: identity(read(path, unique=False)) for name, path in tools.items()},
            "Oracle observed outcome archive tool changed during build")
    result = {"schema": "trnm.oracle-observed-outcome-callable.v1", "status": "PASS_STATIC_BUILD",
              "target": "x86_64-unknown-linux-gnu", "compiler": identity(compiler_raw),
              "source_map": before, "original_declarations": original_declarations(root),
              "archive": {"name": ARCHIVE, **identity(read(archive))},
              "object": {"name": MEMBER, **identity(read(renamed))}, "code": identity(code),
              "public_symbols": [SYMBOL], "members": [MEMBER], "tools": tool_pins,
              "emission": emission, "commands": commands, "ordinary_oracle_selected": False,
              "whole_oracle_qualified": False, "production_activation": False}
    put(output / "result.json", (json.dumps(result, sort_keys=True, indent=2) + "\n").encode())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    result = build(args.output, compiler=args.compiler)
    print(json.dumps({"status": result["status"], "archive": result["archive"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
