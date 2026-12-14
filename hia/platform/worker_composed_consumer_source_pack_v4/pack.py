"""Transport the actual five-owner R/C pair with separately authenticated K tools."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import sys
import traceback

from . import contract as c, codec

serialized, file_row, write_archive = codec.serialized, codec.file_row, codec.write_archive
BASE_TOOLS = (*c.OWN,
    "hia/platform/worker_composed_consumer_source_pack_v1/contract.py",
    "hia/platform/worker_composed_consumer_source_pack_v1/pack.py",
    "hia/platform/worker_private_consumer_source_pack_v1/contract.py",
    "hia/platform/worker_private_consumer_source_v2/contract.py",
    "hia/platform/worker_private_consumer_source_v2/snapshot.py",
    "hia/platform/worker_private_consumer_v3/transform.py",
    *("hia/platform/worker_ingress_consumer_v" + str(version) + "/transform.py" for version in (1, 2, 3, 4)))
DERIVED_SOURCES = ("reference-extractor.rs", "selected-extractor.rs", "composed_source_inventory_v4.rs")
SCOPE = {
    "source_pack_only": True, "original_only_pack_accepted_as_selected": False,
    "candidate_tree_unmodified_by_packaging": True, "complete_worktree_bytes_qualified": False,
    "original_or_selected_worker_executed": False, "selected_worker_built": False,
    "production_activation": False, "composed_five_owner_candidate": True,
    "constructor_is_separate_provenance_domain": True,
    "constructor_ancestry_or_worker_runtime_claimed": False,
    "native_inspection_inputs_are_generated_artifacts": True,
}
DIRECTORY_RECEIPT_SCHEMA = "trnm.worker-composed-consumer-source-directory-verification.v4"
DIRECTORY_SCOPE = {**SCOPE, "directory_payload_verified": True,
                   "archive_write_verified": False, "archive_readback_verified": False}


def tool_names():
    # The portable inspector also reads frozen inputs at their genuine paths.
    # Every business/transform byte here must equal R; new transport code is K.
    return sorted(set(BASE_TOOLS) | set(c.input_pin()["sources"]))


def derived_names():
    return sorted((*DERIVED_SOURCES, *("native/" + name for name in c.input_pin()["native_support"])))


def verify_manifest(value, *, reference_head, candidate_head, constructor_head):
    c.require(isinstance(value, dict) and set(value) == {
        "schema", "reference", "candidate", "constructor", "original_inventory_names", "reference_sources",
        "selected_sources", "delivery_support", "construction_inputs", "tools", "derived", "source_pair", "scope",
    } and value["schema"] == c.SCHEMA and value["scope"] == SCOPE
      and all(type(value["scope"][name]) is bool for name in SCOPE)
      and value["delivery_support"] == c.DELIVERY_SUPPORT
      and value["construction_inputs"] == c.INPUT_IDENTITY,
        "Five-owner source carrier schema or scope differs")
    c.verify_pair_proof(value["reference"], value["candidate"],
                       expected_reference=reference_head, expected_candidate=candidate_head)
    tools = tool_names()
    c.verify_constructor_proof(value["constructor"], value["reference"],
                               expected_constructor=constructor_head, tools=tools)
    original = value["original_inventory_names"]
    c.require(isinstance(original, list) and len(original) == 2196
              and original == sorted(set(original)) and c.INVENTORY in original
              and not (set(c.GENERATED) | set(c.DELIVERY_SUPPORT)) & set(original),
              "Original inventory was relabelled or expanded as a selected inventory")
    for name in original:
        c.common.canonical(name)
        c.require(re.fullmatch(r"[A-Za-z0-9_./+\-]+", name) is not None, "Invalid original source path")
    expected_reference = set(c.reference_names(original))
    c.require(set(value["reference_sources"]) == expected_reference
              and set(value["selected_sources"]) == expected_reference | set(c.GENERATED)
              and set(value["tools"]) == set(tools) and set(value["derived"]) == set(derived_names()),
              "Five-owner carrier file universe differs")
    codec.declared_members(value)
    before, after = value["reference_sources"], value["selected_sources"]
    c.require({name for name in before if before[name] != after[name]} == set(c.ORDINARY),
              "Carrier changed a reference source outside the exact six effective paths")
    for field, proof in (("reference_sources", value["reference"]),
                         ("selected_sources", value["candidate"]), ("tools", value["constructor"])):
        c.require(all(name in proof["entries"] and row["mode"] == proof["entries"][name]["mode"]
                      for name, row in value[field].items()), "Carrier source has no genuine Git entry")
    c.require(value["reference_sources"][c.GENERATOR]
              == {"mode": "100644", **c.GENERATOR_IDENTITY},
              "Pinned original admission program identity differs")
    for name, expected in c.input_pin()["sources"].items():
        c.require({key: value["tools"][name][key] for key in ("bytes", "sha256")} == expected
                  and value["tools"][name] == value["reference_sources"][name],
                  "Constructor business or transform bytes differ from R: " + name)
    c.require(all(value["derived"][name]["mode"] == "100644" for name in derived_names()),
              "Derived inventory or inspection bytes acquired an executable mode")
    for name, expected in c.input_pin()["native_support"].items():
        c.require(value["derived"]["native/" + name] == {"mode": "100644", **expected},
                  "Derived native inspection input differs from the actual package pin")
    return value


def executing_tools(carrier, expected):
    """Match the actually imported verifier modules to authenticated K bytes."""
    for name in tool_names():
        c.require(c.read(c.ROOT, name) == c.read(carrier / "tools", name),
                  "Executing carrier tool differs from the separately authenticated constructor: " + name)
    modules = (sys.modules[__name__], c, codec, c.legacy, c.common, c.snapshot, c.transform,
               c.transform.flush, c.transform.flush.cas, c.transform.flush.cas.read_consumer,
               c.transform.private,
               sys.modules["hia.platform.worker_composed_consumer_source_pack_v1.pack"],
               sys.modules["hia.platform.worker_composed_consumer_source_pack_v1.contract"])
    for module in modules:
        path = Path(module.__file__).resolve(strict=True)
        c.require(path.is_relative_to(c.ROOT), "Carrier imported a verifier outside its actual tool root")
        name = path.relative_to(c.ROOT).as_posix()
        c.require(name in expected and file_row(path) == expected[name],
                  "Imported carrier verifier is not a delivered K tool: " + name)


def verify_directory(root, *, manifest_sha256, reference_head, candidate_head, constructor_head):
    root = Path(root).resolve(strict=True)
    raw = c.read(root, "manifest.json")
    c.require(re.fullmatch(r"[0-9a-f]{64}", manifest_sha256) is not None
              and c.identity(raw)["sha256"] == manifest_sha256,
              "Carrier manifest differs from the externally selected identity")
    value = verify_manifest(c.common.unique_json(raw), reference_head=reference_head,
                            candidate_head=candidate_head, constructor_head=constructor_head)
    c.require({path.name for path in root.iterdir()} == {"manifest.json", "reference", "selected", "tools", "derived"}
              and not any(path.is_symlink() for path in root.iterdir()),
              "Carrier root has missing, extra or linked entries")
    actual_reference = c.payload_snapshot(root / "reference", value["reference_sources"], value["reference"]["entries"])
    actual_selected = c.payload_snapshot(root / "selected", value["selected_sources"], value["candidate"]["entries"])
    actual_tools = c.payload_snapshot(root / "tools", tool_names(), value["constructor"]["entries"])
    c.require(actual_reference == value["reference_sources"]
              and actual_selected == value["selected_sources"] and actual_tools == value["tools"],
              "Delivered source identities differ from the authenticated manifest")
    executing_tools(root, actual_tools)
    actual_derived = sorted(path.relative_to(root / "derived").as_posix()
                            for path in (root / "derived").rglob("*") if not path.is_dir() or path.is_symlink())
    c.require(actual_derived == derived_names(), "Derived carrier artifact roster differs")
    expected_directories = {parent.as_posix() for name in derived_names() for parent in Path(name).parents
                            if parent.as_posix() != "."}
    c.require({path.relative_to(root / "derived").as_posix() for path in (root / "derived").rglob("*")
               if path.is_dir()} == expected_directories,
              "Derived carrier artifact directories differ")
    for name in derived_names():
        c.read(root / "derived", name)
        c.require(file_row(root / "derived" / name) == value["derived"][name], "Derived carrier artifact changed")
    names = c.inventory_names(c.read(root / "reference", c.INVENTORY))
    c.require(names == value["original_inventory_names"]
              and c.read(root / "selected", c.INVENTORY) == c.read(root / "reference", c.INVENTORY),
              "Frozen original inventory bytes or roster changed")
    inventory = c.selected_inventory(sorted(value["selected_sources"]), reference_head, candidate_head)
    c.require(c.read(root / "derived", "composed_source_inventory_v4.rs") == inventory,
              "Selected inventory does not bind this exact real source pair")
    pair = c.source_pair(root / "reference", root / "selected")
    c.require(pair == value["source_pair"], "Carrier source-domain admission differs")
    package = c.common.unique_json(c.read(root / "selected", c.transform.ARTIFACT_ROOT + "manifest.json"))
    inspection = c.inspection_inputs(root / "derived/native", package)
    return {"schema": DIRECTORY_RECEIPT_SCHEMA, "carrier_schema": c.SCHEMA,
            "status": "PASS", "manifest_sha256": manifest_sha256,
            "reference_head": reference_head, "candidate_head": candidate_head,
            "constructor_head": constructor_head, "constructor_runtime_accepted": False,
            "reference_files": len(actual_reference), "selected_files": len(actual_selected),
            "constructor_tool_files": len(actual_tools), "native_inspection": inspection,
            "source_pair": pair, "scope": DIRECTORY_SCOPE}


def unpack_archive(archive_path, destination, *, manifest_sha256, reference_head, candidate_head, constructor_head):
    parameters = dict(manifest_sha256=manifest_sha256, reference_head=reference_head,
                      candidate_head=candidate_head, constructor_head=constructor_head)
    codec.unpack_members(archive_path, destination, manifest_sha256=manifest_sha256,
        admit_manifest=lambda value: verify_manifest(value, reference_head=reference_head,
            candidate_head=candidate_head, constructor_head=constructor_head))
    return verify_directory(destination, **parameters)


def extractor_source(inventory, role, reference_head, candidate_head):
    selected = role == "candidate"
    check = (('assert_eq!(inventory::SCHEMA, ' + json.dumps(c.SCHEMA) + ');\n'
              '    assert_eq!(inventory::REFERENCE_HEAD, ' + json.dumps(reference_head) + ');\n'
              '    assert_eq!(inventory::CANDIDATE_HEAD, ' + json.dumps(candidate_head) + ');')
             if selected else "")
    return (r'''use std::{fs, io::{self, Write}, path::PathBuf};
mod inventory { include!(@INVENTORY@); }
fn main() -> io::Result<()> {
    @CHECK@
    let root = PathBuf::from(std::env::args_os().nth(1).expect("fresh output directory"));
    fs::create_dir(&root)?;
    let mut previous = "";
    let mut total = 0usize;
    for &(name, bytes) in inventory::@ROWS@ {
        assert!(name > previous);
        assert!(name.bytes().all(|b| b.is_ascii_alphanumeric() || b"_./+-".contains(&b)));
        assert!(name.split('/').all(|part| !part.is_empty() && part != "." && part != ".."));
        let path = root.join(name);
        fs::create_dir_all(path.parent().expect("source parent"))?;
        let mut file = fs::OpenOptions::new().write(true).create_new(true).open(path)?;
        file.write_all(bytes)?;
        total += bytes.len();
        previous = name;
    }
    println!("{{\"files\":{},\"bytes\":{}}}", inventory::@ROWS@.len(), total);
    Ok(())
}
'''.replace("@INVENTORY@", json.dumps(str(inventory))).replace("@CHECK@", check)
            .replace("@ROWS@", "COMPOSED_FILES_V4" if selected else "FILES")).encode()


def extract_sources(commands, carrier, source, source_proof, env, runtime, *,
                    selected_inventory, reference_head, candidate_head, role, names, original_count):
    selected = role == "candidate"
    label = "selected" if selected else "reference"
    inventory = selected_inventory if selected else source / c.INVENTORY
    rust = carrier / "derived" / (label + "-extractor.rs")
    rust.write_bytes(extractor_source(inventory, role, reference_head, candidate_head))
    binary = commands.output.parent / (label + "-source-extractor")
    compile_env = dict(env, CARGO_MANIFEST_DIR=str(source / "trillionnium/crates/trnm-pon-node"))
    compiled = commands.run("compile-" + label + "-include-bytes",
        [env["RUSTC"], "--edition=2021", "-Dwarnings", "-Cdebuginfo=0", "-Copt-level=0",
         rust, "-o", binary], env=compile_env, cwd=source, timeout=60)
    c.require(not compiled.stdout and not compiled.stderr, "Source extractor emitted compile diagnostics")
    root = carrier / label
    extracted = commands.run("extract-" + label + "-include-bytes", [binary, root],
                             env=runtime, cwd=source, timeout=60)
    c.require(not extracted.stderr, "Source extractor emitted runtime diagnostics")
    compiled_names = names if selected else c.inventory_names(c.read(source, c.INVENTORY))
    if not selected:
        # All separately bound composed inputs stay outside the original FILES.
        for name in sorted(set(names) - set(compiled_names)):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as held:
                held.write(c.read(source, name))
    for name in names:
        (root / name).chmod(0o755 if source_proof["entries"][name]["mode"] == "100755" else 0o644)
    actual = c.payload_snapshot(root, names, source_proof["entries"])
    expected_output = {"files": len(compiled_names), "bytes": sum(actual[name]["bytes"] for name in compiled_names)}
    c.require(json.loads(extracted.stdout) == expected_output
              and (selected or len(compiled_names) == original_count),
              "Actual include-bytes extraction count differs")
    return actual, {"extractor": c.identity(binary.read_bytes()), "rust_source": c.identity(rust.read_bytes()),
                    "actual_include_bytes_extraction": True, "git_metadata_present": False,
                    "source_modes_restored_from_genuine_git_entries": True,
                    "original_inventory_unchanged": True, **expected_output}


def constructor_capture(qualification):
    captured = qualification.capture(c.ROOT, "reference")
    captured["context"]["role"] = "constructor"
    captured["context"]["reference_is_original_rust_commit"] = None
    return captured


def create(output, reference_root, candidate_root, native_root, *,
           reference_head, candidate_head, constructor_head):
    """Transport an existing genuine R/C pair; never create or relabel that pair."""
    from hia.platform.worker_ingress_consumer_v4 import contract as q
    from hia.platform.worker_private_main_split_v2.commands import Commands
    from hia.tests import check_worker_task_lock_consumer as retained

    c.require(Path.cwd().resolve() == c.ROOT == q.ROOT == retained.ROOT,
              "Create from the actual committed constructor checkout")
    output = Path(output).resolve()
    reference_root, candidate_root, native_root = (Path(path).resolve(strict=True)
                                                   for path in (reference_root, candidate_root, native_root))
    c.require(reference_root != candidate_root and not output.exists()
              and not any(output.is_relative_to(root) for root in (c.ROOT, reference_root, candidate_root, native_root)),
              "Use fresh output outside the genuine source and native artifact domains")
    output.mkdir(parents=True)
    reference = candidate = constructor = commands = None
    native_before = None
    result = {"schema": c.SCHEMA, "status": "FAIL", "scope": SCOPE,
              "worker_runtime_accepted": False, "constructor_runtime_accepted": False}
    try:
        reference, candidate = q.capture(reference_root, "reference"), q.capture(candidate_root, "candidate")
        constructor = constructor_capture(q)
        c.require(reference["context"]["head"] == reference_head
                  and candidate["context"]["head"] == candidate_head
                  and constructor["context"]["head"] == constructor_head,
                  "A source domain differs from its externally selected real commit")
        q.original.bind_original_worker(reference_root)
        domain = c.bind_domains(reference, candidate, reference_root, candidate_root)
        admitted = c.reference_admission(reference_root, check_render=True)
        original_names = c.inventory_names(c.read(reference_root, c.INVENTORY))
        c.require(len(original_names) == 2196 and set(admitted["legacy"]["union"]) <= set(original_names)
                  and not set(c.DELIVERY_SUPPORT) & set(original_names)
                  and set(c.DELIVERY_SUPPORT) <= set(reference["sources"])
                  and set(c.DELIVERY_SUPPORT) <= set(candidate["sources"]),
                  "Frozen inventory or separately bound delivery support differs")
        original_proof = c.proof(reference_root, reference["context"])
        selected_proof = c.proof(candidate_root, candidate["context"])
        constructor_proof = c.proof(c.ROOT, constructor["context"])
        tools = tool_names()
        c.verify_constructor_proof(constructor_proof, original_proof,
                                   expected_constructor=constructor_head, tools=tools)
        package = c.common.unique_json(c.read(candidate_root, c.transform.ARTIFACT_ROOT + "manifest.json"))
        c.package_manifest(package, reference_root)
        native_before = {name: c.identity(c.read(native_root, name)) for name in c.input_pin()["native_support"]}
        c.require(native_before == c.input_pin()["native_support"]
                  and c.read(native_root, "composition.json") == serialized(package["native"]),
                  "Supplied native inspection bytes do not belong to the actual v4 candidate package")
        for role in c.ROLES:
            part = package["native"]["components"][role]
            c.require(part["directory"] == package["native"][role + "_directory"] == str(native_root / role),
                      "Native inspection origin is not the original package output: " + role)

        class ThreeDomainCommands(Commands):
            def fence(self):
                c.common.require_map(reference_root, reference["sources"], "Actual reference carrier source")
                c.common.require_map(candidate_root, candidate["sources"], "Actual selected carrier source")
                c.common.require_map(native_root, native_before, "Actual native inspection artifacts")
                return super().fence()

        commands = ThreeDomainCommands(output / "commands", c.ROOT, constructor["sources"])
        for role, captured in (("reference", reference), ("candidate", candidate), ("constructor", constructor)):
            c.save(output / (role + "-before.json"), captured)
        cargo, env, runtime = retained.fixed_toolchain(commands)
        del cargo
        env = {key: value for key, value in env.items()
               if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
        env.update(LC_ALL="C", LANG="C", LANGUAGE="C")
        runtime.update(LC_ALL="C", LANG="C", LANGUAGE="C")
        carrier = output / "carrier"
        (carrier / "derived").mkdir(parents=True)
        (carrier / "tools").mkdir()
        reference_names = c.reference_names(original_names)
        selected_names = sorted(set(reference_names) | set(c.GENERATED))
        inventory = carrier / "derived/composed_source_inventory_v4.rs"
        inventory.write_bytes(c.selected_inventory(selected_names, reference_head, candidate_head))
        reference_sources, reference_extraction = extract_sources(
            commands, carrier, reference_root, original_proof, env, runtime, selected_inventory=inventory,
            reference_head=reference_head, candidate_head=candidate_head, role="reference",
            names=reference_names, original_count=len(original_names))
        selected_sources, selected_extraction = extract_sources(
            commands, carrier, candidate_root, selected_proof, env, runtime, selected_inventory=inventory,
            reference_head=reference_head, candidate_head=candidate_head, role="candidate",
            names=selected_names, original_count=len(original_names))
        for name in tools:
            target = carrier / "tools" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(c.read(c.ROOT, name))
            target.chmod(0o755 if constructor_proof["entries"][name]["mode"] == "100755" else 0o644)
        actual_tools = c.payload_snapshot(carrier / "tools", tools, constructor_proof["entries"])
        for name in c.input_pin()["native_support"]:
            target = carrier / "derived/native" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(c.read(native_root, name))
            target.chmod(0o644)
        c.inspection_inputs(carrier / "derived/native", package)
        manifest = {
            "schema": c.SCHEMA, "reference": original_proof, "candidate": selected_proof,
            "constructor": constructor_proof, "original_inventory_names": original_names,
            "reference_sources": reference_sources, "selected_sources": selected_sources,
            "delivery_support": c.DELIVERY_SUPPORT, "construction_inputs": c.INPUT_IDENTITY,
            "tools": actual_tools, "derived": {name: file_row(carrier / "derived" / name) for name in derived_names()},
            "source_pair": c.source_pair(carrier / "reference", carrier / "selected"), "scope": SCOPE,
        }
        raw = serialized(manifest)
        (carrier / "manifest.json").write_bytes(raw)
        parameters = dict(manifest_sha256=c.identity(raw)["sha256"], reference_head=reference_head,
                          candidate_head=candidate_head, constructor_head=constructor_head)
        initial = verify_directory(carrier, **parameters)
        archive = output / "composed-source-pack-v4.tar.gz"
        archive_identity = write_archive(carrier, archive)
        readback = unpack_archive(archive, output / "round-trip", **parameters)
        c.require(initial == readback, "Five-owner source carrier changed during actual archive readback")
        result.update(status="PASS", source_contract=domain, constructor=constructor["context"],
                      manifest=c.identity(raw), archive={"path": str(archive), **archive_identity},
                      original_extraction=reference_extraction, selected_extraction=selected_extraction,
                      readback=readback, carrier=str(carrier), parameters=parameters,
                      source_pack_round_trip_verified=True, legacy_source_route_unchanged=True,
                      native_inspection_inputs_relocated_without_byte_changes=True)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        try:
            for role, root, before in (("reference", reference_root, reference), ("candidate", candidate_root, candidate),
                                       ("constructor", c.ROOT, constructor)):
                if before is not None:
                    after = constructor_capture(q) if role == "constructor" else q.capture(root, role)
                    c.save(output / (role + "-after.json"), after)
                    c.require(before == after, "An actual source domain changed while creating the carrier: " + role)
            if native_before is not None:
                c.common.require_map(native_root, native_before, "Native inspection source interval")
            result["actual_source_domains_unchanged"] = all(value is not None for value in (reference, candidate, constructor))
        except Exception as error:
            result.update(status="FAIL", source_failure=repr(error), actual_source_domains_unchanged=False)
        if commands is not None:
            result["commands"] = commands.records
        c.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    create_parser = sub.add_parser("create")
    for name in ("reference", "candidate", "native-directory", "output"):
        create_parser.add_argument("--" + name, required=True, type=Path)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--directory", required=True, type=Path)
    unpack_parser = sub.add_parser("unpack")
    unpack_parser.add_argument("--archive", required=True, type=Path)
    unpack_parser.add_argument("--destination", required=True, type=Path)
    for target in (create_parser, verify_parser, unpack_parser):
        for role in ("reference", "candidate", "constructor"):
            target.add_argument("--" + role + "-head", required=True)
    for target in (verify_parser, unpack_parser):
        target.add_argument("--manifest-sha256", required=True)
    args = parser.parse_args()
    expected = {role + "_head": getattr(args, role + "_head") for role in ("reference", "candidate", "constructor")}
    if args.operation == "create":
        result = create(args.output, args.reference, args.candidate, args.native_directory, **expected)
    else:
        expected["manifest_sha256"] = args.manifest_sha256
        result = (verify_directory(args.directory, **expected) if args.operation == "verify"
                  else unpack_archive(args.archive, args.destination, **expected))
    print(json.dumps({key: result[key] for key in ("schema", "status", "manifest", "parameters", "reference_files",
        "selected_files", "reference_head", "candidate_head", "constructor_head", "failure") if key in result}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
