"""Execute original HIA constructors and emit every exact native ARM member.

This successor produces new evidence. It does not impersonate any missing
historical receipt or change the original production readers and inspectors.
"""
from pathlib import Path
import argparse
import json
import traceback

from hia.platform.worker_clock_aarch64_v1 import static_build as clock
from hia.platform.worker_process_aarch64_v1 import elf_binding
from hia.platform.worker_journal_file_aarch64_v1 import contract as file_contract
from hia.platform.worker_journal_read_aarch64_v1 import contract as reader
from hia.platform.worker_journal_read_aarch64_v1 import validator
from hia.platform.worker_journal_ack_append_aarch64_v1 import programs as ack_programs
from hia.platform.worker_journal_ack_append_aarch64_v1 import static_build as ack
from hia.platform.worker_journal_log_append_aarch64_v1 import programs as log_programs
from hia.platform.worker_journal_log_append_aarch64_v1 import static_build as log
from . import support as s

HERE = Path(__file__).resolve().parent
SCHEMA = "trnm.worker-collector-current-arm-emission.v1"
STATUS = "PASS_CURRENT_NATIVE_ARM_EMISSION"
POLICY_PRIVATE = (
    "fp64_div", "fp64_exponent", "fp64_from_u64", "fp64_jam", "fp64_mantissa",
    "fp64_mul", "fp64_pack", "fp64_product_high", "fp64_product_low", "jf_fixup",
    "jf_odd", "jf_pow10_hi", "jf_pow10_lo", "jf_pow10_m", "value_integer_size",
)


def sources():
    names = set(ack.sources()) | set(log.sources()) | set(clock.REQUIRED)
    names.update(str(path.relative_to(s.ROOT)) for path in
                 (Path(__file__), HERE / "constructor.c", Path(s.__file__)))
    result = {}
    for name in sorted(names):
        raw, mode = s.read(s.ROOT / name)
        result[name] = dict(s.identity(raw), mode=mode)
    return result


def checked(command, name, argv, **kwargs):
    value = command(name, argv, **kwargs)
    s.need(value.returncode == 0 and not value.stderr,
           "native production command failed: " + name)
    return value


def direct(api, source, directory, compiler):
    directory.mkdir(mode=0o700)
    before = s.ref(source)
    receipt, core = api.build_direct_target_object(
        source, directory / "program.o", target=s.TARGET,
        byte_exports=("f0",), toolchain_root=compiler)
    s.need(s.ref(source) == before, "original direct source changed")
    object_ref = s.ref(directory / "program.o")
    s.need(receipt["artifact_bytes"] == object_ref["identity"]["bytes"]
           and receipt["artifact_sha256"] == object_ref["identity"]["sha256"],
           "genuine direct object receipt")
    return {"object": object_ref,
            "receipt": s.save(directory / "receipt.json", receipt),
            "core": s.save(directory / "core.json", core), "source": before}


def constructor(api, source, directory, compiler, command, request, extent):
    emission = direct(api, source, directory, compiler)
    input_path, product = directory / "request.bin", directory / "product.bin"
    s.put(input_path, request, 0o600)
    executable = directory / "constructor.elf"
    checked(command, directory.name + "-link", [
        "/usr/bin/gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        "-pedantic", "-fPIE", "-pie", HERE / "constructor.c",
        emission["object"]["path"], *ack.LINK_OPTIONS, "-o", executable])
    binding = elf_binding.bind_step(s.read(Path(emission["object"]["path"]))[0],
                                    executable, "f0")
    policy = elf_binding.executable_policy(executable)
    executable_before = s.ref(executable)
    observed = checked(command, directory.name + "-execute",
                       [executable, input_path, product, str(extent)])
    summary = json.loads(observed.stdout)
    s.need(summary == {"status": "PASS", "constructor_return": extent,
                        "input_preserved": True, "output_guards": True,
                        "scratch_preserved": True}, "actual native constructor roster")
    s.need(s.ref(executable) == executable_before and s.read(input_path)[0] == request,
           "constructor artifact/input interval changed")
    raw = s.read(product)[0]
    s.need(len(raw) == extent, "complete constructor output extent")
    proof = dict(emission, executable=executable_before,
                 input=s.ref(input_path), product=s.ref(product),
                 native_execution=summary, complete_linked_hia=binding,
                 elf_policy=policy)
    s.save(directory / "constructor-proof.json", proof)
    return product, proof


def program(api, role, directory, compiler):
    if role == "log-encoder":
        receipt, core, bounded, proof = log_programs.build(api, directory, compiler)
    else:
        receipt, core, bounded, proof = ack_programs.build(api, role, directory, compiler)
    return {"object": s.ref(directory / "program.o"),
            "bounded_object": s.ref(directory / "bounded-program.o"),
            "receipt": s.save(directory / "receipt.json", receipt),
            "core": s.save(directory / "core.json", core),
            "bounded_receipt": s.save(directory / "bounded-receipt.json", bounded),
            "entry_preservation": s.save(directory / "entry-preservation.json", proof)}


def policy_localization(before, after):
    """Prove only the original fifteen helper bindings become local."""
    left, right = elf_binding.elf_parts(before), elf_binding.elf_parts(after)
    s.need(left["header"] == right["header"] and left["names"] == right["names"],
           "localized policy ELF header and section ordering")
    globals_before = sorted(row["name"] for row in left["symbols"] if row["bind"] and row["index"])
    s.need(globals_before == sorted(("f0", *POLICY_PRIVATE)), "exact original policy export roster")
    expected = []
    for row in left["symbols"]:
        value = dict(row)
        if row["name"] in POLICY_PRIVATE:
            s.need(row["bind"] == 1 and row["type"] == 2 and row["index"] > 0,
                   "original global defined policy helper")
            value["bind"] = 0
        expected.append(value)
    s.need(sorted(s.jb(row) for row in expected) == sorted(s.jb(row) for row in right["symbols"]),
           "complete symbol semantics except explicit helper localization")
    allocated, relocations = [], []
    for index, name in enumerate(left["names"]):
        old, new = list(left["sections"][index]), list(right["sections"][index])
        if name == ".symtab":
            s.need(new[7] == old[7] + len(POLICY_PRIVATE), "exact new symbol local/global boundary")
            new[7] = old[7]
        s.need(old == new, "all other section metadata unchanged: " + name)
        a, b = left["section"](index), right["section"](index)
        if name not in (".symtab", ".strtab"):
            s.need(a == b, "all non-symbol-section bytes unchanged: " + name)
        if old[2] & 2:
            allocated.append({"section": name, "identity": s.identity(a)})
        if old[1] in (4, 9):
            relocations.append({"section": name, "identity": s.identity(a)})
    s.need(left["relocations"] == right["relocations"], "every complete relocation semantic unchanged")
    s.need(sorted(row["name"] for row in right["symbols"] if row["bind"] and row["index"]) == ["f0"],
           "only original public policy entry remains global")
    return {"before": s.identity(before), "after": s.identity(after),
            "localized_helpers": list(POLICY_PRIVATE), "allocated_sections": allocated,
            "relocation_payloads": relocations, "all_other_symbol_semantics_preserved": True,
            "all_machine_bytes_and_relocations_unchanged": True}


def build(output, compiler):
    observed = s.native()
    output = Path(output).resolve()
    s.need(not output.exists() and not output.is_relative_to(s.ROOT),
           "fresh external native ARM emission output")
    output.mkdir(parents=True, mode=0o700)
    before = sources()
    s.save(output / "source-before.json", before)
    command = s.Commands(output)
    result = {"schema": SCHEMA, "status": "FAIL", "native_host": observed,
              "commands": command.rows, "self_hosted_compiler": False,
              "whole_worker_qualified": False, "production_activation": False,
              "historical_validators_changed": False,
              "business_function_execution_qualified": False}
    try:
        api, compiler_state = s.direct_api(compiler)
        constructors, programs = {}, {}
        file_image, constructors["file"] = constructor(
            api, s.ROOT / "hia/platform/worker_journal_file_aarch64_v1/emitter.hepta",
            output / "file-constructor", compiler, command,
            file_contract.REQUEST, file_contract.IMAGE_BYTES)
        file_contract.inspect_image(s.read(file_image)[0])

        validator.build(api, output / "reader-validator", compiler)
        linked = output / "reader-validator/linked.elf"
        text = output / "reader-validator/linked-text.bin"
        checked(command, "reader-validator-link", [
            "/usr/bin/ld", "--build-id=none", "-z", "max-page-size=4096",
            "-Ttext=" + hex(reader.VALIDATOR_IMAGE_AT),
            "--defsym=abort=" + hex(reader.ABORT_ENTRY), "-e", "f0",
            output / "reader-validator/validator.o", "-o", linked])
        checked(command, "reader-validator-text", [
            "/usr/bin/objcopy", "-O", "binary", "--only-section=.text", linked, text])
        validator_text = s.read(text)[0]
        s.need(s.identity(validator_text) == {
            "bytes": reader.VALIDATOR_TEXT_BYTES, "sha256": reader.VALIDATOR_TEXT_SHA256},
            "complete original linked validator text")
        image, constructors["reader"] = constructor(
            api, s.ROOT / "hia/platform/worker_journal_read_aarch64_v1/emitter.hepta",
            output / "reader-constructor", compiler, command,
            reader.REQUEST + validator_text, reader.IMAGE_BYTES)
        reader.inspect_image(s.read(image)[0])
        s.need(s.read(image)[0][reader.FILE_IMAGE_AT:] == s.read(file_image)[0],
               "actual native File constructor embedded unchanged in Reader")

        objects = output / "objects"
        objects.mkdir()
        for role, source, request, extent in (
            ("ack-adapter", "worker_journal_ack_append_aarch64_v1/emitter.hepta",
             (3549486662432148055).to_bytes(8, "little"), 4040),
            ("append-shared", "worker_journal_ack_append_aarch64_v1/append_shared_emitter.hepta",
             (3550891808529664599).to_bytes(8, "little") + s.read(image)[0], 70304),
            ("log-adapter", "worker_journal_log_append_aarch64_v1/emitter.hepta",
             (3549486662432868951).to_bytes(8, "little"), 4016),
        ):
            product, constructors[role] = constructor(
                api, s.ROOT / "hia/platform" / source, output / (role + "-constructor"),
                compiler, command, request, extent)
            s.put(objects / (role + ".o"), s.read(product)[0])
        for role, public in (("append-policy", "f0"),
                             ("ack-encoder", "wjaa_encode_hia"),
                             ("log-encoder", "wjla_encode_hia")):
            programs[role] = program(api, role, output / (role + "-direct"), compiler)
            raw_path = Path(programs[role]["object"]["path"])
            target = objects / (role + ".o")
            if public == "f0":
                normalized = raw_path.parent / "normalized-program.o"
                checked(command, "policy-object-normalization", ["/usr/bin/objcopy", raw_path, normalized])
                programs[role]["normalization"] = elf_binding.public_symbol_adaptation(
                    s.read(raw_path)[0], s.read(normalized)[0], "f0")
                arguments = ["/usr/bin/objcopy"]
                for name in POLICY_PRIVATE:
                    arguments.extend(("--localize-symbol", name))
                checked(command, "policy-private-helper-bindings", [*arguments, normalized, target])
                programs[role]["helper_localization"] = policy_localization(
                    s.read(normalized)[0], s.read(target)[0])
                programs[role]["normalized_object"] = s.ref(normalized)
            else:
                checked(command, role + "-public-symbol", [
                    "/usr/bin/objcopy", "--redefine-sym", "f0=" + public, raw_path, target])
                programs[role]["public_symbol_adaptation"] = elf_binding.public_symbol_adaptation(
                    s.read(raw_path)[0], s.read(target)[0], public)

        programs["clock-millis"] = direct(api, s.ROOT / clock.SOURCE,
                                           output / "clock-direct", compiler)
        raw_clock = Path(programs["clock-millis"]["object"]["path"])
        checked(command, "clock-public-symbol", ["/usr/bin/objcopy", "--redefine-sym",
                "f0=wnow_millis_hia", raw_clock, objects / "clock-millis.o"])
        programs["clock-millis"]["public_symbol_adaptation"] = elf_binding.public_symbol_adaptation(
            s.read(raw_clock)[0], s.read(objects / "clock-millis.o")[0], "wnow_millis_hia")
        checked(command, "clock-adapter", ["/usr/bin/gcc", "-c", "-x", "assembler-with-cpp",
            s.ROOT / "hia/platform/worker_clock_aarch64_v1/adapter_linux_aarch64.S",
            "-o", objects / "clock-adapter.o"])
        all_expected = dict(ack.EXPECTED_OBJECTS, **log.EXPECTED_OBJECTS)
        object_refs = {role: s.ref(objects / (role + ".o")) for role in all_expected}
        result["emitted_objects"] = object_refs
        s.need(all(row["identity"] == all_expected[role] for role, row in object_refs.items()),
               "all eight complete original ARM objects")

        archives = {}
        for label, module in (("ack", ack), ("log", log)):
            target = objects / ("libtrnm_worker_" + label + "_append_hia.a")
            checked(command, label + "-deterministic-archive", [
                "/usr/bin/ar", "crsD", target, *[role + ".o" for role in module.MEMBERS]], cwd=objects)
            raw = s.read(target)[0]
            members = clock.archive_members(raw)
            s.need(list(members) == [role + ".o" for role in module.MEMBERS]
                   and all(members[role + ".o"] == s.read(objects / (role + ".o"))[0]
                           for role in module.MEMBERS)
                   and s.identity(raw) == module.EXPECTED_ARCHIVE,
                   "actual exact ordered deterministic " + label + " archive")
            archives[label] = s.ref(target)

        fixture_directory = output / "clock-fixture"
        fixture_directory.mkdir()
        fixture = fixture_directory / "libtrnm_clock_fixture.so"
        checked(command, "clock-fixture", [
            "/usr/bin/gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
            "-fPIC", "-shared", "-Wl,-z,noexecstack", "-Wl,--build-id=none",
            "-Wl,-soname,libtrnm_clock_fixture.so",
            s.ROOT / "hia/platform/worker_clock/qualification/clock_fixture.c", "-o", fixture])
        elf_binding.executable_policy(fixture)
        after = sources()
        s.need(after == before, "native emission source interval changed")
        s.need(all(row["tool_before"] == row["tool_after"] and row["exit_code"] == 0
                   and not row["timed_out"] and row["launch_error"] is None
                   for row in command.rows), "complete successful native emission command roster")
        result.update(status=STATUS, compiler_state=compiler_state, source_before=before,
                      source_after=after, source_unchanged=True, objects=object_refs,
                      reader=s.ref(image), file_image=s.ref(file_image),
                      validator={path.name: s.ref(path) for path in
                                 sorted((output / "reader-validator").iterdir()) if path.is_file()},
                      ack_archive=archives["ack"], log_archive=archives["log"],
                      clock_fixture=s.ref(fixture), native_constructors=constructors,
                      direct_programs=programs, native_constructor_executions=5,
                      complete_original_object_identity=True)
        return result
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        s.save(output / "source-after.json", sources())
        s.save(output / "result.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    args = parser.parse_args()
    observed = build(args.output, args.compiler)
    print(json.dumps({"status": observed["status"], "output": str(args.output)}, sort_keys=True))
