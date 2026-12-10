"""Source-bound semantic and evidence contract for the normal TUF public owner."""
from pathlib import Path
import hashlib,json
from hia.platform.qualification_preflight import require_audit
ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
PINS={
"hia/platform/pq_tuf/presign.hepta":"4fb6e99a6abb95c4cbc150960446a6ea63b7f1d76b30826431f6622bd844d5e1",
"hia/platform/pq_tuf_owner/value.hepta":"93a692a8cfcabdfa6e1525a1b911158284e24824483b9e932e971df99878263e",
"hia/platform/pq_tuf_owner/owned_emitter.hepta":"053ed2ed65c547698ef9188a0f0c77c230274eb70f0ae0a37db641b003e676d8",
"hia/platform/pq_tuf_owner/owner_linux_x64.S":"da6fdc26a2b97cf3f08d76fd3b9dff279cf0242e523f883bf1bda3543e490bda",
}
IMAGE={"bytes":1269792,"sha256":"228bb8a3c9db4b2108d1c41d94158d492ad8e23bc9e1a84dd49be34b00d0cf64"}
OWNER_OBJECT={"bytes":9152,"sha256":"2f60d4d04bf6d27e9d25237a6416d4384a86debbfb759c27ba378307f458b089"}
LIMITS={"canonical_bytes":1048576,"values":65536,"depth":64,"preimage_bytes":68,
        "signature_bytes":3309,"pq_message_bytes":65536,"native_partition_seconds":240}
OPEN={"whole_chain_native":False,"node_integration_complete":False,"retirement_accepted":False,
      "openssl_owned_provider_ported":False,"constant_time_qualified":False,
      "allocation_failure_equivalence_qualified":False,"tuf_client_implemented":False,
      "whole_ci":False,"production_activation":False}
DEPENDENCIES=(
"AGENTS.md","scripts/project-preflight.sh","hia/components.json","hia/toolchain.lock.json",
"hia/qualification/compiler-binding.json","hia/tools/toolchain.py","hia/tools/ml_dsa_original.py",
"hia/tools/qualify_ml_dsa.py","hia/platform/pq_auth/build_owned.py",
"hia/platform/pq_auth/qualification/api.py","hia/platform/pq_auth/qualification/contract.py",
"hia/platform/pq_tuf/presign.hepta","hia/platform/pq_tuf/cases.py","hia/platform/pq_tuf/contract.py",
"hia/platform/pq_tuf/original.py","hia/platform/pq_tuf/rust_reference.rs",
"hia/platform/execution_state/cases.py","hia/platform/execution_state/rust_oracle.py",
"hia/platform/execution_state/build.py","hia/platform/execution_state/value.hepta",
"hia/platform/model_state_owner/authoring/structured_ssa.py",
"hia/tests/test_pq_tuf_owner.py",
"hia/platform/qualification_images.py","hia/platform/qualification_preflight.py",
"trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs",
"trillionnium/crates/trnm-crypto-primitives/src/pq_auth/tuf.rs",
"trillionnium/crates/trnm-crypto-primitives/tests/tuf_tap21.rs",
"trillionnium/Cargo.toml","trillionnium/Cargo.lock","rust-toolchain.toml")
def require(condition,message):
    if not condition:raise ValueError(message)
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def file_identity(path):
    path=Path(path)
    require(path.is_file() and not any(p.is_symlink() for p in (path,*path.parents)),"Nonregular source/evidence path")
    return identity(path.read_bytes())
def require_source_pins(root=ROOT):
    for name,sha in PINS.items():
        require(file_identity(root/name)["sha256"]==sha,"Reviewed TUF owner source changed: "+name)
def sources():
    paths=set(DEPENDENCIES)|set(PINS)
    for path in HERE.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:paths.add(path.relative_to(ROOT).as_posix())
    return {name:file_identity(ROOT/name) for name in sorted(paths)}
def require_identity(path,expected):
    require(file_identity(path)==expected,"Source or artifact identity changed: "+str(path))
def compare(original,native,inputs):
    require(len(original)==len(native)==len(inputs)==206,"Incomplete public method corpus")
    names=[r["name"] for r in inputs]
    require(len(set(names))==206,"Duplicated public method corpus")
    require([r["name"] for r in original]==names==[r["name"] for r in native],"Public method order differs")
    require(sum(len(r["variants"]) for r in original)==294,"Incomplete signature variant roster")
    for a,b,c in zip(original,native,inputs,strict=True):
        require(a==b,"Original/native public result differs: "+c["name"])
        require([v["mode"] for v in a["variants"]]==c["variants"],"Signature variant order differs")
        require(a["input_unchanged"] is True,"Original/native Value was changed")
    require(sum(r["sign"]["status"]==0 for r in original)==139,"Incomplete successful signature roster")
    return {"status":"PASS","cases":206,"signatures":139,"borrowed_variants":294,"owned_variants":294,
            "normalization_byte_comparisons":206}
def validate(directory,*,current_source=True):
    out=Path(directory)
    proof=json.loads((out/"report.json").read_text())
    require(proof["status"]=="PASS" and proof["schema"]=="trnm.pq-tuf-sameprocess-owner-qualification.v1","Incomplete owner qualification")
    require(proof["limits"]==LIMITS and proof["open_scope"]==OPEN,"Scope or limits changed")
    before=json.loads((out/"source-before.json").read_text())
    for name in ("hia/platform/qualification_images.py","hia/platform/qualification_preflight.py"):
        require(name in before,"Mandatory qualification helper source omitted: "+name)
    require(before==proof["source_inputs"]==proof["source_after"],"Qualification source graph changed")
    if current_source:
        require_source_pins();require(sources()==before,"Current source differs")
    for name,value in before.items():require_identity(out/"source"/name,value)
    for name,value in proof["retained_files"].items():require_identity(out/name,value)
    require_audit(out/"preflight")
    require_audit(out/"normal-controls",prefix="preflight.")
    require_audit(out/"original-public/preflight")
    build=json.loads((out/"native/build.json").read_text())
    require(build["status"]=="PASS" and build["source_before"]==build["source_after"],"Native build incomplete")
    from hia.platform.pq_tuf_owner.build import require_pq_receipt
    require_pq_receipt(json.loads((out/"native/pq-dependency/build.json").read_text()),
        "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54")
    require(build["final_image"]==IMAGE and build["emitted_object"]==OWNER_OBJECT,"Native image/object changed")
    require(build["reference_object"]==OWNER_OBJECT and len(build["exports"])==71,"Native symbol/reference fence differs")
    require_identity(out/"native/pq-tuf-owned.so",IMAGE)
    for name,value in build["source_before"].items():require_identity(out/"native/inputs"/name,value)
    for name,value in build["artifacts"].items():require_identity(out/"native"/name,value)
    require({r["name"] for r in build["builds"]}=={"presign","value","tuf-owned-emitter"},"Incomplete native build units")
    for row in build["builds"]:
        require(row["receipt"]["claims"]["fallback_used"] is False and row["receipt"]["claims"]["python_emitter_used"] is False,"Non-native compiler fallback")
    original=json.loads((out/"original-public/report.json").read_text())
    native=json.loads((out/"native-public/report.json").read_text())
    require(original["status"]==native["status"]=="PASS","Public execution did not pass")
    require(original["fresh_public_observer_compiled"] is True and original["source_after"]=="PASS"
        and original["artifacts_after"]=="PASS","Original public caller was not freshly bound")
    require_identity(out/"original-public/original-public",original["binary"])
    require(original["cases"]==native["cases"]==206 and original["variants"]==native["variants"]==294,"Incomplete executed method roster")
    require(native["owned_handles_remaining"]==0,"Public owned handles remain")
    inputs=[json.loads(x) for x in (out/"corpus.jsonl").read_text().splitlines()]
    a=[json.loads(x) for x in (out/"original-public/observations.jsonl").read_text().splitlines()]
    b=[json.loads(x) for x in (out/"native-public/observations.jsonl").read_text().splitlines()]
    require(compare(a,b,inputs)==proof["comparison"],"Comparison summary changed")
    controls=json.loads((out/"normal-controls/report.json").read_text())
    require(controls["status"]=="PASS" and len(controls["rows"])==31 and all(r["status"]=="PASS" for r in controls["rows"]),"Normal controls incomplete")
    require(controls["fault_injection"] is False and controls["normal_calls_only"] is True,"Unexpected controls scope")
    require(json.loads((out/"emitter-controls/report.json").read_text())["status"]=="PASS","Emitter controls incomplete")
    require(proof["full_original"]["tests"]==343 and proof["full_original"]["doctests"]==2,"Complete original prerequisite absent")
    require(proof["source_integrity_controls"]=={"status":"PASS","controls":16},"Source/evidence integrity controls incomplete")
    return proof
