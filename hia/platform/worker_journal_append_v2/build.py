"""Build complete append-v2 from actual unchanged policy and v3 reader products."""
from pathlib import Path
import argparse
import json
import shutil
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_journal_append import build as previous
from hia.platform.worker_journal_ingress_snapshot_v3 import build as reader_build
from hia.platform.worker_journal_ingress_snapshot_v3 import compose_reader
from hia.platform.worker_journal_ingress_snapshot_v3.authoring import generate_reader
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_journal_append_v2 import contract, compose_adapter
from hia.platform.worker_journal_append_v2.authoring.generate_emitter import reference, generate
from hia.tools.toolchain import pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
identity, save = previous.identity, previous.save
TOOLS = {**previous.TOOLS, "objcopy": Path("/usr/bin/objcopy").resolve(strict=True)}


def frozen_v1():
    expected = json.loads((HERE / "frozen_v1.json").read_bytes())["source_inputs"]
    actual = {name: identity(ROOT / name) for name in expected}
    contract.require(actual == expected, "Frozen original append closure changed")
    return actual


def sources():
    names = set(previous.sources()) | set(reader_build.sources())
    names.add("hia/platform/worker_journal_next_task/contract.py")
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_append_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def object_roster(objects):
    from collections import Counter
    defined, undefined, members = Counter(), set(), {}
    for name, path in objects.items():
        header, sections, symbols, _ = elf(Path(path).read_bytes())
        contract.require(header[1] == 1 and header[2] == 62, "Append v2 member is not x86-64 ET_REL")
        table = symbols(".symtab")
        contract.require(not any(row["info"] >> 4 == 2 for row in table), "Append v2 acquired a weak symbol")
        actual = sorted(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        defined.update(actual)
        undefined.update(imports)
        allocated = {label: row for label, row in sections.items() if row["bytes"] and row["flags"] & 2}
        expected = {".text", *contract.SECTIONS} if name == "append.o" else {".text"}
        contract.require(set(allocated) == expected, "Append v2 allocated member roster differs")
        members[name] = {"artifact": identity(path), "defined_globals": actual, "undefined": imports,
                         "allocated_sections": {label: {"bytes": row["bytes"], "flags": row["flags"],
                             "sha256": contract.digest(row["data"])} for label, row in allocated.items()}}
    contract.require(defined == Counter({name: 1 for name in contract.GLOBALS})
                     and not undefined - defined.keys(), "Append v2 complete symbol/import roster differs")
    return {"members": members, "defined_globals": sorted(defined), "runtime_imports": [],
            "public": list(contract.PUBLIC), "file_caches": 1, "mutable_native_storage_bytes": 4096}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    frozen, frozen_reader = frozen_v1(), reader_build.frozen_v2()
    before = sources()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": "trnm.worker-journal-append-build.v2", "status": "FAIL",
              "whole_worker_native": False, "production_activation": False,
              "retirement_accepted": False, "semantic_qualification_by_this_build": False}
    try:
        for name in before:
            target = out / "source" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        _, base_proof = previous.build(out / "base-v1")
        base = out / "base-v1"
        contract.require(base_proof["status"] == "PASS"
                         and base_proof["source_inputs"] == base_proof["source_after"],
                         "Frozen original append construction failed")
        text = (base / "reader/validator/validator.text").read_bytes()
        raw_reader_here = reader_build.HERE
        contract.require((raw_reader_here / "reader_adapter_linux_x64.S").read_bytes()
                         == compose_reader.compose()
                         and identity(raw_reader_here / "reader_adapter_linux_x64.S")["sha256"]
                         == contract.failed_reader.READER_ASSEMBLY_SHA256,
                         "Qualified v3 raw ownership composition changed")
        reader_expected, reader_body = generate_reader.reference(text)
        contract.failed_reader.reader(reader_expected)
        contract.require((raw_reader_here / "reader_emitter.hepta").read_bytes()
                         == generate_reader.generate(text), "Qualified v3 raw constructor differs")
        reader_constructor = reader_build.construct(out / "reader-constructor",
            raw_reader_here / "reader_emitter.hepta", contract.failed_reader.READER_REQUEST + text,
            reader_expected)
        reader = (out / "reader-constructor/exact.output.after.raw").read_bytes()[:len(reader_expected)]
        contract.require(reader == reader_expected, "Executed same-read raw reader differs")
        (out / "reader-image.elf").write_bytes(reader)
        (out / "reader-body.text").write_bytes(reader_body)
        contract.require((HERE / "adapter_linux_x64.S").read_bytes() == compose_adapter.compose(),
                         "Append-v2 ownership composition differs")
        expected = reference(reader, out / "reference")
        contract.require((HERE / "emitter.hepta").read_bytes() == generate(reader),
                         "Append-v2 constructor source differs")
        constructor = reader_build.construct(out / "constructor", HERE / "emitter.hepta",
                                             contract.REQUEST + reader, expected)
        owner = (out / "constructor/exact.output.after.raw").read_bytes()[:len(expected)]
        contract.require(owner == expected, "Executed append-v2 object differs from reviewed assembly")
        (out / "append.o").write_bytes(owner)
        copied = subprocess.run([str(TOOLS["objcopy"]), "--redefine-sym", "f0=wja2_policy_hia",
                                 str(base / "policy.o"), str(out / "policy.o")],
                                capture_output=True, timeout=30)
        (out / "rename.stdout.raw").write_bytes(copied.stdout)
        (out / "rename.stderr.raw").write_bytes(copied.stderr)
        contract.require(copied.returncode == 0 and not copied.stdout and not copied.stderr,
                         "Unchanged genuine HIA append policy rename failed")
        renamed = verify_renamed_object((base / "policy.o").read_bytes(), (out / "policy.o").read_bytes(),
                                        "f0", "wja2_policy_hia")
        objects = {name: out / name for name in ("append.o", "policy.o")}
        profile = object_roster(objects)
        target = out / "owner.so"
        argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                "-Bsymbolic-functions", "--version-script=" + str(HERE / "owned.map"),
                "-T", str(HERE / "owner_sections.ld"), "-t", *map(str, objects.values()), "-o", str(target)]
        done = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        (out / "link.stdout.raw").write_bytes(done.stdout)
        (out / "link.stderr.raw").write_bytes(done.stderr)
        contract.require(done.returncode == 0 and not done.stderr
                         and done.stdout.decode().splitlines() == list(map(str, objects.values())),
                         "Append-v2 link failed: " + done.stderr.decode(errors="replace"))
        inspection = contract.inspect_linked(target.read_bytes(), reader)
        _, _, symbols, _ = elf(target.read_bytes())
        public = sorted(row["name"] for row in symbols(".dynsym") if row["section"] and row["name"])
        imports = sorted(row["name"] for row in symbols(".dynsym") if not row["section"] and row["name"])
        contract.require(public == list(contract.PUBLIC) and not imports, "Append-v2 shared public/import roster differs")
        contract.require(frozen_v1() == frozen and reader_build.frozen_v2() == frozen_reader,
                         "Frozen predecessor source interval changed")
        contract.require(all(identity(path) == tools[name] for name, path in TOOLS.items()), "Append-v2 tool changed")
        result.update(status="PASS", source_inputs=before, frozen_v1=frozen, frozen_v2_reader=frozen_reader,
                      base_build=identity(base / "build.json"), reader_constructor=reader_constructor,
                      reader_image=identity(out / "reader-image.elf"), constructor=constructor,
                      objects={name: identity(path) for name, path in objects.items()}, object_profile=profile,
                      policy_rename=renamed, artifact=identity(target), inspection=inspection,
                      link={"argv": argv, "exit_code": done.returncode}, build_tools=tools,
                      genuine_hia_value_admission=True, locked_same_read_failure_owner=True,
                      authentic_utf8_bytes=True, authentic_untrimmed_history_json_line=True,
                      file_and_parent_released_before_owner_transfer=True,
                      runtime_host_business_proxy=False, allocator_unwind_equivalence=False,
                      original_io_order_preserved=True, reader_file_image_unchanged=True)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources()
        save(out / "source-after.json", after)
        result["source_after"], result["source_unchanged"] = after, before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        save(out / "build.json", result)
    contract.require(result["status"] == "PASS" and result["source_unchanged"], "Append-v2 source-bound build failed")
    return out / "owner.so", result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "artifact": str(path), **identity(path)}))
