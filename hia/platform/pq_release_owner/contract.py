"""Exact source, native image and original public observation contract."""
from pathlib import Path
import hashlib
import json
import re
from hia.platform.qualification_preflight import require_audit

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PINS = {
    "hia/platform/pq_release_owner/owner_linux_x64.S":
        "2f9bf8cff7bfd50e35bae3957a653dcf20cc6c653a9d67235729f1567f677d79",
    "hia/platform/pq_release_owner/owned_emitter.hepta":
        "785e7fe0728793f1f665b81d267f47a53e126adf9e0812e4b69d6ad5f2d97f64",
    "hia/src/crypto/sha256.hepta":
        "ca2e746e5e8ce4592cfbc2b593200617c4ec4fd6db82fc23ca2bfde847dbd6ff",
    "hia/src/crypto/sha512_stream.hepta":
        "a8317ed7222d89153c87ddafabf8232c7e68dbe87d2431691f9af0cd3bd564a0",
    "hia/src/crypto/sha512_arena.hepta":
        "ca215a8059b0c3d459f852e8c9e5e86924a7a051b2d27595580097be51677e02",
}
IMAGE = {'bytes': 1079968, 'sha256': 'd918d0183c09be539211bb65571111cc015a27579653d4c7c8e226c182225a13'}
OWNER_OBJECT = {'bytes': 13808, 'sha256': 'e9b0e800454ad33264087d985591602483a5decb516136574b937f28dfcfe61f'}
CORPUS = {"bytes": 18787293, "sha256": "1b1e6d8a92aa3f6fc6fa64bb89f024eb3c3a55187e0ea313000df77549274ba2"}
KEYS = {"bytes": 323201, "sha256": "19f87c9fcf0b0ce238a39d82f18a9e496015470b6f24fe473361a2deab289638"}
LIMITS = {"online_roles": 4, "all_roles": 5, "keys_per_role": 16, "total_keys": 80,
          "strict_spki_bytes": 1974, "root_message_bytes": 94, "root_digest_bytes": 32,
          "max_valid_typed_root_bytes": 161270, "native_partition_seconds": 240}
OPEN = {"whole_chain_native": False, "node_integration_complete": False,
        "retirement_accepted": False, "production_activation": False, "whole_ci": False,
        "complete_release_authority": False, "accept_rotate_recover_ported": False,
        "durable_authority_ported": False, "tuf_client_implemented": False,
        "openssl_owned_provider_ported": False, "constant_time_qualified": False,
        "allocation_failure_equivalence_qualified": False}
DEPENDENCIES = (
    "AGENTS.md", "scripts/project-preflight.sh", "hia/components.json",
    "hia/toolchain.lock.json", "hia/qualification/compiler-binding.json",
    "hia/tools/toolchain.py", "hia/tools/ml_dsa_original.py", "hia/tools/qualify_ml_dsa.py",
    "hia/platform/pq_auth/build_owned.py", "hia/platform/pq_auth/qualification/contract.py",
    "hia/platform/pq_tuf_owner/build.py",
    "hia/platform/model_state_owner/authoring/structured_ssa.py",
    "trillionnium/Cargo.toml", "trillionnium/Cargo.lock", "rust-toolchain.toml",
    "hia/tests/test_pq_release_owner.py",
    "hia/platform/qualification_images.py", "hia/platform/qualification_preflight.py",
)
QUALIFICATION_SOURCES = ("hia/platform/qualification_images.py", "hia/platform/qualification_preflight.py")
def require(condition, message):
    if not condition:
        raise ValueError(message)
def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def file_identity(path):
    path = Path(path)
    require(path.is_file() and not any(item.is_symlink() for item in (path, *path.parents)),
            "Nonregular source/evidence path: " + str(path))
    return identity(path.read_bytes())
def require_identity(path, expected):
    require(file_identity(path) == expected, "Source or artifact identity changed: " + str(path))
def require_qualification_sources(inputs):
    for name in QUALIFICATION_SOURCES:
        value = inputs.get(name)
        require(type(value) is dict and set(value) == {"bytes", "sha256"}
                and type(value["bytes"]) is int and value["bytes"] > 0
                and type(value["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
                "Mandatory qualification helper source omitted or malformed: " + name)
def require_source_pins(root=ROOT):
    for name, sha256 in PINS.items():
        require(file_identity(root / name)["sha256"] == sha256, "Reviewed release source changed: " + name)
def sources():
    from hia.tools import ml_dsa_original, qualify_ml_dsa
    paths = (set(DEPENDENCIES) | set(PINS) | set(ml_dsa_original.boundary_inputs(ROOT))
             | set(qualify_ml_dsa.original_paths()) | set(qualify_ml_dsa.OWNED)
             | set(qualify_ml_dsa.DEPENDENCIES))
    for parent in (HERE, ROOT / "trillionnium/crates/trnm-release-bundle"):
        for path in parent.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                paths.add(path.relative_to(ROOT).as_posix())
    return {name: file_identity(ROOT / name) for name in sorted(paths)}
def compare(original, native, inputs):
    require(len(original) == len(native) == len(inputs) == 143, "Incomplete public method corpus")
    names = [row["id"] for row in inputs]
    require(len(set(names)) == 143, "Duplicated public method case")
    require([row["id"] for row in original] == names == [row["id"] for row in native],
            "Public method order differs")
    for expected, observed, case in zip(original, native, inputs, strict=True):
        require(expected == observed, "Original/native public result differs: " + case["id"])
    by_name = {row["id"]: row for row in original}
    # These are independently read from complete original validate()/bootstrap
    # control flow. A coincidentally equal pair of wrong observations is refused.
    ordered = {
        "offline-threshold-before-missing": "InvalidThreshold",
        "offline-key-before-missing": "InvalidKey",
        "missing-before-online-threshold": "MissingRole",
        "complete-role-before-cross-key": "InvalidKey",
        "cross-before-later-threshold": "CrossRoleKey",
    }
    for name, error in ordered.items():
        for method in ("message", "digest", "prepared", "direct", "with_material"):
            require(by_name[name][method].get("error") == error, "Original error order changed: " + name)
    header = by_name["header-before-all"]
    require(header["message"].get("error") == header["digest"].get("error") == "InvalidThreshold",
            "Message validates at original time zero")
    for method in ("prepared", "direct", "with_material"):
        require(header[method].get("error") == "InvalidRoot", "Trusted initialization time order changed")
    expired = by_name["time-1000"]
    require("ok" in expired["message"] and "ok" in expired["digest"] and expired["matches_base"] is True,
            "Matching material acquired unauthorized time semantics")
    for method in ("prepared", "direct", "with_material"):
        require(expired[method].get("error") == "InvalidRoot", "Expiry recheck was skipped")
    full = by_name["full-five-roles-eighty-keys"]
    require(full["prepared"].get("ok") is True and "root_digest" in full["direct"]
            and full["with_material"].get("error") == "RootPin", "Complete root identity was not retained")
    for name in ("full-matching-material", "full-matching-material-new-time"):
        require("root_digest" in by_name[name]["with_material"], "Maximum original key count rejected")
    require(by_name["full-matching-material"]["with_material"]["checkpoint"] !=
            by_name["full-matching-material-new-time"]["with_material"]["checkpoint"],
            "Fresh initialization time was replaced by preparation time")
    return {"status": "PASS", "cases": 143, "public_observation_fields": 6,
            "complete_original_error_order_controls": 9, "maximum_real_public_keys": 80,
            "root_messages_compared": 143, "root_digests_compared": 143}
def validate(directory, *, current_source=True):
    out = Path(directory)
    proof = json.loads((out / "report.json").read_text())
    require(proof["status"] == "PASS" and proof["schema"] == "trnm.pq-release-initial-owner-qualification.v1",
            "Incomplete release owner qualification")
    require(proof["limits"] == LIMITS and proof["open_scope"] == OPEN, "Scope or limits changed")
    before = json.loads((out / "source-before.json").read_text())
    require_qualification_sources(before)
    require(before == proof["source_inputs"] == proof["source_after"], "Qualification source graph changed")
    if current_source:
        require_source_pins()
        require(sources() == before, "Current source differs")
    for name, expected in before.items():
        require_identity(out / "source" / name, expected)
    for name, expected in proof["retained_files"].items():
        require_identity(out / name, expected)
    require_audit(out / "preflight")
    require_audit(out / "normal-controls", prefix="preflight.")
    require_audit(out / "original-public/preflight")
    build = json.loads((out / "native/build.json").read_text())
    require(build["status"] == "PASS" and build["source_before"] == build["source_after"],
            "Native build incomplete")
    require(build["final_image"] == IMAGE and build["emitted_object"] == OWNER_OBJECT
            and build["reference_object"] == OWNER_OBJECT and len(build["exports"]) == 75,
            "Native symbol/object/image fence differs")
    require_identity(out / "native/pq-release-owned.so", IMAGE)
    from hia.platform.pq_tuf_owner.build import require_pq_receipt
    require_pq_receipt(json.loads((out / "native/pq-dependency/build.json").read_text()),
                       "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
    for name, expected in build["artifacts"].items():
        require_identity(out / "native" / name, expected)
    for name, expected in build["source_before"].items():
        require_identity(out / "native/inputs" / name, expected)
    require({row["name"] for row in build["builds"]} == {"sha256", "sha512", "release-owned-emitter"},
            "Native build unit roster differs")
    for row in build["builds"]:
        require(row["receipt"]["claims"]["fallback_used"] is False
                and row["receipt"]["claims"]["python_emitter_used"] is False, "Compiler fallback")
    original = json.loads((out / "original-public/report.json").read_text())
    native = json.loads((out / "native-public/report.json").read_text())
    require(original["status"] == native["status"] == "PASS", "Public execution did not pass")
    require(original["fresh_public_observer_compiled"] is True
            and original["original_production_bytes_preserved"] is True
            and original["source_after"] == original["artifacts_after"] == "PASS",
            "Original public caller was not freshly bound")
    require(original["cases"] == native["cases"] == 143 and native["owned_handles_remaining"] == 0,
            "Incomplete public method/lifetime roster")
    require_identity(out / "original-public/original-public", original["binary"])
    for row in original["binaries"]:
        require(row["passed"] == len(row["roster"]), "Original test roster incomplete")
        require_identity(out / "original-public" / row["retained"], row["binary"])
    require(original["passed"] == sum(row["passed"] for row in original["binaries"]),
            "Original test count differs")
    for name, expected in original["retained_library_inputs"].items():
        require_identity(out / "original-public" / name, expected)
    require_identity(out / "fixtures/corpus.jsonl", CORPUS)
    require_identity(out / "fixtures/public-keys.json", KEYS)
    inputs = [json.loads(line) for line in (out / "fixtures/corpus.jsonl").read_bytes().splitlines()]
    a = [json.loads(line) for line in (out / "original-public/observations.jsonl").read_bytes().splitlines()]
    b = [json.loads(line) for line in (out / "native-public/observations.jsonl").read_bytes().splitlines()]
    require(compare(a, b, inputs) == proof["comparison"], "Comparison summary changed")
    controls = json.loads((out / "normal-controls/report.json").read_text())
    require(controls["status"] == "PASS" and len(controls["rows"]) == 14
            and all(row["status"] == "PASS" for row in controls["rows"])
            and controls["owned_handles_remaining"] == 0 and controls["fault_injection"] is False,
            "Normal controls incomplete")
    emitter = json.loads((out / "emitter-controls/report.json").read_text())
    require(emitter["status"] == "PASS" and emitter["controls"] == 10, "Emitter controls incomplete")
    require(proof["full_original"]["tests"] == 343 and proof["full_original"]["doctests"] == 2,
            "Complete original crypto prerequisite absent")
    require(proof["source_integrity_controls"] == {"status": "PASS", "controls": 21},
            "Source/evidence integrity controls incomplete")
    require(proof["actual_public_original_and_native"] is True
            and proof["runtime_host_business_proxy"] is False, "Unexpected business delegation")
    return proof
