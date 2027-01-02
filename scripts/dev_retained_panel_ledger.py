#!/usr/bin/env python3
"""Actual local retained-panel execution joined to a conditional evidence ledger.

The reviewed native ELF and same-UID host are trusted. External complete-cost
envelopes remain supplied assumptions, never authenticated physical meters.
This file issues no Evaluation grant, useful-work permission or settlement.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from fractions import Fraction
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import stat
import sys
import time

from dev_clustered_usefulness import (
    MAX_CLUSTERS, Interval, LocalEvidenceLedger, Measurement, MixtureEvidenceLedger, MixtureTerms,
    STRATIFIED_SCHEMA, StratifiedEvidenceLedger, StratifiedTerms,
    Terms, canonical, checked_strata, pair, pin, require, unpair,
)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts/ci"))
from ci_observation import run as owned_run

PROFILE = "trnm-local-native-panel-cluster-join-v1"
MIXTURE_PROFILE = "trnm-local-native-panel-cluster-join-v2"
STRATIFIED_PROFILE = "trnm-local-native-panel-cluster-join-v3"
STRATIFIED_RISK_SCHEMA = "trnm-local-native-panel-stratified-risk-namespace-v1"
STRATIFIED_ALLOCATION_SCHEMA = "trnm-local-declared-stratified-risk-allocation-v1"
STRATIFIED_ENROLLMENT = "trnm-local-native-panel-stratified-enrollment-v1"
PROSPECTIVE_PROFILE = "trnm-local-native-panel-q24-prospective-join-v1"
RISK_SCHEMA = "trnm-local-native-panel-mixture-risk-namespace-v1"
ALLOCATION_SCHEMA = "trnm-local-declared-risk-allocation-v1"
LOSS_RULE = "future-error-with-candidate-max-loss-on-retention-failure-v1"
COST_RULE = "candidate-charged-complete-pipeline-including-joint-evaluation-v1"
MAX_BYTES = 2_097_152
MAX_EXTERNAL_INTEGER = 10**12
MAX_EXTERNAL_HEX_DIGITS = len(format(MAX_EXTERNAL_INTEGER, "x"))
SOURCES = ("scripts/dev_retained_panel_ledger.py", "scripts/dev_clustered_usefulness.py",
           "scripts/ci/ci_observation.py", "formal/pon-nakamoto-v1/bounded_process.py")
PROSPECTIVE_SOURCES = ("scripts/dev_q24_retained_pair.py",
                       "scripts/dev_native_head_cluster_review.py",
                       "scripts/dev_native_head_evaluation.py", "scripts/dev_owned_evaluation.py")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def wire(value):
    return canonical(value).encode()


def identity(value):
    return digest(wire(value))


def strict_json(raw):
    def unique(items):
        result = {}
        for key, value in items:
            require(key not in result, "JOIN_DUPLICATE_KEY")
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError("JOIN_NONFINITE")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)


def stamp(value):
    # Reading may update atime; identity and content-change fields must stay fixed.
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink, value.st_uid,
            value.st_gid, value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def read(path, limit=MAX_BYTES):
    require(path.is_absolute() and path.resolve(strict=True) == path, "JOIN_CANONICAL_PATH")
    # Reject nonregular input through its actual descriptor without waiting for
    # a FIFO writer before fstat can enforce the existing file-type boundary.
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
                "JOIN_REGULAR_BOUNDED_FILE")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        require(stamp(before) == stamp(after) and len(raw) == before.st_size, "JOIN_FILE_CHANGED")
        return raw


def file_digest(path):
    require(path.is_absolute() and path.resolve(strict=True) == path, "JOIN_CANONICAL_BINARY")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 < before.st_size <= 512 * 1024 * 1024, "JOIN_BINARY_FILE")
        require(stream.read(4) == b"\x7fELF", "JOIN_NATIVE_ELF_REQUIRED")
        stream.seek(0)
        h = hashlib.sha256()
        # The admission stat fixes the entire hashing budget. A concurrent
        # append must not let this loop chase a growing file indefinitely.
        remaining = before.st_size
        while remaining:
            block = stream.read(min(1024 * 1024, remaining))
            require(block, "JOIN_BINARY_CHANGED")
            h.update(block)
            remaining -= len(block)
        require(stamp(os.fstat(stream.fileno())) == stamp(before), "JOIN_BINARY_CHANGED")
        return h.hexdigest()


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save(path, value):
    raw = wire(value)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)


def source_pins(*, prospective=False):
    names = SOURCES + (PROSPECTIVE_SOURCES if prospective else ())
    return {name: digest(read(ROOT / name)) for name in names}


def external_fraction(value, *, code="JOIN_RATIONAL"):
    """Admit one bounded canonical external pair before arbitrary-int parsing.

    Internal persisted capital uses the original unrestricted exact encoding.
    External terms/costs must instead have exactly two reduced signed-hex
    fields whose individual integers satisfy the existing 10**12 input cap.
    Bounding only the reduced Fraction would admit enormous cancelling inputs.
    """
    require(type(value) is list and len(value) == 2
            and all(type(part) is str for part in value), code + "_PAIR")
    numerator, denominator = value
    require(0 < len(numerator) <= MAX_EXTERNAL_HEX_DIGITS + 1
            and 0 < len(denominator) <= MAX_EXTERNAL_HEX_DIGITS,
            code + "_BOUND")
    require(re.fullmatch(r"-?(?:0|[1-9a-f][0-9a-f]*)", numerator) is not None
            and re.fullmatch(r"[1-9a-f][0-9a-f]*", denominator) is not None,
            code + "_ENCODING")
    n, d = int(numerator, 16), int(denominator, 16)
    require(abs(n) <= MAX_EXTERNAL_INTEGER and d <= MAX_EXTERNAL_INTEGER,
            code + "_BOUND")
    result = Fraction(n, d)
    require(value == pair(result), code + "_CANONICAL")
    return result


def checked_allocation(value):
    """Bind an explicit local allocation; a digest does not grant global risk."""
    require(type(value) is dict and set(value) == {
        "schema", "declared_owner_scope_sha256", "allocation_id_sha256", "alpha"
    } and value["schema"] == ALLOCATION_SCHEMA, "JOIN_RISK_ALLOCATION_FIELDS")
    pin(value["declared_owner_scope_sha256"])
    pin(value["allocation_id_sha256"])
    alpha = external_fraction(value["alpha"], code="JOIN_RISK_ALPHA")
    require(0 < alpha <= Fraction(1, 20) and value["alpha"] == pair(alpha),
            "JOIN_RISK_ALPHA")
    return alpha


def mixture_namespace(root):
    """Open only a complete original namespace, never initialize or migrate it."""
    require(root.is_absolute() and root.resolve(strict=True) == root
            and root.stat().st_mode & 0o077 == 0, "JOIN_RISK_PRIVATE_ROOT")
    raw = read(root / "RISK_NAMESPACE.json")
    value = strict_json(raw)
    require(wire(value) == raw and set(value) == {
        "schema", "profile", "root", "ledger", "allocation"
    } and value["schema"] == RISK_SCHEMA and value["profile"] == MIXTURE_PROFILE
        and value["root"] == str(root) and value["ledger"] == str(root / "ledger.sqlite3"),
        "JOIN_RISK_NAMESPACE_BINDING")
    alpha = checked_allocation(value["allocation"])
    ready = strict_json(read(root / "READY.json"))
    require(ready == {"schema": RISK_SCHEMA + "/ready", "namespace_sha256": digest(raw)},
            "JOIN_RISK_NAMESPACE_INCOMPLETE")
    ledger_path = root / "ledger.sqlite3"
    metadata = ledger_path.lstat()
    require(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1
            and ledger_path.resolve(strict=True) == ledger_path, "JOIN_RISK_LEDGER_FILE")
    ledger = MixtureEvidenceLedger(ledger_path)
    try:
        require(ledger.budget_observation()["total_alpha"] == pair(alpha), "JOIN_RISK_LEDGER_ALPHA")
    finally:
        ledger.close()
    return dict(root=str(root), ledger=str(ledger_path), namespace_sha256=digest(raw),
                allocation_sha256=identity(value["allocation"]), alpha=pair(alpha),
                allocation_authenticity_verified=False, global_risk_owner_verified=False)


def create_mixture_namespace(root, allocation):
    """Create exactly one fresh V2 ledger with an explicit separately allocated alpha.

    This local owner cannot authenticate the declaration, prevent copies of an
    entire host, or account for V1/other-host trials outside the supplied scope.
    An incomplete creation stays consumed; there is no reset or repair path.
    """
    alpha = checked_allocation(allocation)
    require(root.is_absolute() and root.parent.resolve(strict=True) == root.parent,
            "JOIN_RISK_ROOT")
    root.mkdir(mode=0o700)
    sync_dir(root.parent)
    contract = dict(schema=RISK_SCHEMA, profile=MIXTURE_PROFILE, root=str(root),
                    ledger=str(root / "ledger.sqlite3"), allocation=allocation)
    save(root / "RISK_NAMESPACE.json", contract)
    MixtureEvidenceLedger.create(root / "ledger.sqlite3", alpha).close()
    save(root / "READY.json", dict(schema=RISK_SCHEMA + "/ready", namespace_sha256=identity(contract)))
    return mixture_namespace(root)


def open_join_ledger(manifest):
    profile = manifest["profile"]
    if profile == PROFILE:
        require("risk_namespace" not in manifest, "JOIN_V1_RISK_NAMESPACE")
        return LocalEvidenceLedger(Path(manifest["ledger"]))
    if profile == STRATIFIED_PROFILE:
        require("risk_namespace" in manifest, "JOIN_PROFILE")
        binding = stratified_namespace(Path(manifest["risk_namespace"]["root"]))
        require(binding == manifest["risk_namespace"] and manifest["ledger"] == binding["ledger"],
                "JOIN_RISK_MANIFEST_BINDING")
        return StratifiedEvidenceLedger(Path(binding["ledger"]))
    require(profile in (MIXTURE_PROFILE, PROSPECTIVE_PROFILE)
            and "risk_namespace" in manifest, "JOIN_PROFILE")
    binding = mixture_namespace(Path(manifest["risk_namespace"]["root"]))
    require(binding == manifest["risk_namespace"] and manifest["ledger"] == binding["ledger"],
            "JOIN_RISK_MANIFEST_BINDING")
    return MixtureEvidenceLedger(Path(binding["ledger"]))


def checked_stratified_allocation(value, root):
    """A separately declared V3 allocation, never proof of a global owner."""
    require(type(value) is dict and set(value) == {
        "schema", "declared_owner_scope_sha256", "allocation_id_sha256",
        "alpha", "backend", "namespace"
    } and value["schema"] == STRATIFIED_ALLOCATION_SCHEMA,
            "JOIN_STRATIFIED_ALLOCATION_FIELDS")
    require(value["backend"] == STRATIFIED_SCHEMA
            and type(value["namespace"]) is str and value["namespace"] == str(root),
            "JOIN_STRATIFIED_ALLOCATION_BINDING")
    return checked_allocation(dict(
        schema=ALLOCATION_SCHEMA,
        declared_owner_scope_sha256=value["declared_owner_scope_sha256"],
        allocation_id_sha256=value["allocation_id_sha256"], alpha=value["alpha"]))


def stratified_namespace(root):
    """Reopen one original V3 ledger; V1/V2 are never migrated or imported."""
    require(root.is_absolute() and root.resolve(strict=True) == root
            and root.stat().st_mode & 0o077 == 0, "JOIN_RISK_PRIVATE_ROOT")
    raw = read(root / "RISK_NAMESPACE.json")
    value = strict_json(raw)
    require(wire(value) == raw and set(value) == {
        "schema", "profile", "root", "ledger", "allocation"
    } and value["schema"] == STRATIFIED_RISK_SCHEMA
        and value["profile"] == STRATIFIED_PROFILE
        and value["root"] == str(root) and value["ledger"] == str(root / "ledger.sqlite3"),
        "JOIN_STRATIFIED_NAMESPACE_BINDING")
    alpha = checked_stratified_allocation(value["allocation"], root)
    ready = strict_json(read(root / "READY.json"))
    require(ready == {"schema": STRATIFIED_RISK_SCHEMA + "/ready",
                      "namespace_sha256": digest(raw)}, "JOIN_RISK_NAMESPACE_INCOMPLETE")
    ledger_path = root / "ledger.sqlite3"
    metadata = ledger_path.lstat()
    require(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1
            and ledger_path.resolve(strict=True) == ledger_path, "JOIN_RISK_LEDGER_FILE")
    ledger = StratifiedEvidenceLedger(ledger_path)
    try:
        require(ledger.budget_observation()["total_alpha"] == pair(alpha), "JOIN_RISK_LEDGER_ALPHA")
    finally:
        ledger.close()
    return dict(root=str(root), ledger=str(ledger_path), namespace_sha256=digest(raw),
                allocation_sha256=identity(value["allocation"]), alpha=pair(alpha),
                backend=STRATIFIED_SCHEMA, allocation_authenticity_verified=False,
                global_risk_owner_verified=False)


def create_stratified_namespace(root, allocation):
    """Create a fresh, separately allocated V3 namespace with no reset path.

    The backend/path binding prevents accidentally reusing an unchanged local
    declaration. Re-declaration, complete-host copies and other risk owners
    remain outside this local controller's authority.
    """
    require(root.is_absolute() and root.parent.resolve(strict=True) == root.parent,
            "JOIN_RISK_ROOT")
    alpha = checked_stratified_allocation(allocation, root)
    root.mkdir(mode=0o700)
    sync_dir(root.parent)
    contract = dict(schema=STRATIFIED_RISK_SCHEMA, profile=STRATIFIED_PROFILE,
                    root=str(root), ledger=str(root / "ledger.sqlite3"), allocation=allocation)
    save(root / "RISK_NAMESPACE.json", contract)
    StratifiedEvidenceLedger.create(root / "ledger.sqlite3", alpha).close()
    save(root / "READY.json", dict(schema=STRATIFIED_RISK_SCHEMA + "/ready",
                                   namespace_sha256=identity(contract)))
    return stratified_namespace(root)


def make_stratified_enrollment(spec, risk_namespace_sha256, strata, stratum, member_ids):
    """Freeze the whole roster and this complete cluster before native outcomes.

    Source/category digests are declarations. They do not authenticate operators,
    independence or a global exposure guard.
    """
    checked_spec(spec)
    pin(risk_namespace_sha256)
    checked_strata(strata)
    require(type(stratum) is tuple and len(stratum) == 2 and stratum in strata,
            "JOIN_STRATIFIED_STRATUM")
    require(len(strata) * spec["minimum_clusters"] <= spec["maximum_clusters"],
            "STRATUM_INSUFFICIENT_TOTAL_CAPACITY")
    require(type(member_ids) is tuple and len(member_ids) == len(spec["members"]),
            "JOIN_STRATIFIED_MEMBERS")
    for member in member_ids:
        pin(member)
    require(len(set(member_ids)) == len(member_ids)
            and len({row["root"] for row in spec["members"]}) == len(member_ids),
            "JOIN_STRATIFIED_DUPLICATE_MEMBER")
    return dict(schema=STRATIFIED_ENROLLMENT, risk_namespace_sha256=risk_namespace_sha256,
                spec=strict_json(wire(spec)), strata=[list(item) for item in strata],
                stratum=list(stratum),
                members=[dict(root=row["root"], member_sha256=member)
                         for row, member in zip(spec["members"], member_ids, strict=True)],
                source_category_authenticity_verified=False,
                global_provenance_exposure_guard=False, global_risk_owner_verified=False,
                evaluation_permission_issued=False, useful_work_authorized=False,
                settlement_authorized=False)


def checked_stratified_enrollment(raw, expected_sha256, spec, risk_namespace_sha256):
    pin(expected_sha256)
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES
            and digest(raw) == expected_sha256, "JOIN_STRATIFIED_ENROLLMENT_PIN")
    value = strict_json(raw)
    require(type(value) is dict and value.get("schema") == STRATIFIED_ENROLLMENT
            and wire(value) == raw, "JOIN_STRATIFIED_ENROLLMENT_CANONICAL")
    require(type(value.get("strata")) is list
            and all(type(item) is list and len(item) == 2 for item in value["strata"])
            and type(value.get("stratum")) is list and len(value["stratum"]) == 2,
            "JOIN_STRATIFIED_ROSTER")
    require(type(value.get("members")) is list
            and all(type(row) is dict and set(row) == {"root", "member_sha256"}
                    for row in value["members"]), "JOIN_STRATIFIED_MEMBERS")
    expected = make_stratified_enrollment(
        spec, risk_namespace_sha256, tuple(tuple(item) for item in value["strata"]),
        tuple(value["stratum"]), tuple(row["member_sha256"] for row in value["members"]))
    require(wire(value) == wire(expected), "JOIN_STRATIFIED_ENROLLMENT_CHANGED")
    return expected


def match_stratified_descriptor(descriptor, member):
    require(descriptor["root"] == member["root"]
            and descriptor["member_sha256"] == member["member_sha256"],
            "JOIN_STRATIFIED_MEMBER_CHANGED")


def hash_array(value):
    require(type(value) is list and len(value) == 32
            and all(type(x) is int and 0 <= x <= 255 for x in value), "JOIN_HASH_BYTES")
    return bytes(value).hex()


def commitment_id(value):
    require(set(value) == {"profile", "owner_id", "context_sha256", "hidden_labels_commitment"}
            and value["profile"] == "trnm-hepta-head-retained-panel-owner-v1", "JOIN_PANEL_COMMITMENT")
    for key in ("owner_id", "context_sha256", "hidden_labels_commitment"):
        hash_array(value[key])
    # Trial/cluster IDs deliberately do not let one panel acquire a new identity.
    return identity({"profile": PROFILE + "/member", "commitment": value})


def interval(value, cap):
    require(type(value) is list and len(value) == 2, "JOIN_COST_INTERVAL")
    result = Interval(external_fraction(value[0]), external_fraction(value[1]))
    result.checked(cap)
    return result


def resources():
    me, children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(self_user_seconds=me.ru_utime, self_system_seconds=me.ru_stime,
                waited_child_user_seconds=children.ru_utime, waited_child_system_seconds=children.ru_stime)


def observed_cpu_lower(receipt):
    """Conservative microsecond lower bound on this nonoverlapping command span.

    Keep raw float observations. Expand each endpoint by four binary64 ULPs
    before exact subtraction, then round down and subtract four microseconds.
    This accommodates the timeval-to-float conversion; it is not a whole-cost
    or independent meter attestation. Self and waited-child counters are disjoint.
    """
    r = receipt["resource_observations"]
    total = Fraction(0)
    for key, before in r["before"].items():
        after = r["after"][key]
        require(all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 10**9
                    for v in (before, after)), "JOIN_RUSAGE_RANGE")
        lo, hi = float(after), float(before)
        for _ in range(4):
            lo, hi = math.nextafter(lo, -math.inf), math.nextafter(hi, math.inf)
        total += max(Fraction(0), Fraction(lo) - Fraction(hi))
    micros = total * 1_000_000
    return Fraction(max(0, micros.numerator // micros.denominator - 4), 1_000_000)


def command(binary, root, verb, output):
    """Run the actual fixed native route; a caller cannot supply an output blob."""
    before = resources()
    argv = [str(binary), verb, str(root)] + (["finish"] if verb == "panel-run" else [])
    result = owned_run(argv, output.with_suffix(".log"), timeout=60,
                       env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}, cwd=ROOT)
    fd = os.open(output.with_suffix(".log"), os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_dir(output.parent)
    raw = read(output.with_suffix(".log"))
    result.update(stdout_stderr_combined=True, output_sha256=digest(raw),
                  resource_observations={"before": before, "after": resources()},
                  complete_cost_authenticity_verified=False)
    # Keep raw rusage observations; the later conservative lower bound covers
    # only this measured span and never establishes complete physical cost.
    save(output.with_suffix(".json"), result)
    value = strict_json(raw) if result["exit_code"] == 0 else None
    return result, value


def describe(root, binary_pin):
    require(root.is_absolute() and root.resolve(strict=True) == root
            and root.stat().st_mode & 0o077 == 0, "JOIN_PRIVATE_TARGET_ROOT")
    paths = ["PANEL.json", "PROBE.json", "target/process-owner/OWNER.json",
             "inputs/worker.json", "inputs/pair.json", "inputs/parent.json", "inputs/candidate.json"]
    raw = {name: read(root / name) for name in paths}
    panel = strict_json(raw["PANEL.json"])
    owner = strict_json(raw["target/process-owner/OWNER.json"])
    require(owner["schema"] == "trnm-hepta-head-fixed-process-owner-v1"
            and hash_array(owner["native"]["sha256"]) == binary_pin, "JOIN_INSTALLED_NATIVE_POLICY")
    runtime = {key: owner[key] for key in ("adapter_sha256", "bridge_sha256", "limits")}
    runtime.update(native_sha256=binary_pin, python_sha256=hash_array(owner["python"]["sha256"]))
    systems = {arm: identity({"profile": PROFILE + "/system", "runtime": runtime,
                             "artifact_sha256": digest(raw["inputs/" + arm + ".json"])})
               for arm in ("parent", "candidate")}
    return dict(root=str(root), commitment=panel, member_sha256=commitment_id(panel),
                source_sha256={name: digest(value) for name, value in raw.items()}, systems=systems)


@contextmanager
def run_lock(root):
    path = root / "LOCK"
    fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        m = os.fstat(fd)
        require(stat.S_ISREG(m.st_mode) and m.st_nlink == 1 and m.st_mode & 0o077 == 0,
                "JOIN_PRIVATE_LOCK")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError("JOIN_RUN_BUSY") from error
        yield
    finally:
        os.close(fd)


def crash(requested, at):
    if requested == at:
        os._exit(77)


def checked_spec(spec):
    """Reject malformed external specifications before reads or dispatch."""
    require(type(spec) is dict and set(spec) == {
        "cost_cap", "cost_weight", "net_margin", "minimum_clusters", "maximum_clusters",
        "sampling_rule_sha256", "complete_cost_rule_sha256", "members"
    }, "JOIN_SPEC_FIELDS")
    cap = external_fraction(spec["cost_cap"])
    cost_weight = external_fraction(spec["cost_weight"])
    net_margin = external_fraction(spec["net_margin"])
    require(cap > 0 and cost_weight >= 0 and 0 <= net_margin < 1 + cost_weight * cap,
            "CLUSTER_TERMS_DOMAIN")
    minimum, maximum = spec["minimum_clusters"], spec["maximum_clusters"]
    require(type(minimum) is int and type(maximum) is int
            and 1 <= minimum <= maximum <= MAX_CLUSTERS, "CLUSTER_COUNT_DOMAIN")
    pin(spec["sampling_rule_sha256"])
    pin(spec["complete_cost_rule_sha256"])
    require(type(spec["members"]) is list and 1 <= len(spec["members"]) <= 64,
            "JOIN_MEMBERS_OR_CAP")
    for row in spec["members"]:
        require(type(row) is dict and set(row) == {"root", "external_complete_cost_bounds"},
                "JOIN_MEMBER_FIELDS")
        require(type(row["root"]) is str and "\0" not in row["root"]
                and Path(row["root"]).is_absolute(), "JOIN_MEMBER_ROOT")
        costs = row["external_complete_cost_bounds"]
        if costs is not None:
            require(type(costs) is dict and set(costs) == {"parent", "candidate", "declared_source_sha256"},
                    "JOIN_COST_FIELDS")
            pin(costs["declared_source_sha256"])
            for arm in ("parent", "candidate"):
                interval(costs[arm], cap)
    return cap, cost_weight, net_margin


def enroll(ledger_path, run_root, binary, binary_pin, spec, stop_at=None, *, mixture_root=None,
           prospective_raw=None, prospective_sha256=None, stratified_root=None,
           stratified_raw=None, stratified_sha256=None):
    require(sys.platform == "linux", "JOIN_LINUX_NATIVE_REQUIRED")
    cap, cost_weight, net_margin = checked_spec(spec)
    require(not (mixture_root is not None and stratified_root is not None),
            "JOIN_RISK_BACKEND_CONFLICT")
    require((stratified_raw is None) == (stratified_sha256 is None)
            and (stratified_root is None) == (stratified_raw is None),
            "JOIN_STRATIFIED_PIN_REQUIRED")
    require(stratified_root is None or prospective_raw is None,
            "JOIN_PROSPECTIVE_BACKEND_CONFLICT")
    risk = (stratified_namespace(stratified_root) if stratified_root is not None
            else mixture_namespace(mixture_root) if mixture_root is not None else None)
    profile = (STRATIFIED_PROFILE if stratified_root is not None
               else MIXTURE_PROFILE if risk is not None else PROFILE)
    stratified = (checked_stratified_enrollment(
        stratified_raw, stratified_sha256, spec, risk["namespace_sha256"])
        if stratified_root is not None else None)
    require(risk is None or str(ledger_path) == risk["ledger"], "JOIN_RISK_LEDGER_PATH")
    prospective = None
    require((prospective_raw is None) == (prospective_sha256 is None), "JOIN_PROSPECTIVE_PIN_REQUIRED")
    if prospective_raw is not None:
        import dev_q24_retained_pair as q24
        require(risk is not None, "JOIN_PROSPECTIVE_MIXTURE_REQUIRED")
        prospective = q24.checked_enrollment(prospective_raw, prospective_sha256,
                                             spec, risk["namespace_sha256"])
        profile = PROSPECTIVE_PROFILE
    pin(binary_pin)
    require(file_digest(binary) == binary_pin, "JOIN_BINARY_PIN")
    require(run_root.is_absolute() and run_root.parent.resolve(strict=True) == run_root.parent,
            "JOIN_RUN_ROOT")
    require(ledger_path.resolve(strict=True) == ledger_path, "JOIN_LEDGER_PATH")
    run_root.mkdir(mode=0o700)
    save(run_root / "LOCK", {})
    sync_dir(run_root.parent)
    members = []
    # Validate all declared input bytes before even the first native status call.
    prepared = None
    if prospective is not None or stratified is not None:
        prepared = [describe(Path(row["root"]), binary_pin) for row in spec["members"]]
        if prospective is not None:
            for descriptor, expected in zip(prepared, prospective["members"], strict=True):
                q24.match_descriptor(descriptor, expected)
        else:
            for descriptor, expected in zip(prepared, stratified["members"], strict=True):
                match_stratified_descriptor(descriptor, expected)
    for i, row in enumerate(spec["members"]):
        descriptor = prepared[i] if prepared is not None else describe(Path(row["root"]), binary_pin)
        receipt, status = command(binary, Path(row["root"]), "panel-status", run_root / f"preflight-{i:02d}")
        require(receipt["exit_code"] == 0 and status["commitment"] == descriptor["commitment"]
                and status["phase"] == "ready" and status["revoked"] is False
                and status["historical_result_sha256"] is None, "JOIN_PANEL_NOT_FRESH")
        costs = row["external_complete_cost_bounds"]
        descriptor["external_complete_cost_bounds"] = costs
        members.append(descriptor)
    require(all(m["systems"] == members[0]["systems"] for m in members), "JOIN_MIXED_SYSTEMS")
    ids = tuple(m["member_sha256"] for m in members)
    require(len(set(ids)) == len(ids), "JOIN_DUPLICATE_PANEL")
    terms_type = (StratifiedTerms if stratified is not None
                  else MixtureTerms if risk is not None else Terms)
    terms = terms_type(members[0]["systems"]["parent"], members[0]["systems"]["candidate"],
                  pin(spec["sampling_rule_sha256"]),
                  identity(dict(profile=profile, loss=LOSS_RULE, allocation=COST_RULE,
                                unit="cpu_seconds", external_rule=pin(spec["complete_cost_rule_sha256"]))),
                  cost_weight=cost_weight, cost_cap=cap,
                  net_margin=net_margin,
                  minimum_clusters=spec["minimum_clusters"], maximum_clusters=spec["maximum_clusters"],
                  **({"strata": tuple(tuple(item) for item in stratified["strata"])}
                     if stratified is not None else {}))
    terms_wire = terms.wire()
    trial = identity(terms_wire)
    manifest = dict(profile=profile, ledger=str(ledger_path), run_root=str(run_root),
                    binary=str(binary), binary_sha256=binary_pin,
                    source_sha256=source_pins(prospective=prospective is not None),
                    terms=terms_wire, trial_sha256=trial, members=members,
                    cost_envelopes="caller-supplied conditional assumptions; not physical attestations",
                    evaluation_permission_issued=False, settlement_authorized=False)
    if risk is not None:
        manifest["risk_namespace"] = risk
    if prospective is not None:
        manifest["prospective_enrollment"] = prospective
        manifest["prospective_enrollment_sha256"] = prospective_sha256
    if stratified is not None:
        manifest["stratified_enrollment"] = stratified
        manifest["stratified_enrollment_sha256"] = stratified_sha256
    # Complete durable manifest precedes the atomic entire-membership commit.
    save(run_root / "MANIFEST.json", manifest)
    cluster = identity({"profile": profile + "/cluster", "manifest_sha256": identity(manifest),
                        "ordered_members": ids})
    ledger = open_join_ledger(manifest)
    try:
        require(ledger.reserve(terms) == trial, "JOIN_TRIAL_ID")
        ordinal = (ledger.commit_cluster(trial, cluster, ids, stratum=tuple(stratified["stratum"]))
                   if stratified is not None else ledger.commit_cluster(trial, cluster, ids))
        crash(stop_at, "after-enrollment")
        save(run_root / "ENROLLED.json", dict(trial_sha256=trial, cluster_sha256=cluster,
                                              ordinal=ordinal, manifest_sha256=identity(manifest)))
        return dict(profile=profile, trial_sha256=trial, cluster_sha256=cluster,
                    members=list(ids), budget=ledger.budget_observation())
    finally:
        ledger.close()


def counts_loss(counts):
    def checked(row):
        require(set(row) == {"neither", "parent_only", "candidate_only", "both"}
                and all(type(n) is int and 0 <= n <= 65536 for n in row.values())
                and 0 < sum(row.values()) <= 65536, "JOIN_PAIRED_COUNTS")
        return row
    future, retention = checked(counts["future"]), checked(counts["retention"])
    # Match the native grader's nonvacuous retention predicate exactly. A
    # panel where neither system succeeds cannot establish preserved success.
    preserved = retention["both"] > 0 and retention["parent_only"] == 0
    require(counts["old_parent_successes_preserved"] is preserved
            and counts["future_success_count_delta"] == future["candidate_only"] - future["parent_only"],
            "JOIN_COUNT_CONSISTENCY")
    n = sum(future.values())
    parent = Fraction(future["neither"] + future["candidate_only"], n)
    candidate = Fraction(future["neither"] + future["parent_only"], n) if preserved else Fraction(1)
    return Interval(parent, parent), Interval(candidate, candidate)


def measurement(manifest, member, actual, command_receipt, preflight_receipt):
    require(actual["status"] == "RETAINED_PANEL_UNQUALIFIED_OBSERVATION"
            and actual["m12_unsettled"] is True
            and actual["evaluation_source_permission"] is False
            and actual["independent_panel_administration"] is False, "JOIN_ACTUAL_SCOPE")
    observed = actual["observation"]
    require(observed["commitment"] == member["commitment"], "JOIN_ACTUAL_PANEL_CHANGED")
    process = observed["process"]
    require(process["schema"] == "trnm-hepta-head-live-owned-observation-v1"
            and hash_array(process["native_elf_sha256"]) == manifest["binary_sha256"]
            and type(process["cpu_ns"]) is int and process["cpu_ns"] >= 0, "JOIN_ACTUAL_PROCESS")
    if observed["outcome"] == "process_refusal":
        return None, "actual_process_refusal"
    require(observed["outcome"] == "declared_counts", "JOIN_ACTUAL_OUTCOME")
    parent_loss, candidate_loss = counts_loss(observed["counts"])
    costs = member["external_complete_cost_bounds"]
    if costs is None:
        return None, "complete_cost_envelope_missing"
    cap = unpair(manifest["terms"]["cost_cap"])
    pc, cc = interval(costs["parent"], cap), interval(costs["candidate"], cap)
    # Whole joint evaluation is charged to this candidate by the frozen rule.
    # This measured part is only a lower bound. It cannot create a missing cap.
    # Nested native CPU overlaps the outer waited-child measurement: take max,
    # not their sum. The prior metadata command is a disjoint charged span.
    observed_lower = (max(Fraction(process["cpu_ns"], 1_000_000_000),
                          observed_cpu_lower(command_receipt))
                      + observed_cpu_lower(preflight_receipt))
    if observed_lower > cc.upper:
        return None, "actual_owned_cpu_exceeds_supplied_complete_cost_upper"
    cc = Interval(max(cc.lower, observed_lower), cc.upper)
    return Measurement(member["member_sha256"], parent_loss, candidate_loss, pc, cc), None


class NativePanelJoin:
    """One local execution continuation, with no import/regrade/retry method."""
    def __init__(self, root):
        require(root.is_absolute() and root.resolve(strict=True) == root
                and root.stat().st_mode & 0o077 == 0, "JOIN_PRIVATE_RUN_ROOT")
        self.root = root
        raw = read(root / "MANIFEST.json")
        self.manifest = strict_json(raw)
        m = self.manifest
        require(wire(m) == raw and m["profile"] in (
            PROFILE, MIXTURE_PROFILE, PROSPECTIVE_PROFILE, STRATIFIED_PROFILE)
                and m["run_root"] == str(root),
                "JOIN_MANIFEST")
        prospective = m["profile"] == PROSPECTIVE_PROFILE
        require(m["source_sha256"] == source_pins(prospective=prospective), "JOIN_CONTROLLER_SOURCE_CHANGED")
        if prospective:
            import dev_q24_retained_pair as q24
            require("prospective_enrollment" in m and "prospective_enrollment_sha256" in m
                    and "risk_namespace" in m, "JOIN_PROSPECTIVE_MANIFEST")
            value = m["prospective_enrollment"]
            value = q24.checked_enrollment(wire(value), m["prospective_enrollment_sha256"],
                                           value["spec"], m["risk_namespace"]["namespace_sha256"])
            require(len(m["members"]) == len(value["members"]), "JOIN_PROSPECTIVE_MEMBERS")
            for actual, expected in zip(m["members"], value["members"], strict=True):
                q24.match_descriptor(actual, expected)
            require([dict(root=row["root"], external_complete_cost_bounds=row["external_complete_cost_bounds"])
                     for row in m["members"]] == value["spec"]["members"], "JOIN_PROSPECTIVE_COSTS")
        else:
            require("prospective_enrollment" not in m and "prospective_enrollment_sha256" not in m,
                    "JOIN_PROSPECTIVE_PROFILE_REQUIRED")
        self.stratum = None
        if m["profile"] == STRATIFIED_PROFILE:
            require("stratified_enrollment" in m and "stratified_enrollment_sha256" in m
                    and "risk_namespace" in m, "JOIN_STRATIFIED_MANIFEST")
            value = m["stratified_enrollment"]
            value = checked_stratified_enrollment(
                wire(value), m["stratified_enrollment_sha256"], value["spec"],
                m["risk_namespace"]["namespace_sha256"])
            require(len(m["members"]) == len(value["members"]), "JOIN_STRATIFIED_MEMBERS")
            for actual, expected in zip(m["members"], value["members"], strict=True):
                match_stratified_descriptor(actual, expected)
            require([dict(root=row["root"], external_complete_cost_bounds=row["external_complete_cost_bounds"])
                     for row in m["members"]] == value["spec"]["members"],
                    "JOIN_STRATIFIED_COSTS")
            require(m["terms"]["strata"] == value["strata"], "JOIN_STRATIFIED_TERMS_ROSTER")
            self.stratum = tuple(value["stratum"])
        else:
            require("stratified_enrollment" not in m and "stratified_enrollment_sha256" not in m,
                    "JOIN_STRATIFIED_PROFILE_REQUIRED")
        self.members = tuple(row["member_sha256"] for row in m["members"])
        require(all(commitment_id(row["commitment"]) == row["member_sha256"] for row in m["members"]),
                "JOIN_MEMBER_ID_CHANGED")
        self.trial = identity(m["terms"])
        require(self.trial == m["trial_sha256"], "JOIN_TRIAL_CHANGED")
        self.cluster = identity({"profile": m["profile"] + "/cluster", "manifest_sha256": identity(m),
                                 "ordered_members": self.members})
        self.ledger = open_join_ledger(m)

    def close(self):
        self.ledger.close()

    def enrollment(self):
        t = self.ledger.db.execute("SELECT * FROM trials WHERE id=?", (self.trial,)).fetchone()
        c = self.ledger.db.execute("SELECT * FROM clusters WHERE id=?", (self.cluster,)).fetchone()
        if t is None or c is None:
            return None
        require(t["terms"] == canonical(self.manifest["terms"]) and c["trial"] == self.trial
                and c["members"] == canonical(list(self.members)), "JOIN_LEDGER_BINDING")
        if self.stratum is not None:
            binding = self.ledger.db.execute(
                "SELECT trial,source,category FROM cluster_strata WHERE cluster=?",
                (self.cluster,)).fetchone()
            require(binding is not None and tuple(binding) == (self.trial, *self.stratum),
                    "JOIN_STRATIFIED_LEDGER_BINDING")
        return c

    def status(self):
        c = self.enrollment()
        return dict(profile=self.manifest["profile"], trial_sha256=self.trial, cluster_sha256=self.cluster,
                    enrollment_committed=c is not None,
                    cluster_state=c["state"] if c is not None else "not_enrolled",
                    run_intent_present=(self.root / "RUN_STARTED.json").exists(),
                    final_record_present=(self.root / "FINISHED.json").exists(),
                    retained_command_receipts=[strict_json(read(p)) for p in sorted(self.root.glob("member-??.json"))],
                    ledger=self.ledger.observation(self.trial) if c is not None else None,
                    budget=self.ledger.budget_observation(),
                    complete_cost_authenticity_verified=False, evaluation_permission_issued=False,
                    useful_work_authorized=False, settlement_authorized=False,
                    **(dict(declared_stratum=list(self.stratum),
                            stratified_enrollment_sha256=self.manifest["stratified_enrollment_sha256"],
                            risk_namespace=self.manifest["risk_namespace"],
                            global_risk_owner_verified=False)
                       if self.stratum is not None else {}))

    def execute(self, stop_at=None):
        with run_lock(self.root):
            c = self.enrollment()
            require(c is not None, "JOIN_NO_COMMITTED_MEMBERSHIP")
            if c["state"] == "complete" or (self.root / "RUN_STARTED.json").exists():
                return dict(status="HISTORICAL_NO_NEW_EXECUTION", observation=self.status())
            marker = self.root / "ENROLLED.json"
            if not marker.exists():
                return dict(status="UNRESOLVED_ENROLLMENT_NO_EXECUTION", observation=self.status())
            enrolled = strict_json(read(marker))
            require(enrolled == dict(trial_sha256=self.trial, cluster_sha256=self.cluster,
                                     ordinal=c["ordinal"], manifest_sha256=identity(self.manifest)),
                    "JOIN_ENROLLMENT_MARKER")
            save(self.root / "RUN_STARTED.json", dict(profile=self.manifest["profile"], cluster_sha256=self.cluster,
                                                       manifest_sha256=identity(self.manifest)))
            measurements, blocked = [], []
            m = self.manifest
            for i, member in enumerate(m["members"]):
                stem = self.root / f"member-{i:02d}"
                save(stem.with_suffix(".intent.json"), dict(member_sha256=member["member_sha256"],
                    manifest_sha256=identity(m), external_complete_cost_bounds=member["external_complete_cost_bounds"]))
                crash(stop_at, "after-attempt-intent")
                try:
                    require(file_digest(Path(m["binary"])) == m["binary_sha256"], "JOIN_BINARY_CHANGED")
                    current = describe(Path(member["root"]), m["binary_sha256"])
                    expected = {key: value for key, value in member.items() if key != "external_complete_cost_bounds"}
                    require(current == expected and source_pins(prospective=m["profile"] == PROSPECTIVE_PROFILE)
                            == m["source_sha256"], "JOIN_ENROLLED_SOURCE_CHANGED")
                    receipt, actual = command(Path(m["binary"]), Path(member["root"]), "panel-run", stem)
                    # All actual output/cost data is retained before this real exit.
                    crash(stop_at, "after-execute")
                    preflight = strict_json(read(self.root / f"preflight-{i:02d}.json"))
                    value, reason = (measurement(m, member, actual, receipt, preflight) if actual is not None
                                     else (None, "actual_native_command_failed_or_unknown"))
                    save(stem.with_suffix(".result.json"), dict(actual_native_output=actual,
                        actual_command_receipt=receipt, conditional_measurement=value.wire() if value else None,
                        unresolved_reason=reason, external_complete_cost_bounds=member["external_complete_cost_bounds"],
                        complete_cost_authenticity_verified=False, evaluation_permission_issued=False))
                    if value is None:
                        blocked.append(dict(member=member["member_sha256"], reason=reason))
                    else:
                        measurements.append(value)
                    if receipt["timed_out"]:
                        blocked.append(dict(unstarted_members=list(self.members[i+1:]),
                                            reason="prior_actual_timeout_no_further_dispatch"))
                        break
                except Exception as error:
                    save(stem.with_suffix(".failure.json"), dict(error_type=type(error).__name__,
                        error=str(error), costs_unobserved_are_not_zero=True,
                        complete_cost_authenticity_verified=False))
                    blocked.append(dict(member=member["member_sha256"], reason=str(error),
                                        unstarted_members=list(self.members[i+1:])))
                    break
            if blocked:
                save(self.root / "FINISHED.json", dict(status="UNRESOLVED_CONSUMED_INTENTS", blocked=blocked,
                    no_member_removed=True, no_risk_refund=True, costs_unobserved_are_not_zero=True))
                return dict(status="UNRESOLVED_CONSUMED_INTENTS", blocked=blocked, observation=self.status())
            require(len(measurements) == len(self.members), "JOIN_COMPLETE_MEMBERS_REQUIRED")
            save(self.root / "COMPLETION_INTENT.json", dict(cluster_sha256=self.cluster,
                measurements=[value.wire() for value in measurements], conditional_cost_assumptions=True))
            crash(stop_at, "before-ledger")
            observation = self.ledger.complete_cluster(self.trial, self.cluster, tuple(measurements))
            crash(stop_at, "after-ledger")
            save(self.root / "FINISHED.json", dict(status="CONDITIONAL_CLUSTER_COMPLETED",
                observation=observation, native_execution=True, complete_cost_authenticity_verified=False))
            return dict(status="CONDITIONAL_CLUSTER_COMPLETED", observation=self.status())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    create = sub.add_parser("create-mixture-namespace")
    create.add_argument("--namespace", type=Path, required=True)
    create.add_argument("--allocation", type=Path, required=True)
    create_stratified = sub.add_parser("create-stratified-namespace")
    create_stratified.add_argument("--namespace", type=Path, required=True)
    create_stratified.add_argument("--allocation", type=Path, required=True)
    for name in ("enroll", "enroll-mixture", "enroll-prospective-mixture", "enroll-stratified"):
        prepare = sub.add_parser(name)
        prepare.add_argument("--ledger" if name == "enroll" else "--namespace", type=Path, required=True)
        prepare.add_argument("--run", type=Path, required=True)
        prepare.add_argument("--binary", type=Path, required=True)
        prepare.add_argument("--binary-sha256", required=True)
        prepare.add_argument("--spec", type=Path, required=True)
        prepare.add_argument("--stop-at", choices=["after-enrollment"])
        if name == "enroll-prospective-mixture":
            prepare.add_argument("--prospective", type=Path, required=True)
            prepare.add_argument("--prospective-sha256", required=True)
        if name == "enroll-stratified":
            prepare.add_argument("--stratified", type=Path, required=True)
            prepare.add_argument("--stratified-sha256", required=True)
    for name in ("run", "status"):
        child = sub.add_parser(name)
        child.add_argument("--run", type=Path, required=True)
        if name == "run":
            child.add_argument("--stop-at", choices=["after-attempt-intent", "after-execute", "before-ledger", "after-ledger"])
    args = parser.parse_args()
    if args.action == "create-mixture-namespace":
        result = create_mixture_namespace(args.namespace, strict_json(read(args.allocation)))
    elif args.action == "create-stratified-namespace":
        result = create_stratified_namespace(args.namespace, strict_json(read(args.allocation)))
    elif args.action in ("enroll", "enroll-mixture", "enroll-prospective-mixture", "enroll-stratified"):
        stratified = args.action == "enroll-stratified"
        mixture_root = args.namespace if args.action != "enroll" and not stratified else None
        ledger = args.namespace / "ledger.sqlite3" if args.action != "enroll" else args.ledger
        prospective = args.action == "enroll-prospective-mixture"
        result = enroll(ledger, args.run, args.binary, args.binary_sha256,
                        strict_json(read(args.spec)), args.stop_at, mixture_root=mixture_root,
                        prospective_raw=read(args.prospective) if prospective else None,
                        prospective_sha256=args.prospective_sha256 if prospective else None,
                        stratified_root=args.namespace if stratified else None,
                        stratified_raw=read(args.stratified) if stratified else None,
                        stratified_sha256=args.stratified_sha256 if stratified else None)
    else:
        joined = NativePanelJoin(args.run)
        try:
            result = joined.execute(args.stop_at) if args.action == "run" else joined.status()
        finally:
            joined.close()
    print(canonical(result), flush=True)


if __name__ == "__main__":
    main()
