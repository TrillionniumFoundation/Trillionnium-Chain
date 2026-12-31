"""Publish a source-bound, selfhost HIA Oracle policy callable archive."""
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
PREFIX = "hia/platform/oracle_policy_callable_v1/"
SOURCE = PREFIX + "entry.hepta"
ORIGINAL = "trillionnium/crates/trnm-oracle/src/lib.rs"
ORIGINAL_POLICY = {"bytes": 921, "sha256": "a48fad4cca11d3ad560907914a408b4bf98ec93060ec657bca641c3906c40f90"}
SYMBOL = "trnm_oracle_policy_validate_v1"
ARCHIVE = "libtrnm_oracle_policy_hia.a"
MEMBER = "oracle_policy.o"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
PINS = {
    SOURCE: "f98d02ae09f0600f663459d9032f5865270c7eb51b93b16c609c3bfc064db5c2",
    "hia/components.json": "817317cbc295f58f31d38ddd43e2f35bdc4c292b982a7958d30e094d47c11d68",
    "hia/platform/oracle_id_callable_v1/static_build.py": "cebe41b9e150ecc71a36646f535306b3e4c4aeea9ff0c70d605eb5eb5c557ef1",
    "hia/tools/toolchain.py": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    "hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
    "hia/tests/rust_oracle_policy_callable.rs": "b897014e120c3233946be14ea54706259d0fc9528e9e35456d7817d163bd78bc",
}
INCLUDES = []
FUNCTIONS = (SYMBOL,)
ROSTER = tuple(sorted({
    *PINS, ORIGINAL, "rust-toolchain.toml", "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-oracle/Cargo.toml", PREFIX + "static_build.py", PREFIX + "CONTRACT.md",
    "hia/tests/test_oracle_policy_callable.py",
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


def original_policy(root=ROOT):
    raw = read(Path(root) / ORIGINAL)
    matches = re.findall(rb"(?ms)^    pub fn validate\(&self\) -> Result<\(\), OracleError> \{.*?^    \}\n", raw)
    require(sum(identity(body) == ORIGINAL_POLICY for body in matches) == 1,
            "one unchanged original OraclePolicy::validate required")
    return dict(ORIGINAL_POLICY)


def source_map(root=ROOT):
    root = Path(root)
    sources = {name: identity(read(root / name)) for name in ROSTER}
    for name, digest in PINS.items():
        require(sources[name]["sha256"] == digest, "retained Oracle policy input changed: " + name)
    components = json.loads(read(root / "hia/components.json"))
    require(set(components) == {"schema", "includes"} and
            components["schema"] == "trnm.hia.component-includes.v1",
            "Oracle policy component schema changed")
    require(components["includes"].get(SOURCE.removeprefix("hia/"), []) == INCLUDES,
            "Oracle policy include roster changed")
    original_policy(root)
    return sources


from hia.platform.oracle_id_callable_v1.static_build import elf_object


def archive_object(raw):
    """Read the actual GNU archive independently of ar's member listings."""
    require(raw.startswith(b"!<arch>\n"), "Oracle policy archive magic differs")
    offset, members, strings, index = 8, [], None, None
    while offset < len(raw):
        start = offset
        require(offset + 60 <= len(raw), "truncated Oracle policy archive header")
        header = raw[offset:offset + 60]
        require(header[58:] == b"`\n", "Oracle policy archive header differs")
        size_text = header[48:58].strip()
        require(size_text.isdigit(), "invalid Oracle policy archive member size")
        size = int(size_text)
        offset += 60
        require(offset + size <= len(raw), "truncated Oracle policy archive member")
        payload = raw[offset:offset + size]
        offset += size
        if size & 1:
            require(raw[offset:offset + 1] == b"\n", "invalid Oracle policy archive padding")
            offset += 1
        name = header[:16].rstrip()
        if name == b"/":
            require(index is None and not members, "ambiguous Oracle policy archive symbol index")
            index = payload
        elif name == b"//":
            require(strings is None and not members, "ambiguous Oracle policy archive names")
            strings = payload
        else:
            if name.startswith(b"/"):
                require(name[1:].isdigit() and strings is not None,
                        "invalid Oracle policy archive name reference")
                at = int(name[1:])
                require(at < len(strings), "invalid Oracle policy archive name offset")
                end = strings.find(b"/\n", at)
                require(end >= at, "unterminated Oracle policy archive name")
                name = strings[at:end]
            else:
                require(name.endswith(b"/"), "invalid Oracle policy archive short name")
                name = name[:-1]
            members.append((name, start, payload))
    require(offset == len(raw) and len(members) == 1 and members[0][0] == MEMBER.encode(),
            "Oracle policy archive member roster differs")
    require(index is not None and len(index) >= 8, "Oracle policy archive has no symbol index")
    count, member_offset = struct.unpack_from(">II", index)
    expected_index = struct.pack(">II", 1, members[0][1]) + SYMBOL.encode() + b"\0"
    if len(expected_index) & 1:
        expected_index += b"\0"  # GNU ar includes the symbol-table alignment byte.
    require(count == 1 and member_offset == members[0][1] and index == expected_index,
            "Oracle policy archive symbol index differs")
    elf_object(members[0][2], SYMBOL)
    return members[0][2]


def put(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    require(read(Path(path)) == raw, "Oracle policy publication readback differs")


def build(output, *, compiler=None, root=ROOT):
    root = Path(root)
    output = Path(output).absolute()
    require(output.resolve() == output and not output.is_relative_to(root), "fresh external output required")
    require(not output.exists() and not output.is_symlink(), "Oracle policy output already exists")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=root, check=True)
    before = source_map(root)
    compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    compiler_raw = read(compiler)
    require(identity(compiler_raw) == {"bytes": 673903, "sha256": COMPILER_SHA256}, "Oracle policy compiler pin differs")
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
        require(result.returncode == 0, "Oracle policy archive tool failed")
        return result.stdout
    spec = importlib.util.spec_from_file_location("oracle_policy_callable_toolchain", root / "hia/tools/toolchain.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    renamed = output / MEMBER
    emission, core = module.build_native(root / SOURCE, renamed, kind="object",
                                         backend="selfhost", compiler=compiler, compiler_sha256=COMPILER_SHA256)
    claims = emission["claims"]
    require(claims["self_hosted"] and not claims["fallback_used"] and not claims["python_emitter_used"]
            and not claims["external_linker_used"], "Oracle policy object requires actual selfhost emission")
    require(tuple(function["name"] for function in core["functions"]) == FUNCTIONS, "Oracle policy HIA function roster differs")
    expected_inputs = {"components.json", *(name.removeprefix("hia/") for name in PINS if name.endswith(".hepta"))}
    actual_inputs = emission["chain_migration"]["inputs"]
    require({row["path"] for row in actual_inputs} == expected_inputs and len(actual_inputs) == len(expected_inputs),
            "Oracle policy emission source closure differs")
    for row in actual_inputs:
        require(before["hia/" + row["path"]]["sha256"] == row["sha256"], "Oracle policy emission source digest differs")
    code = elf_object(read(renamed), SYMBOL)
    archive = output / ARCHIVE
    run([tools["ar"], "crsD", archive, renamed])
    require(run([tools["ar"], "t", archive]) == (MEMBER + "\n").encode(), "Oracle policy archive member roster differs")
    require(run([tools["ar"], "p", archive, MEMBER]) == read(renamed), "Oracle policy archive member bytes differ")
    require(archive_object(read(archive)) == read(renamed), "independent Oracle policy archive bytes differ")
    require(before == source_map(root) and compiler_raw == read(compiler), "Oracle policy source or compiler changed during build")
    require(tool_pins == {name: identity(read(path, unique=False)) for name, path in tools.items()},
            "Oracle policy archive tool changed during build")
    result = {"schema": "trnm.oracle-policy-callable.v1", "status": "PASS_STATIC_BUILD",
              "target": "x86_64-unknown-linux-gnu", "compiler": identity(compiler_raw),
              "source_map": before, "original_policy": original_policy(root),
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
