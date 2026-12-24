"""Reproduce the import-free ingress update archive from pinned HIA Selfhost.

The ordinary Worker links only this uniquely named static object. Source
hashes, exported symbols and unchanged machine-code sections are retained;
there is no dynamic library path, host callback or runtime emitter.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

from hia.tools.toolchain import build_native, compose_source, pinned_toolchain
from hia.platform.worker_ingress_flush_update.contract import verify_authored
from hia.platform.worker_ingress_flush_update.authoring.generate_update import generate
from hia.platform.worker_ingress_flush_update import static_build as original
from hia.platform.worker_profiles_current_v1 import common

HERE = original.HERE
ROOT = original.ROOT
SYMBOL = "trnm_worker_ingress_flush_update_hia_v1"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
BOUNDARY = ROOT / common.CURRENT_REL


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def _admit_current_authoring(source, retained_receipt, expected, metadata,
                             retained_sources, component_identity):
    """Admit one registry identity transition only after exact regeneration."""
    source_name = "hia/platform/worker_ingress_flush_update/update.hepta"
    receipt_name = "hia/platform/worker_ingress_flush_update/authoring/receipt.json"
    require(identity(source) == retained_sources[source_name],
            "Retained ingress source identity differs")
    require(identity(retained_receipt) == retained_sources[receipt_name],
            "Retained ingress authoring receipt differs")
    retained = json.loads(retained_receipt)
    require(retained["schema"] == metadata["schema"] ==
            "trnm.worker-ingress-flush-update-authoring.v1",
            "Unsupported ingress authoring schema")
    require(source == expected, "Current complete authored HIA source differs")
    require({"bytes": metadata["source_bytes"], "sha256": metadata["source_sha256"]}
            == identity(source), "Current authored HIA identity differs")
    require(retained["inputs"]["components.json"] ==
            retained_sources["hia/components.json"],
            "Retained component manifest is not bound to the old publication")
    require(metadata["inputs"]["components.json"] == component_identity,
            "Current authoring does not bind the actual complete registry")
    restored = {**metadata, "inputs": {
        **metadata["inputs"],
        "components.json": retained["inputs"]["components.json"],
    }}
    require(restored == retained,
            "Ingress authoring changed beyond the complete registry identity")
    return {
        "schema": "trnm.worker-ingress-current-authoring-equivalence.v1",
        "status": "PASS",
        "retained_receipt": identity(retained_receipt),
        "source": identity(source),
        "current_authoring": metadata,
        "component_manifest": {
            "retained": retained["inputs"]["components.json"],
            "current": component_identity,
        },
        "permitted_metadata_identity_paths": ["inputs.components.json"],
        "complete_generated_source_bytes_equal": True,
        "all_other_authoring_fields_exactly_equal": True,
        "original_authoring_receipt_preserved": True,
        "original_admission_function_preserved": True,
        "native_emission_performed": False,
    }


def _current_authoring():
    retained = common.history()
    manifest_path = ROOT / retained["profiles"]["ingress_flush_update"]["manifest"]
    manifest = json.loads(common.read(manifest_path))
    historical_sources = manifest["sources"]
    require("hia/components.json" in historical_sources,
            "Retained ingress publication omitted the registry")
    for name, pin in historical_sources.items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                "Noncanonical retained ingress input")
        if name != "hia/components.json":
            require(identity(common.read(ROOT / name)) == pin,
                    "Retained nonregistry ingress input changed: " + name)
    source = common.read(HERE / "update.hepta")
    retained_receipt = common.read(HERE / "authoring/receipt.json")
    component_identity = identity(common.read(ROOT / "hia/components.json"))
    expected, metadata = generate()
    proof = _admit_current_authoring(
        source, retained_receipt, expected, metadata,
        historical_sources, component_identity)
    for name, pin in metadata["inputs"].items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                "Noncanonical current authored input")
        require(identity(common.read(ROOT / "hia" / name)) == pin,
                "Current complete authoring input changed: " + name)
    require(common.read(HERE / "update.hepta") == source
            and common.read(HERE / "authoring/receipt.json") == retained_receipt
            and identity(common.read(ROOT / "hia/components.json")) == component_identity,
            "Authoring inputs changed during current admission")
    proof["retained_publication"] = {
        "path": manifest_path.relative_to(ROOT).as_posix(),
        "identity": identity(common.read(manifest_path)),
    }
    return metadata, proof


def sources():
    proof, _ = _current_authoring()
    _, composed = compose_source(HERE / "update.hepta")
    paths = {path for path, _ in composed}
    paths.update(ROOT / "hia" / name for name in proof["inputs"])
    paths.update((HERE / "authoring/generate_update.py", HERE / "authoring/receipt.json",
                  HERE / "contract.py", HERE / "static_build.py",
                  ROOT / "hia/toolchain.lock.json", ROOT / "hia/components.json",
                  ROOT / "hia/tools/toolchain.py",
                  ROOT / "hia/platform/worker_journal_write/contract.py",
                  ROOT / "hia/platform/worker_journal_file/contract.py"))
    native_sources = {
        path.relative_to(ROOT).as_posix(): identity(common.read(path))
        for path in sorted(paths)
    }
    return common.source_union(native_sources)


def command(argv, output):
    result = subprocess.run(list(map(str, argv)), cwd=ROOT, capture_output=True, timeout=60)
    Path(str(output) + ".stdout").write_bytes(result.stdout)
    Path(str(output) + ".stderr").write_bytes(result.stderr)
    require(result.returncode == 0, "Static ingress command failed: " + str(argv))
    return result.stdout


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def binding_bytes(manifest):
    manifest_raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    lines = ["// Generated from the actual current Selfhost emission; do not edit.",
             'pub const PUBLICATION_NAMESPACE: &str = "' + common.NAMESPACE + '";',
             'pub const MANIFEST_SHA256: &str = "' + sha256(manifest_raw).hexdigest() + '";',
             'pub const COMPILER_SHA256: &str = "' + COMPILER + '";',
             'pub const TOOLCHAIN_COMMIT: &str = "' + TOOLCHAIN + '";',
             "pub const ARCHIVE_BYTES: usize = " + str(manifest["archive"]["bytes"]) + ";",
             'pub const ARCHIVE_SHA256: &str = "' + manifest["archive"]["sha256"] + '";',
             "#[rustfmt::skip]",
             "pub const SOURCES: &[(&str, usize, &str)] = &["]
    lines.extend('    (' + json.dumps(name) + ", " + str(info["bytes"]) + ', "' + info["sha256"] + '"),'
                 for name, info in manifest["sources"].items())
    return ("\n".join([*lines, "];"]) + "\n").encode()


def build(output):
    output = Path(output).resolve()
    require(not output.is_relative_to(ROOT), "Native ingress output must be outside source")
    output.mkdir(parents=True, exist_ok=False)
    pinned_toolchain()
    command(["bash", ROOT / "scripts/project-preflight.sh", "--audit"], output / "preflight")
    before = sources()
    save(output / "source-before.json", before)
    _, authoring = _current_authoring()
    save(output / "current-authoring.json", authoring)
    authoring_identity = identity((output / "current-authoring.json").read_bytes())
    receipt, core = build_native(
        HERE / "update.hepta", output / "original.o", kind="object",
        byte_exports=("f0",), backend="selfhost",
        compiler=os.environ.get("HIA_NATIVE_COMPILER"), compiler_sha256=COMPILER,
    )
    require(receipt["compiler_sha256"] == COMPILER and receipt["claims"]["self_hosted"]
            and not receipt["claims"]["fallback_used"], "Native ingress is not pinned Selfhost")
    save(output / "emission.json", receipt)
    save(output / "core.json", core)
    command(["objcopy", "--redefine-sym", "f0=" + SYMBOL,
             output / "original.o", output / "ingress_update.o"], output / "rename")
    for name in ("original", "ingress_update"):
        command(["objcopy", "--dump-section", ".text=" + str(output / (name + ".text")),
                 output / (name + ".o"), output / (name + "-probe.o")], output / (name + "-text"))
    require((output / "original.text").read_bytes() == (output / "ingress_update.text").read_bytes(),
            "Static ingress namespacing changed machine code")
    undefined = command(["nm", "--undefined-only", output / "ingress_update.o"], output / "undefined")
    defined = command(["nm", "-g", "--defined-only", output / "ingress_update.o"], output / "defined")
    require(not undefined.strip() and [line.split()[-1].decode() for line in defined.splitlines()] == [SYMBOL],
            "Static ingress has imports or unexpected public symbols")
    archive = output / "libtrnm_worker_ingress_flush_update_hia.a"
    command(["ar", "crsD", archive, output / "ingress_update.o"], output / "archive")
    require(command(["ar", "t", archive], output / "members") == b"ingress_update.o\n",
            "Static ingress archive member roster differs")
    raw = archive.read_bytes()
    (output / "ingress_flush_update_selfhost.hex").write_text(
        "\n".join(raw.hex()[at:at + 96] for at in range(0, len(raw.hex()), 96)) + "\n")
    after = sources()
    save(output / "source-after.json", after)
    require(before == after, "Native ingress source changed during emission")
    require(_current_authoring()[1] == authoring
            and identity((output / "current-authoring.json").read_bytes()) == authoring_identity,
            "Complete current authoring proof changed during emission")
    legacy_archive = common.unchanged_archive("ingress_flush_update", archive)
    manifest = {
        "publication_namespace": common.NAMESPACE, "retained_history": legacy_archive,
        "current_authoring_proof": authoring_identity,
        "schema": "trnm.worker-ingress-flush-update-static.v1",
        "compiler_sha256": COMPILER, "toolchain_commit": TOOLCHAIN,
        "backend": "selfhost", "symbol": SYMBOL, "imports": [],
        "target": "x86_64-unknown-linux-gnu", "sources": before,
        "original_object": identity((output / "original.o").read_bytes()),
        "renamed_object": identity((output / "ingress_update.o").read_bytes()),
        "code": identity((output / "original.text").read_bytes()),
        "archive": identity(raw), "self_hosted": True, "fallback_used": False,
    }
    save(output / "ingress_flush_update_source.json", manifest)
    (output / "ingress_flush_update_binding.rs").write_bytes(binding_bytes(manifest))
    save(output / "result.json", {"status": "PASS", "source_unchanged": True,
                                  "manifest": manifest, "whole_worker_native": False})
    return output



def inspect_linked_text(raw, native_directory):
    """Bind the complete no-relocation object text in an ordinary Worker ELF."""
    from hia.platform.worker_journal_write.contract import elf
    native_directory = Path(native_directory)
    expected = json.loads((native_directory / "ingress_flush_update_source.json").read_bytes())
    obj = (native_directory / "ingress_update.o").read_bytes()
    require(identity(obj) == expected["renamed_object"], "Native ingress object identity differs")
    head, sections, symbols, _ = elf(obj)
    require(head[1] == 1, "Native ingress must be a relocatable object")
    rows = symbols(".symtab")
    require(not any(row["name"] and not row["section"] for row in rows)
            and not any(section["bytes"] for section in sections.values() if section["type"] in (4, 9)),
            "Native ingress object contains imports or relocations")
    exported = [row for row in rows if row["section"] and row["info"] >> 4 == 1]
    require(len(exported) == 1 and exported[0]["name"] == SYMBOL,
            "Native ingress object exported symbol roster differs")
    text_section = sections[".text"]
    require(exported[0]["section"] == text_section["index"]
            and text_section["flags"] == 6 and text_section["bytes"] > 0,
            "Native ingress object text/entry is invalid")
    code = text_section["data"]
    require(identity(code) == expected["code"], "Complete native ingress object code differs")
    _, linked_sections, linked_symbols, _ = elf(raw)
    entries = [row for row in linked_symbols(".symtab") if row["name"] == SYMBOL and row["section"]]
    require(len(entries) == 1, "Native ingress entry is missing or duplicated in Worker")
    entry = entries[0]
    destinations = [section for section in linked_sections.values() if section["index"] == entry["section"]]
    require(len(destinations) == 1 and destinations[0]["flags"] == 6,
            "Native ingress entry is not in an executable read-only section")
    destination = destinations[0]
    base = entry["value"] - exported[0]["value"]
    start = base - destination["address"]
    require(start >= 0 and start + len(code) <= destination["bytes"]
            and destination["data"][start:start + len(code)] == code,
            "Complete native ingress entry/helper machine code differs in Worker")
    if ".dynsym" in linked_sections:
        require(not any(row["name"] == SYMBOL for row in linked_symbols(".dynsym")),
                "Native ingress symbol crossed a dynamic linking boundary")
    return {"symbol": SYMBOL, "code": identity(code), "text_address": base,
            "complete_native_object": True, "object_imports": [], "object_relocations": 0}


def install(output):
    output = Path(output)
    for name in ("ingress_flush_update_selfhost.hex", "ingress_flush_update_source.json",
                 "ingress_flush_update_binding.rs"):
        target = BOUNDARY / name
        require(not target.exists(), "Native ingress publication already exists: " + str(target))
    for name in ("ingress_flush_update_selfhost.hex", "ingress_flush_update_source.json",
                 "ingress_flush_update_binding.rs"):
        (BOUNDARY / name).write_bytes((output / name).read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    output = build(args.output)
    if args.install:
        install(output)
    print(json.dumps({"status": "PASS", "output": str(output)}))
