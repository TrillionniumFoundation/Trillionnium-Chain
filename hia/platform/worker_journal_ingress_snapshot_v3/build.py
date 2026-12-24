"""Build the new same-read UTF-8 owner around freshly bound unchanged HIA bodies."""
from pathlib import Path
import json
import os
import shutil
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_journal_ingress_snapshot_v2 import build as previous
from hia.platform.worker_journal_ingress_snapshot_v3 import contract, compose_adapter, compose_reader
from hia.platform.worker_journal_ingress_snapshot_v3.authoring import generate_emitter, generate_reader
from hia.platform.worker_journal_typed_read import build as typed_build
from hia.platform.worker_journal_ack_decode import build as decoder_build
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
identity, save = previous.identity, previous.save


def frozen_v2():
    expected = json.loads((HERE / "frozen_v2.json").read_bytes())["source_inputs"]
    actual = {name: identity(ROOT / name) for name in expected}
    contract.require(actual == expected, "Frozen v2 source changed; it cannot be promoted through v3")
    return actual


def sources():
    paths = {ROOT / name for name in previous.sources()}
    paths.update(path for path in HERE.rglob("*") if path.is_file() and "__pycache__" not in path.parts)
    test = ROOT / "hia/tests/test_worker_journal_ingress_snapshot_v3.py"
    if test.exists():
        paths.add(test)
    return {path.relative_to(ROOT).as_posix(): identity(path) for path in sorted(paths)}


def construct(directory, source, request, expected):
    directory.mkdir()
    calls = []
    with NativeModule(source, backend="selfhost", byte_exports=("f0",)) as module:
        for name, supplied, size, result in (
            ("exact", request, len(expected) + 17, len(expected)),
            ("short-output", request, len(expected) - 1, 0xfffffffe),
            ("short-input", request[:-1], len(expected), 0xfffffffe),
            ("wrong-tag", b"wrongtag" + request[8:], len(expected), 0xfffffffe),
        ):
            arguments = [supplied, b"\xa5" * size, b"unchanged-constructor-scratch"]
            observed = module.call("f0", arguments, timeout=60).require_returned()
            wanted = [supplied, expected + b"\xa5" * 17, arguments[2]] if name == "exact" else arguments
            contract.require(observed.abi_status == 0 and observed.value == result and observed.arguments == wanted,
                             "Actual v3 HIA constructor differs: " + name)
            for index, label in enumerate(("input", "output", "scratch")):
                (directory / (name + "." + label + ".before.raw")).write_bytes(arguments[index])
                (directory / (name + "." + label + ".after.raw")).write_bytes(observed.arguments[index])
            calls.append({"case": name, "value": observed.value, "abi_status": observed.abi_status})
        receipt, document = module.receipt, module.document
        contract.require(not receipt["claims"]["fallback_used"] and not receipt["claims"]["python_emitter_used"],
                         "V3 constructor selected a host fallback")
        shutil.copy2(module.library, directory / "executed.so")
    save(directory / "receipt.json", receipt)
    save(directory / "core.json", document)
    from hepta.hia_agent_assembly import render_assembly
    selected = dict(document)
    selected["module"] = "selfhost_elf"
    wire = render_assembly(selected).encode()
    (directory / "source.wire").write_bytes(wire)
    compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    reproduced, invocation = decoder_build.held_producer(directory / "held-compiler", wire, compiler)
    contract.require(contract.digest(reproduced) == receipt["object_sha256"],
                     "Held compiler did not reproduce the executed v3 constructor")
    return {"receipt": receipt, "calls": calls, "held_compiler": invocation}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    frozen = frozen_v2()
    before = sources()
    save(out / "source-before.json", before)
    result = {"schema": "trnm.worker-journal-ingress-snapshot-build.v3", "status": "FAIL",
              "whole_worker_native": False, "production_activation": False, "retirement_accepted": False,
              "unchanged_v2_combined_deadline_closed": False}
    try:
        for name in before:
            target = out / "source" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        tools = {name: identity(path) for name, path in typed_build.TOOLS.items()}
        # Fresh upstream construction binds the unchanged parser/digest/capture
        # bodies. Its product is not selected by a v3 runtime call.
        _, base_proof = previous.build(out / "base-v2")
        base = out / "base-v2"
        text = (base / "typed/reader/validator/validator.text").read_bytes()
        contract.require((HERE / "reader_adapter_linux_x64.S").read_bytes() == compose_reader.compose()
                         and identity(HERE / "reader_adapter_linux_x64.S")["sha256"] == contract.READER_ASSEMBLY_SHA256,
                         "New reader source differs from its checked ownership splice")
        reader_image, body = generate_reader.reference(text)
        contract.reader(reader_image)
        contract.require((HERE / "reader_emitter.hepta").read_bytes() == generate_reader.generate(text),
                         "New reader HIA constructor source differs")
        reader_constructor = construct(out / "reader-constructor", HERE / "reader_emitter.hepta",
                                       contract.READER_REQUEST + text, reader_image)
        (out / "reader-image.elf").write_bytes(reader_image)
        (out / "reader-body.text").write_bytes(body)
        reader_argv = ["/usr/bin/as", "--64", HERE / "reader_adapter_linux_x64.S", "-o", out / "reader-adapter.o"]
        assembled = subprocess.run(reader_argv, capture_output=True, timeout=30)
        (out / "reader-assemble.stdout.raw").write_bytes(assembled.stdout)
        (out / "reader-assemble.stderr.raw").write_bytes(assembled.stderr)
        contract.require(assembled.returncode == 0 and not assembled.stdout and not assembled.stderr,
                         "Reviewed v3 reader assembly failed")
        symbols = subprocess.check_output(["/usr/bin/readelf", "-sW", out / "reader-adapter.o"], timeout=15)
        (out / "reader-symbols.raw").write_bytes(symbols)
        for name, offset in contract.original_reader.ENTRIES.items():
            selected = [line.split() for line in symbols.decode().splitlines() if line.split()[-1:] == ["wjr_" + name]]
            contract.require(len(selected) == 1 and int(selected[0][1], 16) == offset - contract.ENTRY,
                             "New private reader entry offset differs: " + name)
        contract.require((HERE / "adapter_linux_x64.S").read_bytes() == compose_adapter.compose(),
                         "New snapshot source differs from its checked ownership splice")
        owner = generate_emitter.reference(reader_image, out / "reference")
        contract.inspect_object(owner)
        contract.require((HERE / "emitter.hepta").read_bytes() == generate_emitter.generate(reader_image),
                         "V3 snapshot HIA constructor source differs")
        constructor = construct(out / "constructor", HERE / "emitter.hepta", contract.REQUEST + reader_image, owner)
        (out / "owner.o").write_bytes(owner)
        components, objects, consumed = {}, [out / "owner.o"], {}
        for name, raw_path, renamed_path in (
            ("wjt_plan", base / "typed/wjt_plan/owner.o", base / "typed/wjt_plan.o"),
            ("wjt_ack", base / "typed/wjt_ack/owner.o", base / "typed/wjt_ack.o"),
            ("wjt_ingress", base / "typed/wjt_ingress/owner.o", base / "typed/wjt_ingress.o"),
            ("wjt_digest", base / "digest/owner.o", base / "wjt_digest.o"),
            ("wjt_capture", base / "capture/owner.o", base / "wjt_capture.o"),
        ):
            contract.require(base_proof["link_objects"][str(renamed_path)] == identity(renamed_path),
                             "Fresh unchanged component differs from its actual v2 link input")
            components[name] = raw_path.read_bytes()
            consumed[str(raw_path)] = identity(raw_path)
            consumed[str(renamed_path)] = identity(renamed_path)
            target = out / (name + ".o")
            shutil.copy2(renamed_path, target)
            objects.append(target)
        target = out / "owner.so"
        link = ["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
                "--version-script=" + str(HERE / "owned.map"), "-T",
                str(HERE.parent / "worker_journal_typed_read/owner_sections.ld"), "-t",
                *map(str, objects), "-lc", "-o", str(target)]
        completed = subprocess.run(link, capture_output=True, timeout=30,
                                   env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        (out / "link.stdout.raw").write_bytes(completed.stdout)
        (out / "link.stderr.raw").write_bytes(completed.stderr)
        contract.require(completed.returncode == 0 and not completed.stderr, "V3 native link failed")
        trace = completed.stdout.decode().splitlines()
        contract.require(trace[:len(objects)] == list(map(str, objects)), "V3 native link inputs differ")
        platform = {name: identity(name) for name in trace[len(objects):]}
        inspection = typed_build.inspect_linked(target.read_bytes(), reader_image, "shared", components)
        exports = subprocess.check_output(["/usr/bin/nm", "-D", "--defined-only", target], timeout=15)
        (out / "exports.raw").write_bytes(exports)
        contract.require([line.split()[-1] for line in exports.decode().splitlines()] == list(contract.PUBLIC),
                         "V3 public symbol roster differs")
        contract.require(all(identity(name) == expected for name, expected in consumed.items())
                         and all(identity(name) == expected for name, expected in platform.items())
                         and all(identity(path) == tools[name] for name, path in typed_build.TOOLS.items())
                         and frozen_v2() == frozen, "V3 build changed a frozen component or producer")
        target.chmod(0o500)
        result.update(status="PASS", source_inputs=before, frozen_v2=frozen, base_v2_build=base_proof,
                      reader_constructor=reader_constructor, constructor=constructor,
                      reader_image=identity(out / "reader-image.elf"), owner_object=identity(out / "owner.o"),
                      native_components=consumed, build_tools=tools, platform_inputs=platform,
                      link={"argv": link, "exit_code": completed.returncode, "traced_inputs": trace},
                      elf=inspection, artifact=identity(target), reader_utf8_allocation_retained=True,
                      same_raw_allocation_not_recopied=True, real_file_dropped_before_failure_publication=True,
                      genuine_hia_validator_and_record_business_code=True, runtime_host_business_proxy=False)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources()
        save(out / "source-after.json", after)
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        save(out / "build.json", result)
    contract.require(result["status"] == "PASS" and result["source_unchanged"], "V3 source-bound build failed")
    return target, result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    library, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "library": str(library), "artifact": proof["artifact"]}))
