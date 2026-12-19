"""Fresh complete Ack lookup with unchanged HIA business and same-read errors."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil
import struct
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_journal_ack_lookup import build as previous
from hia.platform.worker_journal_ingress_snapshot_v3 import build as reader_build
from hia.platform.worker_journal_ingress_snapshot_v3 import compose_reader
from hia.platform.worker_journal_ingress_snapshot_v3.authoring import generate_reader
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_journal_ack_lookup_v2 import contract, inspection, compose_adapter, compose_typed
from hia.platform.worker_journal_ack_lookup_v2.authoring import generate_emitter, generate_typed
from hia.tools.toolchain import pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
identity, save, require = previous.identity, previous.save, contract.require
MEMBERS = contract.MEMBERS
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("as", "ld", "objcopy")}


def frozen_v1():
    expected = json.loads((HERE / "frozen_v1.json").read_bytes())["source_inputs"]
    actual = {name: identity(ROOT / name) for name in expected}
    require(actual == expected, "Frozen complete Ack lookup source changed")
    return actual


def sources():
    names = set(previous.sources()) | set(reader_build.sources())
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_ack_lookup_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def object_roster(objects):
    require(tuple(objects) == MEMBERS, "Actual Ack lookup member order differs")
    defined, undefined, members = Counter(), set(), {}
    for name, path in objects.items():
        header, sections, symbols, _ = elf(Path(path).read_bytes())
        require(header[1] == 1 and header[2] == 62, "Ack lookup member is not x86-64 ET_REL")
        table = symbols(".symtab")
        require(not any(row["info"] >> 4 == 2 for row in table), "Ack lookup acquired a weak definition")
        definitions = sorted(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        allocated = {label: row for label, row in sections.items() if row["bytes"] and row["flags"] & 2}
        expected = {".text", *contract.SECTIONS} if name == "typed.o" else {".text"}
        require(set(allocated) == expected and allocated[".text"]["flags"] == 6,
                "Ack lookup member acquired unowned storage")
        defined.update(definitions)
        undefined.update(imports)
        members[name] = {"artifact": identity(path), "defined_globals": definitions, "undefined": imports,
                         "allocated_sections": {label: {"bytes": row["bytes"], "flags": row["flags"],
                             "sha256": contract.digest(row["data"])} for label, row in allocated.items()}}
    require(defined == Counter({name: 1 for name in contract.GLOBALS})
            and sorted(undefined - defined.keys()) == list(contract.RUNTIME_IMPORTS),
            "Actual Ack lookup complete globals/imports differ")
    return {"members": members, "defined_globals": sorted(defined), "public": list(contract.PUBLIC),
            "runtime_imports": list(contract.RUNTIME_IMPORTS), "file_caches": 1,
            "mutable_native_storage_bytes": 4096, "weak_bindings": False}


def inspect_product(path, objects, reader):
    raw = Path(path).read_bytes()
    header, sections, symbols, _ = elf(raw)
    owner = contract.inspect_linked(raw, reader)
    require(header[1] == 3, "Ack lookup qualification product is not a shared image")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56) for i in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    relros = [row for row in programs if row[0] == 0x6474e552 and row[1] == 4 and row[6]]
    require(len(relros) <= 1, "Ambiguous fixture DSO RELRO")
    dynamics = list(struct.iter_unpack("<qQ", sections[".dynamic"]["data"]))
    require(any(tag == 24 or tag == 30 and value & 8 or tag == 0x6ffffffb and value & 1
                for tag, value in dynamics), "Ack fixture DSO binding is not eager")
    texts = {name: inspection.complete_text(name, p.read_bytes(), raw, sections, symbols(".symtab"), symbols,
               contract.GLOBALS, contract.RUNTIME_IMPORTS, loads, relros[0] if relros else None)
             for name, p in objects.items()}
    exports = sorted(row["name"] for row in symbols(".dynsym") if row["section"] and row["name"])
    imports = sorted(row["name"] for row in symbols(".dynsym") if not row["section"] and row["name"])
    require(exports == list(contract.PUBLIC) and imports == list(contract.RUNTIME_IMPORTS),
            "Actual Ack lookup public/platform roster differs")
    return {"artifact": identity(path), "owner": owner, "native_text": texts, "public": exports,
            "runtime_imports": imports, "shared_library_relro": bool(relros),
            "final_consumer_relro_gate_separate": True, "all_instruction_bytes_and_relocations_compared": True}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    frozen, frozen_reader = frozen_v1(), reader_build.frozen_v2()
    before = sources()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": "trnm.worker-journal-ack-lookup-build.v2", "status": "FAIL",
              "ordinary_worker_selected": False, "whole_worker_native": False,
              "production_activation": False, "retirement_accepted": False,
              "semantic_qualification_by_this_build": False}
    try:
        for name in before:
            target = out / "source" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        _, base_proof = previous.build(out / "base-v1")
        base = out / "base-v1"
        require(base_proof["status"] == "PASS" and base_proof["source_inputs"] == base_proof["source_after"],
                "Actual frozen lookup construction failed")
        text = (base / "typed-read/reader/validator/validator.text").read_bytes()
        require((reader_build.HERE / "reader_adapter_linux_x64.S").read_bytes() == compose_reader.compose()
                and identity(reader_build.HERE / "reader_adapter_linux_x64.S")["sha256"]
                    == contract.failed_reader.READER_ASSEMBLY_SHA256,
                "Qualified same-read raw reader ownership source changed")
        reader_expected, reader_body = generate_reader.reference(text)
        contract.failed_reader.reader(reader_expected)
        require((reader_build.HERE / "reader_emitter.hepta").read_bytes() == generate_reader.generate(text),
                "Qualified same-read reader constructor differs")
        reader_constructor = reader_build.construct(out / "reader-constructor",
            reader_build.HERE / "reader_emitter.hepta", contract.failed_reader.READER_REQUEST + text, reader_expected)
        reader = (out / "reader-constructor/exact.output.after.raw").read_bytes()[:len(reader_expected)]
        require(reader == reader_expected, "Actual raw reader constructor changed bytes")
        (out / "reader-image.elf").write_bytes(reader)
        (out / "reader-body.text").write_bytes(reader_body)
        require((HERE / "adapter_linux_x64.S").read_bytes() == compose_adapter.compose()
                and (HERE / "typed_adapter_linux_x64.S").read_bytes() == compose_typed.compose(),
                "Complete Ack lookup checked ownership composition differs")
        constructors = {}
        for member, generator, filename, supplied in (
            ("lookup.o", generate_emitter, "emitter.hepta", contract.REQUEST),
            ("typed.o", generate_typed, "typed_emitter.hepta", contract.TYPED_REQUEST + reader),
        ):
            reference = generator.reference(out / ("reference-" + member[:-2])) if member == "lookup.o" else \
                generator.reference(reader, out / "reference-typed")
            generated = generator.generate() if member == "lookup.o" else generator.generate(reader)
            require((HERE / filename).read_bytes() == generated, "Ack lookup constructor source changed: " + filename)
            directory = out / ("constructor-" + member[:-2])
            constructors[member] = reader_build.construct(directory, HERE / filename, supplied, reference)
            actual = (directory / "exact.output.after.raw").read_bytes()[:len(reference)]
            require(actual == reference, "Executed Ack lookup constructor bytes differ")
            (out / member).write_bytes(actual)
        copied, renames = {}, {}
        for member, old_name, new_name, prefix in (
            ("plan.o", "wjt_plan", "wjlk2_plan", base / "typed-inputs"),
            ("ack.o", "wjt_ack", "wjlk2_ack", base / "typed-inputs"),
            ("ingress.o", "wjt_ingress", "wjlk2_ingress", base / "typed-inputs"),
            ("set.o", "wjal_set_hia", "wjals2_set_hia", base),
            ("contains.o", "wjal_contains_hia", "wjals2_contains_hia", base),
        ):
            original, previous_object = prefix / (old_name + "-raw.o"), prefix / (old_name + ".o")
            require(identity(previous_object) == base_proof["link"]["object_identities"][str(previous_object)],
                    "Fresh unchanged kernel differs from original link input")
            verify_renamed_object(original.read_bytes(), previous_object.read_bytes(), "f0", old_name)
            target = out / member
            argv = [TOOLS["objcopy"], "--redefine-sym", "f0=" + new_name, original, target]
            done = subprocess.run(argv, capture_output=True, timeout=30)
            (out / (member + ".rename.stdout.raw")).write_bytes(done.stdout)
            (out / (member + ".rename.stderr.raw")).write_bytes(done.stderr)
            require(done.returncode == 0 and not done.stdout and not done.stderr,
                    "Fresh Ack lookup kernel rename failed")
            renames[member] = verify_renamed_object(original.read_bytes(), target.read_bytes(), "f0", new_name)
            copied[str(original)], copied[str(previous_object)] = identity(original), identity(previous_object)
        objects = {name: out / name for name in MEMBERS}
        profile = object_roster(objects)
        target = out / "owner.so"
        argv = [TOOLS["ld"], "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
                "--version-script=" + str(HERE / "owned.map"), "-T", HERE / "owner_sections.ld", "-t",
                *objects.values(), "-lc", "-o", target]
        done = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        (out / "link.stdout.raw").write_bytes(done.stdout)
        (out / "link.stderr.raw").write_bytes(done.stderr)
        trace = done.stdout.decode().splitlines()
        save(out / "link-command.json", {"argv": list(map(str, argv)), "exit_code": done.returncode,
                                        "stdout": identity(out / "link.stdout.raw"), "stderr": identity(out / "link.stderr.raw")})
        require(done.returncode == 0 and not done.stderr and trace[:len(objects)] == list(map(str, objects.values())),
                "Complete Ack lookup link failed: " + done.stderr.decode(errors="replace"))
        platform = {name: identity(name) for name in trace[len(objects):]}
        product = inspect_product(target, objects, reader)
        require(frozen_v1() == frozen and reader_build.frozen_v2() == frozen_reader
                and all(identity(name) == value for name, value in copied.items())
                and all(identity(name) == value for name, value in platform.items())
                and all(identity(path) == tools[name] for name, path in TOOLS.items()),
                "Ack lookup frozen component, tool or link input changed")
        result.update(status="PASS", source_inputs=before, frozen_v1=frozen, frozen_reader=frozen_reader,
                      base_build=identity(base / "build.json"), reader_constructor=reader_constructor,
                      reader_image=identity(out / "reader-image.elf"), constructors=constructors,
                      member_order=list(MEMBERS), members={name: identity(path) for name, path in objects.items()},
                      native_components=profile, defined_globals=profile["defined_globals"], public=profile["public"],
                      runtime_imports=profile["runtime_imports"], renames=renames, consumed_kernel_inputs=copied,
                      tools=tools, platform_inputs=platform, artifact=identity(target), inspection=product,
                      link_command=identity(out / "link-command.json"), complete_typed_before_accepted_projection=True,
                      same_read_utf8_and_typed_json_owners=True, original_success_wire_unchanged=True,
                      source_file_closed_before_failure_publication=True, one_independent_read_file_cache=True,
                      runtime_host_business_proxy=False, allocator_panic_unwind_equivalence=False,
                      file_caches=1, mutable_native_storage_bytes=4096, platform_isa_boundary=True)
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
    require(result["status"] == "PASS" and result["source_unchanged"], "Ack lookup source-bound native construction failed")
    return out / "owner.so", result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, result = build(args.output)
    print(json.dumps({"status": result["status"], "native_objects": len(result["members"]),
                      "defined_globals": result["defined_globals"], "artifact": str(path), **identity(path)}))
