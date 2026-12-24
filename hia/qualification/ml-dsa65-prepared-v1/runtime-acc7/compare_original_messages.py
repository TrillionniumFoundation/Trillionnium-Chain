"""Read-only comparison of retained real inputs and executed normal observations.

This does not rerun Rust, native code, or any owner API. Rotation's original
Rust observation did not retain its signing message; no such comparison is made.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct


BASE = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "original-message-binding.json"


def digest(data: bytes) -> dict:
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read_json(path: Path):
    return json.loads(path.read_bytes())


def require(value: bool, description: str) -> None:
    if not value:
        raise RuntimeError(description)


def main() -> None:
    ref = BASE / "release_bundle_reference_observations/original-api-run01/observe-checkpoint"
    native = BASE / "release_bundle_observations/prepared_cache_normal01"
    corpus_path = BASE / "release_bundle_recovered/same_call_normal02/observations/corpus.json"
    corpus_raw = corpus_path.read_bytes()
    require(digest(corpus_raw)["sha256"] == "f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3", "corpus identity")
    corpus = json.loads(corpus_raw)
    original = read_json(ref / "result.json")
    observations_raw = (ref / "observations.json").read_bytes()
    require(digest(observations_raw)["sha256"] == "448b3bf8fa8f47b6f7917cfa3277eac605b6753286d7d0f002bcd7b84e548c82", "original observations identity")
    require(original["status"] == "PASS" and original["original_public_api_executed"] and original["normal_public_calls_accepted"], "real original API receipt")
    require(original["observations"] == digest(observations_raw), "original observation receipt")
    require(original["corpus"] == digest(corpus_raw), "original corpus receipt")
    binding = read_json(ref / "input-binding.json")
    requests_raw = (ref / "requests.jsonl").read_bytes()
    require(original["input_binding"] == digest((ref / "input-binding.json").read_bytes()), "original input binding receipt")
    require(binding["requests"] == digest(requests_raw) and binding["corpus"] == digest(corpus_raw), "exact original request transport")
    requests = [json.loads(line) for line in requests_raw.splitlines()]
    obs = {row["id"]: row for row in json.loads(observations_raw)}
    req = {row["id"]: row for row in requests}
    require(len(req) == len(requests) == 10, "unique original requests")
    require(len(obs) == 10, "unique original observations")
    rows = {row["id"]: row for row in corpus["rows"]}
    row_bindings = {row["id"]: row for row in binding["input_rows_binding"]}
    release_ids = [name for name, row in obs.items() if "message" in row]
    require(len(release_ids) == 7, "seven original captured release messages")
    require(req["__initial_root__"]["root"] == corpus["initial"]["root_wire_hex"], "initial root input identity")
    release_signatures = 0
    checks = []
    for name in release_ids:
        signatures = rows[name]["signatures"]
        require(row_bindings[name]["metadata_wire"] == digest(bytes.fromhex(rows[name]["metadata_wire_hex"])), name + " original metadata wire identity")
        require(signatures == req[name]["signatures"], name + " original signature inputs")
        require(req[name]["at"] == rows[name]["now"], name + " actual request time")
        if "bundle_wire_hex" in rows[name]:
            require(req[name]["bundle_wire"] == rows[name]["bundle_wire_hex"], name + " bundle input identity")
        release_signatures += len(signatures)
        checks.append({"id": name, "message": digest(bytes.fromhex(obs[name]["message"])), "signatures": [{"key_id": s["key_id"], "signature": digest(bytes.fromhex(s["signature"]))} for s in signatures]})
    require(release_signatures == 12, "twelve captured release signature inputs")
    rotation = rows["replace-node-role-keys"]
    rotation_request = req[rotation["id"]]
    require("message" not in obs[rotation["id"]], "rotation message was not captured by original observer")
    require(rotation_request["root"] == rotation["root_wire_hex"], "rotation root identity")
    for field in ("old_signatures", "new_signatures"):
        require(rotation_request[field] == rotation[field], "rotation signature identity " + field)
    backend_results = []
    observed_inputs = [corpus_path, ref / "result.json", ref / "observations.json", ref / "input-binding.json", ref / "requests.jsonl"]
    before = {str(p.relative_to(BASE)): digest(p.read_bytes()) for p in observed_inputs}
    for backend in ("selfhost", "direct"):
        report_path = native / backend / "result.json"
        report = read_json(report_path)
        require(report["status"] == "NORMAL_PRIMITIVE_COMPARISON_PASS", backend + " normal primitive receipt")
        require(report["actual_cached_verify_calls"] == report["actual_old_verify_calls"] == 28, backend + " real call counts")
        messages = {row["event"]: row for row in report["messages"]}
        key_slots = {row["slot"]: row for row in report["keys"]}
        matched_calls = []
        for name in release_ids:
            message = bytes.fromhex(obs[name]["message"])
            kept_path = native / backend / messages[name]["file"]
            require(kept_path.read_bytes() == message, backend + " exact original message " + name)
            require(messages[name]["message"] == digest(message), "retained message receipt")
            for pass_index in (1, 2):
                for index, signature_row in enumerate(rows[name]["signatures"]):
                    candidates = [c for c in report["calls"] if c["event"] == name and c["pass"] == pass_index and c["signature_index"] == index]
                    require(len(candidates) == 1, "one actual cached call per retained input")
                    call = candidates[0]
                    signature = bytes.fromhex(signature_row["signature"])
                    key_id = signature_row["key_id"]
                    packet = b"P65VRFY1" + bytes.fromhex(key_id) + struct.pack("<QQ", len(signature), len(message)) + signature + message
                    require(call["status"] == "PASS" and call["cached_status"] == 0, "cached execution acceptance")
                    require(call["message"] == digest(message) and call["signature"] == digest(signature) and call["packet"] == digest(packet), "actual cached packet binds original message/key/signature")
                    require(key_slots[call["slot"]]["key_id"] == key_id, "actual prepared slot key identity")
                    require(call["old_native"]["actual_signer_key_id"] == key_id and call["old_native"]["actual_authenticated_message"] == digest(message), "actual old native result identity")
                    matched_calls.append({"id": name, "pass": pass_index, "signature_index": index, "slot": call["slot"], "packet": digest(packet)})
        require(len(matched_calls) == 24, "24 captured-message verification calls per backend")
        backend_results.append({"backend": backend, "normal_report": digest(report_path.read_bytes()), "captured_original_release_messages": 7, "actual_cached_calls_matched": 24, "actual_old_native_calls_matched": 24, "checks": matched_calls})
    after = {str(p.relative_to(BASE)): digest(p.read_bytes()) for p in observed_inputs}
    require(before == after, "retained original inputs unchanged")
    result = {"schema": "trnm.prepared-cache-original-message-binding.v1", "status": "RETAINED_REAL_INPUT_AND_MESSAGE_COMPARISON_PASS", "normal_inputs_only": True, "comparison_script": digest(Path(__file__).read_bytes()), "retained_original_files": before, "source_unchanged": True, "original_full_public_api_observation_used": True, "original_api_rerun_by_this_comparison": False, "native_code_executed_by_this_comparison": False, "release_inputs": checks, "release_signature_inputs": 12, "backends": backend_results, "rotation": {"same_actual_root_and_two_signature_inputs": True, "original_api_accepted": True, "original_signing_message_independently_captured": False, "original_signing_message_compared": False, "cached_calls_per_backend": 4}, "owner_sidecar_integrated": False, "whole_owner_gate": False, "whole_crate_test_suite_executed": False, "service_budget_qualified": False, "retirement_accepted": False}
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": result["status"], "release_inputs": 7, "release_signature_inputs": 12, "cached_calls_matched_total": 48, "result": digest(OUT.read_bytes())}, indent=2))


if __name__ == "__main__":
    main()
