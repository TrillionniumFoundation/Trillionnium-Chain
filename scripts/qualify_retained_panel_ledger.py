#!/usr/bin/env python3
"""Actual ELF/Node/M12/panel/SQLite integration; synthetic declared labels only."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback

from dev_clustered_usefulness import (
    MIXTURE_SCHEMA, LocalEvidenceLedger, canonical, pair, unpair,
)
from dev_retained_panel_ledger import (
    ALLOCATION_SCHEMA, NativePanelJoin, create_mixture_namespace, observed_cpu_lower,
)
from qualify_hepta_retained_panel import Campaign, numerical_refusal_inputs, synthetic_inputs

CASES = ["positive", "mixed", "retention", "missing-cost", "cost-upper", "process-refusal", "concurrent",
         "cross-trial-reuse", *["crash-"+phase for phase in ["after-enrollment", "after-attempt-intent",
            "after-execute", "before-ledger", "after-ledger"]], "changed-enrolled-source"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        stream.write(canonical(value) + "\n")


class Case:
    def __init__(self, repo, binary, parent, name, binary_pin, profile="v1"):
        self.repo, self.binary, self.name = repo, binary, name
        self.root = parent / name
        self.root.mkdir(mode=0o700)
        (self.root / "commands").mkdir(mode=0o700)
        self.sequence = 0
        self.native = Campaign(repo, binary, self.root / "native")
        self.mixture_root = self.root / "risk-namespace" if profile == "v2" else None
        if self.mixture_root is None:
            self.ledger_path = self.root / "ledger.sqlite3"
            LocalEvidenceLedger.create(self.ledger_path).close()
        else:
            allocation = dict(schema=ALLOCATION_SCHEMA,
                declared_owner_scope_sha256=sha(b"synthetic qualification risk owner; not authenticated"),
                allocation_id_sha256=sha((str(self.root) + "/synthetic allocation").encode()),
                alpha=pair(Fraction(1, 40)))
            self.ledger_path = Path(create_mixture_namespace(self.mixture_root, allocation)["ledger"])
        self.binary_pin = binary_pin
        self.script = repo / "scripts/dev_retained_panel_ledger.py"

    def record(self, argv, code, stdout, stderr, elapsed):
        self.sequence += 1
        save(self.root / "commands" / f"{self.sequence:04d}.json", dict(argv=list(map(str, argv)),
            returncode=code, stdout=stdout, stderr=stderr, observed_wall_seconds=elapsed))

    def call(self, *args, expected=0, error=None):
        argv = [sys.executable, str(self.script), *map(str, args)]
        start = time.monotonic()
        try:
            p = subprocess.run(argv, capture_output=True, text=True, timeout=200)
        except subprocess.TimeoutExpired as failure:
            decode = lambda v: v.decode(errors="replace") if isinstance(v, bytes) else v or ""
            self.record(argv, None, decode(failure.stdout), decode(failure.stderr) + "\nCONTROLLER_TIMEOUT",
                        time.monotonic() - start)
            raise
        self.record(argv, p.returncode, p.stdout, p.stderr, time.monotonic() - start)
        assert p.returncode == expected if expected is not None else p.returncode != 0, (args, p.stderr)
        if error is not None:
            assert error in p.stderr, (error, p.stderr)
        return json.loads(p.stdout) if p.stdout.strip() else None

    def panel(self, name, kind="positive"):
        inputs = None
        if kind != "positive":
            inputs = self.root / (name + "-inputs")
            if kind == "numerical":
                numerical_refusal_inputs(self.repo, inputs)
            else:
                synthetic_inputs(self.repo, inputs, negative=kind == "negative", bad_retention=kind == "retention")
        return self.native.prepare(name, inputs)

    def spec(self, roots, *, missing=False, low=False, rule=None):
        bounds = None if missing else dict(parent=[["0", "1"], ["64", "1"]],
            candidate=[["0", "1"], ["1" if low else "64", "1"]],
            declared_source_sha256=sha(b"synthetic operator cost-envelope assumption, not attestation"))
        return dict(sampling_rule_sha256=sha((rule or self.name).encode()),
            complete_cost_rule_sha256=sha(b"synthetic complete CPU cost assumption; external scope unverified"),
            cost_weight=pair(Fraction(1, 1000)), cost_cap=pair(Fraction(1000)), net_margin=pair(Fraction(0)),
            minimum_clusters=20, maximum_clusters=32,
            members=[dict(root=str(root), external_complete_cost_bounds=bounds) for root in roots])

    def enroll(self, roots, *, name="run", spec=None, stop_at=None, expected=0, error=None):
        spec_path = self.root / (name + "-spec.json")
        save(spec_path, spec if spec is not None else self.spec(roots))
        run = self.root / name
        route = (["enroll", "--ledger", self.ledger_path] if self.mixture_root is None
                 else ["enroll-mixture", "--namespace", self.mixture_root])
        args = [*route, "--run", run, "--binary", self.binary,
                "--binary-sha256", self.binary_pin, "--spec", spec_path]
        if stop_at:
            args += ["--stop-at", stop_at]
        self.call(*args, expected=expected, error=error)
        return run

    def status(self, run):
        return self.call("status", "--run", run)

    def finish(self, run):
        return self.call("run", "--run", run)

    def row(self, run):
        joined = NativePanelJoin(run)
        try:
            row = dict(joined.enrollment())
            observed = joined.ledger.observation(joined.trial)
            if self.mixture_root is not None:
                assert observed["schema"] == MIXTURE_SCHEMA + "/observation"
                assert observed["closed_clusters"] in (0, 1)
                terms = joined.manifest["terms"]
                score = ((unpair(json.loads(row["lower_bound"])) - unpair(terms["net_margin"])) /
                         (1 + unpair(terms["cost_weight"]) * unpair(terms["cost_cap"]) +
                          unpair(terms["net_margin"]))) if row["state"] == "complete" else Fraction(0)
                capital = [1 + score / (2**j) for j in range(1, 8)] + [Fraction(1)]
                assert observed["exact_score_sum"] == pair(score)
                assert observed["exact_component_capitals"] == [pair(c) for c in capital]
                assert observed["exact_wealth"] == pair(sum(capital, Fraction(0)) / 8)
            return row, observed, joined.ledger.budget_observation()
        finally:
            joined.close()

    @staticmethod
    def attempts(root):
        return len(list((root / "target/process-owner/attempts").iterdir()))

    def run(self):
        name = self.name
        if name in {"positive", "mixed", "retention"}:
            roots = [self.panel("first", "retention" if name == "retention" else "positive")]
            if name == "mixed":
                roots.append(self.panel("second", "negative"))
            run = self.enroll(roots)
            before = self.status(run)
            assert before["cluster_state"] == "pending" and not before["run_intent_present"]
            result = self.finish(run)
            assert result["status"] == "CONDITIONAL_CLUSTER_COMPLETED"
            row, observed, budget = self.row(run)
            assert row["state"] == "complete" and observed["closed_clusters"] == 1
            assert unpair(json.loads(row["lower_bound"])) == (Fraction(9, 10) if name == "positive" else Fraction(-1, 10))
            assert len(json.loads(row["members"])) == len(roots) and budget["allocated_candidates"] == 1
            replay = self.finish(run)
            assert replay["status"] == "HISTORICAL_NO_NEW_EXECUTION"
            assert self.row(run)[1] == observed and all(self.attempts(root) == 1 for root in roots)
            facts = dict(closed_clusters=1, actual_worker_attempts=len(roots), complete_members=len(roots),
                         lower_bound=json.loads(row["lower_bound"]), replay_no_new_execution=True)
            if name == "retention":
                actual = json.loads((run / "member-00.result.json").read_bytes())
                counts = actual["actual_native_output"]["observation"]["counts"]
                assert counts["retention"] == dict(neither=1, parent_only=0, candidate_only=0, both=0)
                assert counts["old_parent_successes_preserved"] is False
                assert actual["conditional_measurement"]["candidate_loss"] == [["1", "1"], ["1", "1"]]
                facts.update(nonvacuous_native_retention_checked=True, retention_counts=counts["retention"],
                             candidate_loss_penalized_to_one=True)
        elif name in {"missing-cost", "cost-upper", "process-refusal"}:
            root = self.panel("first", "numerical" if name == "process-refusal" else "positive")
            run = self.enroll([root], spec=self.spec([root], missing=name == "missing-cost", low=name == "cost-upper"))
            result = self.finish(run)
            assert result["status"] == "UNRESOLVED_CONSUMED_INTENTS"
            expected = {"missing-cost": "complete_cost_envelope_missing",
                        "cost-upper": "actual_owned_cpu_exceeds_supplied_complete_cost_upper",
                        "process-refusal": "actual_process_refusal"}[name]
            assert result["blocked"][0]["reason"] == expected
            row, observed, budget = self.row(run)
            assert row["state"] == "pending" and observed["closed_clusters"] == 0 and budget["allocated_candidates"] == 1
            actual = json.loads((run / "member-00.result.json").read_bytes())
            assert actual["actual_native_output"]["observation"]["process"]["cpu_ns"] > 0
            if name == "cost-upper":
                # The small native kernel alone fits one second; the observed
                # full native command CPU contradicts that supplied full cap.
                assert actual["actual_native_output"]["observation"]["process"]["cpu_ns"] <= 1_000_000_000
                assert observed_cpu_lower(actual["actual_command_receipt"]) > 1
            self.finish(run)
            assert self.attempts(root) == 1 and self.row(run)[1] == observed
            facts = dict(unresolved_reason=expected, actual_worker_attempts=1,
                         observed_cost_retained=True, missing_cost_imputed_zero=False, alpha_refunded=False)
        elif name == "concurrent":
            root = self.panel("first")
            run = self.enroll([root])
            argv = [sys.executable, str(self.script), "run", "--run", str(run)]
            started = time.monotonic()
            children = [subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
            codes = []
            for child in children:
                try:
                    stdout, stderr = child.communicate(timeout=200)
                except subprocess.TimeoutExpired:
                    child.kill()
                    stdout, stderr = child.communicate()
                    stderr += "\nCONTROLLER_TIMEOUT"
                self.record(argv, child.returncode, stdout, stderr, time.monotonic() - started)
                codes.append(child.returncode)
            assert sorted(codes) == [0, 1]
            row, observed, budget = self.row(run)
            assert row["state"] == "complete" and observed["closed_clusters"] == 1 and budget["allocated_candidates"] == 1
            assert self.attempts(root) == 1
            facts = dict(process_returncodes=sorted(codes), actual_worker_attempts=1, closed_clusters=1)
        elif name == "cross-trial-reuse":
            root = self.panel("first")
            run = self.enroll([root], name="first-run")
            other = self.enroll([root], name="second-run", spec=self.spec([root], rule="different-frozen-rule"),
                                expected=None, error="CLUSTER_EXPOSED_MEMBER")
            assert self.attempts(root) == 0
            self.call("run", "--run", other, expected=None, error="JOIN_NO_COMMITTED_MEMBERSHIP")
            self.finish(run)
            _, observed, budget = self.row(run)
            assert observed["closed_clusters"] == 1 and budget["allocated_candidates"] == 2 and self.attempts(root) == 1
            facts = dict(reuse_refused_before_worker=True, actual_worker_attempts=1,
                         allocated_candidates=2, failed_trial_alpha_refunded=False)
        elif name.startswith("crash-"):
            phase = name.removeprefix("crash-")
            root = self.panel("first")
            if phase == "after-enrollment":
                run = self.enroll([root], stop_at=phase, expected=77)
            else:
                run = self.enroll([root])
                self.call("run", "--run", run, "--stop-at", phase, expected=77)
            row, observed, budget = self.row(run)
            expected_closed = 1 if phase == "after-ledger" else 0
            expected_attempts = 0 if phase in {"after-enrollment", "after-attempt-intent"} else 1
            assert observed["closed_clusters"] == expected_closed and budget["allocated_candidates"] == 1
            self.finish(run)
            assert self.row(run)[1] == observed and self.attempts(root) == expected_attempts
            facts = dict(actual_exit=77, actual_worker_attempts=expected_attempts,
                         closed_clusters=expected_closed, cold_reopen_no_new_execution=True, no_risk_refund=True)
        elif name == "changed-enrolled-source":
            root = self.panel("first")
            run = self.enroll([root])
            path = root / "PROBE.json"
            value = json.loads(path.read_bytes())
            value["terms"]["budget"] += 1
            path.write_text(json.dumps(value, separators=(",", ":")))
            result = self.finish(run)
            assert result["status"] == "UNRESOLVED_CONSUMED_INTENTS"
            assert result["blocked"][0]["reason"] == "JOIN_ENROLLED_SOURCE_CHANGED"
            assert self.attempts(root) == 0 and self.row(run)[1]["closed_clusters"] == 0
            facts = dict(actual_worker_attempts=0, changed_source_refused=True, risk_not_refunded=True)
        else:
            raise ValueError(name)
        result = dict(name=name, result="PASS", facts=facts, independent_sampling=False,
                      complete_cost_authenticity_verified=False, evaluation_permission_issued=False,
                      useful_work_authorized=False, settlement_authorized=False)
        save(self.root / "RESULT.json", result)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=[1, 2], default=2)
    parser.add_argument("--profile", choices=["v1", "v2"], default="v1")
    parser.add_argument("--cases", nargs="+", choices=CASES)
    args = parser.parse_args()
    args.output.mkdir(mode=0o700)
    sources = ["scripts/dev_retained_panel_ledger.py", "scripts/qualify_retained_panel_ledger.py",
               "scripts/dev_clustered_usefulness.py", "scripts/qualify_hepta_retained_panel.py"]
    names = args.cases or CASES
    assert len(names) == len(set(names))
    binary_pin = sha(args.binary.read_bytes())
    save(args.output / "INTENT.json", dict(schema="actual-native-panel-cluster-join-campaign-" + args.profile, cases=names,
        binary=str(args.binary), binary_sha256=binary_pin,
        source_sha256={p: sha((args.repo / p).read_bytes()) for p in sources},
        synthetic_labels=True, external_cost_envelopes="explicit artificial conditional bounds; not attested",
        independent_sampling=False, complete_cost_authenticity_verified=False,
        evaluation_permission_issued=False, settlement_authorized=False))
    results, failures = [], []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(Case(args.repo, args.binary, args.output, name, binary_pin, args.profile).run): name for name in names}
        for future in as_completed(futures):
            name = futures[future]
            try:
                result = future.result()
                results.append(result)
                print(canonical(result), flush=True)
            except Exception as error:
                failure = dict(name=name, error_type=type(error).__name__, error=str(error),
                               traceback=traceback.format_exc())
                failures.append(failure)
                save(args.output / name / "FAILURE.json", failure)
                print(canonical(failure), flush=True)
    save(args.output / "RESULTS.json", dict(checks=results, failures=failures, complete_cost_authenticity_verified=False,
        evaluation_permission_issued=False, useful_work_authorized=False, settlement_authorized=False))
    assert not failures, failures
    print(canonical(dict(result="PASS", cases=len(results))), flush=True)


if __name__ == "__main__":
    main()
