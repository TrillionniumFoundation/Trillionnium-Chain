#!/usr/bin/env python3
"""Actual native retained-panel regression, using explicitly synthetic labels.

Run a freshly built hepta_head_owned_target, never a substituted worker or JSON
success fixture. Keep every command, failure and local database. Private label
databases are not public evidence; their salts must not enter published logs.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import time


def wire(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).digest()


def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def synthetic_inputs(repo, output, *, zero=False, negative=False, bad_retention=False):
    fixture = repo / "trillionnium/crates/trnm-pon-node/tests/fixtures/hepta_dense_head_v1"
    output.mkdir(mode=0o700)
    parent_raw = (fixture / "parent-artifact.json").read_bytes()
    candidate_raw = (fixture / "candidate-artifact.json").read_bytes()
    parent, candidate = json.loads(parent_raw), json.loads(candidate_raw)
    pair = json.loads((fixture / "replay-contract.json").read_bytes())
    future, retention = [0] * 14, [0] * 14
    retention[4] = 2 << 24 if zero else 1 << 24
    if zero:
        future[4] = 1 << 24
    pair["rows"] = [{"request_id": "future-one", "input_q24": future},
                    {"request_id": "retention-one", "input_q24": retention}]
    pair_raw = wire(pair)
    worker = {"profile": "trnm-hepta-head-panel-input-v1",
              "pair_contract_sha256": list(sha(pair_raw)),
              "panels": [{"panel": "future", "request_ids": ["future-one"]},
                         {"panel": "retention", "request_ids": ["retention-one"]}]}
    context = sha(b"trnm-hepta-head-q24-input-context-v1\0" + bytes(pair["source_profile_digest"])
                  + bytes(parent["encoder_digest"]) + struct.pack(">Q", parent["input_width"]))

    def digest(row):
        return sha(b"trnm-hepta-head-q24-input-v1\0" + context + struct.pack(">Q", len(row))
                   + b"".join(struct.pack(">q", x) for x in row))

    fingerprints = [digest(future), digest(retention)]
    exposure = {"profile": "trnm-hepta-head-known-inputs-v1", "input_context_digest": list(context),
                "known_input_digests": [list(fingerprints[1])]}
    identity = {"pair_contract_sha256": list(sha(pair_raw)), "parent_sha256": list(sha(parent_raw)),
                "candidate_sha256": list(sha(candidate_raw)), "parent_generation": parent["generation"],
                "candidate_generation": candidate["generation"],
                "parent_binding_digest": pair["parent_binding_digest"],
                "candidate_binding_digest": pair["candidate_binding_digest"],
                "candidate_ids": pair["candidate_ids"], "input_context_digest": list(context)}
    labels = {"profile": "trnm-hepta-head-retained-labels-v1", "worker_request_sha256": list(sha(wire(worker))),
              "pair": identity, "known_inputs_sha256": list(sha(wire(exposure))),
              "action_rule": "argmax-lowest-unless-abstain-v1",
              "rows": [{"panel": panel, "request_id": name, "input_digest": list(fingerprint),
                        "expected_action_id": pair["candidate_ids"][action]}
                       for panel, name, fingerprint, action in zip(
                           ["future", "retention"], ["future-one", "retention-one"], fingerprints,
                           [0 if zero or negative else 1, 1 if bad_retention else 0])]}
    for name, raw in [("parent", parent_raw), ("candidate", candidate_raw), ("pair", pair_raw),
                      ("worker", wire(worker)), ("labels", wire(labels)), ("exposure", wire(exposure))]:
        save(output / (name + ".json"), raw)
    return labels


def numerical_refusal_inputs(repo, output):
    """Valid individual values whose actual Q24 dot product is out of range."""
    labels = synthetic_inputs(repo, output)
    candidate = json.loads((output / "candidate.json").read_bytes())
    candidate["weights_q24"][0] = 8 << 24
    parts = [b"hepta.neuron.cell-head.v1", struct.pack(">Q", len(candidate["cell_id"].encode())),
             candidate["cell_id"].encode(), struct.pack(">Q", candidate["generation"]),
             bytes(candidate["encoder_digest"]), struct.pack(">Q", candidate["input_width"]),
             struct.pack(">Q", candidate["action_width"]), struct.pack(">q", candidate["abstain_threshold_q24"])]
    for name in ("weights_q24", "bias_q24"):
        parts += [struct.pack(">Q", len(candidate[name])), b"".join(struct.pack(">q", x) for x in candidate[name])]
    candidate["head_digest"] = list(sha(b"".join(parts)))
    candidate_raw = wire(candidate)
    pair = json.loads((output / "pair.json").read_bytes())
    pair["rows"][0]["input_q24"][0] = 8 << 24
    pair["candidate_sha256"] = list(sha(candidate_raw))
    pair["candidate_binding_digest"] = list(sha(wire([
        "cell-action-head-affine-q24-toward-zero-v1", "witnessed-cell-sparse-activation-q24-v1",
        list(sha(candidate_raw)), pair["source_profile_digest"], candidate["input_width"], pair["candidate_ids"],
        candidate["cell_id"], candidate["generation"], candidate["generation"], candidate["encoder_digest"],
        candidate["head_digest"], candidate["input_width"]])))
    pair_raw = wire(pair)
    worker = json.loads((output / "worker.json").read_bytes())
    worker["pair_contract_sha256"] = list(sha(pair_raw))
    labels["worker_request_sha256"] = list(sha(wire(worker)))
    labels["pair"]["pair_contract_sha256"] = list(sha(pair_raw))
    labels["pair"]["candidate_sha256"] = list(sha(candidate_raw))
    labels["pair"]["candidate_binding_digest"] = pair["candidate_binding_digest"]
    row = pair["rows"][0]["input_q24"]
    labels["rows"][0]["input_digest"] = list(sha(b"trnm-hepta-head-q24-input-v1\0"
        + bytes(labels["pair"]["input_context_digest"]) + struct.pack(">Q", len(row))
        + b"".join(struct.pack(">q", x) for x in row)))
    for name, raw in [("candidate", candidate_raw), ("pair", pair_raw), ("worker", wire(worker)), ("labels", wire(labels))]:
        (output / (name + ".json")).write_bytes(raw)


class Campaign:
    def __init__(self, repo, binary, output):
        self.repo, self.binary, self.output = repo, binary, output
        self.sequence, self.checks = 0, []
        output.mkdir(mode=0o700)
        (output / "commands").mkdir(mode=0o700)
        sources = ["hepta_head_owned_target.rs", "support/hepta_head_grading.rs",
                   "support/hepta_head_process_owner.rs", "support/hepta_head_target.rs",
                   "support/hepta_head_target_owned.rs", "support/hepta_head_retained_panel.rs"]
        source_root = repo / "trillionnium/crates/trnm-pon-node/examples"
        save(output / "INTENT.json", wire({"schema": "actual-native-retained-panel-campaign-v1",
            "binary": str(binary), "binary_sha256": sha(binary.read_bytes()).hex(),
            "source_sha256": {name: sha((source_root / name).read_bytes()).hex() for name in sources},
            "labels": "synthetic declared fixture, no independent future utility or source permission",
            "all_original_failures_retained": True}))
        self.labels = synthetic_inputs(repo, output / "inputs")

    def record(self, args, rc, stdout, stderr, elapsed):
        self.sequence += 1
        save(self.output / "commands" / f"{self.sequence:04d}.json", wire({
            "argv": [str(self.binary), *map(str, args)], "returncode": rc,
            "stdout": stdout, "stderr": stderr, "observed_wall_seconds": elapsed}))

    def call(self, *args, expected=0, error=None):
        start = time.monotonic()
        try:
            r = subprocess.run([str(self.binary), *map(str, args)], capture_output=True, text=True, timeout=45)
        except subprocess.TimeoutExpired as error:
            text = lambda value: value.decode(errors="replace") if isinstance(value, bytes) else value or ""
            self.record(args, None, text(error.stdout), text(error.stderr) + "\nCONTROLLER_TIMEOUT_45_SECONDS",
                        time.monotonic() - start)
            raise
        self.record(args, r.returncode, r.stdout, r.stderr, time.monotonic() - start)
        assert r.returncode == expected if expected is not None else r.returncode != 0, (args, r.returncode, r.stderr)
        if error is not None:
            assert error in r.stderr, (error, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else None

    def prepare(self, name, inputs=None):
        root = self.output / name
        source = inputs or self.output / "inputs"
        self.call("prepare", root, source)
        public = self.call("panel-prepare", root, source / "labels.json", source / "exposure.json")
        assert set(public["commitment"]) == {"profile", "owner_id", "context_sha256", "hidden_labels_commitment"}
        assert public["phase"] == "ready" and not public["revoked"]
        assert "grader_plan_sha256" not in json.dumps(public) and "secret" not in json.dumps(public)
        return root

    @staticmethod
    def attempts(root):
        return len(list((root / "target/process-owner/attempts").iterdir()))

    def check(self, name, **facts):
        self.checks.append({"name": name, **facts})
        print(json.dumps(self.checks[-1]), flush=True)

    def run(self):
        # Exhaust the actual old label space; no claim about breaking salted SHA256.
        old = sha(wire(self.labels))
        matches = 0
        for choices in itertools.product(self.labels["pair"]["candidate_ids"], repeat=2):
            guessed = copy.deepcopy(self.labels)
            for row, action in zip(guessed["rows"], choices):
                row["expected_action_id"] = action
            matches += sha(wire(guessed)) == old
        assert matches == 1
        self.check("old_bare_plan_hash_enumerable", assignments=4, unique_matches=matches)

        inputs = self.output / "numerical-refusal-inputs"
        numerical_refusal_inputs(self.repo, inputs)
        root = self.prepare("numerical-refusal", inputs)
        result = self.call("panel-run", root, "finish")
        assert result["observation"]["outcome"] == "process_refusal" and "counts" not in result["observation"]
        actual_stderr = list((root / "target/process-owner/attempts").glob("*/owned/owned/collector/stderr.log"))
        assert len(actual_stderr) == 1 and b"HEAD_OUTPUT_RANGE" in actual_stderr[0].read_bytes()
        assert self.call("panel-status", root)["phase"] == "retired"
        self.call("panel-run", root, "finish", expected=None, error="HEAD_PANEL_ALREADY_CONSUMED_OR_UNCERTAIN")
        assert self.attempts(root) == 1 and result["m12_unsettled"] and not result["evaluation_source_permission"]
        self.check("actual_numerical_refusal_retires_panel", no_grade=True, actual_process_attempts=1,
                   original_stderr_sha256=sha(actual_stderr[0].read_bytes()).hex())

        root = self.prepare("concurrent")
        args = ["panel-run", root, "finish"]
        start = time.monotonic()
        children = [subprocess.Popen([str(self.binary), *map(str, args)], stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True) for _ in range(2)]
        codes, errors = [], []
        for child in children:
            try:
                stdout, stderr = child.communicate(timeout=45)
            except subprocess.TimeoutExpired:
                child.kill()
                stdout, stderr = child.communicate()
                stderr += "\nCONTROLLER_TIMEOUT_45_SECONDS"
            self.record(args, child.returncode, stdout, stderr, time.monotonic() - start)
            codes.append(child.returncode)
            if child.returncode:
                errors.append(stderr)
        assert all("HEAD_PANEL_ALREADY_CONSUMED_OR_UNCERTAIN" in error for error in errors), errors
        assert sorted(codes) == [0, 1] and self.attempts(root) == 1
        self.check("actual_concurrent_reservation", process_returncodes=sorted(codes), actual_process_attempts=1)

        positive = self.prepare("positive")
        observation = self.call("panel-run", positive, "finish")
        counts = observation["observation"]["counts"]
        assert counts["future_success_count_delta"] == 1 and counts["old_parent_successes_preserved"]
        assert observation["evaluation_source_permission"] is False and observation["m12_unsettled"] is True
        assert "grader_plan_sha256" not in json.dumps(observation)
        self.call("panel-run", positive, "finish", expected=None, error="HEAD_PANEL_ALREADY_CONSUMED_OR_UNCERTAIN")
        assert self.attempts(positive) == 1 and self.call("panel-status", positive)["phase"] == "retired"
        self.check("actual_private_process_grade_once", future_delta=1, actual_process_attempts=1)

        for name, options, delta, preserved in [
            ("negative", {"negative": True}, -1, True),
            ("zero", {"zero": True}, 0, True),
            ("retention-failure", {"bad_retention": True}, 1, False),
        ]:
            inputs = self.output / (name + "-inputs")
            synthetic_inputs(self.repo, inputs, **options)
            root = self.prepare(name, inputs)
            result = self.call("panel-run", root, "finish")
            c = result["observation"]["counts"]
            assert c["future_success_count_delta"] == delta and c["old_parent_successes_preserved"] is preserved
            assert not result["evaluation_source_permission"] and result["m12_unsettled"]
            self.check(name, future_delta=delta, retention_preserved=preserved, no_qualification=True)

        for phase in ["reserved", "running", "computed", "complete", "graded"]:
            root = self.prepare("crash-" + phase)
            self.call("panel-run", root, phase, expected=77)
            s = self.call("panel-status", root)
            assert s["phase"] == ("retired" if phase == "graded" else "reserved")
            self.call("panel-run", root, "finish", expected=None, error="HEAD_PANEL_ALREADY_CONSUMED_OR_UNCERTAIN")
            expected_attempts = 0 if phase in ("reserved", "running") else 1
            assert self.attempts(root) == expected_attempts
            self.check("cold_crash_" + phase, no_new_grade=True, actual_process_attempts=expected_attempts)

        root = self.prepare("revoked-before-reserve")
        self.call("panel-revoke", root)
        self.call("panel-run", root, "finish", expected=None, error="HEAD_PANEL_REVOKED")
        assert self.attempts(root) == 0
        self.check("revoked_before_reserve", actual_process_attempts=0)
        for phase in ["reserved", "running", "computed", "complete", "graded"]:
            root = self.prepare("revoke-" + phase)
            self.call("panel-run", root, "revoke-" + phase, expected=None, error="HEAD_PANEL_REVOKED")
            assert self.call("panel-status", root)["revoked"]
            self.call("panel-run", root, "finish", expected=None, error="HEAD_PANEL_REVOKED")
            expected_attempts = 0 if phase in ("reserved", "running") else 1
            assert self.attempts(root) == expected_attempts
            self.check("second_connection_revoke_" + phase, no_public_grade=True, actual_process_attempts=expected_attempts)

        for field in ["budget", "dispute_deadline", "fee_schedule", "claim", "operation"]:
            root = self.prepare("binding-" + field)
            path = root / "PROBE.json"
            value = json.loads(path.read_bytes())
            if field in ("claim", "operation"):
                old_byte = 31 if field == "claim" else 32
                raw = bytes.fromhex(value["binding_hex"])
                assert raw.count(bytes([old_byte]) * 32) == 1
                value["binding_hex"] = raw.replace(bytes([old_byte]) * 32, bytes([old_byte + 2]) * 32).hex()
            elif field == "fee_schedule":
                value["terms"][field][0] ^= 1
            else:
                value["terms"][field] += 1
            path.write_bytes(wire(value))
            self.call("panel-run", root, "finish", expected=None, error="HEAD_PANEL_EXECUTION_BINDING")
            assert self.attempts(root) == 0 and self.call("panel-status", root)["phase"] == "ready"
            self.check("exact_binding_" + field, actual_process_attempts=0)

        for kind in ["labels", "exposure"]:
            root = self.prepare("changed-private-" + kind)
            with sqlite3.connect(root / "retained-panel/panel.sqlite") as db:
                private = json.loads(db.execute("SELECT private FROM retained_panel").fetchone()[0])
                raw = json.loads(bytes(private[kind]))
                if kind == "labels":
                    raw["rows"][0]["expected_action_id"] = raw["pair"]["candidate_ids"][0]
                else:
                    raw["known_input_digests"][0][0] ^= 1
                private[kind] = list(wire(raw))
                db.execute("UPDATE retained_panel SET private=?", [wire(private)])
            self.call("panel-run", root, "finish", expected=None, error="HEAD_PANEL_COMMITMENT_CHANGED")
            assert self.attempts(root) == 0
            self.check("retained_bytes_changed_" + kind, actual_process_attempts=0)

        for which in ["panel", "target", "node-m12"]:
            root = self.prepare("rollback-" + which)
            before = root / "before"
            before.mkdir(mode=0o700)
            selected = {"panel": ["retained-panel"], "target": ["target"],
                        "node-m12": ["node", "operation.sqlite"]}[which]
            for path in selected:
                if (root / path).is_dir():
                    shutil.copytree(root / path, before / path)
                else:
                    shutil.copyfile(root / path, before / path)
            self.call("panel-run", root, "finish")
            after = root / "after"
            after.mkdir(mode=0o700)
            for path in selected:
                (root / path).rename(after / path)
                if (before / path).is_dir():
                    shutil.copytree(before / path, root / path)
                else:
                    shutil.copyfile(before / path, root / path)
            error = "HEAD_PANEL_TARGET_ALREADY_CONSUMED" if which == "panel" else "HEAD_PANEL_ALREADY_CONSUMED_OR_UNCERTAIN"
            self.call("panel-run", root, "finish", expected=None, error=error)
            self.check("selective_rollback_" + which, no_new_grade=True,
                       whole_host_rollback_resistance=False)

        report = {"schema": "actual-native-retained-panel-results-v1", "checks": self.checks,
                  "command_count": self.sequence, "evaluation_source_permission": False,
                  "independent_panel_administration": False, "future_usefulness": False,
                  "full_physical_cost_coverage": False, "adoption": False, "settlement": False,
                  "whole_host_rollback_resistance": False}
        save(self.output / "RESULTS.json", wire(report))
        print(json.dumps({"result": "PASS", "checks": len(self.checks), "commands": self.sequence}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    a = parser.parse_args()
    assert all(p.is_absolute() for p in (a.repo, a.binary, a.output))
    Campaign(a.repo, a.binary, a.output).run()


if __name__ == "__main__":
    main()
