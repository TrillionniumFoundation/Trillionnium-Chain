"""Fresh whole-CAS construction with the unchanged v3 raw failure reader."""
from pathlib import Path
import argparse
import json
import shutil
import subprocess

from hia.platform.build import new_output
from hia.platform.worker_journal_replace import build as previous
from hia.platform.worker_journal_ingress_snapshot_v3 import build as reader_build
from hia.platform.worker_journal_ingress_snapshot_v3 import compose_reader
from hia.platform.worker_journal_ingress_snapshot_v3.authoring import generate_reader
from hia.platform.worker_journal_replace_v2 import contract, compose_adapter, compose_normal
from hia.platform.worker_journal_replace_v2.authoring.generate_emitter import reference, generate
from hia.tools.toolchain import pinned_toolchain

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
identity, save = previous.identity, previous.save
TOOLS = previous.TOOLS


def frozen_v1():
    expected = json.loads((HERE / "frozen_v1.json").read_bytes())["source_inputs"]
    actual = {name: identity(ROOT / name) for name in expected}
    contract.require(actual == expected, "Frozen whole replacement v1 changed")
    return actual


def sources():
    names = set(previous.sources()) | set(reader_build.sources())
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    wrapper = "hia/tests/test_worker_journal_replace_v2.py"
    if (ROOT / wrapper).is_file():
        names.add(wrapper)
    return {name: identity(ROOT / name) for name in sorted(names)}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    frozen, frozen_reader = frozen_v1(), reader_build.frozen_v2()
    before = sources()
    save(out / "source-before.json", before)
    tools = {name: identity(path) for name, path in TOOLS.items()}
    result = {"schema": "trnm.worker-journal-replace-build.v2", "status": "FAIL",
              "whole_worker_native": False, "production_activation": False,
              "retirement_accepted": False, "semantic_qualification_by_this_build": False}
    try:
        for name in before:
            target = out / "source" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        # Build v1 in full. Its encoder, digest, lock and writer are actual
        # compiler products. Its old failed reader is never selected by v2.
        _, previous_proof = previous.build(out / "base-v1")
        base = out / "base-v1"
        contract.require(previous_proof["status"] == "PASS"
                         and previous_proof["source_inputs"] == previous_proof["source_after"],
                         "Frozen whole replacement construction failed")
        text = (base / "reader/validator/validator.text").read_bytes()
        raw_reader_here = reader_build.HERE
        contract.require((raw_reader_here / "reader_adapter_linux_x64.S").read_bytes()
                         == compose_reader.compose()
                         and identity(raw_reader_here / "reader_adapter_linux_x64.S")["sha256"]
                         == contract.failed_reader.READER_ASSEMBLY_SHA256,
                         "V3 raw ownership splice changed")
        reader_expected, reader_body = generate_reader.reference(text)
        contract.failed_reader.reader(reader_expected)
        contract.require((raw_reader_here / "reader_emitter.hepta").read_bytes()
                         == generate_reader.generate(text), "V3 raw constructor source differs")
        reader_constructor = reader_build.construct(out / "reader-constructor",
            raw_reader_here / "reader_emitter.hepta", contract.failed_reader.READER_REQUEST + text,
            reader_expected)
        reader = (out / "reader-constructor/exact.output.after.raw").read_bytes()[:len(reader_expected)]
        contract.require(reader == reader_expected, "Executed raw reader output differs")
        (out / "reader-image.elf").write_bytes(reader)
        (out / "reader-body.text").write_bytes(reader_body)
        lock = (base / "lock/owner.elf").read_bytes()
        contract.images(reader, lock)
        contract.require((HERE / "adapter_linux_x64.S").read_bytes() == compose_adapter.compose()
                         and (HERE / "normal_linux_x64.inc").read_bytes() == compose_normal.compose(),
                         "Whole replacement v2 ownership-only splice differs")
        expected = reference(reader, lock, out / "reference")
        contract.require((HERE / "emitter.hepta").read_bytes() == generate(reader, lock),
                         "Replacement v2 HIA constructor source differs")
        constructor = reader_build.construct(out / "constructor", HERE / "emitter.hepta",
                                             contract.REQUEST + lock[:8192] + reader, expected)
        owner = (out / "constructor/exact.output.after.raw").read_bytes()[:len(expected)]
        contract.require(owner == expected, "Executed v2 owner differs from reviewed assembly")
        (out / "owner.o").write_bytes(owner)
        components = {}
        for name, source, target, old, new in (
            ("writer", base / "writer/owner.o", base / "writer-owned.o", "_start", "wjr_writer_unused_start"),
            ("encode", base / "encode.o", base / "encode-owned.o", "f0", "wjr_encode"),
            ("digest", base / "digest.o", base / "digest-owned.o", "f0", "wjr_digest"),
        ):
            proof = contract.verify_renamed_object(source.read_bytes(), target.read_bytes(), old, new)
            destination = out / (name + "-owned.o")
            shutil.copy2(target, destination)
            contract.require(destination.read_bytes() == target.read_bytes(), "Actual upstream object copy differs")
            components[name] = {"source": identity(source), "consumed": identity(target), "rename": proof}
        objects = [out / name for name in ("owner.o", "writer-owned.o", "encode-owned.o", "digest-owned.o")]
        links, artifacts, platform = {}, {}, {}
        for kind, filename in (("shared", "owner.so"), ("normal", "owner.elf")):
            target = out / filename
            argv = [str(TOOLS["ld"]), "-m", "elf_x86_64", "-z", "defs", "-z", "noexecstack",
                    "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                    "-Bsymbolic-functions", "--version-script=" + str(HERE / "owned.map"),
                    "-T", str(HERE / "owner_sections.ld"), "-t"]
            argv += ["-shared"] if kind == "shared" else ["-e", "_start", "--dynamic-linker=" + contract.writer_contract.INTERPRETER]
            argv += [*map(str, objects), "-lc", "-o", str(target)]
            done = subprocess.run(argv, capture_output=True, timeout=30,
                                  env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
            (out / (kind + "-link.stdout.raw")).write_bytes(done.stdout)
            (out / (kind + "-link.stderr.raw")).write_bytes(done.stderr)
            trace = done.stdout.decode().splitlines()
            contract.require(done.returncode == 0 and not done.stderr and trace[:4] == list(map(str, objects)),
                             "Whole replacement v2 link failed: " + done.stderr.decode(errors="replace"))
            for name in trace[4:]:
                path = Path(name)
                contract.require(path.is_absolute() and path.is_file(), "Unaccounted linker platform input")
                value = {"resolved": str(path.resolve(strict=True)), **identity(path)}
                contract.require(name not in platform or platform[name] == value, "Platform link input changed")
                platform[name] = value
            links[kind] = {"argv": argv, "exit_code": done.returncode, "traced_inputs": trace}
            artifacts[kind] = {"filename": filename, **identity(target),
                               "elf": contract.inspect_linked(target.read_bytes(), reader, lock, kind)}
            target.chmod(0o500)
        (out / "build-tools").mkdir()
        for name, path in TOOLS.items():
            contract.require(identity(path) == tools[name], "Construction tool changed")
            shutil.copy2(path, out / "build-tools" / name)
        (out / "platform-inputs").mkdir()
        for index, (name, value) in enumerate(sorted(platform.items())):
            contract.require(identity(name) == {key: value[key] for key in ("bytes", "sha256")},
                             "Platform input changed after linking")
            shutil.copy2(name, out / "platform-inputs" / str(index))
            value["retained"] = "platform-inputs/" + str(index)
        contract.require(frozen_v1() == frozen and reader_build.frozen_v2() == frozen_reader,
                         "Frozen predecessor interval changed")
        result.update(status="PASS", source_inputs=before, frozen_v1=frozen, frozen_v2_reader=frozen_reader,
                      previous_build=identity(base / "build.json"), reader_constructor=reader_constructor,
                      reader_image=identity(out / "reader-image.elf"), lock_image=identity(base / "lock/owner.elf"),
                      constructor=constructor, owner_object=identity(out / "owner.o"), components=components,
                      link_objects={path.name: identity(path) for path in objects}, links=links,
                      artifacts=artifacts, platform_inputs=platform, build_tools=tools,
                      genuine_hia_typed_encoding=True, genuine_hia_digest=True,
                      current_journal_typed_decoding=False, same_read_failed_utf8_owner=True,
                      file_and_lock_released_before_failure_transfer=True,
                      runtime_host_business_proxy=False, allocator_unwind_equivalence=False)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources()
        save(out / "source-after.json", after)
        result["source_after"] = after
        result["source_unchanged"] = before == after
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        save(out / "build.json", result)
    contract.require(result["status"] == "PASS" and result["source_unchanged"], "V2 source-bound build failed")
    return out / "owner.elf", result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path, proof = build(args.output)
    print(json.dumps({"status": proof["status"], "executable": str(path), **identity(path)}))
