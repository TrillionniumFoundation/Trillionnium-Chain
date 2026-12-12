#!/usr/bin/env python3
"""Current Git/source observation; frozen models retain their qualification limits."""
from __future__ import annotations
import hashlib
import importlib
import json
from pathlib import Path, PurePosixPath
import re
import sys

SELF = "scripts/ci/pq_root_composition_current_owner_v4.py"
PROFILE = "config/pon/pq-root-composition-current-owners-v4.json"
EVENT_MAP = "config/pon/pq128-source-correspondence-current-v2.json"
PROFILE_SHA256 = "225db7a8efcab76c9e783a8801486452daea596c5f17966c6080826912c6767a"
HISTORICAL_COMMIT = "433e57ced96d3d4add7e904a5ba414e8d36b1a3b"
HISTORICAL_TREE = "ab5b13b7047cccc5ed4984a95bc5cebaa60323a6"
PROVIDER = "scripts/ci/check_pq_source_provider_candidate_v4.py"
PROVIDER_SHA256 = "57c13d38906aa3913ea2eb9d37d46af92ea8a56fba3b3df95bf8c929eba47776"
READER_SHA256 = "b3eb3f23b42c012dc1a5a07daa479db5e2982b2a20006f047552c9f13e1a65cb"
CURRENT_ENTRIES = (SELF, PROFILE, "scripts/ci/pq_root_dependency_current_v4.py",
    "scripts/ci/pq_lifetime_composition_current_v4.py", "scripts/ci/run_pq_root_composition_historical_v4.py",
    "scripts/ci/pq_root_composition_historical_worker_v4.py", "scripts/ci/test_pq_root_dependency_current_v4.py",
    "scripts/ci/test_pq_lifetime_composition_current_v4.py")
QUALIFICATION = {"whole_chain_pq_qualified": False, "pq_128_qualified": False,
    "production_activation": False, "composition_coverage_proved": False,
    "theorem_applicability_verified": False, "transitive_dependency_closure_proved": False,
    "actual_lifetime_failure_bound": None}
DELTA_PATHS = frozenset(("trillionnium/Cargo.lock", "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-crypto-primitives/Cargo.toml", "trillionnium/crates/trnm-protocol/Cargo.toml"))
MAX_BYTES = 4 * 1024 * 1024

class OwnerError(ValueError):
    pass

def require(condition, reason):
    if not condition:
        raise OwnerError(reason)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()

def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON field")
            result[key] = value
        return result
    def nonfinite(_):
        raise OwnerError("non-finite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)

def path_name(value):
    require(type(value) is str and value and "\\" not in value
            and not PurePosixPath(value).is_absolute()
            and all(part not in ("", ".", "..") for part in value.split("/")), "unsafe source path")
    return value

def exact_qualification(value):
    require(type(value) is dict and set(value) == set(QUALIFICATION), "qualification fields differ")
    for key, expected in QUALIFICATION.items():
        require(type(value[key]) is type(expected) and value[key] == expected, "qualification changed: " + key)

def load_profile(root):
    with (Path(root) / PROFILE).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    require(0 < len(raw) <= MAX_BYTES and sha(raw) == PROFILE_SHA256, "owner profile bytes differ")
    value = strict_json(raw)
    require(value["schema"] == "trnm-pq-root-composition-current-owners-v4" and value["status"] == "HOLD", "owner profile namespace differs")
    require((value["historical_commit"], value["historical_tree"]) == (HISTORICAL_COMMIT, HISTORICAL_TREE), "historical owner differs")
    exact_qualification(value["qualification"])
    require(set(value["root_dependency_delta_paths"]) == DELTA_PATHS, "reviewed dependency delta domain differs")
    require(len(value["root_source_paths"]) == 46 and set(value["root_source_paths"]) == set(value["historical_root_source_sha256"]), "root roster differs")
    require(len(value["current_event_source_sha256"]) == 21 and len(value["historical_inputs"]) == 77, "source denominators differ")
    for path in (*value["historical_inputs"], *value["current_frozen_inputs"], *CURRENT_ENTRIES):
        path_name(path)
    return value, raw

def check_hash_map(values, paths, label):
    require(type(values) is dict and set(values) == set(paths), label + " path roster differs")
    for path, digest in values.items():
        path_name(path)
        require(type(digest) is str and re.fullmatch(r"[0-9a-f]{64}", digest) is not None, label + " invalid SHA-256")

def inspect_root_delta(profile, observed):
    historical = profile["historical_root_source_sha256"]
    check_hash_map(observed, profile["root_source_paths"], "current root")
    changed = sorted(path for path in historical if historical[path] != observed[path])
    require(set(changed) == DELTA_PATHS, "root source delta is not the four reviewed dependency inputs")
    return [{"path": path, "historical_sha256": historical[path], "current_sha256": observed[path]} for path in changed]

def check_union(profile, event, root):
    check_hash_map(event, profile["current_event_source_sha256"], "event")
    check_hash_map(root, profile["root_source_paths"], "root")
    require(event == profile["current_event_source_sha256"], "current event source correspondence changed")
    shared = sorted(set(event) & set(root))
    require(shared == ["trillionnium/crates/trnm-release-bundle/src/pq_release.rs"] == profile["shared_source_paths"], "shared source identity differs")
    require(all(event[path] == root[path] for path in shared), "shared source digest conflict")
    union = {**event, **root}
    require((len(event), len(root), len(shared), len(union)) == (21, 46, 1, 66), "source union denominator differs")
    return dict(sorted(union.items()))

def check_source_owner_domains(profile, provider_paths, event_mapping, observed_event):
    """Cover the exact required names with two separately verified owners."""
    require(type(provider_paths) in (set, frozenset) and len(provider_paths) == 2677,
            "preserved provider source domain differs")
    root_paths = set(profile["root_source_paths"])
    event_paths = set(profile["current_event_source_sha256"])
    required = root_paths | event_paths
    require((len(root_paths), len(event_paths), len(root_paths & event_paths), len(required)) == (46, 21, 1, 66),
            "source owner union denominator differs")
    require(sorted(root_paths & event_paths) == profile["shared_source_paths"], "source owner intersection differs")
    require(event_mapping["schema"] == "trnm-pq128-source-correspondence-current-v2"
            and event_mapping["status"] == "HOLD"
            and event_mapping["current_source_files_sha256"] == profile["current_event_source_sha256"],
            "frozen event owner and current profile maps differ")
    check_hash_map(observed_event, event_paths, "verified event owner")
    require(observed_event == profile["current_event_source_sha256"]
            and sha(canonical(observed_event)) == event_mapping["current_source_snapshot_sha256"],
            "event owner source correspondence differs")
    require(root_paths <= provider_paths, "a root source input is outside the actual V4 provider domain")
    require(required <= provider_paths | set(observed_event),
            "a current source input is outside both verified source owners")
    return {"schema": "trnm-pq-root-event-source-owner-coverage-v1",
            "provider_domain_paths": len(provider_paths), "root_paths": 46, "event_paths": 21,
            "root_event_shared_paths": 1, "required_union_paths": 66,
            "provider_covered_required_paths": sorted(required & provider_paths),
            "event_owner_paths": sorted(observed_event),
            "event_owner_only_paths": sorted(required - provider_paths),
            "event_source_map_sha256": sha(canonical(observed_event)),
            "declared_required_name_union_covered": True, "production_authority": False}


def checked_loaded(module, source, relative, read_regular):
    require(Path(module.__file__).absolute() == source.root / relative,
            "module imported from a different source root: " + relative)
    require(read_regular(source.root, relative, MAX_BYTES) == source.read(relative),
            "loaded module differs from current committed source: " + relative)

def context(root):
    import importlib
    import sys
    root = Path(root).absolute()
    require(root == root.resolve(), "current root must be canonical")
    profile, raw = load_profile(root)
    reader = importlib.import_module("pq_source_reader")
    reader_path = "scripts/ci/pq_source_reader.py"
    require(Path(reader.__file__).absolute() == root / reader_path,
            "source reader imported from another root")
    require(sha(Path(reader.__file__).read_bytes()) == READER_SHA256,
            "preserved source reader changed")
    read_regular = reader.read_regular
    require(read_regular(root, PROFILE, MAX_BYTES) == raw, "owner profile read changed")
    require(sha(read_regular(root, PROVIDER, MAX_BYTES)) == PROVIDER_SHA256,
            "preserved V4 checker changed")
    provider = importlib.import_module("check_pq_source_provider_candidate_v4")
    source = provider.GitSource(root)
    checked_loaded(reader, source, reader_path, read_regular)
    checked_loaded(provider, source, PROVIDER, read_regular)
    checked_loaded(sys.modules[__name__], source, SELF, read_regular)
    paths = set(profile["current_frozen_inputs"]) | set(CURRENT_ENTRIES)
    source.read_many(paths)
    for relative in sorted(paths):
        value = read_regular(root, relative, MAX_BYTES)
        require(value == source.read(relative), "current input is not committed: " + relative)
        if relative in profile["current_frozen_inputs"]:
            pin = profile["current_frozen_inputs"][relative]
            require(len(value) == pin["bytes"] and sha(value) == pin["sha256"],
                    "historical contract bytes changed: " + relative)
    report = provider.inspect(root)
    require(report.get("result") == "PASS" and report.get("status") == "HOLD",
            "actual V4 provider observation did not pass in HOLD")
    require((report.get("source_commit"), report.get("source_tree")) ==
            (source.commit, source.tree), "provider observation source differs")
    require(report.get("qualification") == provider.QUALIFICATION,
            "provider qualification changed")
    base = provider.GitSource(root, provider.BASE_COMMIT)
    domain = set(provider.previous_map(base)) | set(provider.SUPPLEMENTAL_PATHS)
    # The fixed event owner includes consensus.rs outside provider2676+1.
    require(EVENT_MAP in profile["current_frozen_inputs"], "event owner map lacks its preserved source pin")
    event_mapping = strict_json(source.read(EVENT_MAP))
    source.read_many(profile["current_event_source_sha256"])
    observed_event = {}
    for relative in sorted(profile["current_event_source_sha256"]):
        value = read_regular(root, relative, MAX_BYTES)
        require(value == source.read(relative), "event owner bytes differ from actual Git input: " + relative)
        observed_event[relative] = sha(value)
    coverage = check_source_owner_domains(profile, domain, event_mapping, observed_event)
    coverage.update(source_commit=source.commit, source_tree=source.tree, event_map=source.identity(EVENT_MAP),
                    actual_git_and_worktree_event_bytes_verified=True,
                    event_inputs={path: source.identity(path) for path in sorted(observed_event)})
    base.unchanged_head()
    return {"root": root, "profile": profile, "profile_raw": raw,
            "source": source, "read_regular": read_regular, "provider_report": report,
            "source_owner_coverage": coverage}

def load_contract(ctx, name):
    import importlib
    relative = "scripts/ci/" + name + ".py"
    require(relative in ctx["profile"]["current_frozen_inputs"], "unreviewed contract module")
    module = importlib.import_module(name)
    checked_loaded(module, ctx["source"], relative, ctx["read_regular"])
    return module

def finish(ctx):
    paths = (set(ctx["profile"]["current_frozen_inputs"]) | set(CURRENT_ENTRIES)
             | set(ctx["profile"]["current_event_source_sha256"]))
    for relative in sorted(paths):
        require(ctx["read_regular"](ctx["root"], relative, MAX_BYTES) == ctx["source"].read(relative),
                "current source changed during observation: " + relative)
    ctx["source"].unchanged_head()

def provider_summary(ctx):
    report = ctx["provider_report"]
    return {key: report[key] for key in ("schema", "result", "status", "source_commit",
            "source_tree", "reader", "config", "source_correspondence", "lock", "qualification")} | {
        "recorded_metadata_execution": report["metadata"]["recorded_execution"],
        "complete_provider_report_sha256": sha(canonical(report)),
    }

def failure(schema, error):
    return {"schema": schema, "result": "REFUSE", "status": "HOLD", "error": str(error),
            "qualification": dict(QUALIFICATION), "native_build_or_test_executed": False,
            "dependency_policy_verified": False}

def run_finite_controls(test_class, expected_ids):
    import unittest
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(test_class)
    def ident(test):
        return test.__class__.__name__ + "." + test._testMethodName
    registered = sorted(ident(test) for test in suite)
    require(registered == sorted(expected_ids) and len(registered) == len(set(registered)),
            "current finite control registration differs")
    class NamedResult(unittest.TextTestResult):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.started = []
            self.succeeded = []
        def startTest(self, test):
            self.started.append(ident(test))
            super().startTest(test)
        def addSuccess(self, test):
            self.succeeded.append(ident(test))
            super().addSuccess(test)
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=NamedResult).run(suite)
    report = {"registered_test_ids": registered, "started_test_ids": sorted(result.started),
              "success_test_ids": sorted(result.succeeded), "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors),
              "skipped": len(result.skipped), "expected_failures": len(result.expectedFailures),
              "unexpected_successes": len(result.unexpectedSuccesses),
              "scope": "ordinary-finite-metadata-controls", "qualification": dict(QUALIFICATION)}
    report["result"] = "PASS" if (result.wasSuccessful() and registered == sorted(result.started)
            == sorted(result.succeeded) and result.testsRun == len(expected_ids)
            and not any(report[key] for key in ("failures", "errors", "skipped", "expected_failures", "unexpected_successes"))) else "REFUSE"
    return report
