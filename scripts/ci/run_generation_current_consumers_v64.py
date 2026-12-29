#!/usr/bin/env python3
"""Qualify every current verify, dispatch, payment and settlement feature combination.

This V64 admission binds the current merged graph and retains all 31 selections.
The common checked-bulk-fold profile requires GQ44 readback, GC45 checkpoint,
and both V47 recovery digests. It preserves historical authorities and receipts.
It executes complete M12, Node and boundary libraries and rechecks the selected coordinator
archives against their original source/Core authorities. Historical Rust/PQ
qualification, ignored funded tests and whole-chain activation remain separate.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import importlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"
for entry in (ROOT, CI_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

# Bootstrap only actual current Git bytes, then use the complete verified import
# census. Repository pyc files and ambient same-name objects are not admitted.
def _committed_module(name):
    import hashlib
    import stat
    import subprocess
    import types
    path = CI_ROOT / (name + ".py")
    before = path.lstat()
    if path.resolve(strict=True) != path or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Nonordinary current bootstrap source: " + name)
    raw = path.read_bytes()
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    command = ["/usr/bin/git", "--no-replace-objects"]
    head = subprocess.check_output([*command, "rev-parse", "HEAD"], cwd=ROOT, env=env).decode().strip()
    relative = "scripts/ci/" + name + ".py"
    row = subprocess.check_output([*command, "ls-tree", "-z", head, "--", relative], cwd=ROOT, env=env)
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()
    mode = "100755" if before.st_mode & 0o111 else "100644"
    if row != (mode + " blob " + oid + "\t" + relative).encode() + b"\0":
        raise ValueError("Bootstrap source differs from actual current Git: " + name)
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_uid", "st_gid", "st_mtime_ns", "st_ctime_ns")
    after = path.lstat()
    if tuple(getattr(before, key) for key in fields) != tuple(getattr(after, key) for key in fields):
        raise ValueError("Bootstrap source changed while reading")
    module = types.ModuleType("trnm_generation_bootstrap_" + name)
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    if module.__file__ != str(path):
        raise ValueError("Bootstrap source changed its own path")
    return module

if __name__ == "__main__":
    _committed_module("hia_exact_ci_python").reexec_canonical_python()
_bootstrap_compat = _committed_module("hia_current_graph_compat_v64")
_CURRENT_HEAD = _bootstrap_compat.git(ROOT, "rev-parse", "HEAD").decode().strip()
_bootstrap_reader = _bootstrap_compat.load_reader(ROOT, _CURRENT_HEAD)
with _bootstrap_reader.verified_imports(ROOT, _CURRENT_HEAD):
    import hia_current_execution_scope_v64 as execution_scope
    import hia_current_graph_compat_v64 as compat
    import hia_exact_ci_inputs_v64 as inputs
    import hia_registry_source_snapshot as registry
    import run_generation_dispatch_consumer_v40 as dispatch
    import run_generation_current_consumers_v40 as retained_current
    import run_generation_streaming_prepare_v32 as shared
for module, name in ((execution_scope, "hia_current_execution_scope_v64.py"),
                     (compat, "hia_current_graph_compat_v64.py"),
                     (inputs, "hia_exact_ci_inputs_v64.py"),
                     (registry, "hia_registry_source_snapshot.py"),
                     (dispatch, "run_generation_dispatch_consumer_v40.py"),
                     (retained_current, "run_generation_current_consumers_v40.py"),
                     (shared, "run_generation_streaming_prepare_v32.py")):
    inputs.require(Path(module.__file__).resolve(strict=True) == CI_ROOT / name,
                   "Current consumer imported a foreign reader: " + name)
inputs.require(dispatch.ROOT == shared.ROOT == retained_current.ROOT == ROOT,
               "A source reader belongs to another producer")

exact, ordinary = shared.exact, shared.ordinary
PACKAGES = {"m12": "trnm-service-settlement", "node": "trnm-pon-node",
            "boundary": "trnm-generation-prepare-boundary"}
CONSUMERS = ("m12", "node")
COMMON_FEATURES = ("hia-generation-prepare-native", "hia-generation-local-mutation-native",
                   "hia-generation-checked-bulk-fold-native")
COMMON_BOUNDARY = ("native", "local-mutation", "checked-bulk-fold")
COMMON_ENTRIES = ("trnm_g32_prepare_step", "trnm_g33_mutate_step", "trnm_g34_fold_step")
FEATURES = {
    "verify": "hia-generation-verify-native", "dispatch": "hia-generation-dispatch-native",
    "payment": "hia-generation-payment-native", "settlement": "hia-generation-settlement-native",
}
FEATURE_COMPONENTS = {
    "verify": ("verify",), "dispatch": ("dispatch",),
    "payment": ("payment", "reobserve"), "settlement": ("settlement",),
}
MODES = {
    "default": (), "verify": ("verify",), "dispatch": ("dispatch",),
    "payment": ("payment",), "settlement": ("settlement",),
    "verify-dispatch": ("verify", "dispatch"), "verify-payment": ("verify", "payment"),
    "verify-settlement": ("verify", "settlement"), "dispatch-payment": ("dispatch", "payment"),
    "dispatch-settlement": ("dispatch", "settlement"), "payment-settlement": ("payment", "settlement"),
    "verify-dispatch-payment": ("verify", "dispatch", "payment"),
    "verify-dispatch-settlement": ("verify", "dispatch", "settlement"),
    "verify-payment-settlement": ("verify", "payment", "settlement"),
    "dispatch-payment-settlement": ("dispatch", "payment", "settlement"),
    "verify-dispatch-payment-settlement": ("verify", "dispatch", "payment", "settlement"),
}
CONTEXTS = (("current-default", None, "default"), *(
    (backend + "-" + mode, backend, mode)
    for mode in MODES if mode != "default" for backend in ("direct", "selfhost")))
GROUPS = {
    "all": tuple(MODES),
    "part-a": ("default", "verify", "dispatch", "payment"),
    "part-b": ("default", "settlement", "verify-dispatch", "verify-payment"),
    "part-c": ("default", "verify-settlement", "dispatch-payment", "dispatch-settlement"),
    "part-d": ("default", "payment-settlement", "verify-dispatch-payment", "verify-dispatch-settlement"),
    "part-e": ("default", "verify-payment-settlement", "dispatch-payment-settlement", "verify-dispatch-payment-settlement"),
}
GROUP_KEYS = {"part-a": "a", "part-b": "b", "part-c": "c", "part-d": "d", "part-e": "e"}
COORDINATORS = {
    "verify": {"feature": "hia-generation-verify-native", "entry": "trnm_g39_verify_step",
               "profile": "hia/platform/generation_streaming_verify_v39", "directory": "verify-v39",
               "receipt": "v39-native-build.json", "archive": "libtrnm_generation_verify_v39.a",
               "schema": "trnm.hia.generation-streaming-verify-static.v39"},
    "dispatch": {"feature": "hia-generation-dispatch-native", "entry": "trnm_g40_dispatch_step",
                 "profile": "hia/platform/generation_streaming_dispatch_v40", "directory": "dispatch-v40",
                 "receipt": "v40-native-build.json", "archive": "libtrnm_generation_dispatch_v40.a",
                 "schema": "trnm.hia.generation-streaming-dispatch-static.v40",
                 "qualification_schema": "trnm.generation-streaming-dispatch-qualification.v40",
                 "qualification_status": "ACTUAL_NATIVE_DISPATCH_AND_MACHINE_READBACK_PASS", "cases": 40},
    "payment": {"feature": "hia-generation-payment-native", "entry": "trnm_g41_payment_step",
                "profile": "hia/platform/generation_streaming_payment_v41", "directory": "payment-v41",
                "receipt": "v41-native-build.json", "archive": "libtrnm_generation_payment_v41.a",
                "schema": "trnm.hia.generation-streaming-payment-static.v41",
                "qualification_schema": "trnm.generation-streaming-payment-qualification.v41",
                "qualification_status": "ACTUAL_NATIVE_PAYMENT_AND_MACHINE_READBACK_PASS", "cases": 40},
    "reobserve": {"feature": FEATURES["payment"], "entry": "trnm_g43_reobserve_step",
                  "profile": "hia/platform/generation_streaming_reobserve_v43", "directory": "reobserve-v43",
                  "receipt": "v43-native-build.json", "archive": "libtrnm_generation_reobserve_v43.a",
                  "schema": "trnm.hia.generation-streaming-reobserve-static.v43",
                  "qualification_schema": "trnm.generation-streaming-reobserve-qualification.v43",
                  "qualification_status": "ACTUAL_NATIVE_REOBSERVE_AND_MACHINE_READBACK_PASS", "cases": 64},
    "settlement": {"feature": FEATURES["settlement"], "entry": "trnm_g42_settlement_step",
                   "profile": "hia/platform/generation_streaming_settlement_v42", "directory": "settlement-v42",
                   "receipt": "v42-native-build.json", "archive": "libtrnm_generation_settlement_v42.a",
                   "schema": "trnm.hia.generation-streaming-settlement-static.v42",
                   "qualification_schema": "trnm.generation-streaming-settlement-qualification.v42",
                   "qualification_status": "ACTUAL_NATIVE_SETTLEMENT_AND_MACHINE_READBACK_PASS", "cases": 80},
}
COORDINATORS.update(execution_scope.COMMON_COORDINATORS)
COMMON_COMPONENTS = execution_scope.COMMON_COMPONENTS
FRESH_COMPONENTS = ("dispatch", "payment", "reobserve", "settlement", *execution_scope.STREAM_COMPONENTS)
DIGEST_COMPONENTS = execution_scope.DIGEST_COMPONENTS
TEST_SOURCES = {
    "verify": {
        "m12": (("trnm-service-settlement/src/native_generation_budget_v2/tests/native_verify_v39.rs",
                 "native_generation_budget_v2::tests::native_verify_v39::"),),
        "node": (("trnm-pon-node/src/store/async_w1_generation_v2/tests/recovery_v3/native_verify_v39.rs",
                  "store::async_w1_generation_v2::tests::recovery_v3::native_verify_v39::"),),
    },
    "dispatch": {kind: (value,) for kind, value in dispatch.TEST_SOURCES.items()},
    "payment": {
        "m12": (("trnm-service-settlement/src/native_generation_budget_v2/tests/native_payment_v41.rs",
                 "native_generation_budget_v2::tests::native_payment_v41::"),
                ("trnm-service-settlement/src/native_generation_budget_v2/tests/native_reobserve_v43.rs",
                 "native_generation_budget_v2::tests::native_reobserve_v43::")),
        "node": (("trnm-pon-node/src/store/async_w1_generation_v2/tests/recovery_v3/native_payment_v41.rs",
                  "store::async_w1_generation_v2::tests::recovery_v3::native_payment_v41::"),
                 ("trnm-pon-node/src/store/async_w1_generation_v2/tests/recovery_v3/native_reobserve_v43.rs",
                  "store::async_w1_generation_v2::tests::recovery_v3::native_reobserve_v43::")),
    },
    "settlement": {
        "m12": (("trnm-service-settlement/src/native_generation_budget_v2/tests/native_settlement_v42.rs",
                 "native_generation_budget_v2::tests::native_settlement_v42::"),),
        "node": (("trnm-pon-node/src/store/async_w1_generation_v2/tests/recovery_v3/native_settlement_v42.rs",
                  "store::async_w1_generation_v2::tests::recovery_v3::native_settlement_v42::"),),
    },
}
NATIVE_SELECTORS = dispatch.NATIVE_SELECTORS
READER_ENVIRONMENT = ("HIA_TOOLCHAIN_ROOT", "TRNM_HIA_PYTHON", "PATH", *NATIVE_SELECTORS)
REPORT_SCHEMA = execution_scope.REPORT_SCHEMA
SUCCESS = execution_scope.SUCCESS
GROUP_SUCCESS = execution_scope.GROUP_SUCCESS
CONTEXT_SUCCESS = execution_scope.CONTEXT_SUCCESS


def selected(mode):
    inputs.require(type(mode) is str and mode in MODES, "Unknown current generation feature profile")
    return MODES[mode]


def selected_components(mode):
    roles = selected(mode)
    return (*COMMON_COMPONENTS, *(component for feature in roles
                                 for component in FEATURE_COMPONENTS[feature])) if roles else ()


def context_directory(name):
    """Keep actual Unix socket paths short while retaining full report identities."""
    rows = [row for row in CONTEXTS if row[0] == name]
    inputs.require(len(rows) == 1, "Unknown current context directory")
    _, backend, mode = rows[0]
    if backend is None:
        return "default"
    mask = sum(1 << index for index, role in enumerate(FEATURES) if role in selected(mode))
    return ("d" if backend == "direct" else "s") + format(mask, "02x")


def contexts_for_group(group):
    inputs.require(type(group) is str and group in GROUPS, "Unknown current context group")
    return tuple(row for row in CONTEXTS if row[2] in GROUPS[group])


def contexts_for_selection(name):
    inputs.require(type(name) is str and name in {row[0] for row in CONTEXTS},
                   "Unknown individual current context observation")
    return tuple(row for row in CONTEXTS if row[0] in ("current-default", name))


def completion_fields(group, context_selection):
    if context_selection is not None:
        inputs.require(group == "all", "A context observation cannot also select a workflow group")
        contexts_for_selection(context_selection)
        status, full = CONTEXT_SUCCESS, False
    else:
        contexts_for_group(group)
        status, full = (SUCCESS, True) if group == "all" else (GROUP_SUCCESS, False)
    return {"status": status, "requested_contexts_qualified": True,
            "current_complete_active_libraries_qualified": full,
            "current_verify_dispatch_payment_settlement_composition_qualified": full,
            "current_v48_common_readback_checkpoint_and_recovery_digests_qualified": full}


def entries(mode):
    roles = selected_components(mode)
    return (*COMMON_ENTRIES, *(COORDINATORS[role]["entry"] for role in roles)) if roles else ()


def verify_features(features, mode, kind):
    roles = selected(mode)
    inputs.require(kind in (*PACKAGES, "boundary") and isinstance(features, list)
                   and all(isinstance(name, str) for name in features)
                   and len(features) == len(set(features)), "Malformed actual Cargo feature observation")
    expected = ((*COMMON_BOUNDARY, *roles) if kind == "boundary" else
                (*COMMON_FEATURES, *(FEATURES[role] for role in roles))) if roles else ()
    exact(sorted(name for name in features if name != "default"), sorted(expected),
          "Actual Cargo features differ from the explicit current generation profile")


def native_entry(name):
    return re.fullmatch(r"trnm_g[0-9]+_[A-Za-z0-9_]+", name) is not None


def readback_kinds(role):
    return tuple(PACKAGES) if role in DIGEST_COMPONENTS else CONSUMERS


def object_stem(role):
    return COORDINATORS[role].get("object_stem", role)


def verify_entries(symbols, mode, kind="m12"):
    expected = entries(mode)
    inputs.require(isinstance(symbols, dict) and all(isinstance(name, str) and isinstance(kind, str)
                   for name, kind in symbols.items()), "Malformed actual consumer symbol observation")
    actual = {name: symbol_kind for name, symbol_kind in symbols.items() if native_entry(name)}
    if kind == "boundary":
        # Boundary unit tests do not necessarily reference every coordinator.
        # Every present native symbol is still admitted, and both digests are
        # mandatory whenever the checked native feature closure is selected.
        inputs.require(set(actual) <= set(expected) and all(value == "T" for value in actual.values()),
                       "Actual boundary ELF exposes an unselected or nonglobal native entry")
        required = {COORDINATORS[role]["entry"] for role in DIGEST_COMPONENTS} if selected(mode) else set()
        inputs.require(required <= set(actual), "Actual boundary ELF omitted a recovery digest")
        return
    exact(actual, {name: "T" for name in expected}, "Actual consumer ELF has another native entry roster")


def required_tests():
    required = {}
    for kind in PACKAGES:
        required[kind] = {}
        for feature, sources in TEST_SOURCES.items():
            if kind == "boundary":
                required[kind][feature] = []
                continue
            names = [name for path, selector in sources[kind]
                     for name in dispatch.declared_names(
                         (ROOT / "trillionnium/crates" / path).read_text(), selector)]
            inputs.require(names and len(names) == len(set(names)),
                           "Empty or duplicate declared current test modules: " + feature)
            required[kind][feature] = sorted(names)
        required[kind]["common"] = execution_scope.common_tests(kind)
        all_names = [name for names in required[kind].values() for name in names]
        inputs.require(len(all_names) == len(set(all_names)), "A native test is assigned to two feature domains")
    return required


def verify_registry(names, ignored, baseline, required, mode):
    roles = selected(mode)
    domains = (*roles, "common") if roles else ()
    needed = sorted(name for role in domains for name in required[role])
    absent = {name for role in (*FEATURES, "common") if role not in domains for name in required[role]}
    inputs.require(set(needed) <= set(names) and not set(needed) & set(ignored),
                   "A selected coordinator test is missing or ignored")
    inputs.require(not absent & set(names), "An unselected coordinator test was activated")
    if roles:
        inputs.require(baseline is not None and set(baseline["registry"]) <= set(names),
                       "A retained current default library test disappeared")
        exact(ignored, baseline["ignored_registry"], "Native selection changed the current ignored test roster")
    else:
        inputs.require(baseline is None, "Current default cannot reuse a prior library observation")
    return needed


def cargo_arguments(env, operation, mode, kind=None):
    roles = selected(mode)
    inputs.require(operation in ("test", "clippy")
                   and (kind in PACKAGES if operation == "test" else kind is None),
                   "Unknown complete-library Cargo context")
    argv = [Path(env["TRNM_HIA_RUSTC"]).with_name("cargo"), operation, "--locked", "--offline",
            "--manifest-path", ROOT / "trillionnium/Cargo.toml", "--no-default-features"]
    for package in ([PACKAGES[kind]] if kind else PACKAGES.values()):
        argv += ["-p", package]
    if roles:
        features = (*COMMON_BOUNDARY, *roles) if kind == "boundary" else tuple(FEATURES[role] for role in roles)
        argv += ["--features", ",".join(features)]
    return argv + (["--lib", "--no-run", "--message-format=json"] if operation == "test" else
                   ["--all-targets", "--", "-D", "warnings"])


def verify_test_profile(profile, kind):
    inputs.require(kind in PACKAGES and type(profile) is dict
                   and profile.get("test") is True and profile.get("debug_assertions") is True
                   and profile.get("overflow_checks") is True
                   and type(profile.get("debuginfo")) is int and profile["debuginfo"] == 2
                   and profile.get("opt_level") == ("3" if kind == "node" else "0"),
                   "Actual complete library does not use its original test profile")


# The frozen parser and actual short-socket preflight are captured source inputs.
# Their reuse does not reuse any historical execution qualification.
complete_execution = retained_current.complete_execution
temporary_path_scope = retained_current.temporary_path_scope
temporary_preflight = retained_current.temporary_preflight


def library_suite(context, kind, mode, env, baseline, required):
    package = PACKAGES[kind]
    compiled = inputs.run(context, kind + "-build", cargo_arguments(env, "test", mode, kind),
                         cwd=ROOT / "trillionnium", env=shared.cargo_environment(env), timeout=2400)
    events = [json.loads(line) for line in compiled.stdout.splitlines() if line]
    inputs.require(events and events[-1] == {"reason": "build-finished", "success": True},
                   "Incomplete actual Cargo test build")
    artifacts = [row for row in events if row.get("reason") == "compiler-artifact"
                 and row["target"]["kind"] == ["lib"]
                 and row["target"]["name"] == package.replace("-", "_")
                 and row["profile"]["test"] is True and row.get("executable")]
    inputs.require(len(artifacts) == 1, "Expected exactly one actual library test executable")
    artifact = artifacts[0]
    executable, target = Path(artifact["executable"]), Path(env["CARGO_TARGET_DIR"])
    inputs.require(artifact["fresh"] is False and executable.parent == target / "debug/deps"
                   and Path(artifact["target"]["src_path"]) == ROOT / "trillionnium/crates" / package / "src/lib.rs",
                   "Actual library source or freshness differs")
    verify_test_profile(artifact["profile"], kind)
    verify_features(artifact["features"], mode, kind)
    if selected(mode):
        boundary = [row for row in events if row.get("reason") == "compiler-artifact"
                    and row["target"]["kind"] == ["lib"]
                    and row["target"]["name"] == "trnm_generation_prepare_boundary"]
        inputs.require(boundary, "Native boundary feature observation is missing")
        for row in boundary:
            verify_features(row["features"], mode, "boundary")
    identity = ordinary(executable)
    digest_reader = module_at("hia.platform.generation_recovery_digests_v47.readback")
    digest_reader.require_executable(executable.read_bytes())
    inputs.save(context / (kind + "-artifact.json"), {"artifact": artifact, "identity": identity})
    cwd = ROOT / "trillionnium/crates" / package
    listed = inputs.run(context, kind + "-registry", [executable, "--list", "--format", "terse"],
                        cwd=cwd, env=env, timeout=60)
    names = shared.registered_tests(listed.stdout)
    ignored_listing = inputs.run(context, kind + "-ignored-registry",
        [executable, "--ignored", "--list", "--format", "terse"], cwd=cwd, env=env, timeout=60)
    ignored = shared.registered_tests(ignored_listing.stdout, allow_empty=True)
    needed = verify_registry(names, ignored, baseline, required, mode)
    verify_entries(shared.public_symbols(context, kind + "-elf-symbols", executable, env), mode, kind)
    executed = inputs.run(context, kind + "-execute",
        [executable, "--test-threads=1", "--format", "pretty"], cwd=cwd, env=env, timeout=2400, check=False)
    inputs.require(executed.returncode == 0, "Actual complete library suite failed: " + kind)
    observation = complete_execution(executed.stdout, names, ignored,
        baseline["executed"]["preexisting_current_ignored"] if baseline else None)
    exact(ordinary(executable), identity, "Actual test image changed during execution")
    return {"executable": str(executable), "identity": identity, "features": artifact["features"],
            "original_test_profile": artifact["profile"], "registry": names, "ignored_registry": ignored,
            "required_coordinator_tests": needed, "executed": observation}


@contextmanager
def reader_environment(env):
    previous = {key: os.environ.get(key) for key in READER_ENVIRONMENT}
    try:
        for key in READER_ENVIRONMENT:
            if key in env:
                os.environ[key] = env[key]
            else:
                os.environ.pop(key, None)
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def module_at(name):
    module = importlib.import_module(name)
    inputs.require(Path(module.__file__).resolve(strict=True) == ROOT / (name.replace(".", "/") + ".py"),
                   "A native artifact reader belongs to another producer: " + name)
    return module


def check_archive_sources(actual, profile, source):
    inputs.require(isinstance(actual.get("source_sha256"), dict) and actual["source_sha256"]
                   and isinstance(actual.get("producer_sha256"), dict) and actual["producer_sha256"],
                   "Native archive source or producer roster is missing")
    for prefix, fields in (("", actual["source_sha256"]), (profile + "/", actual["producer_sha256"])):
        for name, digest in fields.items():
            inputs.require(type(name) is str and not Path(name).is_absolute()
                           and Path(name).as_posix() == name and not {".", ".."} & set(Path(name).parts),
                           "Native archive input path is noncanonical")
            relative = prefix + name
            inputs.require(relative in source["sources"]
                           and source["sources"][relative]["sha256"] == digest
                           and ordinary(ROOT / relative)["sha256"] == digest,
                           "Actual coordinator archive differs from the triggering source")


def check_component(role, component, source):
    inputs.require(role in FRESH_COMPONENTS, "Unknown fresh component")
    spec = COORDINATORS[role]
    inputs.require(component["schema"] == spec["qualification_schema"]
                   and component["status"] == spec["qualification_status"]
                   and component["producer_native_execution_qualified"] is True
                   and component["source_interval_unchanged"] is True
                   and component["observer_and_readback_inputs_captured"] is True
                   and set(component["backends"]) == {"direct", "selfhost"}
                   and all(type(row["cases"]) is int and row["cases"] == spec["cases"]
                           and type(row["native_calls"]) is int and row["native_calls"] > 0
                           for row in component["backends"].values()),
                   "Fresh coordinator component execution, readback or observer input capture failed")
    exact(component["backends"]["direct"]["native_calls"], component["backends"]["selfhost"]["native_calls"],
          "Fresh coordinator backend call observations differ")
    inputs.require(isinstance(component["source_sha256"], dict) and component["source_sha256"]
                   and isinstance(component["observation_input_sha256"], dict)
                   and component["observation_input_sha256"], "Fresh coordinator input capture is empty")
    for name, identity in component["observation_input_sha256"].items():
        exact(component["source_sha256"].get(name), identity, "A qualified observer input was not source captured")
    for name, identity in component["source_sha256"].items():
        inputs.require(name in source["sources"] and all(source["sources"][name][key] == identity[key]
                       for key in ("bytes", "sha256")), "Qualified component differs from triggering source")


def check_digest_sources(values, source):
    inputs.require(type(values) is dict and values, "Recovery digest source capture is missing")
    for name, observed in values.items():
        inputs.require(type(name) is str and name in source["sources"], "Recovery digest input is not source captured")
        exact(observed, source["sources"][name], "Recovery digest input differs from triggering source: " + name)


def digest_build_sources():
    """Read the independently pinned producer contract without compiling."""
    producer = module_at("hia.platform.generation_recovery_digests_v47.build_static")
    sources = {}
    for role in ("context", "checkpoint"):
        _, captured = producer.bind(ROOT, role)
        observed = {path.relative_to(ROOT).as_posix(): producer.identity(raw)
                    for path, raw in captured.items()}
        if sources:
            exact(observed, sources, "The two recovery roles capture different producer inputs")
        sources = observed
    return sources


def check_digest_component(component, source):
    inputs.require(type(component) is dict
                   and component.get("schema") == "trnm.hia.recovery-digests-qualification.v47"
                   and component.get("status") == "ACTUAL_NATIVE_DIGESTS_REFERENCE_AND_MACHINE_READBACK_PASS"
                   and component.get("native_execution_qualified") is True
                   and component.get("independent_hashlib_reference") is True
                   and component.get("source_interval_unchanged") is True
                   and component.get("original_rust_executed") is False
                   and component.get("native_consumer_integrated") is False
                   and component.get("all_current_contexts_qualified") is False
                   and component.get("whole_chain_native") is False
                   and component.get("production_activation") is False,
                   "Recovery digest execution is missing, partial, historical or overclaimed")
    exact(component.get("native_calls_per_backend"), 1961, "Recovery digest call total changed")
    exact(sorted(component.get("backends", {})), ["direct", "selfhost"], "Both actual digest backends are required")
    check_digest_sources(component.get("source_inputs"), source)
    producer_sources = digest_build_sources()
    required = {*producer_sources, "hia/platform/generation_recovery_digests_v47/qualify.py",
                "hia/platform/generation_streaming_bulk_fold_v34/qualify_static.py",
                "hia/platform/generation_witness_constructor_v17/link_readback.py",
                "hia/platform/generation_optimized_native_mutation_v31/elf_exports.py",
                "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs"}
    inputs.require(required <= set(component["source_inputs"]),
                   "Recovery digest observation omitted a required producer or oracle source")
    for backend, rows in component["backends"].items():
        exact(sorted(rows), ["checkpoint", "context"], "Both recovery digest roles are required")
        for role, row in rows.items():
            expected = {"native_calls": 1072 if role == "context" else 889,
                        "successes": 1064 if role == "context" else 877,
                        "typed_sequence_overflows": 0 if role == "context" else 4,
                        "abi_refusals": 8}
            for key, value in expected.items():
                exact(row.get(key), value, "Actual recovery digest case roster differs: " + key)
            build = row["build"]
            exact(build.get("backend"), backend, "Recovery digest compiler backend changed")
            exact(build.get("role"), role, "Recovery digest role changed")
            exact(build.get("schema"), "trnm.hia.recovery-digest-static.v47", "Recovery digest receipt namespace changed")
            exact(build.get("status"), "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED", "Recovery build overclaims execution")
            exact(build.get("public"), "trnm_g47_recovery_" + role, "Recovery public entry changed")
            exact(build.get("native_calls_executed"), 0, "Recovery builder cannot qualify execution")
            for flag in ("rust_hash_implementation_in_archive", "native_consumer_integrated", "original_rust_compared",
                         "whole_chain_native", "production_activation"):
                inputs.require(build.get(flag) is False, "Recovery archive has an overclaimed scope: " + flag)
            check_digest_sources(build.get("source_sha256"), source)
            exact(build["source_sha256"], producer_sources, "Recovery producer input roster is incomplete or changed")
            linked = row["linked"]["complete_relocated_object_readback"]
            inputs.require(linked.get("complete_text_equal_after_exact_relocations") is True
                           and linked.get("actual_native_targets_bound_inside_image") is True,
                           "Recovery digest execution omitted complete object readback")


def check_digest_case_streams(component, read):
    """Replay the complete observed byte streams against the independent oracle."""
    import hashlib
    qualifier = module_at("hia.platform.generation_recovery_digests_v47.qualify")
    streams = {}
    for backend in ("direct", "selfhost"):
        for role in ("context", "checkpoint"):
            raw = read(backend + "/" + role + "/cases.jsonl")
            exact({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
                  component["backends"][backend][role]["case_stream"], "Actual digest case stream changed")
            def reject_constant(value):
                raise ValueError("Nonfinite recovery digest case value: " + value)
            actual = [json.loads(line, object_pairs_hook=qualifier.build_static.unique_object,
                                 parse_constant=reject_constant) for line in raw.splitlines()]
            width = 64 if role == "context" else 72
            vectors = [(name, payload, width, qualifier.WORK_BYTES, *qualifier.reference(role, payload))
                       for name, payload in qualifier.vectors(role)]
            seed = qualifier.vectors(role)[0][1]
            vectors += [("input_extent_" + str(size), (seed + b"\0")[:size], width, qualifier.WORK_BYTES, 101, None)
                        for size in (0, len(seed) - 1, len(seed) + 1)]
            vectors += [("output_extent_" + str(size), seed, size, qualifier.WORK_BYTES, 102, None)
                        for size in (0, width - 1)]
            vectors += [("work_extent_" + str(size), seed, width, size, 102, None)
                        for size in (0, qualifier.WORK_BYTES - 1)]
            vectors += [("shape_precedes_short_capacity", seed[:-1], 0, 0, 101, None),
                        ("larger_private_buffers", seed, width + 16, qualifier.WORK_BYTES + 16,
                         *qualifier.reference(role, seed))]
            exact(len(actual), len(vectors), "Actual recovery digest case stream is incomplete")
            for observed, (name, payload, output_bytes, work_bytes, code, expected) in zip(actual, vectors):
                value = bytes([0xA7]) * output_bytes if expected is None else expected + bytes([0xA7]) * (output_bytes - len(expected))
                exact(observed, {"name": name, "input": payload.hex(), "output_bytes": output_bytes,
                    "work_bytes": work_bytes, "status": code, "output": value.hex(), "expected_status": code,
                    "expected_output": None if expected is None else expected.hex()},
                    "Actual recovery digest case differs from the byte oracle: " + name)
            streams[(backend, role)] = actual
    for role in ("context", "checkpoint"):
        exact(streams[("direct", role)], streams[("selfhost", role)], "Actual digest backend streams differ")


def check_digest_archive(actual, component, source, directory, backend, role):
    stem = object_stem(role)
    reader = module_at("hia.platform.generation_recovery_digests_v47.readback")
    fresh = component["backends"][backend][stem]["build"]
    reader.receipt_matches(actual, fresh, Path(directory), stem)
    check_digest_sources(actual["source_sha256"], source)
    return fresh


def check_digest_readback_artifacts(checked, role, actual_bytes):
    stem, spec = object_stem(role), COORDINATORS[role]
    names = (spec["receipt"], stem + "-raw.o", stem + ".o", spec["archive"])
    exact(sorted(actual_bytes), sorted(names), "Recovery artifact byte roster is incomplete")
    exact(checked.get("artifacts"), {name: execution_scope.identity(raw) for name, raw in actual_bytes.items()},
          "Independent recovery readback differs from a retained receipt, object or archive")


def check_digest_archive_readback(checked, source, backend, role, reader_inputs=None):
    inputs.require(checked.get("status") == "PASS" and checked.get("backend") == backend
                   and checked.get("schema") == "trnm.hia.recovery-digests-consumer-readback.v47.archive"
                   and checked.get("role") == object_stem(role)
                   and checked.get("public") == COORDINATORS[role]["entry"]
                   and checked.get("source_core_and_fresh_raw_objects_replayed") is True
                   and checked.get("normalization_independently_replayed") is True
                   and checked.get("source_tool_and_artifact_intervals_unchanged") is True
                   and checked.get("altered_objects_executed") is False
                   and checked.get("rust_rebuilt") is False
                   and checked.get("rust_consumer_execution_claimed") is False,
                   "Actual recovery archive lacks independent source and machine readback")
    controls = checked.get("rejected_data_controls")
    inputs.require(type(controls) is list and len(controls) == 8
                   and all(type(row) is dict and row.get("rejected") is True
                           and type(row.get("reason")) is str and row["reason"] for row in controls),
                   "Recovery archive refusal controls were not completed")
    names = [object_stem(role) + "_" + suffix for suffix in (
        "omitted_source_input", "changed_core_receipt", "changed_boolean_type",
        "raw_text_and_receipt_hash_rewritten", "normalized_text_changed", "archive_member_changed",
        "archive_extra_members", "archive_truncated")]
    exact([row.get("name") for row in controls], names, "Recovery archive refusal-control roster changed")
    check_digest_sources(checked.get("source_inputs"), source)
    producer_sources = digest_build_sources()
    required = {*producer_sources, "hia/platform/generation_recovery_digests_v47/readback.py",
                "hia/platform/generation_bulk_consumer_v37/build_static.py",
                "hia/platform/generation_witness_constructor_v17/link_readback.py"}
    inputs.require(required <= set(checked["source_inputs"]),
                   "Recovery archive readback omitted a required source or reader")
    if reader_inputs is not None:
        exact(checked["source_inputs"], {**reader_inputs, **producer_sources},
              "Recovery archive readback differs from the complete captured import interval")


def native_reader_inputs(source):
    for role in FRESH_COMPONENTS:
        module_at(COORDINATORS[role]["profile"].replace("/", ".") + ".qualify")
    module_at("hia.platform.generation_recovery_digests_v47.qualify")
    module_at("hia.platform.generation_recovery_digests_v47.readback")
    module_at("hia.platform.generation_streaming_verify_v39.readback")
    module_at("hia.platform.auth_delta_candidate.run_signed_h1")
    capture = module_at("hia.platform.generation_streaming_payment_v41.qualify")
    result = {}
    for path, identity in capture.imported_sources().items():
        relative = path.relative_to(ROOT).as_posix()
        inputs.require(relative in source["sources"] and all(source["sources"][relative][key] == identity[key]
                       for key in ("bytes", "sha256")), "An actual native reader differs from triggering source")
        result[relative] = identity
    inputs.require(result, "Actual native reader import capture is empty")
    return result


def coordinator_readback(context, target, backend, mode, source, components, suites, env):
    roles = selected_components(mode)
    inputs.require(roles and backend in ("direct", "selfhost"), "Readback requires an explicit native profile")
    linker = module_at("hia.platform.generation_witness_constructor_v17.link_readback")
    fold_reader = module_at("hia.platform.generation_streaming_bulk_fold_v34.qualify_static")
    reader_inputs = native_reader_inputs(source)
    inputs.save(context / "native-reader-inputs-before.json", reader_inputs)
    receipts = {role: sorted(target.glob("debug/build/trnm-generation-prepare-boundary-*/out/"
                + spec["directory"] + "/" + spec["receipt"])) for role, spec in COORDINATORS.items()}
    for role, paths in receipts.items():
        inputs.require(bool(paths) == (role in roles), "Cargo emitted a missing or unselected coordinator archive")
    for role in roles[1:]:
        exact(sorted(str(path.parent.parent) for path in receipts[roles[0]]),
              sorted(str(path.parent.parent) for path in receipts[role]),
              "Combined coordinators came from different actual Cargo invocations")
    result, permitted = {}, set(entries(mode))
    with reader_environment(env):
        for role in roles:
            spec, rows = COORDINATORS[role], []
            for index, path in enumerate(receipts[role]):
                directory, actual = path.parent, json.loads(path.read_bytes())
                for key, value in (("schema", spec["schema"]), ("backend", backend), ("public", spec["entry"]),
                                   ("status", "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED"),
                                   ("production_activation", False)):
                    exact(actual[key], value, "Actual coordinator archive scope differs: " + key)
                if role in DIGEST_COMPONENTS:
                    fresh = check_digest_archive(actual, components["recovery_digests"], source, directory, backend, role)
                    for filename, key in ((object_stem(role) + "-raw.o", "raw_identity"),
                                          (object_stem(role) + ".o", "object_identity"),
                                          (spec["archive"], "archive_identity")):
                        exact(ordinary(directory / filename), fresh[key], "Actual Cargo recovery digest differs from fresh execution")
                    reader = module_at("hia.platform.generation_recovery_digests_v47.readback")
                    kwargs = {} if backend == "direct" else {
                        "compiler": env["TRNM_HIA_PREPARE_COMPILER"],
                        "compiler_sha256": env["TRNM_HIA_PREPARE_COMPILER_SHA256"]}
                    checked = reader.archive(ROOT, directory, context / (role + "-readback-" + str(index)),
                                             backend, object_stem(role), **kwargs)
                    check_digest_archive_readback(checked, source, backend, role, reader_inputs)
                    stem = object_stem(role)
                    check_digest_readback_artifacts(checked, role, {filename: (directory / filename).read_bytes()
                        for filename in (spec["receipt"], stem + "-raw.o", stem + ".o", spec["archive"])})
                elif role == "verify":
                    check_archive_sources(actual, spec["profile"], source)
                    reader = module_at("hia.platform.generation_streaming_verify_v39.readback")
                    kwargs = {} if backend == "direct" else {
                        "compiler": env["TRNM_HIA_PREPARE_COMPILER"],
                        "compiler_sha256": env["TRNM_HIA_PREPARE_COMPILER_SHA256"]}
                    checked = reader.archive(ROOT, directory, context / ("verify-readback-" + str(index)),
                                             backend, **kwargs)
                    inputs.require(checked["status"] == "PASS" and checked["backend"] == backend
                                   and checked["source_core_and_fresh_raw_objects_replayed"] is True
                                   and checked["normalization_independently_replayed"] is True
                                   and checked["source_tool_and_artifact_intervals_unchanged"] is True,
                                   "Current V39 archive failed its unchanged independent authority")
                else:
                    check_archive_sources(actual, spec["profile"], source)
                    fresh = components[role]["backends"][backend]["build"]
                    for filename, key in ((role + "-raw.o", "raw_sha256"), (role + ".o", "object_sha256"),
                                          (spec["archive"], "archive_sha256")):
                        exact(ordinary(directory / filename)["sha256"], fresh[key],
                              "Actual Cargo coordinator artifact differs from fresh component execution")
                    exact(actual["source_sha256"], fresh["source_sha256"], "Coordinator composition roster differs")
                    exact(actual["producer_sha256"], fresh["producer_sha256"], "Coordinator producer roster differs")
                    checked = fold_reader.object_readback(directory, role, spec["entry"],
                        actual["compiler_receipt"], directory / spec["archive"])
                obj, linked = directory / (object_stem(role) + ".o"), {}
                object_identity = ordinary(obj)
                for kind in readback_kinds(role):
                    suite = suites[kind]
                    executable = Path(suite["executable"])
                    exact(ordinary(executable), suite["identity"], "Executed library changed before readback")
                    linked[kind] = linker.check_object(executable.read_bytes(), obj.read_bytes(), spec["entry"], permitted)
                    exact(ordinary(executable), suite["identity"], "Executed library changed during readback")
                exact(ordinary(obj), object_identity, "Coordinator object changed during consumer readback")
                row = {"receipt": shared.retain(path, context / (role + "-receipt-" + str(index) + ".json")),
                       "object": object_identity, "archive_readback": checked,
                       "actual_executed_library_readback": linked}
                inputs.save(context / (role + "-consumer-readback-" + str(index) + ".json"), row)
                rows.append(row)
            result[role] = rows
    reader_after = native_reader_inputs(source)
    inputs.save(context / "native-reader-inputs-after.json", reader_after)
    exact(reader_after, reader_inputs, "Actual native reader import interval changed")
    return result


# Preserve actual ELFs, native outputs and dep-info before deleting only a
# completed context's private rebuildable target with the retained reader.
def retain_completed_target(context, target, suites):
    """Keep actual execution/native/dep-info evidence before releasing one cache."""
    context, target = Path(context), Path(target)
    inputs.require(context.is_absolute() and context.resolve(strict=True) == context
                   and not context.is_relative_to(ROOT) and target == context / "target"
                   and target.resolve(strict=True) == target and not target.is_symlink()
                   and set(suites) == set(PACKAGES), "Only this completed context's private target may be released")
    retained_root = context / "retained-target"
    inputs.require(not retained_root.exists() and not retained_root.is_symlink(),
                   "Retained compiler evidence must start in a fresh directory")
    paths = set()
    for suite in suites.values():
        executable = Path(suite["executable"])
        observed = suite["executed"]
        inputs.require(executable.parent == target / "debug/deps" and observed["failed"] == 0
                       and observed["filtered"] == 0 and observed["passed"] > 0,
                       "Cannot release an incomplete or foreign library build")
        exact(ordinary(executable), suite["identity"], "Executed library changed before retention")
        paths.add(executable)
    dep_info = set(target.rglob("*.d"))
    inputs.require(dep_info, "Actual compiler dep-info must be retained before releasing its target")
    paths.update(dep_info)
    build_logs = {path for directory in target.glob("debug/build/*") if directory.is_dir()
                  for name in ("output", "stderr", "root-output", "invoked.timestamp")
                  if (path := directory / name).exists() or path.is_symlink()}
    paths.update(build_logs)
    for directory in target.glob("debug/build/trnm-generation-prepare-boundary-*/out"):
        inputs.require(directory.resolve(strict=True) == directory, "Native output directory is aliased")
        paths.update(path for path in directory.rglob("*") if path.is_file() or path.is_symlink())
    retained = []
    for path in sorted(paths):
        inputs.require(path.is_relative_to(target), "A retained compiler output escaped its target")
        retained.append(shared.retain(path, retained_root / path.relative_to(target)))
    report = {"schema": "trnm.current-generation-retained-target.v48", "files": retained,
              "executables": {kind: str(context / "retained-target" / Path(suite["executable"]).relative_to(target))
                              for kind, suite in suites.items()},
              "dep_info_files": len(dep_info), "build_log_files": len(build_logs),
              "bytes": sum(row["bytes"] for row in retained),
              "rebuildable_target_removed": False}
    inputs.save(context / "retained-target.json", report)
    # Do not remove anything if a copy is missing or changes before the last gate.
    for row in retained:
        expected = {key: row[key] for key in ("bytes", "sha256")}
        exact(ordinary(Path(row["retained"])), expected, "Retained compiler evidence changed before cleanup")
        exact(ordinary(Path(row["path"])), expected, "Actual compiler output changed before cleanup")
    shutil.rmtree(target)
    report["rebuildable_target_removed"] = True
    inputs.save(context / "retained-target.json", report)
    return report


def complete_observations(contexts, expected):
    inputs.require(type(expected) is tuple and expected and expected[0] == CONTEXTS[0]
                   and len(expected) == len(set(expected)) and set(expected) <= set(CONTEXTS),
                   "An observation requires a fresh default and exact declared current contexts")
    exact(sorted(contexts), sorted(name for name, _, _ in expected), "A required current consumer context is missing")
    for name, backend, mode in expected:
        row = contexts[name]
        inputs.require(row["status"] == "PASS" and row["backend"] == backend and row["mode"] == mode
                       and row["fresh_target"] is True and row["source_interval_unchanged"] is True
                       and set(row["suites"]) == set(PACKAGES)
                       and row["temporary_preflight"]["status"] == "PASS"
                       and row["temporary_preflight"]["bind_connect_accept_roundtrip"] is True
                       and row["retained_target"]["rebuildable_target_removed"] is True,
                       "A complete current consumer context has not passed")
        exact(sorted(row["coordinator_readback"]), sorted(selected_components(mode)), "A selected coordinator readback is missing")
        for role, records in row["coordinator_readback"].items():
            inputs.require(isinstance(records, list) and records and all(
                set(record["actual_executed_library_readback"]) == set(readback_kinds(role))
                and all(type(checked) is dict
                        and checked.get("complete_text_equal_after_exact_relocations") is True
                        and checked.get("actual_native_targets_bound_inside_image") is True
                        for checked in record["actual_executed_library_readback"].values()) for record in records),
                "A coordinator has no complete required actual library ELF readback")
        for suite in row["suites"].values():
            executed = suite["executed"]
            inputs.require(all(type(executed[key]) is int for key in
                               ("registered", "passed", "failed", "ignored", "filtered"))
                           and executed["failed"] == 0 and executed["filtered"] == 0 and executed["passed"] > 0
                           and executed["ignored_tests_qualified"] is False
                           and executed["registered"] == len(suite["registry"])
                           == executed["passed"] + executed["ignored"],
                           "A complete current library has no unfiltered successful execution")


def complete_context_group(contexts, group):
    complete_observations(contexts, contexts_for_group(group))
    for mode in GROUPS[group]:
        if mode == "default":
            continue
        for kind in PACKAGES:
            direct = contexts["direct-" + mode]["suites"][kind]
            selfhost = contexts["selfhost-" + mode]["suites"][kind]
            exact(direct["registry"], selfhost["registry"], "Direct/Selfhost complete test registries differ")
            exact(direct["executed"], selfhost["executed"], "Direct/Selfhost complete test observations differ")
    if group != "all":
        return
    for backend in ("direct", "selfhost"):
        for mode, roles in MODES.items():
            if len(roles) < 2:
                continue
            for kind in PACKAGES:
                individual = set().union(*(set(contexts[backend + "-" + role]["suites"][kind]["registry"])
                                           for role in roles))
                exact(sorted(individual), contexts[backend + "-" + mode]["suites"][kind]["registry"],
                      "Combined coordinator registry differs from the selected singleton union")


def complete_contexts(contexts):
    complete_context_group(contexts, "all")


def _qualify_current(input_receipt, expected_head, output, group="all", context_selection=None):
    completion_fields(group, context_selection)
    requested = (contexts_for_group(group) if context_selection is None else
                 contexts_for_selection(context_selection))
    input_receipt, output = Path(input_receipt).resolve(strict=True), Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT), "Use fresh evidence outside the producer")
    output.mkdir(parents=True)
    result = {"schema": REPORT_SCHEMA, "status": "FAIL",
              "expected_head": expected_head, "root": str(ROOT), "output_root": str(output),
              "group": group if context_selection is None else "context-observation",
              "context_selection": context_selection,
              "requested_contexts": [name for name, _, _ in requested], "contexts": {},
              "requested_contexts_qualified": False,
              "current_complete_active_libraries_qualified": False,
              "current_verify_dispatch_payment_settlement_composition_qualified": False,
              "current_v48_common_readback_checkpoint_and_recovery_digests_qualified": False,
              "source_and_registry_intervals_unchanged": False,
              "historical_v39_qualification_reused": False,
              "historical_original_full_libraries_compared": False,
              "historical_original_verify59_compared": False,
              "historical_original_payment40_compared": False,
              "historical_original_settlement80_compared": False,
              "historical_original_reobserve64_compared": False,
              "historical_original_readback60_compared": False,
              "historical_original_checkpoint96_compared": False,
              "historical_pq_profile_qualified": False,
              "all_retained_native_objects_requalified": False,
              "ignored_tests_qualified": False, "whole_chain_native": False, "production_activation": False}
    before = extra_before = registry_before = registry_metadata = env = python_before = scope_before = None

    def interval(directory, phase):
        observed = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(directory / ("source-" + phase + ".json"), observed)
        exact(observed, before, "The complete producer source interval changed")
        observed = shared.extra_compiled_snapshot(ROOT, expected_head)
        inputs.save(directory / ("compiled-inputs-" + phase + ".json"), observed)
        exact(observed, extra_before, "An original compiled fixture input changed")
        observed = registry.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
        inputs.save(directory / ("registry-" + phase + ".json"), observed)
        exact(observed, registry_before, "An actual locked registry archive or source changed")

    try:
        reader = compat.load_reader(ROOT, expected_head)
        prepared, env = reader.load_inputs(input_receipt, ROOT, expected_head)
        selected_inputs = compat.input_profile(prepared)
        inputs.require(selected_inputs["input_schema"] == "trnm.hia-public-exact-ci-inputs.v10"
                       and prepared["producer_graph"]["schema"] == "trnm.current-native-input-source-graph.v64",
                       "Current generation qualification requires its complete V10/V64 source authority")
        compat.metadata_profile(prepared["producer_graph"], prepared["producer_metadata"])
        result["producer_inputs"] = {"receipt": ordinary(input_receipt), "schema": prepared["schema"],
                                     "graph": prepared["producer_graph"], "default_metadata": prepared["producer_metadata"]}
        scoped = {"RUSTC": prepared["tools"]["rustc"]["path"], "CARGO_PROFILE_DEV_DEBUG": "0"}
        exact({name: env.get(name) for name in scoped}, scoped, "Prepared compiler scope differs")
        del env["CARGO_PROFILE_DEV_DEBUG"]
        result["prepared_build_only_environment"] = {"CARGO_PROFILE_DEV_DEBUG": "0"}
        result["selected_rustc"] = prepared["tools"]["rustc"]
        python_before = shared.build_python(env)
        result["native_build_python"] = python_before
        overrides = {"RUSTFLAGS", "RUSTDOCFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
            "CARGO_ENCODED_RUSTFLAGS", "CARGO_ENCODED_RUSTDOCFLAGS", "RUSTC_BOOTSTRAP",
            "CARGO_BUILD_TARGET", "CARGO_TARGET_DIR", "PKG_CONFIG_PATH", "PKG_CONFIG_LIBDIR",
            "CC", "CXX", "CFLAGS", "CXXFLAGS", "LDFLAGS"}
        inputs.require(not any(value for name, value in env.items() if name in overrides
                       or name.startswith(("CARGO_PROFILE_", "CARGO_SOURCE_", "CARGO_REGISTRIES_", "OPENSSL_"))),
                       "Unadmitted Cargo, compiler, profile, source or provider override")
        inputs.require(not any(value for name, value in env.items()
                               if re.match(r"TRNM_V[0-9]+_GRAPH_TEST_", name)),
                       "Public graph controls require actual Cargo metadata")
        for name in NATIVE_SELECTORS:
            env.pop(name, None)
        rust_context = module_at("hia.platform.auth_delta_candidate.run_signed_h1")
        rust_context.check_cargo_context(ROOT / "trillionnium", env)
        before = inputs.source_snapshot(ROOT, expected_head)
        scope_before = execution_scope.capture(before)
        result["execution_scope"] = scope_before
        inputs.save(output / "execution-scope-before.json", scope_before)
        extra_before = shared.extra_compiled_snapshot(ROOT, expected_head)
        inputs.save(output / "source-before.json", before)
        inputs.save(output / "compiled-inputs-before.json", extra_before)
        cargo = Path(env["TRNM_HIA_RUSTC"]).with_name("cargo")
        inputs.run(output, "format", [cargo, "fmt", "--all", "--check"], cwd=ROOT / "trillionnium", env=env, timeout=180)
        for label, script in (("current-execution-scope-controls", "test_hia_generation_current_admission_v64.py"),
                              ("current-consumer-controls", "test_hia_generation_current_consumers_v48.py"),
                              ("current-join-controls", "test_hia_generation_current_join_v48.py"),
                              ("current-observation-controls", "test_hia_generation_current_observation_v48.py"),
                              ("node-observation-controls", "test_hia_generation_current_observation_v41.py"),
                              ("observer-input-controls", "test_hia_dispatch_qualification_inputs_v40.py"),
                              ("registry-source-controls", "test_hia_registry_source_snapshot.py")):
            inputs.run(output, label, [sys.executable, "-B", CI_ROOT / script, "-v"], cwd=ROOT, env=env, timeout=180)
        inputs.run(output, "recovery-digest-source-controls", [sys.executable, "-B",
            ROOT / "hia/platform/generation_recovery_digests_v47/test_source_integrity.py"],
            cwd=ROOT, env=env, timeout=180)
        inputs.run(output, "v64-graph-and-input-controls", [sys.executable, "-B",
            CI_ROOT / "test_hia_generation_feature_metadata_v64.py", "--metadata", "--expected-head", expected_head,
            "--result", output / "graph-controls.json"],
            cwd=ROOT, env=env, timeout=300)
        default_metadata = inputs.run(output, "current-default-metadata", [cargo, "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", ROOT / "trillionnium/Cargo.toml"],
            cwd=ROOT / "trillionnium", env=env, timeout=180)
        graph, authority = reader.producer_graph(ROOT, expected_head)
        reader.revalidate_producer_graph(ROOT, expected_head, graph)
        observed = reader.validate_producer_metadata(ROOT, expected_head, graph, json.loads(default_metadata.stdout), env["CARGO_HOME"])
        exact(observed, prepared["producer_metadata"], "Actual current default metadata changed after preparation")
        result["actual_current_default_metadata"] = observed
        combined = ",".join("trnm-pon-node/" + FEATURES[role]
                            for role in selected("verify-dispatch-payment-settlement"))
        metadata = inputs.run(output, "combined-registry-metadata", [cargo, "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", ROOT / "trillionnium/Cargo.toml", "--features", combined],
            cwd=ROOT / "trillionnium", env=env, timeout=180)
        registry_metadata = json.loads(metadata.stdout)
        registry_before = registry.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
        inputs.require(registry_before["locked_registry_packages"] == 162
                       and registry_before["active_registry_packages"] == 157,
                       "Combined selection changed the admitted current registry source domain")
        inputs.save(output / "registry-before.json", registry_before)
        components = {}
        for role in FRESH_COMPONENTS:
            inputs.run(output, "fresh-" + role + "-component-both-backends", [sys.executable, "-B",
                ROOT / COORDINATORS[role]["profile"] / "qualify.py", "--output", output / (role + "-component"),
                "--compiler", env["HIA_NATIVE_COMPILER"], "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]],
                cwd=ROOT, env=env, timeout=1800)
            component_path = output / (role + "-component/result.json")
            components[role] = json.loads(component_path.read_bytes())
            check_component(role, components[role], before)
            result["fresh_" + role + "_component"] = ordinary(component_path)
        digest_output = output / "recovery-digests-component"
        inputs.run(output, "fresh-recovery-digests-both-backends", [sys.executable, "-B",
            ROOT / "hia/platform/generation_recovery_digests_v47/qualify.py", "--output", digest_output,
            "--compiler", env["HIA_NATIVE_COMPILER"], "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]],
            cwd=ROOT, env=env, timeout=1800)
        digest_path = digest_output / "result.json"
        components["recovery_digests"] = json.loads(digest_path.read_bytes())
        check_digest_component(components["recovery_digests"], before)
        check_digest_case_streams(components["recovery_digests"], lambda name: (digest_output / name).read_bytes())
        result["fresh_recovery_digests_component"] = ordinary(digest_path)
        required, baseline = required_tests(), {}
        result["declared_coordinator_tests"] = required
        for name, backend, mode in requested:
            context = output / context_directory(name)
            context.mkdir()
            target, temporary = context / "target", context / "tmp"
            inputs.require(not target.exists(), "A supposedly fresh Cargo target already exists")
            temporary.mkdir()
            runtime = {**env, "CARGO_TARGET_DIR": str(target), "TMPDIR": str(temporary)}
            if backend is not None:
                runtime["TRNM_HIA_PREPARE_BACKEND"] = backend
                if backend == "selfhost":
                    runtime.update(TRNM_HIA_PREPARE_COMPILER=env["HIA_NATIVE_COMPILER"],
                                   TRNM_HIA_PREPARE_COMPILER_SHA256=env["HIA_NATIVE_COMPILER_SHA256"])
            row = {"status": "RUNNING", "backend": backend, "mode": mode, "fresh_target": True,
                   "source_interval_unchanged": False, "suites": {}, "coordinator_readback": {}}
            result["contexts"][name] = row
            rust_context.check_cargo_context(ROOT / "trillionnium", runtime)
            interval(context, "before")
            keys = ("CARGO_HOME", "CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "CARGO_NET_OFFLINE",
                    "TMPDIR", "TRNM_HIA_RUSTC", "RUSTC", "TRNM_HIA_PYTHON", "HIA_TOOLCHAIN_ROOT",
                    "HIA_NATIVE_COMPILER", "HIA_NATIVE_COMPILER_SHA256", "PATH", *NATIVE_SELECTORS)
            scope = {key: runtime[key] for key in keys if key in runtime}
            scope["build_only_environment"] = {"LD_LIBRARY_PATH": shared.cargo_environment(runtime)["LD_LIBRARY_PATH"]}
            inputs.save(context / "environment.json", scope)
            row["temporary_preflight"] = temporary_preflight(context, temporary)
            inputs.run(context, "complete-consumer-strict-clippy", cargo_arguments(runtime, "clippy", mode),
                       cwd=ROOT / "trillionnium", env=shared.cargo_environment(runtime), timeout=2400)
            for kind in PACKAGES:
                row["suites"][kind] = library_suite(context, kind, mode, runtime, baseline.get(kind), required[kind])
                if backend is None:
                    baseline[kind] = row["suites"][kind]
            if backend is not None:
                row["coordinator_readback"] = coordinator_readback(
                    context, target, backend, mode, before, components, row["suites"], runtime)
            else:
                inputs.require(not list(target.glob("debug/build/trnm-generation-prepare-boundary-*/out/**/*.a")),
                               "Current default unexpectedly emitted a native generation archive")
            compiled = shared.compiled_dependencies(ROOT, target, before, extra_before)
            inputs.save(context / "actual-compiler-dependencies.json", compiled)
            row["actual_compiler_dependencies"] = ordinary(context / "actual-compiler-dependencies.json")
            interval(context, "after")
            row["retained_target"] = retain_completed_target(context, target, row["suites"])
            row.update(status="PASS", source_interval_unchanged=True)
            inputs.save(context / "result.json", row)
        if context_selection is None:
            complete_context_group(result["contexts"], group)
        else:
            complete_observations(result["contexts"], requested)
        reader.load_inputs(input_receipt, ROOT, expected_head)
        rust_context.check_cargo_context(ROOT / "trillionnium", env)
        result.update(completion_fields(group, context_selection))
    except BaseException as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        failures = []
        for label, capture, expected in (
                ("source", lambda: inputs.source_snapshot(ROOT, expected_head), before),
                ("execution-scope", lambda: execution_scope.capture(before), scope_before),
                ("compiled-inputs", lambda: shared.extra_compiled_snapshot(ROOT, expected_head), extra_before),
                ("registry", lambda: registry.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata), registry_before),
                ("python", lambda: shared.build_python(env), python_before)):
            if expected is None:
                continue
            try:
                observed = capture()
                inputs.save(output / (label + "-after.json"), observed)
                exact(observed, expected, "The final " + label + " interval changed")
            except BaseException as error:
                failures.append({"interval": label, "failure": repr(error)})
        if failures:
            result.update(status="FAIL", interval_failures=failures,
                          requested_contexts_qualified=False,
                          current_complete_active_libraries_qualified=False,
                          current_verify_dispatch_payment_settlement_composition_qualified=False,
                          current_v48_common_readback_checkpoint_and_recovery_digests_qualified=False)
        if result["status"] in (SUCCESS, GROUP_SUCCESS, CONTEXT_SUCCESS):
            result["source_and_registry_intervals_unchanged"] = True
        inputs.save(output / "result.json", result)
    return result


def qualify(input_receipt, expected_head, output, group="all", context_selection=None):
    with inputs.verified_imports(ROOT, expected_head):
        return _qualify_current(input_receipt, expected_head, output, group, context_selection)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--group", choices=tuple(GROUPS), default="all")
    selection.add_argument("--context", choices=tuple(row[0] for row in CONTEXTS),
                           help="Scoped observation with a fresh default; never a full-group qualification")
    for name in ("baseline-root", "source-parent-root", "incoming-root", "phase2-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    for name, environment in (("baseline_root", inputs.BASELINE_ENV), ("source_parent_root", inputs.SOURCE_PARENT_ENV),
                              ("incoming_root", inputs.INCOMING_ENV), ("phase2_root", inputs.PHASE2_ENV)):
        os.environ[environment] = str(getattr(args, name).resolve(strict=True))
    report = qualify(args.inputs, args.expected_head, args.output, args.group, args.context)
    print(json.dumps({key: report[key] for key in ("schema", "status", "expected_head")}))
    return 0 if report["status"] in (SUCCESS, GROUP_SUCCESS, CONTEXT_SUCCESS) else 1


if __name__ == "__main__":
    sys.exit(main())
