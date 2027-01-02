"""Read real journal build evidence for prelinked qualification runners.

Records describe retained test fixtures or already verified Ack/log objects.
They are not toolchain receipts or production qualification. This reader never
invokes a compiler, linker or native function.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "trnm.hia.worker-journal-existing-native-build.v1"
OWNERS = {"hia/tests/test_worker_journal_string_decode_runs.py",
          "hia/tests/test_worker_journal_string_runs.py"}
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
HELPER = "hia/tools/worker_journal_native_observation.py"
COMMON_SOURCES = {HELPER, "hia/tools/qualify.py", "hia/tests/native_support.py",
                  "hia/platform/worker_journal_write/contract.py", "hia/toolchain.lock.json"}
LINK_PREFIX = ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
               "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both"]


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def unique(pairs):
    value = {}
    for key, item in pairs:
        need(key not in value, "Duplicate journal evidence field")
        value[key] = item
    return value


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique)


def relative(name):
    need(type(name) is str and name and "\\" not in name and "\0" not in name
         and not Path(name).is_absolute() and ".." not in Path(name).parts
         and Path(name).as_posix() == name and name != ".", "Noncanonical journal evidence name")
    return name


def absolute(name):
    need(type(name) is str and Path(name).is_absolute() and ".." not in Path(name).parts
         and Path(name).as_posix() == name and "\0" not in name,
         "Noncanonical original journal evidence path")
    return Path(name)


def digest_value(value):
    need(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
         "Invalid journal evidence SHA256")
    return value


def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def physical(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read(path, watched):
    from hia.tests.native_support import unlinked_path
    path = unlinked_path(path)
    named = path.lstat()
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        held = os.fstat(stream.fileno())
        need(stat.S_ISREG(held.st_mode) and held.st_nlink == 1
             and physical(named) == physical(held), "Aliased journal build evidence")
        raw = stream.read()
        need(len(raw) == held.st_size and physical(held) == physical(os.fstat(stream.fileno()))
             == physical(path.lstat()), "Journal build input changed while reading")
    value = (physical(held), pin(raw))
    name = str(path)
    need(name not in watched or watched[name] == value,
         "Journal build input changed after its first observation")
    watched.setdefault(name, value)
    return raw


def retained(raw):
    return {**pin(raw), "base64": base64.b64encode(raw).decode()}


def raw_record(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256", "base64"}
         and type(value["bytes"]) is int and value["bytes"] >= 0
         and type(value["base64"]) is str, "Malformed retained journal bytes")
    raw = base64.b64decode(value["base64"], validate=True)
    need(pin(raw) == {"bytes": value["bytes"], "sha256": digest_value(value["sha256"])},
         "Retained journal bytes differ")
    return raw


def _product(schema):
    if schema == "trnm.genuine-ack-record-encode-build.v1":
        from hia.platform.worker_journal_ack_encode import build
    elif schema == "trnm.genuine-worker-log-record-encode-build.v1":
        from hia.platform.worker_journal_log_encode import build
    else:
        raise ValueError("Unregistered journal product build")
    return build


def validate(record, source_inputs):
    """Validate retained original bytes in the child or its process collector."""
    need(type(record) is dict and set(record) == {
        "schema", "scope", "owner", "backend", "generated_fixture", "exports",
        "artifact_sha256", "compiler_sha256", "source_root", "directory",
        "source_inputs", "source_snapshot", "files", "compiler_image", "linker",
    } and record["schema"] == SCHEMA and record["scope"] == "qualification-only",
         "Malformed journal native observation")
    owner = record["owner"]
    need(owner in OWNERS and record["backend"] in ("direct", "selfhost")
         and type(record["generated_fixture"]) is bool and record["exports"] == ["f0"],
         "Journal runner owner, backend or exports differ")
    root, directory = absolute(record["source_root"]), absolute(record["directory"])
    sources = record["source_inputs"]
    need(type(sources) is dict and COMMON_SOURCES | {owner} <= set(sources),
         "Incomplete journal runner source bindings")
    for name, expected in sources.items():
        relative(name)
        need(source_inputs.get(name) == digest_value(expected),
             "Journal build source differs from the complete qualification map")
    snapshot = decode(raw_record(record["source_snapshot"]))
    need(type(snapshot) is dict and bool(snapshot) and owner in snapshot,
         "Missing original journal source-before observation")
    for name, expected in snapshot.items():
        relative(name)
        need(type(expected) is dict and set(expected) == {"bytes", "sha256"}
             and type(expected["bytes"]) is int and expected["bytes"] >= 0
             and sources.get(name) == digest_value(expected["sha256"]),
             "Journal source-before identity differs")
    need(set(sources) == set(snapshot) | COMMON_SOURCES | {owner},
         "Unexpected journal source binding domain")
    files = record["files"]
    need(type(files) is dict and bool(files), "Missing journal native evidence")
    data = {relative(name): raw_record(row) for name, row in files.items()}
    fixture = record["generated_fixture"]
    object_name, library_name = (("fixture.o", "fixture.so") if fixture else ("owner.o", "owner.so"))
    source_name = "fixture.hepta" if fixture else "composed.hepta"
    base = ({"artifact.json", "compiler.json", "link.json", "link.stdout", "link.stderr"}
            if fixture else {"build.json", "receipt.json", "link.command.json", "link.stdout.raw",
                             "link.stderr.raw", "owned.map"})
    expected_names = base | {object_name, library_name, source_name, "core.json"}
    backend = record["backend"]
    compiler = decode(data["compiler.json" if fixture else "receipt.json"])
    core = decode(data["core.json"])
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    from hia.platform.worker_journal_write.contract import elf
    need(assemble_program(data[source_name]).as_dict() == core,
         "Retained journal HIA does not reconstruct its actual Core")
    inspect_owned_shared_elf(data[library_name], ("f0",))
    need(sha(data[library_name]) == digest_value(record["artifact_sha256"]),
         "Journal invoked ELF differs from its recorded build")
    if fixture:
        proof = decode(data["artifact.json"])
        need(type(proof) is dict and set(proof) == {"fixture", "object", "library", "backend", "test_fixture_only"}
             and proof["test_fixture_only"] is True and proof["backend"] == backend
             and proof["fixture"] == pin(data[source_name])
             and proof["object"] == pin(data[object_name]) and proof["library"] == pin(data[library_name]),
             "Original journal fixture artifact receipt differs")
        link = decode(data["link.json"])
        need(set(link) == {"argv", "exit_code", "timeout_seconds", "linker"},
             "Original journal fixture link fields differ")
        stdout, stderr = data["link.stdout"], data["link.stderr"]
    else:
        proof = decode(data["build.json"])
        product = _product(proof.get("schema"))
        captured = product.check_receipt(compiler, backend)
        need(proof["status"] == "PASS" and proof["backend"] == backend
             and proof["compiler_receipt"] == compiler
             and proof["source_inputs"] == proof["source_after"] == captured
             and proof["object"] == pin(data[object_name]) and proof["library"] == pin(data[library_name])
             and proof["whole_worker_native"] is False and proof["rust_retired"] is False,
             "Original journal product build receipt differs")
        for name, expected in captured.items():
            relative(name)
            expected_names.add("source/" + name)
            need(sources.get("hia/" + name) == expected == sha(data["source/" + name]),
                 "Journal product's captured source differs")
        need(sha(data[source_name]) == compiler["chain_migration"]["composed_source_sha256"]
             and sha(encoded(core)) == compiler["chain_migration"]["core_sha256"],
             "Journal product composed source or Core differs")
        link = decode(data["link.command.json"])
        need(link == proof["link_command"] and link["timed_out"] is False,
             "Original journal product linker observation differs")
        stdout, stderr = data["link.stdout.raw"], data["link.stderr.raw"]
        need(link["stdout"] == pin(stdout) and link["stderr"] == pin(stderr)
             and data["owned.map"] == b"{\n  global: f0;\n  local: *;\n};\n"
             and proof["export_map"] == pin(data["owned.map"]),
             "Journal linker streams or private export map differ")
    linker = record["linker"]
    need(type(linker) is dict and set(linker) == {"path", "bytes", "sha256"}
         and type(linker["bytes"]) is int and linker["bytes"] > 0,
         "Missing original linker identity")
    absolute(linker["path"]); digest_value(linker["sha256"])
    expected_argv = [linker["path"], *LINK_PREFIX]
    if not fixture:
        expected_argv.append("--version-script=" + str(directory / "owned.map"))
    expected_argv += [str(directory / object_name), "-lc", "-o", str(directory / library_name)]
    need(type(link["exit_code"]) is int and link["exit_code"] == 0
         and type(link["timeout_seconds"]) is int and link["timeout_seconds"] == 30
         and not stdout and not stderr and link["argv"] == expected_argv,
         "Original journal link did not complete under its original command")
    need((link["linker"] == {k: linker[k] for k in ("bytes", "sha256")} if fixture
          else proof["linker"] == linker), "Journal linker bytes differ")
    if backend == "direct":
        need(record["compiler_image"] is None and record["compiler_sha256"] is None
             and compiler.get("schema") == "hepta.hia.program.direct-native.v1"
             and compiler.get("ok") is True and compiler.get("kind") == "object"
             and compiler.get("exports") == ["f0"]
             and compiler.get("output") == str(directory / object_name)
             and compiler.get("artifact_sha256") == compiler.get("object_sha256") == sha(data[object_name])
             and type(compiler.get("artifact_bytes")) is int and compiler["artifact_bytes"] == len(data[object_name])
             and compiler.get("input_sha256") == compiler.get("core_sha256") == sha(encoded(core))
             and compiler.get("foreign_buffer_exports") == [["f0", 1 << 20]]
             and compiler.get("claims", {}).get("direct_machine_code") is True
             and compiler.get("claims", {}).get("fallback_used") is False,
             "Actual Direct journal object receipt differs")
        compilers = set()
    else:
        expected_names |= {"source.wire", "producer/compiler.receipt.json",
                           "producer/compiler.stdin.raw", "producer/compiler.stdout.raw", "producer/compiler.stderr.raw"}
        invocation = decode(data["producer/compiler.receipt.json"])
        need((compiler == invocation if fixture else proof["compiler_invocation"] == invocation),
             "Original held compiler receipt differs")
        need(record["compiler_sha256"] == COMPILER and type(record["compiler_image"]) is dict
             and set(record["compiler_image"]) == {"bytes", "sha256"}
             and type(record["compiler_image"]["bytes"]) is int and record["compiler_image"]["bytes"] > 0
             and record["compiler_image"]["sha256"] == COMPILER,
             "Held original compiler identity differs")
        need(type(invocation.get("exit_code")) is int and invocation["exit_code"] == 0
             and invocation.get("timed_out") is False and type(invocation.get("seals")) is int and invocation["seals"] == 15
             and type(invocation.get("timeout_seconds")) is int and invocation["timeout_seconds"] == 30
             and invocation.get("compiler_sha256") == COMPILER
             and invocation.get("environment") == {"PATH": ""} and invocation.get("cwd") == str(root)
             and type(invocation.get("pass_fds")) is list and len(invocation["pass_fds"]) == 1
             and type(invocation["pass_fds"][0]) is int and invocation["pass_fds"][0] >= 0
             and invocation.get("argv") == ["/proc/self/fd/" + str(invocation["pass_fds"][0])]
             and type(invocation.get("seconds")) in (int, float)
             and math.isfinite(invocation["seconds"]) and invocation["seconds"] >= 0,
             "Actual sealed compiler command or terminal identity differs")
        selected = dict(core); selected["module"] = "selfhost_elf"
        wire = render_assembly(selected).encode()
        need(data["source.wire"] == data["producer/compiler.stdin.raw"] == wire
             and data["producer/compiler.stdout.raw"] == data[object_name]
             and not data["producer/compiler.stderr.raw"], "Original compiler stream bytes differ")
        for stream in ("stdin", "stdout", "stderr"):
            need(invocation[stream + "_sha256"] == sha(data["producer/compiler." + stream + ".raw"]),
                 "Original compiler stream identity differs")
        header, sections, symbols, _ = elf(data[object_name])
        table = symbols(".symtab")
        need(header[1] == 1 and [r["name"] for r in table if r["section"] and r["info"] >> 4 == 1] == ["f0"]
             and not any(r["section"] == 0 and r["name"] for r in table)
             and not any(s["type"] in (4, 9) for s in sections.values()),
             "Original Selfhost journal object imports, exports or relocations differ")
        _, linked, _, _ = elf(data[library_name])
        need(sections[".text"]["data"] == linked[".text"]["data"],
             "Journal linking changed the original HIA instructions")
        compilers = {COMPILER}
    need(set(files) == expected_names, "Journal retained evidence roster differs")
    return backend, compilers


def bind_run(module, document, owner):
    """Attach complete existing evidence without inventing a toolchain receipt."""
    from hia.tests.native_support import NativeModule, unlinked_path
    need(type(module) is NativeModule and not hasattr(module, "receipt")
         and not hasattr(module, "journal_build"), "Unexpected prelinked journal runner")
    owner = unlinked_path(owner).relative_to(ROOT).as_posix()
    need(owner in OWNERS, "Unregistered journal fixture factory")
    library = unlinked_path(module.library)
    directory = library.parent
    need(library.name in ("fixture.so", "owner.so") and module.exports == frozenset(("f0",))
         and module.byte_exports == ("f0",) and module.max_input_extent == 1 << 20,
         "Journal private runner profile differs")
    watched = {}
    snapshot_raw = read(directory.parent / "source-before.json", watched)
    snapshot = decode(snapshot_raw)
    sources = {}
    for name, expected in snapshot.items():
        relative(name)
        raw = read(ROOT / name, watched)
        need(pin(raw) == expected, "Journal original source changed since build preparation")
        sources[name] = sha(raw)
    for name in COMMON_SOURCES | {owner}:
        sources[name] = sha(read(ROOT / name, watched))
    fixture = library.name == "fixture.so"
    proof = decode(read(directory / ("artifact.json" if fixture else "build.json"), watched))
    backend = proof["backend"]
    names = ({"artifact.json", "compiler.json", "link.json", "link.stdout", "link.stderr",
              "fixture.hepta", "fixture.o", "fixture.so", "core.json"} if fixture else
             {"build.json", "receipt.json", "link.command.json", "link.stdout.raw", "link.stderr.raw",
              "owned.map", "composed.hepta", "owner.o", "owner.so", "core.json"})
    if not fixture:
        names |= {"source/" + relative(name) for name in proof["source_inputs"]}
    compiler_image = None
    if backend == "selfhost":
        names |= {"source.wire", "producer/compiler.receipt.json", "producer/compiler.stdin.raw",
                  "producer/compiler.stdout.raw", "producer/compiler.stderr.raw"}
        compiler_image = pin(read(directory / "producer/native-compiler.elf", watched))
    files = {name: retained(read(directory / name, watched)) for name in sorted(names)}
    link = decode(raw_record(files["link.json" if fixture else "link.command.json"]))
    linker_path = unlinked_path(link["argv"][0])
    linker = {"path": str(linker_path), **pin(read(linker_path, watched))}
    if not fixture:
        need(pin(read(directory / "linker-retained", watched)) == {k: linker[k] for k in ("bytes", "sha256")},
             "Original journal product linker copy differs")
        need(_product(proof["schema"]).verify(directory) == pin(raw_record(files[library.name])),
             "Original journal product reader refused its complete build")
    core = decode(raw_record(files["core.json"]))
    need(document == core and module.functions == {f["name"]: f for f in core["functions"]},
         "Journal call ABI differs from the compiled Core")
    record = {"schema": SCHEMA, "scope": "qualification-only", "owner": owner,
              "backend": backend, "generated_fixture": fixture, "exports": ["f0"],
              "artifact_sha256": module.artifact_sha256, "compiler_sha256": COMPILER if backend == "selfhost" else None,
              "source_root": str(ROOT), "directory": str(directory), "source_inputs": sources,
              "source_snapshot": retained(snapshot_raw), "files": files,
              "compiler_image": compiler_image, "linker": linker}
    validate(record, sources)
    for name in tuple(watched):
        read(Path(name), watched)
    module.journal_build = record
    module._journal_observation_sha256 = sha(encoded(record))
    module._journal_observation_inputs = watched
    return module


def capture(module, source_inputs):
    from hia.tests.native_support import NativeModule
    need(type(module) is NativeModule and not hasattr(module, "receipt"),
         "Journal observation belongs to an unexpected runner")
    record = module.journal_build
    need(sha(encoded(record)) == module._journal_observation_sha256
         and module.artifact_sha256 == record["artifact_sha256"]
         and str(module.library) == str(Path(record["directory"]) / ("fixture.so" if record["generated_fixture"] else "owner.so"))
         and module.exports == frozenset(("f0",)) and module.byte_exports == ("f0",)
         and module.max_input_extent == 1 << 20
         and module.functions == {f["name"]: f for f in decode(raw_record(record["files"]["core.json"]))["functions"]},
         "Journal runner changed after its actual build binding")
    for name in tuple(module._journal_observation_inputs):
        read(Path(name), module._journal_observation_inputs)
    validate(record, source_inputs)
    return decode(encoded(record))
