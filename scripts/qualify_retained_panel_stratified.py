#!/usr/bin/env python3
"""Ordinary native V3 controller interoperability with declared synthetic labels.

This driver reuses only prepare/call/record/attempts from the existing helper.
Its independent constructor uses current authored unsigned Q24 artifacts; it
never constructs the historical Campaign or loads its retired input fixture.
Each worker is the actual pinned hepta_head_owned_target ELF.
The four-cell plan is this experiment's prospective discipline, not a promise
that the controller fixes every future trial member before the trial begins.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import time
import traceback

from dev_clustered_usefulness import STRATIFIED_SCHEMA, StratifiedEvidenceLedger, pair
from dev_retained_panel_ledger import (
    STRATIFIED_ALLOCATION_SCHEMA, STRATIFIED_PROFILE, NativePanelJoin,
    create_stratified_namespace, describe, file_digest, make_stratified_enrollment,
    save, source_pins, wire,
)
from qualify_hepta_retained_panel import Campaign, save as save_raw, wire as native_wire

CASES = ("four-cells", "wrong-cell", "allocation-binding", "retained-result-only",
         "after-execute", "changed-input", "missing-cost", "cost-upper")
CURRENT_FIXTURE = "trillionnium/crates/trnm-pon-node/tests/fixtures/hepta-cell-head-fresh-current-v1"
CURRENT_FIXTURE_PINS = {
    "unsigned-parent.json": "8bb934f55124153aed5816a9c11d2169d9bc9e14d3901879e4517fc98677b98b",
    "unsigned-candidate.json": "71d34ed3364ac4805c8e9d571f4e78ffb04bd5cc79e3a968acb869b471b83973",
    "unsigned-contract.json": "92f36078ed6a54b2aaa40fb82ffef21665d52a6826778e52cc1002d802d73637",
}
SOURCES = ("scripts/qualify_retained_panel_stratified.py",
           "scripts/qualify_hepta_retained_panel.py",
           "scripts/dev_retained_panel_ledger.py", "scripts/dev_clustered_usefulness.py",
           "scripts/ci/ci_observation.py", "formal/pon-nakamoto-v1/bounded_process.py",
           *(CURRENT_FIXTURE + "/" + name for name in CURRENT_FIXTURE_PINS))
FALSE_FLAGS = dict(source_category_authenticity_verified=False,
                   complete_cost_authenticity_verified=False,
                   global_risk_owner_verified=False, independent_sampling=False,
                   evaluation_permission_issued=False, useful_work_authorized=False,
                   settlement_authorized=False, production_activation=False)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def source_record(repo):
    p = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo,
                       capture_output=True, text=True, timeout=20, check=True)
    return dict(commit=p.stdout.strip(),
                sources={name: digest((repo / name).read_bytes()) for name in SOURCES},
                controller=source_pins())



def fresh_current_inputs(repo, output):
    """Repackage current authored heads with two declared, independent input rows.

    The head bytes, encoder, generations, action order, and binding digests are
    unchanged current fixtures. Only pair rows and their panel/label inputs are
    authored here. No expected numerical result is loaded or passed to a worker.
    """
    raw = {name: (repo / CURRENT_FIXTURE / name).read_bytes()
           for name in CURRENT_FIXTURE_PINS}
    require(all(digest(raw[name]) == pin for name, pin in CURRENT_FIXTURE_PINS.items()),
            "current authored fixture pin differs")
    parsed = {name: json.loads(value) for name, value in raw.items()}
    require(all(native_wire(parsed[name]) == value for name, value in raw.items()),
            "current authored fixture is not canonical")
    parent, candidate = (parsed["unsigned-" + name + ".json"] for name in ("parent", "candidate"))
    pair_contract = parsed["unsigned-contract.json"]
    require(parent["input_width"] == candidate["input_width"] == 5
            and parent["action_width"] == candidate["action_width"] == 2,
            "current authored fixture geometry differs")
    future, retention = [1 << 24, 0, 0, 0, 0], [0, 0, 0, 0, 0]
    pair_contract["rows"] = [dict(request_id=name, input_q24=values) for name, values in
                             (("future-one", future), ("retention-one", retention))]
    pair_raw = native_wire(pair_contract)
    byte_pin = lambda value: list(hashlib.sha256(value).digest())
    worker = dict(profile="trnm-hepta-head-panel-input-v1",
                  pair_contract_sha256=byte_pin(pair_raw),
                  panels=[dict(panel=panel, request_ids=[name]) for panel, name in
                          (("future", "future-one"), ("retention", "retention-one"))])
    # Exact existing unsigned input context and integer-vector encoding.
    context = hashlib.sha256(
        b"trnm-hepta-head-q24-input-context-v1\0" + bytes(pair_contract["source_profile_digest"])
        + bytes(parent["encoder_digest"]) + struct.pack(">Q", parent["input_width"])).digest()
    fingerprints = [byte_pin(b"trnm-hepta-head-q24-input-v1\0" + context
                    + struct.pack(">Q", len(values))
                    + b"".join(struct.pack(">q", x) for x in values))
                    for values in (future, retention)]
    exposure = dict(profile="trnm-hepta-head-known-inputs-v1",
                    input_context_digest=list(context), known_input_digests=[fingerprints[1]])
    identity = dict(pair_contract_sha256=byte_pin(pair_raw),
                    parent_sha256=byte_pin(raw["unsigned-parent.json"]),
                    candidate_sha256=byte_pin(raw["unsigned-candidate.json"]),
                    parent_generation=parent["generation"], candidate_generation=candidate["generation"],
                    parent_binding_digest=pair_contract["parent_binding_digest"],
                    candidate_binding_digest=pair_contract["candidate_binding_digest"],
                    candidate_ids=pair_contract["candidate_ids"], input_context_digest=list(context))
    labels = dict(profile="trnm-hepta-head-retained-labels-v1",
                  worker_request_sha256=byte_pin(native_wire(worker)), pair=identity,
                  known_inputs_sha256=byte_pin(native_wire(exposure)),
                  action_rule="argmax-lowest-unless-abstain-v1",
                  rows=[dict(panel=panel, request_id=name, input_digest=fingerprint,
                             expected_action_id=pair_contract["candidate_ids"][1])
                        for panel, name, fingerprint in zip(
                            ("future", "retention"), ("future-one", "retention-one"),
                            fingerprints, strict=True)])
    artifacts = dict(parent=raw["unsigned-parent.json"], candidate=raw["unsigned-candidate.json"],
                     pair=pair_raw, worker=native_wire(worker), labels=native_wire(labels),
                     exposure=native_wire(exposure))
    require(all(len(value) <= 1_048_576 for value in artifacts.values()),
            "current authored input exceeds original native bound")
    output.mkdir(mode=0o700)
    for name, value in artifacts.items():
        save_raw(output / (name + ".json"), value)
    save(output / "ORIGIN.json", dict(schema="ordinary-native-v3-current-input-origin-v1",
         fixture_source_sha256={CURRENT_FIXTURE + "/" + name: pin
                               for name, pin in CURRENT_FIXTURE_PINS.items()},
         unchanged_head_bytes=True, unchanged_ordered_binding=True,
         authored_rows=pair_contract["rows"], label_origin="declared synthetic action-b labels",
         expected_numerical_results_loaded=False, historical_fixture_loaded=False,
         new_training=False, **FALSE_FLAGS))
    return labels


class OrdinaryNativePanel:
    """Only these four reviewed ordinary methods are shared with the old helper."""

    record = Campaign.record
    call = Campaign.call
    prepare = Campaign.prepare
    attempts = staticmethod(Campaign.attempts)

    def __init__(self, repo, binary, output):
        self.repo, self.binary, self.output = repo, binary, output
        self.sequence = 0
        output.mkdir(mode=0o700)
        (output / "commands").mkdir(mode=0o700)
        save(output / "INTENT.json", dict(schema="ordinary-native-current-q24-panel-v1",
             binary=str(binary), binary_sha256=file_digest(binary),
             current_fixture_pins=CURRENT_FIXTURE_PINS,
             shared_methods=["Campaign.prepare", "Campaign.call", "Campaign.record", "Campaign.attempts"],
             historical_constructor_called=False, historical_campaign_run_called=False,
             all_original_failures_retained=True, **FALSE_FLAGS))
        self.labels = fresh_current_inputs(repo, output / "inputs")

class Case:
    def __init__(self, repo, binary, parent, name, binary_pin):
        self.repo, self.binary, self.name, self.binary_pin = repo, binary, name, binary_pin
        self.root = parent / name
        self.root.mkdir(mode=0o700)
        (self.root / "commands").mkdir(mode=0o700)
        self.sequence = 0
        self.native = OrdinaryNativePanel(repo, binary, self.root / "native")
        self.namespace = self.root / "risk"
        self.allocation = dict(schema=STRATIFIED_ALLOCATION_SCHEMA,
            declared_owner_scope_sha256=digest(b"local synthetic owner declaration; not authenticated"),
            allocation_id_sha256=digest((str(self.namespace) + "/independent-v3-declaration").encode()),
            alpha=pair(Fraction(1, 40)), backend=STRATIFIED_SCHEMA, namespace=str(self.namespace))
        self.risk = create_stratified_namespace(self.namespace, self.allocation)
        self.sources = sorted(digest(x) for x in (b"synthetic-source-a", b"synthetic-source-b"))
        self.categories = sorted(digest(x) for x in (b"synthetic-category-a", b"synthetic-category-b"))
        self.strata = tuple((a, b) for a in self.sources for b in self.categories)

    def cli(self, *args, expected=0, error=None):
        argv = [sys.executable, "-B", str(self.repo / "scripts/dev_retained_panel_ledger.py"),
                *map(str, args)]
        started = time.monotonic()
        try:
            p = subprocess.run(argv, capture_output=True, text=True, timeout=200)
        except subprocess.TimeoutExpired as failure:
            decode = lambda x: x.decode(errors="replace") if isinstance(x, bytes) else x or ""
            self.sequence += 1
            save(self.root / "commands" / ("%04d.json" % self.sequence), dict(
                argv=argv, returncode=None, stdout=decode(failure.stdout),
                stderr=decode(failure.stderr), controller_timeout_seconds=200,
                elapsed=time.monotonic() - started))
            raise
        self.sequence += 1
        save(self.root / "commands" / ("%04d.json" % self.sequence), dict(
            argv=argv, returncode=p.returncode, stdout=p.stdout, stderr=p.stderr,
            elapsed=time.monotonic() - started))
        require((p.returncode == expected if expected is not None else p.returncode != 0),
                "unexpected controller exit: " + str(p.returncode) + " " + p.stderr)
        require(error is None or error in p.stderr, "expected refusal was not observed")
        return json.loads(p.stdout) if p.stdout.strip() else None

    def spec(self, panel, *, missing=False, low=False):
        # The negative cost control freezes an explicitly zero upper bound.
        # Any real positive owned CPU violates it; no speed assumption is needed.
        bounds = None if missing else dict(
            parent=[["0", "1"], ["64", "1"]],
            candidate=[["0", "1"], ["0" if low else "64", "1"]],
            declared_source_sha256=digest(b"synthetic operator cost-envelope assumption, not attestation"))
        return dict(sampling_rule_sha256=digest(("prospective-local-fixture/" + self.name).encode()),
            complete_cost_rule_sha256=digest(b"synthetic complete CPU cost assumption; external scope unverified"),
            cost_weight=pair(Fraction(1, 1000)), cost_cap=pair(Fraction(1000)),
            net_margin=pair(Fraction(0)), minimum_clusters=20, maximum_clusters=128,
            members=[dict(root=str(panel), external_complete_cost_bounds=bounds)])

    def plan(self, panel, cell, name, **cost):
        spec = self.spec(panel, **cost)
        member = describe(panel, self.binary_pin)["member_sha256"]
        plan = make_stratified_enrollment(spec, self.risk["namespace_sha256"],
                                         self.strata, cell, (member,))
        spec_path, plan_path = self.root / (name + ".spec.json"), self.root / (name + ".plan.json")
        save(spec_path, spec)
        save(plan_path, plan)
        return dict(name=name, panel=str(panel), spec=str(spec_path), plan=str(plan_path),
                    plan_sha256=digest(wire(plan)), member_sha256=member, stratum=list(cell))

    def enroll(self, item, *, expected=0, error=None):
        run = self.root / item["name"]
        self.cli("enroll-stratified", "--namespace", self.namespace, "--run", run,
                 "--binary", self.binary, "--binary-sha256", self.binary_pin,
                 "--spec", item["spec"], "--stratified", item["plan"],
                 "--stratified-sha256", item["plan_sha256"], expected=expected, error=error)
        return run

    def snapshot(self, run):
        # New object and new SQLite connection: no in-memory owner continuation.
        joined = NativePanelJoin(run)
        try:
            c = joined.enrollment()
            return dict(row=dict(c) if c is not None else None, status=joined.status())
        finally:
            joined.close()

    def unchanged_attempts(self, panel, count):
        require(OrdinaryNativePanel.attempts(panel) == count, "unexpected native execution count")

    def execution_witness(self, panel):
        attempts = sorted((panel / "target/process-owner/attempts").iterdir())
        require(len(attempts) == 1, "exactly one real process-owner attempt required")
        root = attempts[0]
        dispatch = read(root / "DISPATCH.json")
        live = read(root / "LIVE_OBSERVATION.json")
        request = read(root / "owned/REQUEST.json")
        measurement = read(root / "owned/owned/MEASUREMENT_RESULT.json")
        collector = read(root / "owned/owned/collector/result.json")
        kernel = read(root / "owned/KERNEL_PREEXEC.json")
        require(dispatch["binding"]["native_sha256"] == self.binary_pin
                and bytes(live["native_elf_sha256"]).hex() == self.binary_pin
                and request["native_executable"]["sha256"] == self.binary_pin
                and kernel["native_executable_sha256"] == self.binary_pin, "actual ELF witness differs")
        require(measurement["collector_wait_domain_reaped"] is True
                and measurement["collector_command_success"] is True
                and measurement["collector_returncode"] == 0
                and collector["collector_wait_domain_reaped"] is True
                and collector["wrapper_returncode"] == 0 and collector["root_returncode"] == 0
                and kernel["process_id"] == collector["root_identity"]["pid"],
                "actual terminal process witness missing")
        require(measurement["cpu_ns"] > 0 and live["cpu_ns"] > 0,
                "actual owned CPU measurement missing")
        names = ("DISPATCH.json", "LIVE_OBSERVATION.json", "owned/REQUEST.json",
                 "owned/owned/MEASUREMENT_RESULT.json", "owned/owned/collector/result.json",
                 "owned/KERNEL_PREEXEC.json")
        return dict(attempt=str(root), evidence_sha256={
            name: digest((root / name).read_bytes()) for name in names},
            native_process_id=kernel["process_id"],
            bridge_process_id=live["bridge_process_id"],
            actual_owned_cpu_ns=live["cpu_ns"],
            actual_collector_returncode=measurement["collector_returncode"])

    def pending(self, run, panel, count):
        before = self.snapshot(run)
        require(before["row"]["state"] == "pending", "unresolved cluster was changed")
        require(before["status"]["ledger"]["closed_clusters"] == 0,
                "unresolved cluster advanced evidence")
        budget = before["status"]["budget"]
        require(budget["allocated_candidates"] == 1, "original risk was refunded or duplicated")
        returned = self.cli("run", "--run", run)
        require(returned["status"] == "HISTORICAL_NO_NEW_EXECUTION", "cold history redispatched")
        self.unchanged_attempts(panel, count)
        after = self.snapshot(run)
        require(after == before, "cold history changed original evidence")
        require(after["status"]["global_risk_owner_verified"] is False, "local owner overclaim")
        return after

    def run(self):
        if self.name == "allocation-binding":
            budget = StratifiedEvidenceLedger(self.namespace / "ledger.sqlite3")
            try:
                before = budget.budget_observation()
            finally:
                budget.close()
            altered = dict(self.allocation, backend="trnm-conditional-clustered-net-usefulness-v2")
            for name, allocation in (("wrong-backend", altered), ("wrong-namespace", self.allocation)):
                path = self.root / (name + ".allocation.json")
                other = self.root / name
                if name == "wrong-backend":
                    allocation = dict(allocation, namespace=str(other))
                save(path, allocation)
                self.cli("create-stratified-namespace", "--namespace", other,
                         "--allocation", path, expected=None,
                         error="JOIN_STRATIFIED_ALLOCATION_BINDING")
                require(not other.exists(), "invalid allocation created a namespace")
            budget = StratifiedEvidenceLedger(self.namespace / "ledger.sqlite3")
            try:
                require(budget.budget_observation() == before, "foreign declaration changed budget")
            finally:
                budget.close()
            return dict(case=self.name, owned_worker_executions=0,
                        unchanged_local_budget=before, **FALSE_FLAGS)

        count = 4 if self.name == "four-cells" else 1
        panels = [self.native.prepare("panel-%02d" % i) for i in range(count)]
        plans = [self.plan(panel, self.strata[i], "run-%02d" % i,
                           missing=self.name == "missing-cost", low=self.name == "cost-upper")
                 for i, panel in enumerate(panels)]
        for panel in panels:
            self.unchanged_attempts(panel, 0)
        save(self.root / "CAMPAIGN_INTENT.json", dict(
            schema="ordinary-native-stratified-campaign-intent-v1",
            full_source_category_roster=[list(x) for x in self.strata],
            all_experiment_clusters=plans, all_experiment_members_frozen_before_first_result=True,
            controller_future_cluster_members_globally_frozen=False,
            binary_sha256=self.binary_pin, namespace_sha256=self.risk["namespace_sha256"],
            original_minimum_clusters_per_cell=20, source_record=source_record(self.repo),
            **FALSE_FLAGS))

        if self.name == "wrong-cell":
            item = plans[0]
            plan = read(Path(item["plan"]))
            plan["stratum"] = [digest(b"unregistered-source"), self.categories[0]]
            bad = self.root / "wrong-cell.plan.json"
            save(bad, plan)
            item = dict(item, plan=str(bad), plan_sha256=digest(wire(plan)))
            run = self.enroll(item, expected=None, error="JOIN_STRATIFIED_STRATUM")
            require(not run.exists(), "wrong cell reached run creation")
            self.unchanged_attempts(panels[0], 0)
            ledger = StratifiedEvidenceLedger(self.namespace / "ledger.sqlite3")
            try:
                budget = ledger.budget_observation()
            finally:
                ledger.close()
            require(budget["allocated_candidates"] == 0, "wrong cell spent trial budget")
            return dict(case=self.name, owned_worker_executions=0, budget=budget, **FALSE_FLAGS)

        if self.name == "four-cells":
            trials, snapshots, witnesses = [], [], []
            for i, (panel, item) in enumerate(zip(panels, plans, strict=True)):
                require(digest(Path(item["plan"]).read_bytes()) == item["plan_sha256"],
                        "prospective experiment plan changed")
                run = self.enroll(item)
                pre = self.snapshot(run)
                require(pre["row"]["state"] == "pending" and
                        pre["status"]["ledger"]["closed_clusters"] == i,
                        "cluster was not prospectively committed")
                require(pre["status"]["declared_stratum"] == item["stratum"],
                        "selected cell changed on reopen")
                result = self.cli("run", "--run", run)
                require(result["status"] == "CONDITIONAL_CLUSTER_COMPLETED", "native cluster unresolved")
                after = self.snapshot(run)
                require(after["row"]["state"] == "complete" and
                        after["status"]["ledger"]["closed_clusters"] == i + 1,
                        "native cluster completion not durable")
                trials.append(after["status"]["trial_sha256"])
                witnesses.append(self.execution_witness(panel))
                again = self.cli("run", "--run", run)
                require(again["status"] == "HISTORICAL_NO_NEW_EXECUTION", "completed cluster redispatched")
                self.unchanged_attempts(panel, 1)
                require(self.snapshot(run) == after, "cold complete replay changed state")
                snapshots.append(after)
            require(len(set(trials)) == 1, "four cells did not share original trial")
            final = snapshots[-1]["status"]
            require(final["budget"]["allocated_candidates"] == 1, "four cells spent separate candidate alpha")
            require([x["closed_clusters"] for x in final["ledger"]["stratum_results"]] == [1, 1, 1, 1]
                    and final["ledger"]["all_strata_crossed"] is False,
                    "four-cell conditional state differs")
            require(all(x["first_crossing"] is None for x in final["ledger"]["stratum_results"]),
                    "minimum per cell was bypassed")
            return dict(case=self.name, owned_worker_executions=4, witnesses=witnesses,
                        final_snapshot=snapshots[-1], **FALSE_FLAGS)

        panel, item = panels[0], plans[0]
        run = self.enroll(item)
        if self.name == "retained-result-only":
            manifest = read(run / "MANIFEST.json")
            current = self.snapshot(run)
            save(run / "RUN_STARTED.json", dict(profile=STRATIFIED_PROFILE,
                 cluster_sha256=current["status"]["cluster_sha256"],
                 manifest_sha256=digest(wire(manifest))))
            save(run / "FINISHED.json", dict(status="CONDITIONAL_CLUSTER_COMPLETED",
                 native_execution=True, fixture_claim_only=True,
                 explanation="deliberately supplied retained data; no process was executed"))
            require(not (run / "member-00.intent.json").exists(), "forged-data case unexpectedly has actual intent")
            state = self.pending(run, panel, 0)
            return dict(case=self.name, owned_worker_executions=0, retained_fixture_claim_did_not_advance=True,
                        final_snapshot=state, **FALSE_FLAGS)
        if self.name == "changed-input":
            path = panel / "inputs/worker.json"
            with path.open("ab") as stream:
                stream.write(b"\n")
            result = self.cli("run", "--run", run)
            require(result["status"] == "UNRESOLVED_CONSUMED_INTENTS", "changed source was accepted")
            state = self.pending(run, panel, 0)
            return dict(case=self.name, owned_worker_executions=0, final_snapshot=state, **FALSE_FLAGS)
        if self.name == "after-execute":
            self.cli("run", "--run", run, "--stop-at", "after-execute", expected=77)
            require((run / "member-00.intent.json").is_file()
                    and (run / "member-00.json").is_file()
                    and not (run / "member-00.result.json").exists(),
                    "original crash boundary moved")
        else:
            result = self.cli("run", "--run", run)
            require(result["status"] == "UNRESOLVED_CONSUMED_INTENTS", "incomplete cost was accepted")
        witness = self.execution_witness(panel)
        state = self.pending(run, panel, 1)
        return dict(case=self.name, owned_worker_executions=1, witness=witness,
                    final_snapshot=state, **FALSE_FLAGS)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--source-commit", required=True)
    p.add_argument("--binary", type=Path, required=True)
    p.add_argument("--binary-sha256", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    a = p.parse_args()
    require(sys.platform == "linux" and all(x.is_absolute() for x in (a.repo, a.binary, a.output)),
            "absolute Linux inputs required")
    require(a.repo.resolve(strict=True) == Path(__file__).resolve().parent.parent,
            "runner and controller source repository differ")
    require(len(a.cases) == len(set(a.cases)), "duplicate cases")
    require(file_digest(a.binary) == a.binary_sha256, "actual original ELF pin differs")
    before = source_record(a.repo)
    require(before["commit"] == a.source_commit, "actual source commit differs")
    a.output.mkdir(mode=0o700)
    save(a.output / "INTENT.json", dict(schema="ordinary-native-stratified-v3-qualification-v1",
         cases=list(a.cases), source=before, binary=str(a.binary), binary_sha256=a.binary_sha256,
         reachable_native_verbs=["prepare", "panel-prepare", "panel-status", "panel-run finish",
                                 "numeric fixed Q24 worker entry"],
         fixture_helper_methods=["OrdinaryNativePanel.__init__", "fresh_current_inputs",
                                 "Campaign.prepare", "Campaign.call", "Campaign.record", "Campaign.attempts"],
         historical_constructor_called=False, historical_fixture_loaded=False,
         historical_campaign_run_called=False, repository_research_lane_called=False,
         **FALSE_FLAGS))
    results, failures = [], []
    for name in a.cases:
        try:
            result = Case(a.repo, a.binary, a.output, name, a.binary_sha256).run()
            results.append(result)
            save(a.output / name / "RESULT.json", result)
            print(json.dumps(dict(case=name, status="PASS",
                                  owned_worker_executions=result["owned_worker_executions"])), flush=True)
        except Exception as e:
            failure = dict(case=name, error_type=type(e).__name__, error=str(e),
                           traceback=traceback.format_exc())
            failures.append(failure)
            save(a.output / (name + ".FAILURE.json"), failure)
            print(json.dumps(dict(case=name, status="FAIL", error=str(e))), flush=True)
    after = source_record(a.repo)
    stable = before == after and file_digest(a.binary) == a.binary_sha256
    report = dict(schema="ordinary-native-stratified-v3-result-v1", cases=results,
                  failures=failures, source_before=before, source_after=after,
                  source_and_binary_unchanged=stable, **FALSE_FLAGS)
    save(a.output / "RESULTS.json", report)
    require(stable and not failures and len(results) == len(a.cases),
            "ordinary functional qualification incomplete")
    print(json.dumps(dict(result="PASS", cases=len(results),
                          owned_worker_executions=sum(x["owned_worker_executions"] for x in results))), flush=True)


if __name__ == "__main__":
    main()
