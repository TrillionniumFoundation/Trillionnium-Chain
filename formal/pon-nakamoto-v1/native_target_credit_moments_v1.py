"""Exact inclusive-target credit moments under a stipulated fresh-ticket law.

This is a bounded mathematical component, not a miner, verifier, block builder,
network client, resource meter or consensus qualification reader. The source
pins identify three reviewed files only. They do not authenticate the fresh
conditional law, a loaded binary, actual work costs, or all runtime entry points.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from typing import Any

SCHEMA = "pon-native-target-credit-moments-v1"
SOURCE_COMMIT = "017149cc83a910426d39eda5f1e63e515c7e8e2f"
SOURCE_PINS = {
    "config/pon/devnet-v1.json":
        "4491b96ead11a020e8d71f27713368b65e663eef5cfc6fd0800a166b0c2a20d4",
    "trillionnium/crates/trnm-pon-node/src/consensus.rs":
        "dbbd44790428ae0aff32d7305e062a6fc09ca0add0e3c4c077deefd8bfec760d",
    "formal/pon-nakamoto-v1/native_consensus_reference_v1.py":
        "eddea7293209cc018f10131b0ec1aa29cfbe2bc44a5cb0992a7a76ffcce0ebdb",
}
MAX_SOURCE_BYTES = 128 * 1024
MAX_MOMENT_BITS = 32_768
NATIVE_BITS = 256


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def fraction_json(value: Fraction) -> dict[str, int]:
    return {"numerator": value.numerator, "denominator": value.denominator}


@dataclass(frozen=True)
class TicketProfile:
    """Declared arithmetic domain; smaller bit widths are finite controls only."""

    bits: int
    pow_limit: int

    def __post_init__(self) -> None:
        require(type(self.bits) is int and 4 <= self.bits <= NATIVE_BITS,
                "ticket bits outside finite arithmetic profile")
        require(type(self.pow_limit) is int
                and 1 <= self.pow_limit < (1 << self.bits),
                "pow limit outside ticket domain")

    @property
    def cardinality(self) -> int:
        return 1 << self.bits

    def law(self, target: int) -> CreditLaw:
        return CreditLaw(self, target)


@dataclass(frozen=True)
class CreditLaw:
    """One declared Bernoulli law; no observation of an actual hash oracle."""

    profile: TicketProfile
    target: int

    def __post_init__(self) -> None:
        require(type(self.profile) is TicketProfile, "explicit ticket profile")
        require(type(self.target) is int
                and 1 <= self.target <= self.profile.pow_limit,
                "target outside selected nonzero profile")

    @property
    def winners(self) -> int:
        return self.target + 1

    @property
    def credit(self) -> int:
        return self.profile.cardinality // self.winners

    @property
    def probability(self) -> Fraction:
        return Fraction(self.winners, self.profile.cardinality)

    @property
    def mean(self) -> Fraction:
        return self.probability * self.credit

    @property
    def variance(self) -> Fraction:
        p = self.probability
        return p * (1 - p) * self.credit ** 2

    @property
    def rounding_remainder(self) -> int:
        return self.profile.cardinality - self.credit * self.winners

    def moment(self, z: Fraction) -> Fraction:
        """E[z**X]; refuse expensive materialization, including huge native W.

        The theorem remains symbolic outside this finite evaluator's bound.
        A refusal here changes no native target, credit or work rule.
        """
        require(type(z) is Fraction and z > 0, "positive exact rational tilt")
        if z == 1:
            return Fraction(1)
        width = max(z.numerator.bit_length(), z.denominator.bit_length())
        require(width * self.credit + 2 * self.profile.bits <= MAX_MOMENT_BITS,
                "finite moment materialization bound")
        return 1 - self.probability + self.probability * z ** self.credit

    def summary(self) -> dict[str, Any]:
        return {
            "target_hex": format(self.target, f"0{(self.profile.bits + 3) // 4}x"),
            "ticket_bits": self.profile.bits,
            "inclusive_winning_tickets": self.winners,
            "required_credit": self.credit,
            "probability": fraction_json(self.probability),
            "mean_credit_per_declared_attempt": fraction_json(self.mean),
            "conditional_variance": fraction_json(self.variance),
            "division_remainder": self.rounding_remainder,
        }


def half_limit_profile(bits: int = NATIVE_BITS) -> TicketProfile:
    require(type(bits) is int and 4 <= bits <= NATIVE_BITS, "ticket bit domain")
    return TicketProfile(bits, (1 << (bits - 1)) - 1)


def half_limit_minimum_mean(profile: TicketProfile) -> Fraction:
    """Exact minimum on the arithmetic target domain, for powers of two >= 16.

    This does not assert that its equality case is reachable by native DAA.
    See the elementary proof in CREDIT_CALIBRATION_DISTORTION_V1.md.
    """
    require(type(profile) is TicketProfile
            and profile.pow_limit == (profile.cardinality // 2) - 1,
            "minimum theorem requires the declared half-limit profile")
    q = profile.cardinality
    return Fraction(2 * (q // 3 + 1), q)


def normalizer_product(laws: tuple[CreditLaw, ...], z: Fraction) -> Fraction:
    """Predictable exponential normalizer, if the caller's laws are predictable."""
    require(type(laws) is tuple and len(laws) <= 16, "finite path bound")
    require(type(z) is Fraction and z > 0, "positive exact rational tilt")
    result = Fraction(1)
    for law in laws:
        require(type(law) is CreditLaw, "explicit conditional credit law")
        result *= law.moment(z)
        require(max(result.numerator.bit_length(), result.denominator.bit_length())
                <= MAX_MOMENT_BITS, "finite path materialization bound")
    return result


def inspect_source(root: Path) -> tuple[TicketProfile, dict[str, Any]]:
    """Read bounded local files against fixed selected-source SHA-256 pins."""
    snapshots: dict[str, bytes] = {}
    rows = []
    for relative, expected in SOURCE_PINS.items():
        path = root / relative
        require(path.is_file() and not path.is_symlink(), "regular pinned source")
        with path.open("rb") as stream:
            content = stream.read(MAX_SOURCE_BYTES + 1)
        require(len(content) <= MAX_SOURCE_BYTES, "pinned source size bound")
        observed = hashlib.sha256(content).hexdigest()
        require(observed == expected, "reviewed source pin changed: " + relative)
        snapshots[relative] = content
        rows.append({"path": relative, "bytes": len(content), "sha256": observed})

    config = json.loads(snapshots["config/pon/devnet-v1.json"])
    require(config["work_profile"] == "pon-matmul-transcript-64-v1",
            "reviewed work profile")
    require(config["not_mainnet"] is True and config["production_activation"] is False,
            "development qualification boundary")
    require(config["confirmation_depth"] == 6
            and config["confirmation_work_multiplier"] == 6,
            "reviewed confirmation configuration")
    profile = TicketProfile(NATIVE_BITS, int(config["pow_limit_hex"], 16))
    require(profile == half_limit_profile(), "reviewed native target limit")
    require(int(config["initial_target_hex"], 16) == profile.pow_limit,
            "reviewed initial target")

    # A second bounded read detects ordinary changes; it is not an atomic
    # snapshot or a guarantee against a privileged concurrent writer.
    for relative, before in snapshots.items():
        path = root / relative
        require(path.is_file() and not path.is_symlink(), "regular source recheck")
        with path.open("rb") as stream:
            after = stream.read(MAX_SOURCE_BYTES + 1)
        require(after == before, "selected source changed during observation")

    return profile, {
        "reviewed_source_commit": SOURCE_COMMIT,
        "scope": "three-listed-files-only-not-build-or-runtime-closure",
        "files": rows,
        "source_identity_authenticated": False,
        "atomic_snapshot_against_privileged_writer": False,
    }


def report(root: Path) -> dict[str, Any]:
    profile, observed = inspect_source(root)
    q = profile.cardinality
    minimum = half_limit_minimum_mean(profile)
    initial = profile.law(profile.pow_limit)
    # These are predeclared arithmetic controls, not a legal retarget trajectory.
    divisors = (2, 3, 4, 5, 7, 8, 16, 31, 64)
    cases = []
    for divisor in divisors:
        law = profile.law(q // divisor - 1)
        row = law.summary()
        row["declared_divisor"] = divisor
        row["tilt_three_halves_moment"] = fraction_json(law.moment(Fraction(3, 2)))
        cases.append(row)

    require(initial.credit == 2 and initial.probability == Fraction(1, 2)
            and initial.mean == 1, "initial arithmetic control")
    require(minimum == Fraction(2, 3) + Fraction(4, 3 * q),
            "native power-of-two remainder control")

    return {
        "schema": SCHEMA,
        "status": "CONDITIONAL_MATHEMATICS_ONLY",
        "qualification": "HOLD_NO_GO",
        "selected_source": observed,
        "premise": "every counted attempt has a fresh conditionally uniform ticket; "
                   "target and admission chosen before that ticket",
        "native_initial": initial.summary(),
        "arithmetic_domain_minimum_mean": fraction_json(minimum),
        "maximum_mean": fraction_json(Fraction(1)),
        "finite_evaluator_maximum_result_bits": MAX_MOMENT_BITS,
        "arithmetic_controls": cases,
        "qualifications": {
            "fresh_ticket_premise_established_for_w1": False,
            "all_algorithm_w1_cost_bound": False,
            "quantum_cost_qualified": False,
            "actual_source_binary_executed": False,
            "legal_native_daa_trajectory_verified": False,
            "honest_physical_time_progress_qualified": False,
            "native_consensus_qualified": False,
            "model_improvement_established": False,
            "production_activation": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path,
                        default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    try:
        result = report(args.source_root)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"schema": SCHEMA, "status": "REJECTED_OR_UNAVAILABLE",
                          "qualification": "HOLD_NO_GO", "error": str(error)},
                         sort_keys=True))
        return 1
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
