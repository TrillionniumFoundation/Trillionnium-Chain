"""Link the exact HIA-built Ingress v3 owner and five original operations.

This command is a native build step. Emission and complete semantic qualification
remain explicit separate steps; it never reports a whole Worker or Cargo PASS.
"""
from pathlib import Path
import argparse
import json
import os
import platform
import re
import stat
import struct
import subprocess
import time
import traceback
from . import contract as c
from .elf_binding import elf, symkey, relkey, object_binding


def link(output, owner_path, reader_path, operations_path):
    output = Path(output).absolute()
    c.need(not output.exists() and not output.is_symlink()
           and output.parent.resolve() == output.parent, "Fresh canonical build directory required")
    c.need(platform.system() == "Linux" and platform.machine() == "aarch64",
           "Native Linux AArch64 linker required")
    output.mkdir(mode=0o700)
    commands, originals = [], {}
    source_before = c.sources()

    def put(name, raw):
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        path.chmod(0o600)
        c.need(c.read(path) == raw, "Complete persisted build output")
        return {"path": str(path), "identity": c.identity(raw)}

    def save(name, value):
        return put(name, c.jb(value))

    def read_input(path):
        path = Path(path)
        raw = c.read(path)
        before = (raw, stat.S_IMODE(path.stat().st_mode))
        if str(path) in originals:
            c.need(originals[str(path)] == before, "Input changed between reads")
        originals[str(path)] = before
        return raw

    def fixed(ref):
        raw = read_input(ref["path"])
        c.exact(raw, ref["identity"], ref["path"])
        return raw

    def run(name, argv, timeout=60):
        argv = list(map(str, argv))
        started = time.monotonic_ns()
        try:
            completed = subprocess.run(argv, cwd=output, capture_output=True, timeout=timeout)
            code, stdout, stderr, timed_out = completed.returncode, completed.stdout, completed.stderr, False
        except subprocess.TimeoutExpired as failure:
            code, stdout, stderr, timed_out = None, failure.stdout or b"", failure.stderr or b"", True
        row = {"name": name, "argv": argv, "cwd": str(output), "returncode": code,
               "timed_out": timed_out, "timeout_seconds": timeout,
               "started_monotonic_ns": started, "finished_monotonic_ns": time.monotonic_ns(),
               "stdout": put("commands/" + name + "/stdout.raw", stdout),
               "stderr": put("commands/" + name + "/stderr.raw", stderr)}
        commands.append(row)
        save("commands/" + name + "/command.json", row)
        c.need(code == 0 and not timed_out and not stderr, "Actual native build operation failed: " + name)
        return stdout

    result = {"schema": "trnm.ingress-v3.arm-native-build.v1", "status": "FAIL", "commands": commands,
              "semantic_qualification_executed": False, "whole_worker_qualified": False}
    try:
        owner, reader = read_input(owner_path), read_input(reader_path)
        c.inspect_owner(owner, reader)
        manifest_raw = read_input(operations_path)
        manifest = json.loads(manifest_raw)
        rows = manifest["programs"]
        c.need([row["role"] for row in rows] == list(c.OPERATIONS), "Exact five original operation inputs")
        save("source-before.json", source_before)
        save("supplied-operation-manifest.json", manifest)
        owner_ref = put("owner.o", owner)
        put("reader-image.elf", reader)
        objects, proofs = [Path(owner_ref["path"])], {}
        for row in rows:
            role = row["role"]
            raw = fixed(row["object"])
            reference = fixed(row["bounded_reference"])
            receipt = json.loads(fixed(row["receipt"]))
            reference_receipt = json.loads(fixed(row["bounded_receipt"]))
            core = fixed(row["core"])
            proof = c.verify_operation(role, raw, receipt, core, reference, reference_receipt)
            proofs[role] = save(role + "-core-and-entry-proof.json", proof)
            put(role + ".bounded-reference.o", reference)
            put(role + ".core.json", core)
            save(role + ".receipt.json", receipt)
            save(role + ".bounded-receipt.json", reference_receipt)
            h, sections, symbols, relocations = elf(raw)
            c.need(h[1] == 1, "Original relocatable operation")
            names = sorted(s["name"] for s in symbols[".symtab"]
                           if s["bind"] == 1 and s["section"] not in ("UND", "ABS"))
            c.need(names == c.OPERATIONS[role]["defined"] and "f0" in names,
                   "Original complete operation exports")
            localize = [name for name in names if name != "f0"]
            original = put(role + ".original.o", raw)
            target = output / (role + ".o")
            run(role + "-private-link-names",
                ["/usr/bin/objcopy", "--redefine-sym", "f0=" + role,
                 *["--localize-symbol=" + name for name in localize], original["path"], target], 30)
            changed = c.read(target)
            h2, sections2, symbols2, relocations2 = elf(changed)
            c.need(h[1:3] == h2[1:3] and set(sections) == set(sections2), "Original object sections and ISA")
            c.need(sorted(symkey(s, {"f0": role}, localize) for s in symbols[".symtab"])
                   == sorted(symkey(s) for s in symbols2[".symtab"]), "Only private symbol names and bindings change")
            c.need(sorted(relkey(r, {"f0": role}, localize) for r in relocations)
                   == sorted(relkey(r) for r in relocations2), "Complete original relocation semantics")
            for name, section in sections.items():
                after = sections2[name]
                if name not in (".symtab", ".strtab", ".shstrtab") and section["type"] != 4:
                    c.need(raw[section["offset"]:section["offset"] + section["size"]]
                           == changed[after["offset"]:after["offset"] + after["size"]],
                           "Complete original section payload: " + name)
            objects.append(target)
        linker = put("owner_sections.ld", c.read(c.HERE / "owner_sections.ld"))
        version = put("owned.map", ("{ global: " + "; ".join(c.PUBLIC_SYMBOLS) + "; local: *; };\n").encode())
        library = output / "owner.so"
        trace = run("link-six-original-objects",
                    ["/usr/bin/ld", "-m", "aarch64linux", "-shared", "-z", "defs",
                     "-z", "noexecstack", "-z", "relro", "-z", "now",
                     "-z", "max-page-size=4096", "-z", "separate-code",
                     "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
                     "--version-script=" + version["path"], "-T", linker["path"], "-t",
                     *objects, "-lc", "-o", library]).decode().splitlines()
        c.need(trace[:6] == list(map(str, objects)), "All six actual objects linked in order")
        platform_inputs = []
        for index, name in enumerate(trace[6:]):
            path = Path(name)
            c.need(path.is_absolute() and path.is_file(), "Actual ordinary platform link input")
            platform_inputs.append({"original_path": name, "resolved": str(path.resolve()),
                                    "retained": put("platform/" + str(index) + ".bin", c.read(path.resolve()))})
        inspection = run("complete-linked-elf",
                         ["/usr/bin/readelf", "-h", "-l", "-S", "-s", "-r", "-d", "--wide", library])
        plt_text = run("actual-platform-plt", ["/usr/bin/objdump", "-d", "-j", ".plt", library]).decode()
        plt = {name: int(value, 16) for value, name in re.findall(r"^([0-9a-f]+) <([^<>]+)@plt>:$", plt_text, re.M)}
        c.need(set(plt) == {"abort", "memcpy", "memset"}, "Only original libc imports")
        image = c.read(library)
        h, sections, symbols, relocations = elf(image)
        c.need(h[1] == 3 and h[4] == 0 and h[9] == 56, "Ordinary callable shared image")
        segments = [struct.unpack_from("<IIQQQQQQ", image, h[5] + 56*i) for i in range(h[10])]
        c.need(all(not (s[1] & 1 and s[1] & 2) for s in segments if s[0] == 1), "No writable executable segment")
        stacks = [s for s in segments if s[0] == 0x6474E551]
        c.need(len(stacks) == 1 and stacks[0][1] == 6
               and any(s[0] == 0x6474E552 for s in segments), "Non-executable stack and actual RELRO")
        rx, rw = sections[".wjt_read_rx"], sections[".wjt_read_rw"]
        c.need(rx["size"] == c.RX_BYTES and rw["size"] == c.RW_BYTES
               and rw["addr"] == rx["addr"] + c.RX_BYTES
               and rx["flags"] == 6 and rw["flags"] == 3, "Exact embedded reader relative geometry")
        c.need(image[rx["offset"]:rx["offset"] + c.RX_BYTES]
               + image[rw["offset"]:rw["offset"] + c.RW_BYTES] == reader,
               "Complete actual HIA reader bytes retained")
        defined = sorted(s["name"] for s in symbols[".dynsym"] if s["section"] != "UND" and s["bind"] in (1, 2))
        undefined = sorted(s["name"] for s in symbols[".dynsym"] if s["section"] == "UND" and s["name"])
        c.need(defined == c.PUBLIC_SYMBOLS and undefined == sorted(plt), "Twelve original callable exports; only libc imports")
        c.need(re.findall(rb"\(NEEDED\).*?\[([^\]]+)\]", inspection) == [b"libc.so.6"], "Ordinary libc-only runtime")
        bindings = [object_binding(owner, image, "trnm_worker_journal_ingress_snapshot_read_v3", plt)]
        bindings.extend(object_binding(c.read(path), image, role, plt)
                        for role, path in zip(c.OPERATIONS, objects[1:]))
        result.update(status="EXACT_HIA_OWNER_AND_FIVE_ORIGINAL_OPERATIONS_LINKED",
                      actual_command_count=len(commands), library={"path": str(library), "identity": c.identity(image)},
                      operation_proofs=proofs, complete_text_bindings=bindings, platform_inputs=platform_inputs,
                      reader=c.READER, owner=c.OWNER, source_before=source_before,
                      actual_hia_execution_claimed_by_this_build=False)
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        errors = []
        for name, (raw, mode) in originals.items():
            if c.read(name) != raw or stat.S_IMODE(Path(name).stat().st_mode) != mode:
                errors.append(name)
        source_after = c.sources()
        if source_after != source_before:
            errors.append("complete-declared-source-interval")
        result.update(source_after=source_after, final_guard_errors=errors)
        if errors:
            result["status"] = "FAIL"
        save("result.json", result)
    c.need(result["status"] == "EXACT_HIA_OWNER_AND_FIVE_ORIGINAL_OPERATIONS_LINKED",
           "Native build failed; complete original failure remains in result.json")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", required=True, type=Path)
    parser.add_argument("--reader", required=True, type=Path)
    parser.add_argument("--operations", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    value = link(args.output, args.owner, args.reader, args.operations)
    print(json.dumps({"status": value["status"], "library": value["library"]}, sort_keys=True))


if __name__ == "__main__":
    main()
