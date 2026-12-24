"""Source-bound nine-member ordinary initialization schema publication.

All eight predecessor members stay exact. Static preparation is distinct from
installation, which requires the actual accepted guard parent and receipt.
This prepared source revision keeps both actual parent identities unbound.
"""
from __future__ import annotations
import argparse
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_init_schema_validation_v1/"
PARENT_PATH = "hia/platform/node_init_guard_validation_v1/install_publication.py"
PARENT_PIN = (31639, '895c48b06bdbaa28186bca7f3c27fddea18b1c385e2d1ea10dff016b80496c20')

def _parent():
    path = ROOT / PARENT_PATH
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked predecessor publisher")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("predecessor publisher is not one regular file")
    import hashlib
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != PARENT_PIN:
        raise ValueError("unchanged predecessor publisher differs")
    spec = importlib.util.spec_from_file_location("_node_init_guard_publication_parent", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ) or path.read_bytes() != raw:
        raise ValueError("predecessor publisher changed during import")
    return module

BASE = _parent()
PublicationError = BASE.PublicationError
require = BASE.require
identity = BASE.identity
canonical_json = BASE.canonical_json
parse_json = BASE.parse_json
relative_name = BASE.relative_name
root_path = BASE.root_path
read_regular = BASE.read_regular
validate_source_map = BASE.validate_source_map
archive_members = BASE.archive_members
write_new = BASE.write_new
install_files = BASE.install_files
NATIVE = BASE.NATIVE
BOUNDARY = BASE.BOUNDARY
NODE = BASE.NODE
PUBLICATION_NAMES = BASE.PUBLICATION_NAMES
COMPILER_SHA256 = BASE.COMPILER_SHA256
COMPILER = BASE.COMPILER
TOOLCHAIN_COMMIT = BASE.TOOLCHAIN_COMMIT
SCHEMA = "trnm.node-init-io.complete-schema-source-bound-installation.v6"
STATIC_SCHEMA = "trnm.node-init-io.complete-schema-static-publication.v6"
FOUNDATION_ID = "platform/node-init-schema-v1"
STEP = PREFIX + "validate.hepta"
PUBLIC_SYMBOL = "trnm_node_init_schema_validate_hia_v1"
COMPONENT_DELTA = b',\n    "platform/node_init_schema_validation_v1/validate.hepta": []'
PARENT_COMPONENTS = {"bytes": 1100111, "sha256": "3e557ba51cb8c23b330c5b760d2fc477b8b52b78a104e6427b60154ed5ddd539"}
PARENT_MIGRATION = {"bytes": 221547, "sha256": "19b1c9d0ba7fb80f7105c5b1d7705e2fa35c3ad82d054a7e4f7f61fe2fa41b6f"}
IMMUTABLE = BASE.IMMUTABLE
SCHEMA_SOURCES = tuple(PREFIX + name for name in ("validate.hepta", "CONTRACT.md", "static_build.py"))
NATIVE_SOURCES = BASE.NATIVE_SOURCES + SCHEMA_SOURCES
SUPPORT_SOURCES = BASE.SUPPORT_SOURCES
TOOLING_SOURCES = BASE.TOOLING_SOURCES
# A source-only candidate cannot silently omit its later qualification owner.
# These real files must exist before publication; placeholders are not accepted.
QUALIFICATION_SOURCES = tuple(PREFIX + name for name in (
    "qualify.py", "qualification_common.py", "node_init_elf.py",
    "qualification_controller.py", "QUALIFICATION.md",
)) + ("hia/tests/test_node_init_schema_validation_qualification.py",)
REUSED_CALLERS = tuple(PREFIX + name for name in (
    "static_build.py", "install_publication.py", "PUBLICATION.md", "store_original.py",
    "store_inverse.json", "store_chain.py", "source_census.py", "qualification_test_fixtures.py",
)) + (
    BOUNDARY + "src/node_init_schema_validation.rs",
    "hia/tests/rust_node_init_schema_validation_boundary.rs",
    "hia/tests/node_init_schema_source.rs",
    "hia/tests/test_node_init_schema_validation_publication.py",
    *QUALIFICATION_SOURCES,
)
FOUNDATION_TESTS = (PREFIX + "CONTRACT.md", *REUSED_CALLERS)
FOUNDATION_SCOPE = (
    "Optional ordinary Node SQLite schema intake under the existing "
    "hia-node-init-io-native feature and TRNM_NODE_INIT_IO_PROFILE=selfhost. "
    "The NSV1 HIA owner selects the original empty-schema intent branch or "
    "compares all nonempty sorted key/value entries, complete lengths and bytes. "
    "Node retains SQLite observations, normalization, original errors, metadata "
    "and connection order. Only ordinary Legacy/AuthenticatedV1 initialization "
    "without existing owner or observation selects this owner; defaults retain "
    "the original Rust decision. The 384-byte request carries a private 64-byte "
    "continuation, and success writes 72 bytes. Malformed framing precedes "
    "capacity and refuses without output/scratch mutation. All eight predecessor "
    "objects and original initialization tests remain exact. Seven bounded "
    "native tests bind the pre-format source; recorded formatting has a strict "
    "inverse and does not relabel that evidence. Static composition, pure support "
    "and the later original Node qualification have separate evidence. Actual "
    "Node19 parent/receipt remain null in this prepared historical composition. "
    "Any incoming directory-sync publication and caller changes require an "
    "explicit retained actual-parent revision. Whole Node/chain completion, "
    "SQLite I/O profile, retirement and production activation remain unclaimed."
)
REQUIRED_CALLERS = tuple(sorted(set((*BASE.REQUIRED_CALLERS, *FOUNDATION_TESTS))))
REVIEWED = {name: pin for name, pin in BASE.REVIEWED.items()
            if name not in (NODE + "src/store.rs", BOUNDARY + "src/lib.rs")}
REVIEWED.update({
    "hia/platform/node_init_schema_validation_v1/CONTRACT.md": [
        7499,
        "14947d8508e48992d7efcf0f531d6227b35869e7bea681b11a8fe3b4005cffee"
    ],
    "hia/platform/node_init_schema_validation_v1/store_inverse.json": [
        20477,
        "1f62361545c50fe6c30d2b653e2f9633d9f79b2152cfb3ff305be2e11290f207"
    ],
    "hia/platform/node_init_schema_validation_v1/store_original.py": [
        1622,
        "12c912a53f3c05f303a4fb9924a0b73c1c649b6255a86b4e7d93512ed7d26a87"
    ],
    "hia/platform/node_init_schema_validation_v1/validate.hepta": [
        19439,
        "8438a5ea02a725371b0a91ae40ee69b7a5a3156492d4e046c4daf9665fecd529"
    ],
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs": [
        10902,
        "9633f5769a37bdb3f57077fe7eedf3937bad02db841c1d3a3db1b13d77ddfd5c"
    ],
    "hia/platform/node_init_schema_validation_v1/source_census.py": [
        6779,
        "a718903fbb9fd5f9b6989c1065ac9179004bfd9a4aa7d09b2776f58a647379da"
    ],
    "hia/tests/rust_node_init_schema_validation_boundary.rs": [
        17697,
        "669dfcbd778854af99af964253c5cb352e0e4ebb7faf349d56b67ecfdb661411"
    ],
    "hia/tests/node_init_schema_source.rs": [
        1119,
        "e35f4410eb9322fa1b9385c3b92e84ecbad1611678dfd8fb6c2f83c45e4ba565"
    ],
    "hia/platform/node_init_schema_validation_v1/node_init_elf.py": [
        41799,
        "2daa9f63cfc0b3f075cc5d3f6ed7148837118c6dd187b57659a92f498be4fa80"
    ],
    "hia/platform/node_init_schema_validation_v1/store_chain.py": [
        8338,
        "e07a4a818a8b6d150c598bee767bd7ab1a2b14724c24c8aba4c723ac9bcbf0d4"
    ]
})
REVIEWED_CURRENT_CALLERS = {
    NODE + "src/store.rs": (403682, "e8f26f3ac9727437d5ff2d6b5c4b90e60f171d12d2f4488d40f28f307838ec56"),
    BOUNDARY + "src/lib.rs": (3352, "3fea78862f01465ed176e829cfff6115e6592251b3603b08f29a594fa80e9cd2"),
}
CURRENT_CALLER_PATHS = (NODE + "src/store.rs", BOUNDARY + "src/lib.rs")
SCHEMA_MEMBER = "node_init_schema_validation.o"
MEMBER_ORDER = BASE.MEMBER_ORDER + (SCHEMA_MEMBER,)
PUBLIC_SYMBOLS = BASE.PUBLIC_SYMBOLS + (PUBLIC_SYMBOL,)
PRIVATE_STEP_SYMBOLS = BASE.PRIVATE_STEP_SYMBOLS
TRANSPORT_CALLS = BASE.TRANSPORT_CALLS
ORIGINALS = {**BASE.ORIGINALS, "node_init_schema_validation":
    {"bytes": 20368, "sha256": "e6636c25f51a4cf45213d050426c67deba4ffc73a474e395106bc4f955697c92"}}
ARCHIVE = {"bytes": 96904, "sha256": "05d416499f77babc1d9c8e753cdd470f3ccf15b635a1da9eb0c572fd5db605a3"}
ARCHIVE_HEX = {"bytes": 193809, "sha256": "bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b"}
MEMBERS = {**BASE.MEMBERS, SCHEMA_MEMBER: {
    "object": {"bytes": 20400, "sha256": "c130b60497d534e80ff283304034905b9359935028f2a50096a21c82142bb569"},
    "text": {"bytes": 19791, "sha256": "fe5a0eff2fc8ea759a324c8c6bd1897887897f88bc410ee422b6503454942d55"},
    "defined_symbols": [PUBLIC_SYMBOL], "relocation_sections": {},
}}
# These are deliberately null in the prepared revision. Filling them requires
# a separately reviewed actual-parent source revision and fresh same-cohort evidence.
ACTUAL_NODE19_COMMIT = None
ACTUAL_NODE19_RECEIPT = None

def foundation_record():
    return {"id": FOUNDATION_ID, "node_integration_complete": False,
            "retirement_accepted": False, "scope": FOUNDATION_SCOPE,
            "sources": [STEP], "tests": list(FOUNDATION_TESTS)}

def predecessor_extensions():
    previous = {owner: paths + list(BASE.REUSED_CALLERS)
                for owner, paths in BASE.predecessor_extensions().items()}
    previous[BASE.BASE.FOUNDATION_ID] = list(BASE.REUSED_CALLERS)
    return previous

def registration_parent(raw_files):
    """Return only the exact prepared nineteenth registration, after strict inverse."""
    for name, (size, sha) in IMMUTABLE.items():
        require(identity(raw_files[name]) == {"bytes": size, "sha256": sha},
                "immutable registration identity differs: " + name)
    raw_components = raw_files["hia/components.json"]
    components = parse_json(raw_components, "complete components")
    require(set(components) == {"schema", "includes"}
            and components["schema"] == "trnm.hia.component-includes.v1"
            and isinstance(components["includes"], dict), "component shape differs")
    require(components["includes"].pop("platform/node_init_schema_validation_v1/validate.hepta", None) == []
            and len(components["includes"]) == 765, "complete initialization schema include registration differs")
    require(raw_components.count(COMPONENT_DELTA) == 1, "missing exact initialization schema include fragment")
    prior_components = raw_components.replace(COMPONENT_DELTA, b"", 1)
    require(identity(prior_components) == PARENT_COMPONENTS, "complete prepared nineteenth component graph differs")
    migration = parse_json(raw_files["config/hia-migration-additions-v2.json"], "additive migration")
    require(migration.get("schema") == "trnm.hia.migration.additions.v2"
            and migration.get("whole_chain_native") is False
            and migration.get("production_activation") is False, "migration execution scope differs")
    foundations = migration.get("native_foundations")
    extensions = migration.get("caller_extensions")
    require(isinstance(foundations, list) and len(foundations) == 72
            and isinstance(extensions, dict), "complete initialization schema migration shape differs")
    require(foundations[-1] == foundation_record(), "initialization schema foundation differs")
    foundations.pop()
    require(extensions.pop(BASE.FOUNDATION_ID, None) == list(REUSED_CALLERS),
            "existing guard caller extension differs")
    for owner, previous in predecessor_extensions().items():
        require(extensions.get(owner) == previous + list(REUSED_CALLERS),
                "existing initialization caller extension differs: " + owner)
        extensions[owner] = previous
    prior_migration = canonical_json(migration)
    require(identity(prior_migration) == PARENT_MIGRATION, "complete prepared nineteenth migration graph differs")
    restored = dict(raw_files)
    restored["hia/components.json"] = prior_components
    restored["config/hia-migration-additions-v2.json"] = prior_migration
    return restored

def validate_registration(raw_files):
    restored = registration_parent(raw_files)
    prior = BASE.validate_registration(restored)
    return {
        "prior_include_entries": 765, "current_include_entries": 766,
        "prior_additional_foundations": 71, "current_additional_foundations": 72,
        "prior_registration_exact": prior,
        "prior_component_bytes": identity(restored["hia/components.json"]),
        "prior_migration_bytes": identity(restored["config/hia-migration-additions-v2.json"]),
        "encoder_source_owner_unchanged": True, "initialization_io_source_owner_unchanged": True,
        "cleanup_source_owner_unchanged": True, "marker_source_owner_unchanged": True,
        "path_validation_source_owner_unchanged": True, "guard_source_owner_unchanged": True,
        "source_ownership_file_unchanged": True,
        "global_gates_unchanged": True, "open_gates": prior["open_gates"],
        "whole_chain_native": False, "retirement_accepted": False,
    }

def _support_module(root, name):
    raw = read_regular(root, name)
    size, sha = REVIEWED[name]
    require(identity(raw) == {"bytes": size, "sha256": sha}, "initialization schema support reader differs")
    spec = importlib.util.spec_from_file_location("_node_schema_" + Path(name).stem, root / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(read_regular(root, name) == raw, "initialization schema support reader changed during import")
    return module

def caller_sources(root, additional=()):
    root = root_path(root)
    required = tuple(REQUIRED_CALLERS) + tuple(additional)
    bound_inputs = BASE.caller_sources(root, required)
    return _support_module(root, PREFIX + "source_census.py").caller_sources(
        root, required, bound_inputs=bound_inputs)

def schema_source_binding(root):
    result = _support_module(root, PREFIX + "store_chain.py").current_binding(root)
    for field, name in (("store_chain", NODE + "src/store.rs"),
                        ("library_chain", BOUNDARY + "src/lib.rs")):
        size, sha = BASE.REVIEWED_CURRENT_CALLERS[name]
        require(result[field]["initialization_guards"] == {"bytes": size, "sha256": sha},
                "initialization schema inverse does not restore exact prepared nineteenth consumer")
    return result

def capture_sources(root, callers):
    require(set(REVIEWED_CURRENT_CALLERS) == set(CURRENT_CALLER_PATHS),
            "initialization schema consumer has not been bound")
    names = sorted(set(NATIVE_SOURCES + SUPPORT_SOURCES + TOOLING_SOURCES + tuple(callers)))
    raw = {name: read_regular(root, name) for name in names}
    for name, (size, sha) in {**REVIEWED, **REVIEWED_CURRENT_CALLERS, PARENT_PATH: PARENT_PIN}.items():
        require(identity(raw[name]) == {"bytes": size, "sha256": sha},
                "reviewed source identity differs: " + name)
    registration = validate_registration(raw)
    registration["selected_schema_source_binding"] = schema_source_binding(root)
    registration["original_c_witness"] = _support_module(root, PREFIX + "source_census.py").witness_binding(root)
    return {name: identity(value) for name, value in raw.items()}, registration

def _schema_receipt(record, source_map):
    stem = "node_init_schema_validation"
    require(set(record) == {"original", "renamed", "export", "receipt"}
            and record["original"] == ORIGINALS[stem]
            and record["renamed"] == MEMBERS[SCHEMA_MEMBER]["object"]
            and record["export"] == PUBLIC_SYMBOL, "initialization schema original/renamed object record differs")
    receipt = record["receipt"]
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"] and receipt.get("compiler_sha256") == COMPILER_SHA256
            and receipt.get("artifact_bytes") == ORIGINALS[stem]["bytes"]
            and receipt.get("artifact_sha256") == ORIGINALS[stem]["sha256"]
            and receipt.get("object_sha256") == ORIGINALS[stem]["sha256"],
            "initialization schema Selfhost receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "initialization schema emission scope differs")
    chain = receipt.get("chain_migration", {})
    require(chain.get("backend") == "selfhost" and chain.get("toolchain_revision") == TOOLCHAIN_COMMIT
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == source_map[STEP]["sha256"]
            and chain.get("composed_source_sha256") == source_map[STEP]["sha256"]
            and chain.get("inputs") == [
                {"path": STEP.removeprefix("hia/"), "sha256": source_map[STEP]["sha256"]},
                {"path": "components.json", "sha256": source_map["hia/components.json"]["sha256"]},
            ], "initialization schema receipt does not bind complete current registry")

def validate_static_manifest(manifest, source_map, callers):
    validate_source_map(source_map)
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "prior_eight_manifest", "prior_eight_archive_unchanged",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields, "nine-member manifest fields differ")
    require(manifest["schema"] == STATIC_SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu",
            "nine-member manifest profile or scope differs")
    for key, value in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_eight_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is value, "nine-member manifest claim differs: " + key)
    require(set(REQUIRED_CALLERS) <= set(callers), "complete mandatory caller roster missing")
    groups = (("source_files", NATIVE_SOURCES), ("support_files", SUPPORT_SOURCES),
              ("tooling_files", TOOLING_SOURCES), ("caller_sources", tuple(callers)))
    expected_names = set(NATIVE_SOURCES + SUPPORT_SOURCES + TOOLING_SOURCES + tuple(callers))
    require(set(source_map) == expected_names, "complete source roster differs")
    merged = {}
    for key, names in groups:
        require(manifest[key] == {name: source_map[name] for name in names},
                "nine-member source group differs: " + key)
        for name, value in manifest[key].items():
            require(name not in merged or merged[name] == value, "conflicting source identity")
            merged[name] = value
    require(merged == source_map, "source binding union omits inputs")
    require(manifest["compiler"] == COMPILER and manifest["archive"] == ARCHIVE
            and manifest["archive_hex"] == ARCHIVE_HEX, "compiler or nine-member archive differs")
    require(manifest["member_order"] == list(MEMBER_ORDER)
            and manifest["archive_members"] == MEMBERS
            and manifest["public_symbols"] == list(PUBLIC_SYMBOLS)
            and manifest["private_step_symbols"] == list(PRIVATE_STEP_SYMBOLS)
            and manifest["transport_calls"] == TRANSPORT_CALLS,
            "nine-member symbol/relocation roster differs")
    prior_names = set(BASE.NATIVE_SOURCES + BASE.SUPPORT_SOURCES + BASE.TOOLING_SOURCES + tuple(callers))
    prior_sources = {name: source_map[name] for name in prior_names}
    prior = manifest["prior_eight_manifest"]
    BASE.validate_static_manifest(prior, prior_sources, callers)
    require(prior["archive"] == BASE.ARCHIVE
            and {name: manifest["archive_members"][name] for name in BASE.MEMBER_ORDER} == BASE.MEMBERS,
            "original eight-member composition changed")
    records = manifest["build_records"]
    require(isinstance(records, dict) and set(records) == set(ORIGINALS), "HIA build roster differs")
    require({name: records[name] for name in BASE.ORIGINALS} == prior["build_records"],
            "eight-member predecessor build record not retained")
    _schema_receipt(records["node_init_schema_validation"], source_map)
    return merged

def validate_archive(raw, encoded):
    require(identity(raw) == ARCHIVE and identity(encoded) == ARCHIVE_HEX,
            "complete nine-member archive or encoded bytes differ")
    require(encoded == (raw.hex() + "\n").encode("ascii"), "archive encoding is not canonical lowercase hex")
    members = archive_members(raw)
    require(tuple(members) == MEMBER_ORDER, "complete nine-member archive member order differs")
    for name, data in members.items():
        require(identity(data) == MEMBERS[name]["object"], "complete member identity differs: " + name)
    require({name: identity(members[name]) for name in BASE.MEMBER_ORDER}
            == {name: BASE.MEMBERS[name]["object"] for name in BASE.MEMBER_ORDER},
            "retained eight-member predecessor changed")
    return members

def render_binding(manifest_raw, source_map):
    validate_source_map(source_map)
    mid = identity(manifest_raw)
    lines = [
        "// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.",
        "// Source/archive binding only; emission is not Node qualification.",
        "pub const MANIFEST_BYTES: usize = " + str(mid["bytes"]) + ";",
        'pub const MANIFEST_SHA256: &str = "' + mid["sha256"] + '";',
        "pub const ARCHIVE_BYTES: usize = " + str(ARCHIVE["bytes"]) + ";",
        'pub const ARCHIVE_SHA256: &str = "' + ARCHIVE["sha256"] + '";',
        "pub const ARCHIVE_HEX_BYTES: usize = " + str(ARCHIVE_HEX["bytes"]) + ";",
        'pub const ARCHIVE_HEX_SHA256: &str = "' + ARCHIVE_HEX["sha256"] + '";',
        'pub const COMPILER_SHA256: &str = "' + COMPILER_SHA256 + '";',
        'pub const TOOLCHAIN_COMMIT: &str = "' + TOOLCHAIN_COMMIT + '";',
        "pub const SOURCES: &[(&str, usize, &str)] = &[",
    ]
    for name, value in sorted(source_map.items()):
        lines.extend(("    (", "        " + json.dumps(name, ensure_ascii=False) + ",",
                      "        " + str(value["bytes"]) + ",",
                      '        "' + value["sha256"] + '",', "    ),"))
    lines.extend(("];", ""))
    import re
    return re.sub(
        r'(?m)^(pub const [A-Z0-9_]+: &str =) ("[0-9a-f]{64}";)$',
        lambda match: match[1] + "\n    " + match[2] if len(match[0]) > 100 else match[0],
        "\n".join(lines)).encode("utf-8")

def prepared_publication(root, build_directory, source_map, callers):
    root, build_directory = root_path(root), root_path(build_directory)
    require(caller_sources(root, callers) == tuple(callers), "caller closure changed after capture")
    manifest_raw = read_regular(build_directory, PUBLICATION_NAMES[1])
    manifest = parse_json(manifest_raw, "complete static publication")
    validate_static_manifest(manifest, source_map, callers)
    raw = read_regular(build_directory, "libtrnm_node_init_io_hia.a")
    encoded = read_regular(build_directory, PUBLICATION_NAMES[0])
    validate_archive(raw, encoded)
    for stem, expected in ORIGINALS.items():
        require(identity(read_regular(build_directory, stem + ".original.o")) == expected,
                "original emitted object differs")
    for name, expected in MEMBERS.items():
        require(identity(read_regular(build_directory, name)) == expected["object"],
                "emitted member differs")
    require(capture_sources(root, callers)[0] == source_map, "source interval changed before publication")
    return {PUBLICATION_NAMES[0]: encoded, PUBLICATION_NAMES[1]: manifest_raw,
            PUBLICATION_NAMES[2]: render_binding(manifest_raw, source_map)}

def build_command(root, output, compiler, callers):
    return [sys.executable, str(root / (PREFIX + "static_build.py")),
            "--source-root", str(root), "--tooling-root", str(root),
            "--output-dir", str(output), "--compiler", str(compiler),
            "--compiler-sha256", COMPILER_SHA256, "--caller-root", str(root),
            *[item for name in callers for item in ("--caller-source", name)]]

def actual_parent_binding(root, install=False, receipt_path=None):
    if not install:
        require(receipt_path is None, "parent receipt is only consumed by actual installation")
        return {"commit": ACTUAL_NODE19_COMMIT, "receipt": ACTUAL_NODE19_RECEIPT,
                "actual_parent_bound": False}
    import re
    require(isinstance(ACTUAL_NODE19_COMMIT, str)
            and re.fullmatch(r"[0-9a-f]{40}", ACTUAL_NODE19_COMMIT) is not None
            and isinstance(ACTUAL_NODE19_RECEIPT, dict),
            "actual19 commit and installed eight-member receipt are unbound")
    expected = ACTUAL_NODE19_RECEIPT
    require(set(expected) == {"path", "bytes", "sha256"} and receipt_path is not None,
            "actual19 receipt identity is incomplete")
    path = Path(receipt_path).absolute()
    require(str(path) == expected["path"], "actual19 receipt path differs")
    raw = read_regular(root_path(path.parent), path.name)
    require(identity(raw) == {name: expected[name] for name in ("bytes", "sha256")},
            "actual19 receipt bytes differ")
    prior = parse_json(raw, "actual19 installation")
    expected_publication = previous_installation(prior)
    environment = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    command = ["git", "-c", "gc.auto=0", "rev-parse", "--verify", "HEAD"]
    completed = subprocess.run(command, cwd=root, env=environment, capture_output=True, timeout=30)
    require(completed.returncode == 0 and not completed.stderr
            and completed.stdout == (ACTUAL_NODE19_COMMIT + "\n").encode(),
            "actual source HEAD does not match accepted19 commit")
    require(read_regular(path.parent, path.name) == raw, "actual19 receipt interval changed")
    return {"commit": ACTUAL_NODE19_COMMIT, "receipt": expected,
            "actual_parent_bound": True, "expected_publication": expected_publication}

def prepare(root, output, compiler, additional=(), install=False, expected_existing=None):
    root = root_path(root)
    parent_binding = actual_parent_binding(root, install, expected_existing)
    output = Path(output).absolute()
    require(not output.exists() and not output.is_symlink() and root not in output.parents,
            "publication output must be new and external to sources")
    root_path(output.parent)
    callers = caller_sources(root, additional)
    source_map, registration = capture_sources(root, callers)
    compiler = Path(compiler).absolute()
    require(identity(read_regular(compiler.parent, compiler.name)) == COMPILER, "pinned compiler differs")
    output.mkdir(mode=0o700)
    args = build_command(root, output / "static", compiler, callers)
    completed = subprocess.run(args, cwd=root, capture_output=True, timeout=600)
    write_new(output / "static.stdout.raw", completed.stdout)
    write_new(output / "static.stderr.raw", completed.stderr)
    write_new(output / "static.command.json", canonical_json({
        "argv": args, "cwd": str(root), "returncode": completed.returncode,
        "stdout": identity(completed.stdout), "stderr": identity(completed.stderr),
    }))
    require(completed.returncode == 0 and not completed.stderr, "static build failed; original streams retained")
    files = prepared_publication(root, output / "static", source_map, callers)
    prepared = output / "prepared" / NATIVE
    prepared.mkdir(parents=True)
    for name, raw in files.items():
        write_new(prepared / name, raw)
    require(capture_sources(root, callers)[0] == source_map, "source interval changed before installation")
    require(actual_parent_binding(root, install, expected_existing) == parent_binding,
            "actual19 parent interval changed before installation")
    installed = install_files(root, files, parent_binding["expected_publication"]) if install else None
    require(actual_parent_binding(root, install, expected_existing) == parent_binding,
            "actual19 parent interval changed after installation")
    require(capture_sources(root, callers)[0] == source_map, "source interval changed after installation")
    result = {
        "schema": SCHEMA, "status": "INSTALLED_NOT_EXECUTED" if install else "PREPARED_NOT_EXECUTED",
        "source_root": str(root), "source_map": source_map, "source_count": len(source_map),
        "actual19_parent": parent_binding,
        "caller_sources": list(callers), "registration": registration,
        "publication": {name: identity(raw) for name, raw in files.items()},
        "archive": ARCHIVE, "archive_members": MEMBERS, "installation": installed,
        "prior_eight_archive": BASE.ARCHIVE, "prior_eight_members_unchanged": True,
        "source_interval_unchanged": True, "native_io_executed": False,
        "cargo_executed": False, "whole_node_qualified": False, "production_activation": False,
    }
    write_new(output / "result.json", canonical_json(result))
    return result

def previous_installation(previous):
    require(previous.get("schema") == BASE.SCHEMA, "actual19 installer receipt schema differs")
    require(previous.get("status") == "INSTALLED_NOT_EXECUTED"
            and previous.get("archive") == BASE.ARCHIVE
            and previous.get("archive_members") == BASE.MEMBERS
            and previous.get("source_interval_unchanged") is True,
            "actual19 accepted complete installation receipt differs")
    expected = previous.get("publication")
    require(isinstance(expected, dict) and set(expected) == set(PUBLICATION_NAMES),
            "actual19 installation file group differs")
    for row in expected.values():
        require(isinstance(row, dict) and set(row) == {"bytes", "sha256"}
                and type(row["bytes"]) is int and row["bytes"] > 0
                and isinstance(row["sha256"], str) and len(row["sha256"]) == 64
                and all(c in "0123456789abcdef" for c in row["sha256"]),
                "actual19 installation file identity differs")
    return expected

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, default=os.environ.get("HIA_NATIVE_COMPILER"))
    parser.add_argument("--compiler-sha256", default=os.environ.get("HIA_NATIVE_COMPILER_SHA256", COMPILER_SHA256))
    parser.add_argument("--caller-source", action="append", default=[])
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--expected-existing", type=Path,
                        help="exact accepted actual19 eight-member installer result; required by --install")
    args = parser.parse_args()
    if args.compiler is None or args.compiler_sha256 != COMPILER_SHA256:
        parser.error("exact pinned Selfhost compiler path and SHA256 are required")
    if args.expected_existing and not args.install:
        parser.error("--expected-existing requires --install")
    if args.install and args.expected_existing is None:
        parser.error("--install requires the exact actual19 accepted receipt")
    result = prepare(args.root, args.output_dir, args.compiler, args.caller_source,
                     args.install, args.expected_existing)
    print(json.dumps({"status": result["status"], "source_count": result["source_count"],
                      "archive": result["archive"], "publication": result["publication"]}, sort_keys=True))

if __name__ == "__main__":
    main()
