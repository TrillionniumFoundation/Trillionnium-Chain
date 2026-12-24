"""Create and verify a portable source-only carrier for the exact composed Worker."""
from __future__ import annotations

import argparse
import gzip
import io
import json
from pathlib import Path
import re
import tarfile
import traceback

from . import contract as c

TOOLS = (*c.OWN, "hia/platform/worker_private_consumer_source_pack_v1/contract.py",
         "hia/platform/worker_private_consumer_source_v2/contract.py",
         "hia/platform/worker_private_consumer_source_v2/snapshot.py",
         "hia/platform/worker_private_consumer_v3/transform.py",
         "hia/platform/worker_ingress_consumer_v1/transform.py")
DERIVED = ("reference-extractor.rs", "selected-extractor.rs", "composed_source_inventory_v1.rs")
SCOPE = {
    "source_pack_only": True, "original_only_pack_accepted_as_selected": False,
    "candidate_tree_unmodified_by_packaging": True, "complete_worktree_bytes_qualified": False,
    "original_or_selected_worker_executed": False, "selected_worker_built": False,
    "production_activation": False, "composed_private_and_ingress_candidate": True,
}


DIRECTORY_RECEIPT_SCHEMA = "trnm.worker-composed-consumer-source-directory-verification.v1"
DIRECTORY_SCOPE = {
    **SCOPE,
    "directory_payload_verified": True,
    "archive_write_verified": False,
    "archive_readback_verified": False,
}


def serialized(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def mode(path):
    return "100755" if Path(path).stat().st_mode & 0o111 else "100644"


def file_row(path):
    return {"mode": mode(path), **c.identity(Path(path).read_bytes())}


def verify_manifest(value, *, reference_head, candidate_head):
    c.require(isinstance(value, dict) and set(value) == {
        "schema", "reference", "candidate", "original_inventory_names", "reference_sources",
        "selected_sources", "delivery_support", "construction_inputs", "tools", "derived", "source_pair", "scope",
    } and value["schema"] == c.SCHEMA and value["scope"] == SCOPE
      and value["delivery_support"] == c.DELIVERY_SUPPORT
      and value["construction_inputs"] == c.INPUT_IDENTITY,
        "Selected source carrier schema or scope differs")
    c.verify_pair_proof(value["reference"], value["candidate"],
                       expected_reference=reference_head, expected_candidate=candidate_head)
    original = value["original_inventory_names"]
    c.require(isinstance(original, list) and 1 <= len(original) <= 10000
              and original == sorted(set(original)) and c.INVENTORY in original
              and not (set(c.GENERATED) | set(c.DELIVERY_SUPPORT)) & set(original),
              "Original inventory was relabelled or expanded as a selected inventory")
    for name in original:
        c.common.canonical(name)
        c.require(re.fullmatch(r"[A-Za-z0-9_./+\-]+", name) is not None, "Invalid original source path")
    expected_reference = set(c.reference_names(original))
    c.require(set(value["reference_sources"]) == expected_reference
              and set(value["selected_sources"]) == expected_reference | set(c.GENERATED)
              and set(value["tools"]) == set(TOOLS) and set(value["derived"]) == set(DERIVED),
              "Selected carrier file universe differs")
    for field in ("reference_sources", "selected_sources", "tools", "derived"):
        for name, row in value[field].items():
            c.common.canonical(name)
            c.require(isinstance(row, dict) and set(row) == {"mode", "bytes", "sha256"}
                      and row["mode"] in ("100644", "100755")
                      and c.common.valid_identity({key: row[key] for key in ("bytes", "sha256")}),
                      "Invalid carrier file identity")
    before, after = value["reference_sources"], value["selected_sources"]
    c.require({name for name in before if before[name] != after[name]} == set(c.ORDINARY),
              "Carrier changed a reference source outside the exact four effective paths")
    for field, proof in (("reference_sources", value["reference"]),
                         ("selected_sources", value["candidate"]), ("tools", value["reference"])):
        c.require(all(name in proof["entries"] and row["mode"] == proof["entries"][name]["mode"]
                      for name, row in value[field].items()), "Carrier source has no genuine Git entry")
    for name in TOOLS:
        c.require(value["reference"]["entries"][name] == value["candidate"]["entries"][name],
                  "Candidate changed a source-carrier program")
    c.require(value["reference_sources"][c.GENERATOR]
              == {"mode": "100644", **c.GENERATOR_IDENTITY},
              "Pinned original admission program identity differs")
    return value


def verify_directory(root, *, manifest_sha256, reference_head, candidate_head):
    root = Path(root).resolve(strict=True)
    raw = c.read(root, "manifest.json")
    c.require(re.fullmatch(r"[0-9a-f]{64}", manifest_sha256) is not None
              and c.identity(raw)["sha256"] == manifest_sha256,
              "Carrier manifest differs from the externally selected identity")
    value = verify_manifest(c.common.unique_json(raw), reference_head=reference_head,
                            candidate_head=candidate_head)
    c.require({path.name for path in root.iterdir()} == {"manifest.json", "reference", "selected", "tools", "derived"},
              "Carrier root has missing or extra entries")
    actual_reference = c.payload_snapshot(root / "reference", value["reference_sources"],
                                          value["reference"]["entries"])
    actual_selected = c.payload_snapshot(root / "selected", value["selected_sources"],
                                         value["candidate"]["entries"])
    actual_tools = c.payload_snapshot(root / "tools", TOOLS, value["reference"]["entries"])
    c.require(actual_reference == value["reference_sources"]
              and actual_selected == value["selected_sources"] and actual_tools == value["tools"],
              "Delivered source identities differ from the authenticated manifest")
    actual_derived = sorted(path.name for path in (root / "derived").iterdir())
    c.require(actual_derived == sorted(DERIVED), "Derived carrier artifact roster differs")
    for name in DERIVED:
        c.read(root / "derived", name)
        c.require(file_row(root / "derived" / name) == value["derived"][name],
                  "Derived carrier artifact changed")
    names = c.inventory_names(c.read(root / "reference", c.INVENTORY))
    c.require(names == value["original_inventory_names"]
              and c.read(root / "selected", c.INVENTORY) == c.read(root / "reference", c.INVENTORY),
              "Frozen original inventory bytes or roster changed")
    derived = c.selected_inventory(sorted(value["selected_sources"]), reference_head, candidate_head)
    c.require(c.read(root / "derived", "composed_source_inventory_v1.rs") == derived,
              "Selected inventory does not bind this exact real source pair")
    pair = c.source_pair(root / "reference", root / "selected")
    c.require(pair == value["source_pair"], "Carrier source-domain admission differs")
    return {"schema": DIRECTORY_RECEIPT_SCHEMA, "carrier_schema": c.SCHEMA,
            "status": "PASS", "manifest_sha256": manifest_sha256,
            "reference_head": reference_head, "candidate_head": candidate_head,
            "reference_files": len(actual_reference), "selected_files": len(actual_selected),
            "source_pair": pair, "scope": DIRECTORY_SCOPE}


def archive_members(value):
    result = {"manifest.json": None}
    for field, prefix in (("reference_sources", "reference"), ("selected_sources", "selected"),
                          ("tools", "tools"), ("derived", "derived")):
        for name, row in value[field].items():
            result[prefix + "/" + name] = row
    return result


def write_archive(root, destination):
    value = c.common.unique_json(c.read(root, "manifest.json"))
    members = archive_members(value)
    c.require(not Path(destination).exists(), "Use a fresh carrier archive path")
    with Path(destination).open("xb") as output:
        with gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as archive:
                for name in ("manifest.json", *sorted(set(members) - {"manifest.json"})):
                    raw = c.read(root, name)
                    info = tarfile.TarInfo(name)
                    info.size, info.mode, info.mtime = len(raw), 0o755 if mode(Path(root) / name) == "100755" else 0o644, 0
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    archive.addfile(info, io.BytesIO(raw))
    return c.identity(Path(destination).read_bytes())


def unpack_archive(archive_path, destination, *, manifest_sha256, reference_head, candidate_head):
    destination = Path(destination)
    c.require(destination.is_absolute() and destination.resolve() == destination
              and not destination.exists(), "Extract only into a fresh canonical directory")
    destination.mkdir(parents=True)
    seen, declared = set(), None
    with tarfile.open(archive_path, mode="r:gz") as archive:
        for member in archive:
            c.common.canonical(member.name)
            c.require(member.isfile() and member.name not in seen and not member.linkname
                      and 0 <= member.size <= c.common.MAX_SOURCE_BYTES
                      and member.mode in (0o644, 0o755) and member.uid == member.gid == 0,
                      "Carrier has a linked, duplicate, irregular or oversized member")
            stream = archive.extractfile(member)
            c.require(stream is not None, "Carrier regular member has no byte stream")
            raw = stream.read(member.size + 1)
            c.require(len(raw) == member.size, "Carrier member byte count differs")
            if not seen:
                c.require(member.name == "manifest.json"
                          and c.identity(raw)["sha256"] == manifest_sha256 and member.mode == 0o644,
                          "First carrier member is not the selected manifest")
                value = verify_manifest(c.common.unique_json(raw), reference_head=reference_head,
                                        candidate_head=candidate_head)
                declared = archive_members(value)
            c.require(declared is not None and member.name in declared, "Undeclared carrier member")
            expected = declared[member.name]
            if expected is not None:
                c.require({**c.identity(raw), "mode": "100755" if member.mode == 0o755 else "100644"}
                          == expected, "Carrier member differs from its admitted bytes or mode")
            target = destination / member.name
            target.parent.mkdir(parents=True, exist_ok=True)
            c.require(not target.exists() and not any(parent.is_symlink() for parent in target.parents),
                      "Carrier extraction encountered an aliased or existing target")
            with target.open("xb") as held:
                held.write(raw)
            target.chmod(member.mode)
            seen.add(member.name)
    c.require(declared is not None and seen == set(declared), "Carrier is truncated or missing a declared member")
    return verify_directory(destination, manifest_sha256=manifest_sha256,
                            reference_head=reference_head, candidate_head=candidate_head)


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
            .replace("@ROWS@", "COMPOSED_FILES_V1" if selected else "FILES")).encode()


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


def prepare(output):
    """Prepare only a genuine reviewed child; this does not qualify its runtime."""
    from hia.platform.worker_ingress_consumer_v1 import contract as q, qualify as qualification
    import sys
    from hia.platform.worker_private_main_split_v2.commands import Commands

    c.require(Path.cwd().resolve() == c.ROOT == q.ROOT,
              "Prepare from the actual committed source-carrier producer")
    output = Path(output).resolve()
    c.require(not output.exists() and not output.is_relative_to(c.ROOT),
              "Use a fresh separate candidate preparation directory")
    output.mkdir(parents=True)
    before = commands = None
    result = {"schema": c.SCHEMA + ".preparation", "status": "FAIL", "worker_runtime_accepted": False}
    try:
        before = q.capture(c.ROOT, "reference")
        c.save(output / "source-before.json", before)
        q.original.bind_original_worker(c.ROOT)
        c.reference_admission(c.ROOT, check_render=True)
        commands = Commands(output / "commands", c.ROOT, before["sources"])
        package_directory = output / "package"
        commands.run("fresh-composed-native-package", [sys.executable, "-B", "-m",
            "hia.platform.worker_ingress_consumer_v1.package", "--output", package_directory],
            env=q.original.qualification_environment(), timeout=300)
        c.package_artifacts(package_directory, c.ROOT)
        candidate, observed, materialized = qualification.materialize(commands, before, output, package_directory)
        domain = c.bind_domains(before, observed, c.ROOT, candidate)
        c.save(output / "materialized-sources-and-artifacts.json", materialized)
        c.require(q.capture(c.ROOT, "reference") == before, "Producer changed during actual child preparation")
        result.update(status="PASS", reference_head=before["context"]["head"],
                      candidate_head=observed["context"]["head"], candidate_root=str(candidate),
                      source_contract=domain)
    except Exception as error:
        result.update(failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        try:
            if before is not None:
                after = q.capture(c.ROOT, "reference")
                c.save(output / "source-after.json", after)
                c.require(before == after, "Producer changed during actual child preparation")
        except Exception as error:
            result.update(status="FAIL", source_failure=repr(error))
    if commands is not None:
        result["commands"] = commands.records
    c.save(output / "result.json", result)
    return result


def create(output, candidate_root):
    """Build a carrier from two clean real commits; never modify either source."""
    from hia.platform.worker_ingress_consumer_v1 import contract as q
    from hia.platform.worker_private_main_split_v2.commands import Commands
    from hia.tests import check_worker_task_lock_consumer as retained

    c.require(Path.cwd().resolve() == c.ROOT == q.ROOT == retained.ROOT,
              "Create the carrier from its actual producer checkout")
    output, candidate_root = Path(output).resolve(), Path(candidate_root).resolve(strict=True)
    c.require(not output.exists() and not output.is_relative_to(c.ROOT)
              and not output.is_relative_to(candidate_root) and candidate_root != c.ROOT,
              "Use fresh carrier output outside both genuine source domains")
    output.mkdir(parents=True)
    reference = candidate = commands = None
    result = {"schema": c.SCHEMA, "status": "FAIL", "scope": SCOPE}
    try:
        reference, candidate = q.capture(c.ROOT, "reference"), q.capture(candidate_root, "candidate")
        q.original.bind_original_worker(c.ROOT)
        domain = c.bind_domains(reference, candidate, c.ROOT, candidate_root)
        admitted = c.reference_admission(c.ROOT, check_render=True)
        c.source_pair(c.ROOT, candidate_root)
        original_names = c.inventory_names(c.read(c.ROOT, c.INVENTORY))
        c.require(set(admitted["legacy"]["union"]) <= set(original_names),
                  "Original inventory omitted a legacy/current pinned source")
        c.require(not set(c.DELIVERY_SUPPORT) & set(original_names)
                  and set(c.DELIVERY_SUPPORT) <= set(reference["sources"])
                  and set(c.DELIVERY_SUPPORT) <= set(candidate["sources"]),
                  "Explicit delivery support is not separately bound in both actual domains")
        reference_names = c.reference_names(original_names)
        selected_names = sorted(set(reference_names) | set(c.GENERATED))
        original_proof = c.proof(c.ROOT, reference["context"])
        selected_proof = c.proof(candidate_root, candidate["context"])
        for name in TOOLS:
            c.require(reference["sources"][name] == candidate["sources"][name],
                      "Selected domain changed a source-carrier program")

        class PairCommands(Commands):
            def fence(self):
                c.common.require_map(candidate_root, candidate["sources"], "Actual selected carrier source")
                return super().fence()

        commands = PairCommands(output / "commands", c.ROOT, reference["sources"])
        c.save(output / "reference-before.json", reference)
        c.save(output / "candidate-before.json", candidate)
        cargo, env, runtime = retained.fixed_toolchain(commands)
        del cargo
        env = {key: value for key, value in env.items()
               if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
        env.update(LC_ALL="C", LANG="C", LANGUAGE="C")
        runtime.update(LC_ALL="C", LANG="C", LANGUAGE="C")
        carrier = output / "carrier"
        (carrier / "derived").mkdir(parents=True)
        (carrier / "tools").mkdir()
        selected_inventory = carrier / "derived/composed_source_inventory_v1.rs"
        selected_inventory.write_bytes(c.selected_inventory(
            selected_names, reference["context"]["head"], candidate["context"]["head"]))
        reference_sources, reference_extraction = extract_sources(
            commands, carrier, c.ROOT, original_proof, env, runtime,
            selected_inventory=selected_inventory, reference_head=reference["context"]["head"],
            candidate_head=candidate["context"]["head"], role="reference",
            names=reference_names, original_count=len(original_names))
        selected_sources, selected_extraction = extract_sources(
            commands, carrier, candidate_root, selected_proof, env, runtime,
            selected_inventory=selected_inventory, reference_head=reference["context"]["head"],
            candidate_head=candidate["context"]["head"], role="candidate",
            names=selected_names, original_count=len(original_names))
        for name in TOOLS:
            target = carrier / "tools" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(c.read(c.ROOT, name))
            target.chmod(0o755 if original_proof["entries"][name]["mode"] == "100755" else 0o644)
        tools = c.payload_snapshot(carrier / "tools", TOOLS, original_proof["entries"])
        manifest = {
            "schema": c.SCHEMA, "reference": original_proof, "candidate": selected_proof,
            "original_inventory_names": original_names, "reference_sources": reference_sources,
            "selected_sources": selected_sources, "delivery_support": c.DELIVERY_SUPPORT,
            "construction_inputs": c.INPUT_IDENTITY, "tools": tools,
            "derived": {name: file_row(carrier / "derived" / name) for name in DERIVED},
            "source_pair": c.source_pair(carrier / "reference", carrier / "selected"), "scope": SCOPE,
        }
        raw = serialized(manifest)
        (carrier / "manifest.json").write_bytes(raw)
        parameters = {"manifest_sha256": c.identity(raw)["sha256"],
                      "reference_head": reference["context"]["head"], "candidate_head": candidate["context"]["head"]}
        initial = verify_directory(carrier, **parameters)
        archive = output / "composed-source-pack-v1.tar.gz"
        archive_identity = write_archive(carrier, archive)
        readback = unpack_archive(archive, output / "round-trip", **parameters)
        c.require(initial == readback, "Selected source carrier changed during archive readback")
        result.update(status="PASS", source_contract=domain, manifest=c.identity(raw),
                      archive={"path": str(archive), **archive_identity},
                      original_extraction=reference_extraction, selected_extraction=selected_extraction,
                      readback=readback, carrier=str(carrier), parameters=parameters,
                      source_pack_round_trip_verified=True,
                      legacy_source_route_unchanged=True, worker_runtime_accepted=False)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        try:
            for role, root, before in (("reference", c.ROOT, reference), ("candidate", candidate_root, candidate)):
                if before is not None:
                    after = q.capture(root, role)
                    c.save(output / (role + "-after.json"), after)
                    c.require(before == after, "Actual source domain changed while creating the carrier")
            result["actual_source_domains_unchanged"] = reference is not None and candidate is not None
        except Exception as error:
            result.update(status="FAIL", source_failure=repr(error), actual_source_domains_unchanged=False)
        if commands is not None:
            result["commands"] = commands.records
        c.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    prepare_parser = sub.add_parser("prepare")
    prepare_parser.add_argument("--output", required=True, type=Path)
    create_parser = sub.add_parser("create")
    create_parser.add_argument("--candidate", required=True, type=Path)
    create_parser.add_argument("--output", required=True, type=Path)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--directory", required=True, type=Path)
    unpack_parser = sub.add_parser("unpack")
    unpack_parser.add_argument("--archive", required=True, type=Path)
    unpack_parser.add_argument("--destination", required=True, type=Path)
    for target in (verify_parser, unpack_parser):
        target.add_argument("--manifest-sha256", required=True)
        target.add_argument("--reference-head", required=True)
        target.add_argument("--candidate-head", required=True)
    args = parser.parse_args()
    if args.operation == "prepare":
        result = prepare(args.output)
    elif args.operation == "create":
        result = create(args.output, args.candidate)
    else:
        expected = {"manifest_sha256": args.manifest_sha256, "reference_head": args.reference_head,
                    "candidate_head": args.candidate_head}
        result = (verify_directory(args.directory, **expected) if args.operation == "verify"
                  else unpack_archive(args.archive, args.destination, **expected))
    print(json.dumps({key: result[key] for key in ("schema", "status", "manifest", "parameters",
                                                  "reference_files", "selected_files", "reference_head",
                                                  "candidate_head", "candidate_root", "failure")
                      if key in result}, sort_keys=True))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
