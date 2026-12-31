"""Publish a source-bound, selfhost HIA Oracle signed deviation callable archive."""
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
PREFIX = "hia/platform/oracle_deviation_callable_v1/"
SOURCE = PREFIX + "entry.hepta"
ORIGINAL = "trillionnium/crates/trnm-oracle/src/lib.rs"
ORIGINAL_DECLARATIONS = {"bytes": 670, "sha256": "fd9fb168b9c4270c703dbbe9e9166b37475f9b9f6010d564ceb526d493aa58d3"}
SYMBOL = "trnm_oracle_deviation_v1"
ARCHIVE = "libtrnm_oracle_deviation_hia.a"
MEMBER = "oracle_deviation.o"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
PINS = {
    SOURCE: "bc190b3d2d18232acccf8942c04f48bf353ec6d1a6ffcc0b1c00bf2e413de2fd",
    "hia/components.json": "855b64538907ec0eaea20d8edc5ac80b03956a1e5c65e3298d15f7a6cbfd6a35",
    "hia/platform/oracle_id_callable_v1/static_build.py": "33c57405d8071c8ae9c4ee7f0e2ee9632266a61983c0eb966522d61d1c582f4c",
    "hia/tools/toolchain.py": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    "hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
    "hia/tests/rust_oracle_deviation_callable.rs": "e4a2108c4a341887b11dd28a2c012665b73b6f25b97e73d3cc17778a2bccb340",
    "config/hia-migration-additions-v2.json": "ee39fb258443e0af8a4c5c8e32e48664c6bc2a9a98a18674a890adf271f07c9a",
    "hia/tools/check_migration.py": "3417c0d6249f7a63b9c63a2afdac9ea5bd37c16d8bf0920d2a32bc6ba737bf7a",
    "hia/tests/test_migration_external_oracle_deviation_witness_paths.py": "fa368b97b0be2c184259b0b913f8c5702bcd9e7cbb1075b983351ecdfb504548",
}
INCLUDES = []
FUNCTIONS = (SYMBOL,)
RUST_WITNESSES = tuple("trillionnium/crates/trnm-oracle/" + name for name in (
    "Cargo.toml", "build.rs", "deviation_build.rs", "src/deviation_hia.rs", "src/lib.rs"))
ROSTER = tuple(sorted({
    *PINS, *RUST_WITNESSES, "rust-toolchain.toml", "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    PREFIX + "static_build.py", PREFIX + "CONTRACT.md", "hia/tests/test_oracle_deviation_callable.py",
}))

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
    """Bind only the retained Rust declarations, excluding selection attributes."""
    raw = read(Path(root) / ORIGINAL)
    selectors = (
        (rb"(?m)^const MAX_DEVIATION_BPS_CAP: u32 = [^\n]+\n",
         {"bytes": 43, "sha256": "d0e27247ea4fef74860f097e05239b74823b3b34f213c429c28cb40c7afb5d67"}),
        (rb"(?ms)^fn deviation_reaches_boundary\(.*?^}\n",
         {"bytes": 198, "sha256": "7890a391d6ded50fdd89f03c59f835d398c8ad7eca34ed7b170377442af9c5f1"}),
        (rb"(?ms)^fn deviation_bps\(.*?^}\n",
         {"bytes": 428, "sha256": "dac9d28b496a282b736af9e5774b86d6f28ede583144b73cc45321fe31536c23"}),
    )
    parts = []
    for pattern, expected in selectors:
        matches = re.findall(pattern, raw)
        require(len(matches) == 1 and identity(matches[0]) == expected,
                "unchanged original deviation declaration required")
        parts.append(matches[0])
    require(identity(parts[0] + parts[1] + b"\n" + parts[2]) == ORIGINAL_DECLARATIONS,
            "original deviation functions or cap constant changed")
    return dict(ORIGINAL_DECLARATIONS)

def registered_owner(root):
    extra = json.loads(read(Path(root) / "config/hia-migration-additions-v2.json"))
    rows = [row for row in extra["native_foundations"]
            if row["id"] == "oracle/deviation-callable-v1"]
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
            "Oracle deviation final registry pins are pending")
    root = Path(root)
    sources = {name: identity(read(root / name)) for name in ROSTER}
    for name, digest in PINS.items():
        require(sources[name]["sha256"] == digest, "retained Oracle deviation input changed: " + name)
    components = json.loads(read(root / "hia/components.json"))
    require(set(components) == {"schema", "includes"} and
            components["schema"] == "trnm.hia.component-includes.v1",
            "Oracle deviation component schema changed")
    require(components["includes"].get(SOURCE.removeprefix("hia/")) == INCLUDES,
            "Oracle deviation include roster changed")
    original_declarations(root)
    registered_owner(root)
    return sources


from hia.platform.oracle_id_callable_v1.static_build import elf_object


def archive_object(raw):
    """Read the actual GNU archive independently of ar's member listings."""
    require(raw.startswith(b"!<arch>\n"), "Oracle deviation archive magic differs")
    offset, members, strings, index = 8, [], None, None
    while offset < len(raw):
        start = offset
        require(offset + 60 <= len(raw), "truncated Oracle deviation archive header")
        header = raw[offset:offset + 60]
        require(header[58:] == b"`\n", "Oracle deviation archive header differs")
        size_text = header[48:58].strip()
        require(size_text.isdigit(), "invalid Oracle deviation archive member size")
        size = int(size_text)
        offset += 60
        require(offset + size <= len(raw), "truncated Oracle deviation archive member")
        payload = raw[offset:offset + size]
        offset += size
        if size & 1:
            require(raw[offset:offset + 1] == b"\n", "invalid Oracle deviation archive padding")
            offset += 1
        name = header[:16].rstrip()
        if name == b"/":
            require(index is None and not members, "ambiguous Oracle deviation archive symbol index")
            index = payload
        elif name == b"//":
            require(strings is None and not members, "ambiguous Oracle deviation archive names")
            strings = payload
        else:
            if name.startswith(b"/"):
                require(name[1:].isdigit() and strings is not None,
                        "invalid Oracle deviation archive name reference")
                at = int(name[1:])
                require(at < len(strings), "invalid Oracle deviation archive name offset")
                end = strings.find(b"/\n", at)
                require(end >= at, "unterminated Oracle deviation archive name")
                name = strings[at:end]
            else:
                require(name.endswith(b"/"), "invalid Oracle deviation archive short name")
                name = name[:-1]
            members.append((name, start, payload))
    require(offset == len(raw) and len(members) == 1 and members[0][0] == MEMBER.encode(),
            "Oracle deviation archive member roster differs")
    require(index is not None and len(index) >= 8, "Oracle deviation archive has no symbol index")
    count, member_offset = struct.unpack_from(">II", index)
    expected_index = struct.pack(">II", 1, members[0][1]) + SYMBOL.encode() + b"\0"
    if len(expected_index) & 1:
        expected_index += b"\0"  # GNU ar includes the symbol-table alignment byte.
    require(count == 1 and member_offset == members[0][1] and index == expected_index,
            "Oracle deviation archive symbol index differs")
    elf_object(members[0][2], SYMBOL)
    return members[0][2]


def put(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    require(read(Path(path)) == raw, "Oracle deviation publication readback differs")


def build(output, *, compiler=None, root=ROOT):
    root = Path(root)
    output = Path(output).absolute()
    require(output.resolve() == output and not output.is_relative_to(root), "fresh external output required")
    require(not output.exists() and not output.is_symlink(), "Oracle deviation output already exists")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=root, check=True)
    before = source_map(root)
    compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    compiler_raw = read(compiler)
    require(identity(compiler_raw) == {"bytes": 673903, "sha256": COMPILER_SHA256}, "Oracle deviation compiler pin differs")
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
        require(result.returncode == 0, "Oracle deviation archive tool failed")
        return result.stdout
    spec = importlib.util.spec_from_file_location("oracle_deviation_callable_toolchain", root / "hia/tools/toolchain.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    renamed = output / MEMBER
    emission, core = module.build_native(root / SOURCE, renamed, kind="object",
                                         backend="selfhost", compiler=compiler, compiler_sha256=COMPILER_SHA256)
    claims = emission["claims"]
    require(claims["self_hosted"] and not claims["fallback_used"] and not claims["python_emitter_used"]
            and not claims["external_linker_used"], "Oracle deviation object requires actual selfhost emission")
    require(tuple(function["name"] for function in core["functions"]) == FUNCTIONS, "Oracle deviation HIA function roster differs")
    expected_inputs = {"components.json", *(name.removeprefix("hia/") for name in PINS if name.endswith(".hepta"))}
    actual_inputs = emission["chain_migration"]["inputs"]
    require({row["path"] for row in actual_inputs} == expected_inputs and len(actual_inputs) == len(expected_inputs),
            "Oracle deviation emission source closure differs")
    for row in actual_inputs:
        require(before["hia/" + row["path"]]["sha256"] == row["sha256"], "Oracle deviation emission source digest differs")
    require(identity(read(renamed)) == {"bytes": 9800, "sha256": "4aa2c23bdc3b05f0b0ca6735f8f3dbd75714c8d75b9fe7979179066028a81145"},
            "qualified deviation object bytes differ")
    code = elf_object(read(renamed), SYMBOL)
    require(identity(code) == {"bytes": 9124, "sha256": "e4a24a52a5b5353f91f49404248b6ca48e53f1503f7c51283f08fb109fb34e65"},
            "qualified deviation instruction bytes differ")
    archive = output / ARCHIVE
    run([tools["ar"], "crsD", archive, renamed])
    require(run([tools["ar"], "t", archive]) == (MEMBER + "\n").encode(), "Oracle deviation archive member roster differs")
    require(run([tools["ar"], "p", archive, MEMBER]) == read(renamed), "Oracle deviation archive member bytes differ")
    require(identity(read(archive)) == {"bytes": 10042, "sha256": "cedcc78bc777d89ca6808ffabe3dd6d60f7e858801a4ee04f86388ad637d4e99"},
            "qualified deviation archive bytes differ")
    require(archive_object(read(archive)) == read(renamed), "independent Oracle deviation archive bytes differ")
    require(before == source_map(root) and compiler_raw == read(compiler), "Oracle deviation source or compiler changed during build")
    require(tool_pins == {name: identity(read(path, unique=False)) for name, path in tools.items()},
            "Oracle deviation archive tool changed during build")
    result = {"schema": "trnm.oracle-deviation-callable.v1", "status": "PASS_STATIC_BUILD",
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
