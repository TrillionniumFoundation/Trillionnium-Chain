"""Build two Log objects and link the one shared complete Ack append owner."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil
import struct
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_journal_log_append import build as previous
from hia.platform.worker_journal_log_encode import build as encoder_build
from hia.platform.worker_journal_ack_append_static_v2 import build as shared
from hia.platform.worker_journal_ingress_snapshot_v3 import build as constructor_build
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_journal_log_append_v2 import contract, compose_adapter
from hia.platform.worker_journal_log_append_v2.authoring.generate_emitter import generate, reference
from hia.tools.toolchain import pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
identity, save, require = previous.identity, previous.save, contract.require
MEMBERS = ("log.o", "encoder.o")
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ld", "objcopy", "as")}


def frozen_v1():
    expected = json.loads((HERE / "frozen_v1.json").read_bytes())["source_inputs"]
    actual = {name: identity(ROOT / name) for name in expected}
    require(actual == expected, "Frozen complete Log-v1 source closure changed")
    return actual


def sources():
    names = set(previous.sources()) | set(shared.sources())
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_log_append_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def object_roster(objects):
    require(tuple(objects) == MEMBERS, "Log extension member order differs")
    definitions, undefined, members = Counter(), set(), {}
    for name, path in objects.items():
        header, sections, symbols, _ = elf(Path(path).read_bytes())
        require(header[1] == 1 and header[2] == 62, "Log member is not x86-64 ET_REL")
        table = symbols(".symtab")
        require(not any(row["info"] >> 4 == 2 for row in table), "Log member acquired a weak symbol")
        defined = sorted(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        allocated = {label: row for label, row in sections.items() if row["bytes"] and row["flags"] & 2}
        require(set(allocated) == {".text"} and allocated[".text"]["flags"] == 6,
                "Log extension introduced storage or another allocated section")
        definitions.update(defined)
        undefined.update(imports)
        members[name] = {"artifact": identity(path), "defined_globals": defined, "undefined": imports,
                         "allocated_sections": {".text": {"bytes": allocated[".text"]["bytes"], "flags": 6,
                             "sha256": contract.digest(allocated[".text"]["data"])}}}
    require(definitions == Counter({name: 1 for name in contract.GLOBALS})
            and sorted(undefined - definitions.keys()) == list(contract.REQUIRED_NATIVE_IMPORTS),
            "Actual Log extension globals/imports differ")
    return {"members": members, "defined_globals": sorted(definitions), "public": list(contract.PUBLIC),
            "runtime_imports": list(contract.REQUIRED_NATIVE_IMPORTS),
            "required_native_imports": list(contract.REQUIRED_NATIVE_IMPORTS),
            "file_caches": 0, "mutable_native_storage_bytes": 0, "weak_bindings": False}


def inspect_product(path, objects, shared_manifest, shared_directory):
    raw = Path(path).read_bytes()
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 3 and header[2] == 62 and header[9] == 56, "Log product is not an x86-64 shared image")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * 56) for index in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    relros = [row for row in programs if row[0] == 0x6474e552 and row[1] == 4 and row[6]]
    require(len(relros) <= 1 and loads and all(row[1] in (4, 5, 6)
            and row[5] <= row[6] and row[2] + row[5] <= len(raw) for row in loads),
            "Log shared executable/writable ownership differs")
    globals_ = sorted(set(contract.GLOBALS) | set(shared_manifest["defined_globals"]))
    # These two objects call only their genuine encoder and the defined native
    # append entry. They have no platform PLT reference. The inherited fixture
    # DSO may omit GNU_RELRO; actual final PIE acceptance separately requires it.
    texts = {name: shared.complete_text(name, target.read_bytes(), raw, sections, symbols(".symtab"), symbols,
                                       globals_, (), loads, relros[0] if relros else None)
             for name, target in objects.items()}
    reader = (shared_directory / "native/append/reader-image.elf").read_bytes()
    append = contract.append.inspect_linked(raw, reader)
    exports = sorted(row["name"] for row in symbols(".dynsym") if row["section"] and row["name"])
    imports = sorted(row["name"] for row in symbols(".dynsym") if not row["section"] and row["name"])
    require(exports == sorted((*contract.PUBLIC, *shared_manifest["public"]))
            and imports == shared_manifest["runtime_imports"], "Log shared exports/imports differ")
    return {"artifact": identity(path), "native_text": texts, "shared_append": append,
            "public": exports, "runtime_imports": imports, "one_shared_append_image": True,
            "all_log_instruction_bytes_and_relocations_compared": True, "log_file_caches": 0,
            "shared_library_relro": bool(relros), "final_consumer_relro_gate_separate": True}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    frozen = frozen_v1()
    before = sources()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": "trnm.worker-journal-log-append-build.v2", "status": "FAIL",
              "whole_worker_native": False, "ordinary_worker_selected": False,
              "production_activation": False, "retirement_accepted": False,
              "semantic_qualification_by_this_build": False}
    try:
        for name in before:
            target = out / "source" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        archive, shared_manifest = shared.build(out / "shared-ack")
        require(shared_manifest["status"] == "PASS" and shared_manifest["source_unchanged"],
                "Actual shared Ack owner construction failed")
        _, encoder_proof = encoder_build.build(out / "encoder", "selfhost")
        encoder_build.inspect_selfhost((out / "encoder/owner.o").read_bytes())
        renamed = subprocess.run([str(TOOLS["objcopy"]), "--redefine-sym", "f0=wjla2_encode_hia",
            str(out / "encoder/owner.o"), str(out / "encoder.o")], capture_output=True, timeout=30)
        (out / "rename.stdout.raw").write_bytes(renamed.stdout)
        (out / "rename.stderr.raw").write_bytes(renamed.stderr)
        require(renamed.returncode == 0 and not renamed.stdout and not renamed.stderr,
                "Log encoder private rename failed")
        rename = verify_renamed_object((out / "encoder/owner.o").read_bytes(), (out / "encoder.o").read_bytes(),
                                       "f0", "wjla2_encode_hia")
        require((HERE / "adapter_linux_x64.S").read_bytes() == compose_adapter.compose(),
                "Log complete transaction/owner forwarding composition differs")
        expected = reference(out / "reference")
        require((HERE / "emitter.hepta").read_bytes() == generate(), "Log-v2 source constructor differs")
        constructor = constructor_build.construct(out / "constructor", HERE / "emitter.hepta", contract.REQUEST, expected)
        actual = (out / "constructor/exact.output.after.raw").read_bytes()[:len(expected)]
        require(actual == expected, "Executed Log-v2 object differs from reviewed source")
        (out / "log.o").write_bytes(actual)
        objects = {name: out / name for name in MEMBERS}
        profile = object_roster(objects)
        require(not set(profile["defined_globals"]).intersection(shared_manifest["defined_globals"]),
                "Log extension duplicates a shared owner definition")
        public = sorted((*contract.PUBLIC, *shared_manifest["public"]))
        (out / "owned.map").write_text("{ global: " + "; ".join(public) + "; local: *; };\n")
        shutil.copy2(out / "shared-ack/owner_sections.ld", out / "owner_sections.ld")
        target = out / "owner.so"
        argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
                "--version-script=" + str(out / "owned.map"), "-T", str(out / "owner_sections.ld"),
                "-t", *map(str, objects.values()), "--whole-archive", str(archive), "--no-whole-archive",
                "-lc", "-o", str(target)]
        linked = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        (out / "link.stdout.raw").write_bytes(linked.stdout)
        (out / "link.stderr.raw").write_bytes(linked.stderr)
        trace = linked.stdout.decode().splitlines()
        expected_inputs = [*map(str, objects.values()), str(archive)]
        require(linked.returncode == 0 and not linked.stderr and trace[:len(expected_inputs)] == expected_inputs,
                "Complete shared Log native link failed: " + linked.stderr.decode(errors="replace"))
        platform = {name: identity(name) for name in trace[len(expected_inputs):]}
        inspection = inspect_product(target, objects, shared_manifest, out / "shared-ack")
        require(frozen_v1() == frozen and all(identity(path) == tools[name] for name, path in TOOLS.items())
                and all(identity(name) == value for name, value in platform.items())
                and identity(archive) == shared_manifest["archive"], "Log frozen/tool/shared-owner interval changed")
        result.update(status="PASS", source_inputs=before, frozen_v1=frozen, tools=tools, platform_inputs=platform,
                      member_order=list(MEMBERS), members={name: identity(path) for name, path in objects.items()},
                      native_components=profile, defined_globals=profile["defined_globals"], public=profile["public"],
                      runtime_imports=profile["runtime_imports"], required_native_imports=profile["required_native_imports"],
                      shared_ack_static_manifest=identity(out / "shared-ack/static-owner.json"),
                      shared_ack_archive=identity(archive), shared_ack_members=shared_manifest["members"],
                      shared_ack_globals=shared_manifest["defined_globals"],
                      shared_runtime_imports=shared_manifest["runtime_imports"], encoder_build=encoder_proof,
                      encoder_rename=rename, constructor=constructor, artifact=identity(target), inspection=inspection,
                      link={"argv": argv, "trace": trace, "exit_code": linked.returncode},
                      complete_event_progress_append=True, genuine_hia_serialization=True,
                      same_locked_read_diagnostic_owner=True, no_log_clock_operation=True,
                      no_duplicate_append_image_or_cache=True, platform_isa_boundary=True,
                      runtime_host_business_proxy=False, allocator_panic_unwind_equivalence=False,
                      file_caches=0, mutable_native_storage_bytes=0)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources()
        save(out / "source-after.json", after)
        result.update(source_after=after, source_unchanged=before == after)
        if before != after:
            result["status"] = "FAIL"
        save(out / "build.json", result)
    require(result["status"] == "PASS" and result["source_unchanged"], "Log-v2 source-bound build failed")
    return out / "owner.so", result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, manifest = build(args.output)
    print(json.dumps({"status": manifest["status"], "artifact": str(path), **identity(path)}))
