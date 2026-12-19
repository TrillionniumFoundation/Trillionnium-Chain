"""Run unchanged and composed ingress code in ordinary C/C++ static consumers."""
from pathlib import Path
import argparse
import json
import traceback

from . import build, fixtures

require, identity, save = build.require, build.identity, build.save


def inspect_reference(path, original_object):
    """Retain all original entry/helper bytes used for the paired observations."""
    raw, source = Path(path).read_bytes(), Path(original_object).read_bytes()
    _, sections, symbols, _ = build.elf(raw)
    _, original_sections, original_symbols, _ = build.elf(source)
    rows = [row for row in symbols(".symtab") if row["name"] == "f0" and row["section"]]
    entries = [row for row in original_symbols(".symtab") if row["name"] == "f0" and row["section"]]
    require(len(rows) == len(entries) == 1, "Actual original comparison entry is missing or duplicated")
    section = next(value for value in sections.values() if value["index"] == rows[0]["section"])
    original_text = original_sections[".text"]["data"]
    at = rows[0]["value"] - entries[0]["value"] - section["address"]
    require(section["flags"] == 6 and at >= 0
            and section["data"][at:at + len(original_text)] == original_text,
            "Complete unchanged original comparison instructions differ")
    return {"artifact": identity(raw), "original_object": identity(source),
            "complete_original_text": identity(original_text), "original_entry": "f0"}


def qualify(output):
    out = Path(output).resolve()
    require(not out.is_relative_to(build.ROOT), "Keep static qualification outside source")
    out.mkdir(parents=True, exist_ok=False)
    before = build.sources()
    save(out / "source-before.json", before)
    result = {"schema": build.SCHEMA + ".qualification", "status": "FAIL", "source_unchanged": False,
              "original_business_kernel_changed": False, "ordinary_worker_selected": False,
              "ordinary_worker_runtime_accepted": False, "production_activation": False,
              "whole_worker_native": False, "retirement_accepted": False}
    try:
        archive, manifest = build.build(out / "native")
        rows = fixtures.write(out / "fixtures.bin")
        save(out / "fixtures.json", {"cases": rows, "artifact": identity(out / "fixtures.bin")})
        source = build.HERE / "qualification/client.c"
        original = out / "native/native/original.o"
        script = out / "native/owner_sections.ld"
        consumers = []
        for compiler_name, standard, language in (("cc", "c11", "c"), ("c++", "c++17", "c++")):
            compiler = Path("/usr/bin", compiler_name).resolve(strict=True)
            compiler_before = identity(compiler)
            for optimization in ("-O0", "-O2"):
                name = standard.replace("+", "p") + optimization
                binary = out / (name + "-static")
                build.command(out / "commands" / (name + "-compile"), [compiler, "-x", language,
                    "-std=" + standard, optimization, "-Wall", "-Wextra", "-Werror", "-pedantic",
                    "-fPIE", "-pie", source, "-x", "none", original,
                    "-Wl,--whole-archive", archive, "-Wl,--no-whole-archive", "-Wl,-T," + str(script),
                    "-Wl,-z,noexecstack,-z,relro,-z,now,--as-needed", "-o", binary],
                    inputs=(compiler, source, original, archive, script))
                native_inspection = build.inspect_consumer(binary, out / "native")
                reference_inspection = inspect_reference(binary, original)
                require(native_inspection["artifact"] == reference_inspection["artifact"],
                        "Original and composed inspection did not see the same image")
                raw = build.command(out / "commands" / (name + "-execute"), [binary, out / "fixtures.bin"],
                                    inputs=(binary, out / "fixtures.bin"), timeout=60)
                observed = json.loads(raw)
                kinds = observed["result_kinds"]
                require(observed["status"] == "PASS" and observed["ordinary_cases"] == len(rows)
                        and len(kinds) == 4 and all(type(value) is int and value > 0 for value in kinds)
                        and sum(kinds) == len(rows)
                        and observed["paired_calls"] == len(rows) * 7 - kinds[1]
                        and observed["complete_buffers"] and observed["input_preserved"]
                        and not observed["runtime_observer"], "Ordinary paired observation is incomplete")
                require(identity(binary) == native_inspection["artifact"]
                        and identity(compiler) == compiler_before, "Compiler or final consumer changed")
                consumers.append({"compiler": {"path": str(compiler), **compiler_before},
                                  "language": standard, "optimization": optimization,
                                  "native": native_inspection, "reference": reference_inspection,
                                  "observation": observed})
        require(len(consumers) == 4, "Incomplete C/C++ static consumer roster")
        result.update(status="PASS", native_manifest=identity(out / "native/static-owner.json"),
                      archive=manifest["archive"], defined_globals=manifest["defined_globals"],
                      exact_native_object_count=manifest["exact_native_object_count"],
                      fixture_cases=len(rows), consumers=consumers,
                      complete_original_code_compared=True, complete_final_elf_inspected=True,
                      original_rust_comparator_rerun=False, resource_failure_equivalence=False)
    except Exception as error:
        result["failure"] = repr(error)
        (out / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        after = build.sources()
        save(out / "source-after.json", after)
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        save(out / "result.json", result)
    require(result["status"] == "PASS" and result["source_unchanged"], "Static ingress qualification failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({key: result[key] for key in ("schema", "status", "source_unchanged",
                     "fixture_cases", "exact_native_object_count", "defined_globals")}, sort_keys=True))
