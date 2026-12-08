#!/usr/bin/env python3
"""Read-only identity/inventory and bounded arithmetic review; no native HIA run."""
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile
import tomllib

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
BASE = "66b8702b492fcc531df32f48cb316931c4a4cdf9"
HEAD = "4540befa36f45428256c844a6a3b4ab110abaa53"
EXPECTED = {
    BASE: {"components": 504, "native_kernel_labels": 503, "candidate_labels": 1,
           "native_foundations": 142, "include_entries": 625},
    HEAD: {"components": 517, "native_kernel_labels": 516, "candidate_labels": 1,
           "native_foundations": 146, "include_entries": 632},
}
GATES = {"system-io", "persistent-node", "cryptography", "node-integration",
         "service-budget", "cross-target", "model-loop", "consensus-research", "retirement"}


def require(value, why):
    if not value:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read_sources(records):
    wanted = {f"snapshots/{r['revision'][:8]}/{r['path']}": r for r in records}
    if (ROOT / "snapshots").is_dir():
        data = {name: (ROOT / name).read_bytes() for name in wanted}
    else:
        with tarfile.open(ROOT / "source-snapshots.tar.gz", "r:gz") as source:
            members = source.getmembers()
            require(all(m.isfile() for m in members), "Archive has a non-regular member")
            require(len(members) == len(wanted) and {m.name for m in members} == set(wanted),
                    "Archive source roster changed")
            data = {m.name: source.extractfile(m).read() for m in members}
    for name, raw in data.items():
        expected = wanted[name]
        require((len(raw), sha(raw), blob(raw)) ==
                (expected["bytes"], expected["sha256"], expected["git_blob"]),
                "Source identity mismatch: " + name)
    return data


def inventory(data, rev):
    prefix = "snapshots/" + rev[:8] + "/"
    c = json.loads(data[prefix + "config/hia-migration-v1.json"])
    index = json.loads(data[prefix + "hia/components.json"])
    components, foundations = c["components"], c["native_foundations"]
    require(len({x["id"] for x in components}) == len(components), "Duplicate component")
    require(len({x["id"] for x in foundations}) == len(foundations), "Duplicate foundation")
    observed = {
        "components": len(components),
        "native_kernel_labels": sum(x["state"] == "native-kernel-implemented" for x in components),
        "candidate_labels": sum(x["state"] == "native-candidate-awaiting-qualification" for x in components),
        "native_foundations": len(foundations), "include_entries": len(index["includes"]),
    }
    require(observed == EXPECTED[rev], "Inventory count changed")
    require({x["id"] for x in c["blocking_gates"]} == GATES and
            all(x["state"] == "OPEN" for x in c["blocking_gates"]), "Blocking gates differ")
    require(len(c["legacy_packages"]) == 26 and
            all(x["retirement_accepted"] is False and x["state"] == "partially-ported"
                for x in c["legacy_packages"]), "Legacy retirement changed")
    require(all(x["node_integration_complete"] is False for x in components + foundations),
            "Unexpected completed Node integration")
    require(all(x["retirement_accepted"] is False for x in foundations),
            "Unexpected accepted foundation retirement")
    require(c["status"] == "IN_PROGRESS" and c["historical_failures_preserved"] is True and
            all(c[k] is False for k in ("old_stack_can_be_removed", "whole_chain_native", "production_activation")),
            "Whole-system qualification flags changed")
    observed.update(open_gates=sorted(GATES), legacy_packages=26, retirement_accepted=0,
                    node_integration_complete=0, whole_chain_native=False, production_activation=False)
    return c, observed


def arithmetic_bound(data):
    path = "hia/src/model/held_upgrade_evalue_prerequisite.hepta"
    raw = data["snapshots/4540befa/" + path]
    text = raw.decode()
    # This pins the assumptions to the reviewed source. It is not a verifier
    # for arbitrary HIA programs or proof of the statistical sampling model.
    for literal in (
        'high:u64 = const() {"value":64}',
        'max_cost:u64 = const() {"value":1000000000000}',
        'max_alpha:u64 = const() {"value":1000000000}',
        'max_seq:u64 = const() {"value":1024}',
        'limit:u64 = const() {"value":16}',
        'span:usize = const() {"value":1024}',
        'under:bool = compare.le(billed,sx)',
        'fit:bool = compare.le(num_limit,yd)',
    ):
        require(literal in text, "Bound premise changed: " + literal)
    n, ratio, cap, fixed, alpha, sequence = 64, 16, 10**12, 4*10**12, 10**9, 1024
    # Conservative simultaneous maxima; allowing unreduced maxima only enlarges
    # this bound. Valid source records have row cost <= cap and fixed <= 4e12.
    bound = ratio*n*(ratio+ratio) + (cap*n + fixed)*ratio*ratio
    denom_factor = bound*ratio
    numerator_factor = 2*denom_factor
    allowance = 4*alpha*sequence*(sequence+1)
    left = numerator_factor**n * alpha
    right = denom_factor**n * allowance
    scalar = max(numerator_factor, allowance, alpha)
    # For radix 16, carry < multiplier; digit*multiplier+carry < 16*multiplier.
    digit_accumulator_exclusive_bound = 16*scalar
    require(bound < 2**54 and numerator_factor < 2**59 and denom_factor < 2**58,
            "Factor bound exceeded")
    require(left < 2**4096 and right < 2**4096 and digit_accumulator_exclusive_bound < 2**63,
            "Limb or scalar capacity exceeded")
    return {
        "scope": "Independent integer interval calculation for the manually reviewed accepted domain; no HIA native execution, general program proof, cost attestation, or e-process validity theorem.",
        "source": path, "source_sha256": sha(raw),
        "n_max": n, "ratio_numerator_denominator_max": ratio,
        "per_row_total_cap": cap, "fixed_four_bucket_total_max": fixed,
        "alpha_component_max": alpha, "attempt_sequence_max": sequence,
        "B_conservative_upper_bound": bound,
        "numerator_factor_upper_bound": numerator_factor,
        "denominator_factor_upper_bound": denom_factor,
        "allowance_multiplier_upper_bound": allowance,
        "numerator_product_bit_length_upper_bound": left.bit_length(),
        "denominator_product_bit_length_upper_bound": right.bit_length(),
        "limb_capacity_bits": 4096,
        "digit_plus_carry_exclusive_upper_bound": digit_accumulator_exclusive_bound,
        "result": "PASS_WITH_STATED_DOMAIN",
    }


def main():
    rec = json.loads((ROOT / "retrieved-files.json").read_text())["files"]
    require(len(rec) == 113, "Source record count differs")
    data = read_sources(rec)
    api = json.loads((ROOT / "github-api-manifest.json").read_text())
    require((api["api_base_sha"], api["api_head_sha"]) == (BASE, HEAD), "Wrong compare endpoints")
    require(len(api["commits"]) == 34 and len(api["files"]) == 111, "Wrong delta extent")
    expected = {r["path"]: r["git_blob"] for r in api["files"]}
    actual = {r["path"]: r["git_blob"] for r in rec if r["revision"] == HEAD}
    require(expected == actual, "Head source differs from API file inventory")
    require(not any(p.startswith("trillionnium/") for p in expected), "Unexpected Rust production delta")
    require(sum(r["status"] == "added" for r in api["files"]) == 88 and
            sum(r["status"] == "modified" for r in api["files"]) == 23, "File statuses changed")
    previous = BASE
    for row in api["commits"]:
        require(previous in row["parents"], "Commit chain discontinuity")
        previous = row["sha"]
    require(previous == HEAD, "Commit chain endpoint mismatch")
    old, before = inventory(data, BASE)
    new, after = inventory(data, HEAD)
    added = sorted({x["id"] for x in new["components"]} - {x["id"] for x in old["components"]})
    foundations = sorted({x["id"] for x in new["native_foundations"]} -
                         {x["id"] for x in old["native_foundations"]})
    require(len(added) == 13 and len(foundations) == 4, "Unexpected newly inventoried item count")
    workflow = data["snapshots/4540befa/.github/workflows/hia-native-migration.yml"]
    timeouts = list(map(int, re.findall(rb"^    timeout-minutes: ([0-9]+)$", workflow, re.M)))
    require(len(timeouts) == 89 and set(timeouts) == {20}, "Current workflow job timeout differs")
    lock = (ROOT / "retained-cargo-lock.toml").read_bytes()
    lock_identity = json.loads((ROOT / "retained-lock.identity.json").read_text())
    require((len(lock), sha(lock), blob(lock)) ==
            (lock_identity["bytes"], lock_identity["sha256"], lock_identity["git_blob"]), "Lock identity differs")
    require([p["version"] for p in tomllib.loads(lock.decode())["package"] if p["name"] == "serde_json"] == ["1.0.149"],
            "Observed HIA lock version differs")
    ci = json.loads((ROOT / "ci-observation.json").read_text())
    selected = [x["response"] for x in ci["selected_runs"]]
    require(len(selected) == 2 and all(x["head_sha"] == HEAD for x in selected), "Wrong fixed-head CI metadata")
    result = {"schema": "trnm-hia-delta-independent-review-v1", "result": "PASS",
              "scope": "Immutable source, inventory and interval-bound checks only; native HIA tests not executed by this auditor.",
              "base": BASE, "head": HEAD, "commits": 34, "changed_files": 111,
              "verified_snapshot_files": len(rec), "verified_snapshot_bytes": sum(len(x) for x in data.values()),
              "before": before, "after": after, "new_component_ids": added,
              "new_foundation_ids": foundations, "changed_production_rust_paths": [],
              "workflow_job_timeout_minutes": sorted(set(timeouts)), "workflow_jobs_with_timeout": len(timeouts),
              "retained_serde_json": "1.0.149", "evalue_arithmetic_bound": arithmetic_bound(data),
              "ci_observed_at_utc": ci["observed_at_utc"],
              "ci_selected_runs": [{k: x[k] for k in ("id", "head_sha", "event", "status", "conclusion", "html_url")}
                                   for x in selected]}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
