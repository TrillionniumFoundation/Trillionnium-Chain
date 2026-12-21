#!/usr/bin/env python3
"""Check frozen artifact bytes and necessary capacity cuts; never run network or Chain code."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

EXPECTED = {
    "cloud_capacity_scale_v1_original.py": "058fb75fb5f1895cc95c919b5e0cdf6e53b49c987dea8f0cfd0ead225eb974fa",
    "capacity_inputs.json": "10401fcd8ddbdd8fcb22b6b623f5337cd114ef56b25381f2a303d1233f3fdd81",
    "capacity_results.json": "79ac19c80f3724aa5b3d7db4b4c201a8924a676eb0ca9da2f2190cba8efd7426",
}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    material = {}
    identities = []
    for name, expected in EXPECTED.items():
        data = (args.directory / name).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected:
            raise ValueError(f"frozen source mismatch: {name}")
        material[name] = data
        identities.append({"file": name, "bytes": len(data), "sha256": actual})
    inputs = json.loads(material["capacity_inputs.json"])
    result = json.loads(material["capacity_results.json"])
    assert result["schema"] == "trnm-normal-cell-capacity-scale-v1"
    assert result["native_chain_execution"] is False
    assert result["network_transfer_benchmark"] is False
    assert result["source_sha256"] == EXPECTED["cloud_capacity_scale_v1_original.py"]
    assert result["input_sha256"] == EXPECTED["capacity_inputs.json"]
    assert result["cases"] == len(inputs) == len(result["rows"]) == 12
    checks = []
    for item, row in zip(inputs, result["rows"], strict=True):
        objects = item["objects"]
        rates = item["provider_rates"]
        groups = item["group_residual_rates"]
        receiver = item["receiver_mib_s"]
        assert len(rates) == 64 and len(groups) == 8 and receiver > 0
        assert all(isinstance(x, int) and x > 0 for x in rates + groups)
        assert [o["id"] for o in objects] == list(range(len(objects)))
        assert item["scenario"] == row["scenario"]
        assert len(objects) == row["objects"]
        for o in objects:
            assert isinstance(o["missing_mib"], int) and o["missing_mib"] >= 0
            assert o["providers"] == sorted(set(o["providers"]))
            assert o["providers"] and all(isinstance(p, int) and 0 <= p < 64 for p in o["providers"])
        total = sum(o["missing_mib"] for o in objects)
        assert total == row["missing_mib"]
        cuts = {
            "receiver": Fraction(total, receiver),
            "aggregate_groups": Fraction(total, sum(groups)),
        }
        for provider, rate in enumerate(rates):
            demand = sum(o["missing_mib"] for o in objects if o["providers"] == [provider])
            if demand:
                cuts[f"exclusive_provider_{provider}"] = Fraction(demand, rate)
        for group, rate in enumerate(groups):
            demand = sum(o["missing_mib"] for o in objects if all(p // 8 == group for p in o["providers"]))
            if demand:
                cuts[f"exclusive_group_{group}"] = Fraction(demand, rate)
        lower = max(cuts.values())
        duration = Fraction(str(row["ideal_fluid_seconds"]))
        tolerance = Fraction(1, 10**10) * max(Fraction(1), abs(duration))
        assert abs(duration - lower) <= tolerance
        original_limit = Fraction(str(row["acceptance_tolerance_mib"]))
        for field in ("maximum_equality_residual_mib", "maximum_capacity_residual_mib", "maximum_nonnegative_residual_mib"):
            assert 0 <= Fraction(str(row[field])) <= original_limit
        checks.append({
            "scenario": item["scenario"],
            "objects": len(objects),
            "missing_mib": total,
            "reported_ideal_fluid_seconds": row["ideal_fluid_seconds"],
            "independent_necessary_lower_bound_fraction": str(lower),
            "active_necessary_cuts": [name for name, value in cuts.items() if value == lower],
            "reported_time_matches_lower_bound_in_tolerance": True,
            "missing_bytes_already_exceed_current_16_gib_release_profile": total > 16 * 1024,
        })
    receipt = {
        "schema": "trnm-frozen-capacity-artifact-check-v1",
        "scope": "Original byte identities, input structure, independently computed necessary cuts, and reported residual fields.",
        "independent_primal_allocation_verification": False,
        "limitation": "The saved result has no full allocation witness. Numerical optimality is conditional on the original solver's feasibility checks; rerun the frozen solver for a new allocation.",
        "native_or_network_execution": False,
        "original_cloud_execution_repeated": False,
        "frozen_artifacts": identities,
        "checked_cases": len(checks),
        "checks": checks,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2)
        handle.write("\n")
    print(json.dumps({"status": "PASS_FROZEN_HASHES_AND_NECESSARY_CUTS", "cases": len(checks), "independent_primal_verification": False, "output": str(args.output)}))

if __name__ == "__main__":
    main()
