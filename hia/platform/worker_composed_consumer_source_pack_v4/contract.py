"""Five-owner source carrier with distinct runtime and constructor Git domains."""
from __future__ import annotations

import json
from pathlib import Path
import re

from hia.platform.worker_private_consumer_source_pack_v1 import contract as legacy
from hia.platform.worker_ingress_consumer_v4 import transform

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SCHEMA = "trnm.worker-composed-consumer-selected-source-pack.v4"
PREFIX = "hia/platform/worker_composed_consumer_source_pack_v4/"
INPUT_PIN = PREFIX + "construction_inputs_v4.json"
# Populated only from the actual committed v4 R/C package; absent means refusal.
INPUT_IDENTITY = {'bytes': 192619, 'sha256': 'ad2dd0e2cac0394e50056a73223ecfa3b3378fd839850915d1908e3d5a8a1691'}
CONSTRUCTION_REFERENCE = 'a4050df0354ad5465d10a43be632be5b7803ea9d'
CONSTRUCTION_CANDIDATE = 'f32d47f808f633f4986e593a943273accab45bbf'
PACKAGE_SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-package.v4"
PROFILE, PROFILE_VALUE, FEATURE = transform.PROFILE, transform.PROFILE_VALUE, transform.FEATURE
ROLES = ("private", "ingress", "replace", "flush", "task_lock")
OBJECT_COUNTS = dict(zip(ROLES, (19, 6, 4, 1, 2)))
ORDINARY = tuple(sorted(transform.ORIGINALS))
GENERATED_SOURCES = tuple(sorted((*legacy.GENERATED, transform.flush.cas.read_consumer.DISPATCH,
                                 transform.flush.cas.DISPATCH, transform.flush.cas.JOURNAL_SELECTED,
                                 transform.BUILDER)))
ARTIFACTS = transform.ARTIFACT_NAMES
GENERATED = tuple(sorted((*GENERATED_SOURCES, *ARTIFACTS)))
DELIVERY_SUPPORT = dict(legacy.DELIVERY_SUPPORT)
INVENTORY, GENERATOR = legacy.INVENTORY, legacy.GENERATOR
GENERATOR_IDENTITY = legacy.GENERATOR_IDENTITY
OWN = tuple(PREFIX + name for name in (
    "README.md", "contract.py", "codec.py", "pack.py", "qualify.py", "construction_inputs_v4.json",
)) + ("hia/tests/test_worker_composed_consumer_source_pack_v4.py",)
common, snapshot = legacy.common, legacy.snapshot
require, identity, read, save = legacy.require, legacy.identity, legacy.read, legacy.save
git_object, tree_identity = legacy.git_object, legacy.tree_identity
proof, verify_proof = legacy.proof, legacy.verify_proof
inventory_names, payload_snapshot = legacy.inventory_names, legacy.payload_snapshot


def input_pin(root=ROOT):
    require(common.valid_identity(INPUT_IDENTITY), "No actual five-owner construction has been pinned")
    raw = read(root, INPUT_PIN)
    require(identity(raw) == INPUT_IDENTITY, "Five-owner construction input binding changed")
    value = common.unique_json(raw)
    require(isinstance(value, dict) and value["schema"] == "trnm.worker-composed-carrier-source-inputs.v4"
            and value["source_reference_head"] == CONSTRUCTION_REFERENCE
            and value["artifact_source_head"] == CONSTRUCTION_CANDIDATE
            and all(re.fullmatch(r"[0-9a-f]{40}", head) is not None
                    for head in (CONSTRUCTION_REFERENCE, CONSTRUCTION_CANDIDATE))
            and CONSTRUCTION_REFERENCE != CONSTRUCTION_CANDIDATE
            and value["feature"] == FEATURE and value["profile"] == PROFILE_VALUE
            and len(value["sources"]) == 665 and len(value["native_source_names"]) == 628
            and value["native_source_names"] == sorted(set(value["native_source_names"]))
            and set(value["native_source_names"]) <= set(value["sources"])
            and set(value["candidate_sources"]) == set(ORDINARY) | set(GENERATED_SOURCES)
            and len(value["candidate_sources"]) == 15
            and len(ORDINARY) == 6 and len(GENERATED) == 21
            and len(ARTIFACTS) == 12 and set(value["components"]) == set(ROLES)
            and value["object_counts"] == OBJECT_COUNTS
            and not set(ARTIFACTS) & (set(value["sources"]) | set(value["candidate_sources"]))
            and not set(OWN) & (set(value["sources"]) | set(value["candidate_sources"]))
            and not any(name.startswith(PREFIX) for name in value["sources"]),
            "Five-owner source/artifact domains are incomplete or circular")
    for field in ("sources", "candidate_sources", "native_support"):
        common.validate_map(value[field])
    require(set(value["native_support"]) == set(native_support_names(value["native_members"])),
            "Five-owner inspection support closure differs")
    require(common.valid_identity(value["package_manifest"])
            and common.valid_identity(value["native_composition_manifest"])
            and value["native_support"]["composition.json"] == value["native_composition_manifest"]
            and value["rust_toolchain_commit"] == "59807616e1fa2540724bfbac14d7976d7e4a3860",
            "Five-owner actual package/composition identity differs")
    for role in ROLES:
        common.validate_map(value["native_members"][role])
        require(len(value["native_members"][role]) == OBJECT_COUNTS[role],
                "Five-owner archive member count differs: " + role)
    return value


def native_support_names(members):
    require(isinstance(members, dict) and set(members) == set(ROLES),
            "Five-owner inspection role roster differs")
    names = {"composition.json", "private-ingress-replace-flush-lock-ack.o", "frozen-ack.a",
             "commands/partial-link/command.json"}
    extras = {
        "private": ("native/automatic/custody/v2/v1/automatic/manual/file/owner.elf",
                    "source-before.json", "source-after.json"),
        "ingress": ("native/reader-image.elf",),
        "replace": ("native/reader-image.elf", "native/base-v1/lock/owner.elf", "native/build.json"),
        "flush": ("native/ingress_flush_update_source.json", "native/original.o", "native/ingress_update.o"),
        "task_lock": ("native/task_lock_source.json", "native/result.json",
                      "native/native/build.json", "native/native/lock/owner.elf"),
    }
    for role in ROLES:
        names.update(role + "/" + name for name in ("static-owner.json", "owner.a", "owner_sections.ld"))
        names.update(role + "/" + name for name in extras[role])
        for name in members[role]:
            require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_.-]+[.]o", name) is not None
                    and name != ".o", "Invalid five-owner object member name")
            names.add(role + "/objects/" + name)
            if role in {"flush", "task_lock"}:
                names.add(role + "/recovered/" + name)
            if role == "task_lock":
                names.add(role + "/native/native/" + name)
    return sorted(names)


def verify_pair_proof(reference, candidate, *, expected_reference, expected_candidate):
    pinned = input_pin()
    require(expected_reference == pinned["source_reference_head"]
            and expected_candidate == pinned["artifact_source_head"],
            "The actual five-owner construction pair differs from the selected pin")
    verify_proof(reference, expected_head=expected_reference, role="reference")
    parents = verify_proof(candidate, expected_head=expected_candidate, role="candidate")
    require(parents == [expected_reference] and expected_reference != expected_candidate,
            "Composed candidate is not the genuine reference's single child")
    before, after = reference["entries"], candidate["entries"]
    require(set(after) == set(before) | set(GENERATED) and not set(GENERATED) & set(before)
            and {name for name in before if before[name] != after[name]} == set(ORDINARY)
            and all(before[name] == after[name] for name in before if name not in ORDINARY)
            and all(after[name]["mode"] == "100644" for name in (*ORDINARY, *GENERATED)),
            "Full five-owner Git-tree change is not six modifications and twenty-one additions")


def verify_constructor_proof(constructor, reference, *, expected_constructor, tools):
    """Authenticate K separately; no ancestry or Worker-runtime claim follows."""
    verify_proof(constructor, expected_head=expected_constructor, role="constructor")
    require(set(tools) <= set(constructor["entries"]),
            "Constructor proof omitted a delivered tool or inspection input")
    for name in set(tools) & set(input_pin()["sources"]):
        require(constructor["entries"][name] == reference["entries"][name],
                "Constructor changed an original business or transform input: " + name)


def reference_names(original_names):
    return sorted(set(original_names) | set(input_pin()["sources"]) | set(DELIVERY_SUPPORT))


def reference_admission(root, *, check_render=False):
    original = legacy.reference_admission(root, check_render=check_render)
    pinned = input_pin()
    for name, wanted in pinned["sources"].items():
        require(identity(read(root, name)) == wanted, "Composed original source changed: " + name)
    for module in (transform, transform.flush, transform.flush.cas, transform.flush.cas.read_consumer,
                   transform.private):
        name = Path(module.__file__).relative_to(ROOT).as_posix()
        require(identity(read(ROOT, name)) == pinned["sources"][name],
                "Executing composed transform differs from the retained source")
    effective = transform.preview(root)
    require({name: identity(raw) for name, raw in effective.items()} == pinned["candidate_sources"],
            "Composed fifteen-source preview differs from the qualified construction")
    return {"legacy": original, "pin": pinned, "preview": effective}


def source_domains(reference, candidate):
    admitted = reference_admission(reference)
    pinned, expected = admitted["pin"], admitted["preview"]
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Selected composed payload differs from the reviewed fifteen sources")
    recovered = transform.inverse(actual)
    require(set(recovered) == set(ORDINARY)
            and all(recovered[name] == read(reference, name) for name in ORDINARY),
            "Composed inverse does not recover all six actual original files")
    for name in set(admitted["legacy"]["union"]) | set(pinned["sources"]):
        wanted = pinned["candidate_sources"].get(name, identity(read(reference, name)))
        require(identity(read(candidate, name)) == wanted,
                "Selected composed payload changed an unmodified input: " + name)
    support = {name: identity(read(reference, name)) for name in DELIVERY_SUPPORT}
    require(all(identity(read(candidate, name)) == wanted for name, wanted in support.items()),
            "Selected composed delivery support differs from actual original bytes")
    generator = legacy.load_module(candidate, GENERATOR, GENERATOR_IDENTITY)
    try:
        generator.private_submission_v6_inputs()
    except ValueError as error:
        require("private submission v6 source identity differs:" in str(error),
                "Composed original-only refusal occurred at the wrong boundary")
        refusal = str(error)
    else:
        raise ValueError("The original-only admission accepted composed Worker sources")
    return {
        "construction_inputs": INPUT_IDENTITY,
        "legacy_admission_counts": {name: len(rows) for name, rows in admitted["legacy"]["closures"].items()},
        "original_admission_union": 466, "original_v6_inputs": 439,
        "composed_original_sources": len(pinned["sources"]),
        "composed_effective_sources": len(set(pinned["sources"]) | set(expected)),
        "candidate_sources": pinned["candidate_sources"],
        "inverse": {name: identity(raw) for name, raw in recovered.items()},
        "delivery_support_sources": support, "original_only_selected_refusal": refusal,
        "legacy_pins_changed": False, "inverse_used_as_current_selected_bytes": False,
    }


def frozen_private_record(root):
    raw = read(root, legacy.MANIFEST)
    require(identity(raw) == legacy.R4_IDENTITY, "Frozen private manifest changed")
    data = common.unique_json(raw)
    bridge = tuple(legacy.BOUNDARY + "private_submission_v6_" + suffix
                   for suffix in ("source.json", "binding.rs", "selfhost.hex", "sections.ld"))
    return {
        "manifest": legacy.R4_IDENTITY, "original_sources": data["sources"],
        "candidate_sources": data["candidate_sources"],
        "bridge_files": {name: identity(read(root, name)) for name in bridge},
        "archive": data["archive"], "original_count": 435, "candidate_count": 9,
        "original_inventory_admission_count": 439, "old_owner_manifests_rewritten": False,
    }


def binding_source(manifest, raw_manifest):
    """Independently reconstruct the complete generated, non-self-hashing binding."""
    quote = lambda value: json.dumps(value, ensure_ascii=False)
    rows = [
        "// Generated by worker_ingress_consumer_v4.package.",
        "// This file is bound by final candidate Git/source qualification, not a self-hash.",
        "pub const COMPILER_SHA256: &str = " + quote(manifest["compiler_sha256"]) + ";",
        "pub const TOOLCHAIN_COMMIT: &str = " + quote(manifest["toolchain_commit"]) + ";",
        "pub const MANIFEST_BYTES: usize = " + str(len(raw_manifest)) + ";",
        "pub const MANIFEST_SHA256: &str = " + quote(identity(raw_manifest)["sha256"]) + ";",
        "pub const NATIVE_OBJECT_COUNT: usize = " + str(manifest["native"]["native_object_count"]) + ";",
    ]
    for constant, field in (("SOURCES", "sources"), ("CANDIDATE_SOURCES", "candidate_sources")):
        rows.append("pub const " + constant + ": &[(&str, usize, &str)] = &[")
        rows.extend("    (" + quote(name) + ", " + str(value["bytes"]) + ", "
                    + quote(value["sha256"]) + ")," for name, value in sorted(manifest[field].items()))
        rows.append("];")
    rows.append("pub const ARCHIVES: &[(&str, &str, usize, &str, usize, &str)] = &[")
    for role in ROLES:
        archive = manifest["archives"][role]
        rows.append("    (" + quote(role) + ", " + quote(archive["path"]) + ", "
                    + str(archive["hex"]["bytes"]) + ", " + quote(archive["hex"]["sha256"]) + ", "
                    + str(archive["decoded"]["bytes"]) + ", " + quote(archive["decoded"]["sha256"]) + "),")
    rows.append("];")
    rows.append("pub const SCRIPTS: &[(&str, &str, usize, &str)] = &[")
    for role in ROLES:
        script = manifest["scripts"][role]
        rows.append("    (" + quote(role) + ", " + quote(script["path"]) + ", "
                    + str(script["bytes"]) + ", " + quote(script["sha256"]) + "),")
    rows.append("];")
    for constant in ("NATIVE_MEMBERS", "COMPONENT_GLOBALS"):
        rows.append("pub const " + constant + ": &[(&str, &[&str])] = &[")
        for role in ROLES:
            names = (sorted(manifest["native_members"][role]) if constant == "NATIVE_MEMBERS"
                     else manifest["native"]["components"][role]["defined_globals"])
            rows.append("    (" + quote(role) + ", &[")
            rows.extend("        " + quote(name) + "," for name in names)
            rows.append("    ]),")
        rows.append("];")
    rows.append("pub const NATIVE_GLOBALS: &[&str] = &[")
    rows.extend("    " + quote(name) + "," for name in manifest["native"]["defined_globals"])
    return ("\n".join(rows + ["];", ""])).encode("utf-8")


def package_manifest(value, reference):
    pinned = input_pin()
    require(isinstance(value, dict) and set(value) == set(pinned["package_fields"])
            and {name: value[name] for name in pinned["package_policy"]} == pinned["package_policy"]
            and value["schema"] == PACKAGE_SCHEMA
            and value["sources"] == pinned["sources"]
            and value["candidate_sources"] == pinned["candidate_sources"]
            and value["native_members"] == pinned["native_members"]
            and value["overwritten_reference_sources"] == {name: pinned["sources"][name] for name in ORDINARY}
            and value["frozen_private_admission"] == frozen_private_record(reference)
            and common.valid_identity(value["native_composition_manifest"]),
            "Composed package source, schema, profile or frozen binding differs")
    native = value["native"]
    require(isinstance(native, dict) and set(native) == set(pinned["native_fields"])
            and {name: native[name] for name in pinned["native_policy"]} == pinned["native_policy"]
            and native["source_inputs"] == {name: pinned["sources"][name] for name in pinned["native_source_names"]}
            and native["frozen_ack"] == pinned["frozen_ack"]
            and native["native_object_count"] == sum(OBJECT_COUNTS.values()) == 32
            and all(native[role + "_native_object_count"] == OBJECT_COUNTS[role] for role in ROLES)
            and {name: native["partial_link"][name] for name in pinned["partial_link"]} == pinned["partial_link"]
            and set(native["partial_link"]) == set(pinned["partial_link"]) | {"command"}
            and common.valid_identity(native["partial_link"]["command"])
            and set(native["components"]) == set(ROLES)
            and set(value["archives"]) == set(ROLES) == set(value["scripts"]),
            "Composed native construction or compatibility binding differs")
    for field in ("defined_globals", "public", "runtime_imports"):
        require(native[field] == sorted(set().union(*(set(pinned["components"][role][field]) for role in ROLES))),
                "Complete composed native roster differs: " + field)
    for role in ROLES:
        part, expected = native["components"][role], pinned["components"][role]
        require(set(part) == {"directory", "archive", "linker_script", "manifest",
                              "defined_globals", "public", "runtime_imports"}
                and isinstance(part["directory"], str)
                and part["directory"] == native[role + "_directory"],
                "Composed native component role differs: " + role)
        for field in ("defined_globals", "public", "runtime_imports"):
            require(part[field] == expected[field], "Composed component roster differs: " + role + "/" + field)
        for field, filename in (("archive", "owner.a"), ("linker_script", "owner_sections.ld"),
                                ("manifest", "static-owner.json")):
            row = part[field]
            require(set(row) == {"path", "bytes", "sha256"}
                    and row["path"] == part["directory"] + "/" + filename
                    and common.valid_identity({key: row[key] for key in ("bytes", "sha256")}),
                    "Composed component artifact identity differs")
            if field != "manifest":
                require({key: row[key] for key in ("bytes", "sha256")} == expected[field],
                        "Composed component content differs: " + role + "/" + field)
        archive, script = value["archives"][role], value["scripts"][role]
        require(set(archive) == {"path", "hex", "decoded", "encoding"}
                and archive["path"] == role + ".hex"
                and archive["encoding"] == "lowercase-hex-64-byte-lines-lf"
                and common.valid_identity(archive["hex"]) and archive["decoded"] == expected["archive"]
                and script == {"path": role + ".ld", **expected["linker_script"]},
                "Composed carried archive or linker-script role differs")
    require(value["native_composition_manifest"]
            == identity((json.dumps(native, sort_keys=True, indent=2) + "\n").encode("utf-8")),
            "Composed native manifest identity does not bind the embedded canonical JSON")
    return value


def encoded_archive(raw):
    encoded = raw.hex()
    return ("\n".join(encoded[offset:offset + 128] for offset in range(0, len(encoded), 128)) + "\n").encode("ascii")


def package_artifacts(directory, reference):
    directory = Path(directory)
    raw = read(directory, "manifest.json")
    require(identity(raw) == input_pin()["package_manifest"], "Actual five-owner package manifest changed")
    manifest = package_manifest(common.unique_json(raw), reference)
    require(read(directory, "binding.rs") == binding_source(manifest, raw),
            "Generated composed binding does not match the complete actual manifest")
    decoded = {}
    for role in ROLES:
        encoded = read(directory, role + ".hex")
        archive = bytes.fromhex(encoded.decode("ascii"))
        require(encoded == encoded_archive(archive) and archive.startswith(b"!<arch>\n")
                and identity(encoded) == manifest["archives"][role]["hex"]
                and identity(archive) == manifest["archives"][role]["decoded"]
                and identity(read(directory, role + ".ld")) == input_pin()["components"][role]["linker_script"],
                "Composed carried archive or linker bytes differ: " + role)
        decoded[role] = identity(archive)
    return {"manifest": identity(raw), "decoded_archives": decoded,
            "artifacts": {name: identity(read(directory, Path(name).name)) for name in ARTIFACTS},
            "complete_generated_binding_verified": True, "binding_self_hash_claimed": False}


def source_pair(reference, candidate):
    result = source_domains(reference, candidate)
    result["composed_package"] = package_artifacts(Path(candidate) / transform.ARTIFACT_ROOT, reference)
    return result


def inspection_inputs(directory, package):
    """Check the independently pinned raw inspection artifacts without relocation edits."""
    directory = Path(directory).resolve(strict=True)
    pinned = input_pin()
    names = native_support_names(package["native_members"])
    actual = sorted(path.relative_to(directory).as_posix() for path in directory.rglob("*")
                    if not path.is_dir() or path.is_symlink())
    require(actual == names, "Five-owner inspection payload contains missing, extra or linked files")
    directories = {parent.as_posix() for name in names for parent in Path(name).parents
                   if parent.as_posix() != "."}
    require({path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_dir()}
            == directories, "Five-owner inspection payload has an extra or missing directory")
    require({name: identity(read(directory, name)) for name in names} == pinned["native_support"],
            "Five-owner inspection artifacts differ from the actual construction")
    native_raw = read(directory, "composition.json")
    require(native_raw == (json.dumps(package["native"], sort_keys=True, indent=2) + "\n").encode()
            and identity(native_raw) == package["native_composition_manifest"],
            "Inspection composition is not the actual candidate's raw canonical manifest")
    for role in ROLES:
        part = package["native"]["components"][role]
        for field, filename in (("archive", "owner.a"), ("linker_script", "owner_sections.ld"),
                                ("manifest", "static-owner.json")):
            require(identity(read(directory, role + "/" + filename))
                    == {key: part[field][key] for key in ("bytes", "sha256")},
                    "Inspection component differs from the candidate package: " + role + "/" + field)
        manifest = common.unique_json(read(directory, role + "/static-owner.json"))
        require(manifest["status"] == "PASS"
                and manifest["members"] == package["native_members"][role]
                and manifest["defined_globals"] == part["defined_globals"]
                and manifest["public"] == part["public"]
                and manifest["runtime_imports"] == part["runtime_imports"],
                "Inspection member or global roster differs: " + role)
        if role == "private":
            before = common.unique_json(read(directory, role + "/source-before.json"))
            after = common.unique_json(read(directory, role + "/source-after.json"))
            common.validate_map(before)
            require(before == after == manifest["sources"]
                    and all(pinned["sources"].get(name) == expected for name, expected in before.items()),
                    "Frozen private inspection source interval differs")
        else:
            require(manifest["source_unchanged"] is True,
                    "Five-owner inspection component source interval changed: " + role)
        for name, expected in manifest["members"].items():
            require(identity(read(directory, role + "/objects/" + name)) == expected,
                    "Inspection object differs from its source-bound member: " + role + "/" + name)
    return {"files": len(names), "raw_composition_identity": identity(native_raw),
            "original_manifest_paths_rewritten": False,
            "all_five_component_manifests_and_members_bound": True}


def selected_inventory(names, reference_head, candidate_head):
    require(names == sorted(set(names)) and set(GENERATED) <= set(names),
            "Composed inventory omitted a generated source or artifact")
    require(set(input_pin()["sources"]) | set(DELIVERY_SUPPORT) <= set(names),
            "Composed inventory omitted original inputs or explicit delivery support")
    require(reference_head != candidate_head
            and all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (reference_head, candidate_head)),
            "Composed inventory requires distinct real commit identities")
    rows = ["// Derived five-owner source inventory v4; the original inventory is unchanged.",
            'pub const SCHEMA: &str = "' + SCHEMA + '";',
            'pub const REFERENCE_HEAD: &str = "' + reference_head + '";',
            'pub const CANDIDATE_HEAD: &str = "' + candidate_head + '";',
            "pub const COMPOSED_FILES_V4: &[(&str, &[u8])] = &["]
    for name in names:
        common.canonical(name)
        require(re.fullmatch(r"[A-Za-z0-9_./+\-]+", name) is not None, "Unsupported composed inventory path")
        rows.extend(("    (", '        "' + name + '",', "        include_bytes!(concat!(",
                     '            env!("CARGO_MANIFEST_DIR"),', '            "/../../../' + name + '"',
                     "        )),", "    ),"))
    return ("\n".join(rows + ["];", ""])).encode()


def bind_domains(reference, candidate, reference_root, candidate_root):
    left, right = proof(reference_root, reference["context"]), proof(candidate_root, candidate["context"])
    verify_pair_proof(left, right, expected_reference=reference["context"]["head"],
                      expected_candidate=candidate["context"]["head"])
    pair = source_pair(reference_root, candidate_root)
    require(reference["qualifier_sources"] == candidate["qualifier_sources"],
            "Composed candidate changed its separately bound runtime qualifier")
    return {"schema": SCHEMA, "reference": reference["context"], "candidate": candidate["context"],
            "effective_sources": pair["candidate_sources"], "artifacts": pair["composed_package"]["artifacts"],
            "inverse": pair["inverse"], "full_git_tree_changes": sorted((*ORDINARY, *GENERATED)),
            "six_modified_twenty_one_added": True, "unreviewed_tree_changes": [],
            "projection_used_as_current_source": False}
