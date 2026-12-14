"""Build the complete Ack owner with unchanged genuine HIA business products."""
from collections import Counter
from pathlib import Path
import argparse
import json
import shutil
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_journal_ack_append import build as previous
from hia.platform.worker_journal_ack_encode import build as encoder_build
from hia.platform.worker_clock import build as clock_build
from hia.platform.worker_journal_append_v2 import build as append_build
from hia.platform.worker_journal_ingress_snapshot_v3 import build as constructor_build
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf
from hia.platform.worker_journal_ack_append_v2 import contract, compose_adapter
from hia.platform.worker_journal_ack_append_v2.authoring.generate_emitter import generate, reference
from hia.tools.toolchain import pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
identity, save = previous.identity, previous.save
MEMBERS = ("ack.o", "append.o", "policy.o", "encoder.o", "clock.o", "millis.o")
IMPORTS = ("__errno_location", "clock_gettime")
RENAMES = {"f0": "wjaa2_encode_hia", "trnm_worker_now_ms_v1": "wjaa2_now_ms",
           "wnow_millis_hia": "wjaa2_millis_hia"}
TOOLS = {name: Path("/usr/bin", name).resolve(strict=True) for name in ("ld", "objcopy", "as")}


def frozen_v1():
    expected = json.loads((HERE / "frozen_v1.json").read_bytes())["source_inputs"]
    actual = {name: identity(ROOT / name) for name in expected}
    contract.require(actual == expected, "Frozen complete Ack-v1 source closure changed")
    return actual


def sources():
    names = set(previous.sources()) | set(append_build.sources())
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_ack_append_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def rename(source, target, old, new, directory):
    directory.mkdir(parents=True, exist_ok=False)
    observed = subprocess.run([str(TOOLS["objcopy"]), "--redefine-sym", old + "=" + new,
                               str(source), str(target)], capture_output=True, timeout=30)
    (directory / "stdout.raw").write_bytes(observed.stdout)
    (directory / "stderr.raw").write_bytes(observed.stderr)
    contract.require(observed.returncode == 0 and not observed.stdout and not observed.stderr,
                     "Ack private symbol rename failed: " + old)
    return verify_renamed_object(Path(source).read_bytes(), Path(target).read_bytes(), old, new)


def object_roster(objects):
    definitions, undefined, members = Counter(), set(), {}
    contract.require(tuple(objects) == MEMBERS, "Complete Ack member order changed")
    for name, path in objects.items():
        raw = Path(path).read_bytes()
        header, sections, symbols, _ = elf(raw)
        contract.require(header[1] == 1 and header[2] == 62, "Ack native member is not x86-64 ET_REL")
        table = symbols(".symtab")
        contract.require(not any(row["info"] >> 4 == 2 for row in table), "Ack acquired a weak native symbol")
        defined = sorted(row["name"] for row in table if row["section"] and row["info"] >> 4 == 1)
        imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
        definitions.update(defined)
        undefined.update(imports)
        allocated = {label: row for label, row in sections.items() if row["bytes"] and row["flags"] & 2}
        expected = {".text", *contract.append.SECTIONS} if name == "append.o" else {".text"}
        contract.require(set(allocated) == expected and allocated[".text"]["flags"] == 6,
                         "Ack allocated member section roster differs: " + name)
        members[name] = {"artifact": identity(path), "defined_globals": defined, "undefined": imports,
                         "allocated_sections": {label: {"bytes": row["bytes"], "flags": row["flags"],
                             "sha256": contract.digest(row["data"])} for label, row in allocated.items()}}
    expected_globals = set(contract.append.GLOBALS) | set(contract.ACK_PUBLIC) | set(RENAMES.values())
    contract.require(definitions == Counter({name: 1 for name in expected_globals})
                     and sorted(undefined - definitions.keys()) == list(IMPORTS),
                     "Actual complete Ack global/import ownership roster differs")
    return {"members": members, "defined_globals": sorted(definitions), "runtime_imports": list(IMPORTS),
            "public": list(contract.PUBLIC), "file_caches": 1, "mutable_native_storage_bytes": 4096,
            "weak_bindings": False}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    frozen = frozen_v1()
    before = sources()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": "trnm.worker-journal-ack-append-build.v2", "status": "FAIL",
              "whole_worker_native": False, "production_activation": False, "retirement_accepted": False,
              "semantic_qualification_by_this_build": False, "ordinary_worker_selected": False}
    try:
        for name in before:
            target = out / "source" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        _, append_proof = append_build.build(out / "append")
        contract.require(append_proof["status"] == "PASS" and append_proof["source_unchanged"],
                         "Complete same-read append build failed")
        for name in ("append.o", "policy.o"):
            shutil.copy2(out / "append" / name, out / name)
        _, encoder_proof = encoder_build.build(out / "encoder", "selfhost")
        encoder_build.inspect_selfhost((out / "encoder/owner.o").read_bytes())
        _, clock_proof = clock_build.build(out / "clock")
        renames = {}
        renames["encoder"] = rename(out / "encoder/owner.o", out / "encoder.o", "f0", "wjaa2_encode_hia",
                                     out / "renames/encoder")
        renames["clock-entry"] = rename(out / "clock/adapter.o", out / "clock-intermediate.o",
            "trnm_worker_now_ms_v1", "wjaa2_now_ms", out / "renames/clock-entry")
        renames["clock-reference"] = rename(out / "clock-intermediate.o", out / "clock.o",
            "wnow_millis_hia", "wjaa2_millis_hia", out / "renames/clock-reference")
        renames["millis"] = rename(out / "clock/conversion-renamed.o", out / "millis.o",
            "wnow_millis_hia", "wjaa2_millis_hia", out / "renames/millis")
        contract.require((HERE / "adapter_linux_x64.S").read_bytes() == compose_adapter.compose(),
                         "Ack-v2 complete transaction/owner forwarding composition differs")
        expected = reference(out / "reference")
        contract.require((HERE / "emitter.hepta").read_bytes() == generate(), "Ack-v2 constructor source differs")
        constructor = constructor_build.construct(out / "constructor", HERE / "emitter.hepta", contract.REQUEST, expected)
        actual = (out / "constructor/exact.output.after.raw").read_bytes()[:len(expected)]
        contract.require(actual == expected, "Executed Ack-v2 object differs from reviewed source")
        (out / "ack.o").write_bytes(actual)
        objects = {name: out / name for name in MEMBERS}
        profile = object_roster(objects)
        shutil.copy2(append_build.HERE / "owner_sections.ld", out / "owner_sections.ld")
        target = out / "owner.so"
        argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
                "--version-script=" + str(HERE / "owned.map"), "-T", str(out / "owner_sections.ld"),
                "-t", *map(str, objects.values()), "-lc", "-o", str(target)]
        observed = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        (out / "link.stdout.raw").write_bytes(observed.stdout)
        (out / "link.stderr.raw").write_bytes(observed.stderr)
        trace = observed.stdout.decode().splitlines()
        contract.require(observed.returncode == 0 and not observed.stderr and trace[:len(objects)] == list(map(str, objects.values())),
                         "Ack-v2 complete native link failed: " + observed.stderr.decode(errors="replace"))
        platform = {name: identity(name) for name in trace[len(objects):]}
        inspection = contract.append.inspect_linked(target.read_bytes(), (out / "append/reader-image.elf").read_bytes())
        _, _, symbols, _ = elf(target.read_bytes())
        public = sorted(row["name"] for row in symbols(".dynsym") if row["section"] and row["name"])
        imports = sorted(row["name"] for row in symbols(".dynsym") if not row["section"] and row["name"])
        contract.require(public == list(contract.PUBLIC) and imports == list(IMPORTS), "Ack-v2 shared public/import roster differs")
        contract.require(frozen_v1() == frozen and all(identity(path) == tools[name] for name, path in TOOLS.items())
                         and all(identity(name) == value for name, value in platform.items()), "Ack-v2 frozen/tool/platform interval changed")
        result.update(status="PASS", source_inputs=before, frozen_v1=frozen, tools=tools, platform_inputs=platform,
                      append_build=identity(out / "append/build.json"), clock_build=identity(out / "clock/build.json"),
                      encoder_build=encoder_proof, clock_source=clock_proof["source"], renames=renames,
                      constructor=constructor, member_order=list(MEMBERS), members={name: identity(path) for name, path in objects.items()},
                      native_components=profile, defined_globals=profile["defined_globals"], public=profile["public"],
                      runtime_imports=profile["runtime_imports"], reader_image=identity(out / "append/reader-image.elf"),
                      artifact=identity(target), inspection=inspection, link={"argv": argv, "trace": trace, "exit_code": observed.returncode},
                      complete_ack_append=True, genuine_hia_serialization=True, genuine_hia_clock_conversion=True,
                      genuine_hia_journal_admission=True, same_locked_read_diagnostic_owner=True,
                      clock_before_borrowed_input_allocation=True, runtime_host_business_proxy=False,
                      allocator_panic_unwind_equivalence=False, panic_source_location_equivalence=False,
                      file_caches=1, mutable_native_storage_bytes=4096)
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
    contract.require(result["status"] == "PASS" and result["source_unchanged"], "Ack-v2 source-bound build failed")
    return out / "owner.so", result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, result = build(args.output)
    print(json.dumps({"status": result["status"], "artifact": str(path), **identity(path)}))
