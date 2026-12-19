#!/usr/bin/env python3
"""Qualify current default, verify, dispatch and combined M12/Node libraries.

This additive V6/V40 route keeps the historical V39 qualification unchanged.
It executes complete current libraries and rechecks the selected coordinator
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
import socket
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"
for entry in (ROOT, CI_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))
if __name__ == "__main__":
    import hia_exact_ci_python as python_entry
    if Path(python_entry.__file__).resolve(strict=True) != CI_ROOT / "hia_exact_ci_python.py":
        raise RuntimeError("Canonical Python entry belongs to another producer")
    python_entry.reexec_canonical_python()

import hia_current_graph_compat_v40 as compat
import hia_exact_ci_inputs_v40 as inputs
import hia_registry_source_snapshot as registry
import run_generation_dispatch_consumer_v40 as dispatch
import run_generation_streaming_prepare_v32 as shared

for module, name in ((compat, "hia_current_graph_compat_v40.py"),
                     (inputs, "hia_exact_ci_inputs_v40.py"),
                     (registry, "hia_registry_source_snapshot.py"),
                     (dispatch, "run_generation_dispatch_consumer_v40.py"),
                     (shared, "run_generation_streaming_prepare_v32.py")):
    inputs.require(Path(module.__file__).resolve(strict=True) == CI_ROOT / name,
                   "Current consumer imported a foreign reader: " + name)
inputs.require(dispatch.ROOT == shared.ROOT == ROOT, "A source reader belongs to another producer")

exact, ordinary = shared.exact, shared.ordinary
PACKAGES = {"m12": "trnm-service-settlement", "node": "trnm-pon-node"}
COMMON_FEATURES = ("hia-generation-prepare-native", "hia-generation-local-mutation-native",
                   "hia-generation-checked-bulk-fold-native")
COMMON_BOUNDARY = ("native", "local-mutation", "checked-bulk-fold")
COMMON_ENTRIES = ("trnm_g32_prepare_step", "trnm_g33_mutate_step", "trnm_g34_fold_step")
MODES = {"default": (), "verify": ("verify",), "dispatch": ("dispatch",),
         "verify-dispatch": ("verify", "dispatch")}
CONTEXTS = (("current-default", None, "default"), *(
    (backend + "-" + mode, backend, mode)
    for mode in ("verify", "dispatch", "verify-dispatch") for backend in ("direct", "selfhost")))
COORDINATORS = {
    "verify": {"feature": "hia-generation-verify-native", "entry": "trnm_g39_verify_step",
               "profile": "hia/platform/generation_streaming_verify_v39", "directory": "verify-v39",
               "receipt": "v39-native-build.json", "archive": "libtrnm_generation_verify_v39.a",
               "schema": "trnm.hia.generation-streaming-verify-static.v39"},
    "dispatch": {"feature": "hia-generation-dispatch-native", "entry": "trnm_g40_dispatch_step",
                 "profile": "hia/platform/generation_streaming_dispatch_v40", "directory": "dispatch-v40",
                 "receipt": "v40-native-build.json", "archive": "libtrnm_generation_dispatch_v40.a",
                 "schema": "trnm.hia.generation-streaming-dispatch-static.v40"},
}
TEST_SOURCES = {
    "verify": {
        "m12": ("trnm-service-settlement/src/native_generation_budget_v2/tests/native_verify_v39.rs",
                "native_generation_budget_v2::tests::native_verify_v39::"),
        "node": ("trnm-pon-node/src/store/async_w1_generation_v2/tests/recovery_v3/native_verify_v39.rs",
                 "store::async_w1_generation_v2::tests::recovery_v3::native_verify_v39::"),
    },
    "dispatch": dispatch.TEST_SOURCES,
}
NATIVE_SELECTORS = dispatch.NATIVE_SELECTORS
READER_ENVIRONMENT = ("HIA_TOOLCHAIN_ROOT", "TRNM_HIA_PYTHON", "PATH", *NATIVE_SELECTORS)
SUCCESS = "CURRENT_V40_VERIFY_DISPATCH_AND_COMBINED_LIBRARIES_PASS"


def selected(mode):
    inputs.require(type(mode) is str and mode in MODES, "Unknown current generation feature profile")
    return MODES[mode]


def entries(mode):
    roles = selected(mode)
    return (*COMMON_ENTRIES, *(COORDINATORS[role]["entry"] for role in roles)) if roles else ()


def verify_features(features, mode, kind):
    roles = selected(mode)
    inputs.require(kind in (*PACKAGES, "boundary") and isinstance(features, list)
                   and all(isinstance(name, str) for name in features)
                   and len(features) == len(set(features)), "Malformed actual Cargo feature observation")
    expected = ((*COMMON_BOUNDARY, *roles) if kind == "boundary" else
                (*COMMON_FEATURES, *(COORDINATORS[role]["feature"] for role in roles))) if roles else ()
    exact(sorted(name for name in features if name != "default"), sorted(expected),
          "Actual Cargo features differ from the explicit current generation profile")


def verify_entries(symbols, mode):
    expected = entries(mode)
    inputs.require(isinstance(symbols, dict) and all(isinstance(name, str) and isinstance(kind, str)
                   for name, kind in symbols.items()), "Malformed actual consumer symbol observation")
    actual = {name: kind for name, kind in symbols.items()
              if re.fullmatch(r"trnm_g[0-9]+_[A-Za-z0-9_]+_step", name)}
    exact(actual, {name: "T" for name in expected}, "Actual consumer ELF has another native entry roster")


def required_tests():
    return {kind: {role: dispatch.declared_names(
        (ROOT / "trillionnium/crates" / sources[kind][0]).read_text(), sources[kind][1])
        for role, sources in TEST_SOURCES.items()} for kind in PACKAGES}


def verify_registry(names, ignored, baseline, required, mode):
    roles = selected(mode)
    needed = sorted(name for role in roles for name in required[role])
    absent = {name for role in COORDINATORS if role not in roles for name in required[role]}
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
        argv += ["--features", ",".join(COORDINATORS[role]["feature"] for role in roles)]
    return argv + (["--lib", "--no-run", "--message-format=json"] if operation == "test" else
                   ["--all-targets", "--", "-D", "warnings"])


def complete_execution(raw, expected, ignored, previous=None):
    """Read named outer results without counting nested libtest output twice.

Single-threaded libtest prints an outer test's name before entering that test.
Inherited child stdout can interrupt that line. A detached status may finish
only one explicitly pending name; an unnamed or ambiguous status is refused.
Header-only children killed by an outer process-death test contribute no test
results. Completed child runs must supply their own named results and summary.
"""
    inputs.require(isinstance(raw, bytes) and isinstance(expected, list)
                   and expected == sorted(set(expected)) and expected
                   and isinstance(ignored, list) and ignored == sorted(set(ignored))
                   and set(ignored) <= set(expected), "Invalid complete test registry")
    frames, outer, finished = [], None, False

    def empty_children(parent):
        for child in frames[parent + 1:]:
            inputs.require(child["count"] == 1 and not child["rows"] and child["pending"] is None,
                           "An unfinished nested libtest has a partial or ambiguous result")
        del frames[parent + 1:]

    def result(frame, name, status):
        inputs.require(name in expected and name not in frame["rows"],
                       "An actual libtest name is unregistered or repeated")
        allowed = status == "ok" or status == "ignored" or status.startswith("ignored, ")
        inputs.require(allowed, "An outer or nested library test failed or has an unsupported status")
        if frame is outer:
            inputs.require((status == "ok") == (name not in ignored),
                           "A library test failed or acquired an unlisted ignore")
        frame["rows"][name] = status
        inputs.require(len(frame["rows"]) <= frame["count"], "A libtest frame has more named results than declared")

    for line in raw.decode("utf-8").splitlines():
        if not line:
            continue
        inputs.require(not finished, "Unexpected output after the outer libtest summary")
        header = re.fullmatch(r"running (\d+) tests?", line)
        if header:
            count = int(header[1])
            if outer is None:
                inputs.require(count == len(expected), "Outer libtest count differs from its actual registry")
                outer = {"count": count, "rows": {}, "pending": None}
                frames.append(outer)
            else:
                pending = [index for index, frame in enumerate(frames) if frame["pending"] is not None]
                inputs.require(pending, "Nested libtest has no interrupted named parent test")
                empty_children(pending[-1])
                frames.append({"count": count, "rows": {}, "pending": None})
            continue
        inputs.require(outer is not None and frames, "Libtest output has no outer registry header")
        named = re.fullmatch(r"test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. (.*)", line)
        if named:
            frame = frames[-1]
            inputs.require(frame["pending"] is None, "Overlapping libtest names have ambiguous completion")
            name, status = named.groups()
            inputs.require(name in expected and name not in frame["rows"],
                           "An actual libtest name is unregistered or repeated")
            if status:
                result(frame, name, status)
            else:
                frame["pending"] = name
            continue
        if line == "ok" or line == "FAILED" or line == "ignored" or line.startswith("ignored, "):
            pending = [(index, frame) for index, frame in enumerate(frames) if frame["pending"] is not None]
            inputs.require(len(pending) == 1, "A detached libtest status has no unique named owner")
            index, frame = pending[0]
            empty_children(index)
            result(frame, frame["pending"], line)
            frame["pending"] = None
            continue
        summary = re.fullmatch(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                               r"(\d+) measured; (\d+) filtered out; finished in .+", line)
        if summary:
            state, passed, failed, ignored_count, measured, filtered = summary.groups()
            passed, failed, ignored_count, measured, filtered = map(int,
                (passed, failed, ignored_count, measured, filtered))
            frame = frames[-1]
            inputs.require(state == "ok" and failed == measured == 0 and frame["pending"] is None,
                           "An outer or nested libtest did not finish successfully")
            exact((len(frame["rows"]), sum(value == "ok" for value in frame["rows"].values()),
                   sum(value == "ignored" or value.startswith("ignored, ") for value in frame["rows"].values())),
                  (frame["count"], passed, ignored_count), "Libtest summary lacks its complete named result roster")
            inputs.require(passed + ignored_count == frame["count"], "Libtest summary counts differ from its header")
            if frame is outer:
                exact(sorted(frame["rows"]), expected, "A complete retained library test disappeared or was not observed")
                inputs.require(filtered == 0 and ignored_count == len(ignored),
                               "Full library execution did not finish with zero filtered tests")
                finished = True
            else:
                inputs.require(passed + ignored_count + filtered == len(expected),
                               "A nested libtest does not belong to the actual executable registry")
                frames.pop()
            continue
        inputs.require(not line.startswith(("running ", "test ", "failures:"))
                       and any(frame["pending"] is not None for frame in frames),
                       "Unframed or malformed libtest output")
    inputs.require(finished and outer is not None and frames == [outer],
                   "Complete outer libtest execution or its summary is missing")
    ignored_statuses = {name: outer["rows"][name] for name in ignored}
    if previous is not None:
        exact(ignored_statuses, previous, "A retained ignored test or its reason changed")
    return {"registered": len(expected), "passed": len(expected) - len(ignored),
            "failed": 0, "ignored": len(ignored), "filtered": 0,
            "tests": [name for name in expected if name not in ignored],
            "preexisting_current_ignored": ignored_statuses, "ignored_tests_qualified": False}


def temporary_path_scope(temporary):
    temporary = Path(temporary)
    inputs.require(temporary.is_absolute() and temporary.resolve(strict=True) == temporary
                   and temporary.is_dir() and not temporary.is_symlink(), "TMPDIR must be a canonical actual directory")
    # The retained Rust tempfile default uses .tmp + six random characters.
    # Its longest native-store socket sidecar is native.sqlite-journal.
    probe = temporary / ".tmp000000/native.sqlite-journal"
    extent = len(os.fsencode(probe))
    inputs.require(extent <= 107,
                   "TMPDIR exceeds the Linux Unix-socket path budget; use a fresh shorter evidence/output path")
    return {"tmpdir": str(temporary), "tmpdir_bytes": len(os.fsencode(temporary)),
            "actual_probe": str(probe), "socket_path_bytes": extent, "maximum_socket_path_bytes": 107}


def temporary_preflight(context, temporary):
    report = {"schema": "trnm.current-generation-temporary-path-preflight.v40", "status": "FAIL",
              "tmpdir": str(temporary), "bind_connect_accept_roundtrip": False}
    directory = probe = None
    created = False
    try:
        report.update(temporary_path_scope(temporary))
        probe = Path(report["actual_probe"])
        directory = probe.parent
        directory.mkdir(mode=0o700)
        created = True
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server, socket.socket(
                socket.AF_UNIX, socket.SOCK_STREAM) as client:
            server.settimeout(2)
            client.settimeout(2)
            server.bind(os.fsencode(probe))
            server.listen(1)
            client.connect(os.fsencode(probe))
            connection, _ = server.accept()
            with connection:
                connection.settimeout(2)
                client.sendall(b"V")
                inputs.require(connection.recv(1) == b"V", "Actual Unix-socket preflight request differs")
                connection.sendall(b"4")
                inputs.require(client.recv(1) == b"4", "Actual Unix-socket preflight response differs")
        report.update(status="PASS", bind_connect_accept_roundtrip=True)
    except BaseException as error:
        report["failure"] = repr(error)
        raise
    finally:
        if created and probe.is_socket():
            probe.unlink()
        if created and directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
        inputs.save(context / "temporary-path-preflight.json", report)
    return report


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
    inputs.require(not artifact["fresh"] and executable.parent == target / "debug/deps"
                   and Path(artifact["target"]["src_path"]) == ROOT / "trillionnium/crates" / package / "src/lib.rs"
                   and artifact["profile"]["debug_assertions"] is True
                   and artifact["profile"]["opt_level"] == ("3" if kind == "node" else "0"),
                   "Actual library source, freshness or original Cargo profile differs")
    verify_features(artifact["features"], mode, kind)
    if selected(mode):
        boundary = [row for row in events if row.get("reason") == "compiler-artifact"
                    and row["target"]["kind"] == ["lib"]
                    and row["target"]["name"] == "trnm_generation_prepare_boundary"]
        inputs.require(boundary, "Native boundary feature observation is missing")
        for row in boundary:
            verify_features(row["features"], mode, "boundary")
    identity = ordinary(executable)
    with executable.open("rb") as stream:
        inputs.require(stream.read(4) == b"\x7fELF", "Actual library test image is not ELF")
    inputs.save(context / (kind + "-artifact.json"), {"artifact": artifact, "identity": identity})
    cwd = ROOT / "trillionnium/crates" / package
    listed = inputs.run(context, kind + "-registry", [executable, "--list", "--format", "terse"],
                        cwd=cwd, env=env, timeout=60)
    names = shared.registered_tests(listed.stdout)
    ignored_listing = inputs.run(context, kind + "-ignored-registry",
        [executable, "--ignored", "--list", "--format", "terse"], cwd=cwd, env=env, timeout=60)
    ignored = shared.registered_tests(ignored_listing.stdout, allow_empty=True)
    needed = verify_registry(names, ignored, baseline, required, mode)
    verify_entries(shared.public_symbols(context, kind + "-elf-symbols", executable, env), mode)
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


def check_component(component, source):
    inputs.require(component["schema"] == "trnm.generation-streaming-dispatch-qualification.v40"
                   and component["status"] == "ACTUAL_NATIVE_DISPATCH_AND_MACHINE_READBACK_PASS"
                   and component["producer_native_execution_qualified"] is True
                   and component["source_interval_unchanged"] is True
                   and component["observer_and_readback_inputs_captured"] is True
                   and set(component["backends"]) == {"direct", "selfhost"}
                   and all(type(row["cases"]) is int and row["cases"] == 40
                           and type(row["native_calls"]) is int and row["native_calls"] > 0
                           for row in component["backends"].values()),
                   "Fresh dispatch component execution, readback or observer input capture failed")
    exact(component["backends"]["direct"]["native_calls"], component["backends"]["selfhost"]["native_calls"],
          "Fresh dispatch backend call observations differ")
    inputs.require(isinstance(component["source_sha256"], dict) and component["source_sha256"]
                   and isinstance(component["observation_input_sha256"], dict)
                   and component["observation_input_sha256"], "Fresh dispatch input capture is empty")
    for name, identity in component["observation_input_sha256"].items():
        exact(component["source_sha256"].get(name), identity, "A qualified observer input was not source captured")
    for name, identity in component["source_sha256"].items():
        inputs.require(name in source["sources"] and all(source["sources"][name][key] == identity[key]
                       for key in ("bytes", "sha256")), "Qualified component differs from triggering source")


def native_reader_inputs(source):
    capture = module_at("hia.platform.generation_streaming_dispatch_v40.qualify")
    result = {}
    for path, identity in capture.imported_sources().items():
        relative = path.relative_to(ROOT).as_posix()
        inputs.require(relative in source["sources"] and all(source["sources"][relative][key] == identity[key]
                       for key in ("bytes", "sha256")), "An actual native reader differs from triggering source")
        result[relative] = identity
    inputs.require(result, "Actual native reader import capture is empty")
    return result


def coordinator_readback(context, target, backend, mode, source, component, suites, env):
    roles = selected(mode)
    inputs.require(roles and backend in ("direct", "selfhost"), "Readback requires an explicit native profile")
    linker = module_at("hia.platform.generation_witness_constructor_v17.link_readback")
    fold_reader = module_at("hia.platform.generation_streaming_bulk_fold_v34.qualify_static")
    inputs.save(context / "native-reader-inputs-before.json", native_reader_inputs(source))
    receipts = {role: sorted(target.glob("debug/build/trnm-generation-prepare-boundary-*/out/"
                + spec["directory"] + "/" + spec["receipt"])) for role, spec in COORDINATORS.items()}
    for role, paths in receipts.items():
        inputs.require(bool(paths) == (role in roles), "Cargo emitted a missing or unselected coordinator archive")
    if len(roles) == 2:
        exact(sorted(str(path.parent.parent) for path in receipts["verify"]),
              sorted(str(path.parent.parent) for path in receipts["dispatch"]),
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
                check_archive_sources(actual, spec["profile"], source)
                if role == "verify":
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
                    fresh = component["backends"][backend]["build"]
                    for filename, key in (("dispatch-raw.o", "raw_sha256"), ("dispatch.o", "object_sha256"),
                                          (spec["archive"], "archive_sha256")):
                        exact(ordinary(directory / filename)["sha256"], fresh[key],
                              "Actual Cargo dispatch artifact differs from fresh component execution")
                    exact(actual["source_sha256"], fresh["source_sha256"], "Dispatch composition roster differs")
                    exact(actual["producer_sha256"], fresh["producer_sha256"], "Dispatch producer roster differs")
                    checked = fold_reader.object_readback(directory, role, spec["entry"],
                        actual["compiler_receipt"], directory / spec["archive"])
                obj, linked = directory / (role + ".o"), {}
                object_identity = ordinary(obj)
                for kind, suite in suites.items():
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
    inputs.save(context / "native-reader-inputs-after.json", native_reader_inputs(source))
    return result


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
    report = {"schema": "trnm.current-generation-retained-target.v40", "files": retained,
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


def complete_contexts(contexts):
    exact(sorted(contexts), sorted(name for name, _, _ in CONTEXTS), "A required current consumer context is missing")
    for name, backend, mode in CONTEXTS:
        row = contexts[name]
        inputs.require(row["status"] == "PASS" and row["backend"] == backend and row["mode"] == mode
                       and row["fresh_target"] is True and row["source_interval_unchanged"] is True
                       and set(row["suites"]) == set(PACKAGES)
                       and row["temporary_preflight"]["status"] == "PASS"
                       and row["temporary_preflight"]["bind_connect_accept_roundtrip"] is True
                       and row["retained_target"]["rebuildable_target_removed"] is True,
                       "A complete current consumer context has not passed")
        exact(sorted(row["coordinator_readback"]), sorted(selected(mode)), "A selected coordinator readback is missing")
        for records in row["coordinator_readback"].values():
            inputs.require(isinstance(records, list) and records and all(
                set(record["actual_executed_library_readback"]) == set(PACKAGES)
                and all(record["actual_executed_library_readback"].values()) for record in records),
                "A coordinator has no complete actual M12/Node ELF readback")
        for suite in row["suites"].values():
            executed = suite["executed"]
            inputs.require(executed["failed"] == 0 and executed["filtered"] == 0 and executed["passed"] > 0
                           and executed["ignored_tests_qualified"] is False
                           and executed["registered"] == len(suite["registry"])
                           == executed["passed"] + executed["ignored"],
                           "A complete current library has no unfiltered successful execution")
    for mode in ("verify", "dispatch", "verify-dispatch"):
        for kind in PACKAGES:
            direct = contexts["direct-" + mode]["suites"][kind]
            selfhost = contexts["selfhost-" + mode]["suites"][kind]
            exact(direct["registry"], selfhost["registry"], "Direct/Selfhost complete test registries differ")
            exact(direct["executed"], selfhost["executed"], "Direct/Selfhost complete test observations differ")
    for backend in ("direct", "selfhost"):
        for kind in PACKAGES:
            individual = set(contexts[backend + "-verify"]["suites"][kind]["registry"])
            individual.update(contexts[backend + "-dispatch"]["suites"][kind]["registry"])
            inputs.require(individual <= set(contexts[backend + "-verify-dispatch"]["suites"][kind]["registry"]),
                           "Combining coordinators removed an individually retained library test")


def qualify(input_receipt, expected_head, output):
    input_receipt, output = Path(input_receipt).resolve(strict=True), Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT), "Use fresh evidence outside the producer")
    output.mkdir(parents=True)
    result = {"schema": "trnm.generation-current-consumers-public-ci.v40", "status": "FAIL",
              "expected_head": expected_head, "root": str(ROOT), "contexts": {},
              "current_complete_active_libraries_qualified": False,
              "current_verify_and_dispatch_composition_qualified": False,
              "source_and_registry_intervals_unchanged": False,
              "historical_v39_qualification_reused": False,
              "historical_original_full_libraries_compared": False,
              "historical_original_verify59_compared": False,
              "historical_pq_profile_qualified": False,
              "all_retained_native_objects_requalified": False,
              "ignored_tests_qualified": False, "whole_chain_native": False, "production_activation": False}
    before = extra_before = registry_before = registry_metadata = env = python_before = None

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
        inputs.require(selected_inputs["input_schema"] == "trnm.hia-public-exact-ci-inputs.v6"
                       and prepared["producer_graph"]["schema"] == "trnm.generation-dispatch-producer-graph.v40",
                       "Current generation qualification requires its exact V6/V40 source authority")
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
        extra_before = shared.extra_compiled_snapshot(ROOT, expected_head)
        inputs.save(output / "source-before.json", before)
        inputs.save(output / "compiled-inputs-before.json", extra_before)
        cargo = Path(env["TRNM_HIA_RUSTC"]).with_name("cargo")
        inputs.run(output, "format", [cargo, "fmt", "--all", "--check"], cwd=ROOT / "trillionnium", env=env, timeout=180)
        for label, script in (("current-consumer-controls", "test_hia_generation_current_consumers_v40.py"),
                              ("current-observation-controls", "test_hia_generation_current_observation_v40.py"),
                              ("dispatch-consumer-controls", "test_hia_generation_dispatch_consumer_v40.py"),
                              ("observer-input-controls", "test_hia_dispatch_qualification_inputs_v40.py"),
                              ("registry-source-controls", "test_hia_registry_source_snapshot.py")):
            inputs.run(output, label, [sys.executable, "-B", CI_ROOT / script, "-v"], cwd=ROOT, env=env, timeout=180)
        inputs.run(output, "v40-graph-and-input-controls", [sys.executable, "-B",
            CI_ROOT / "test_hia_exact_ci_graph_v40.py", "--metadata", "--result", output / "graph-controls.json"],
            cwd=ROOT, env=env, timeout=300)
        default_metadata = inputs.run(output, "current-default-metadata", [cargo, "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", ROOT / "trillionnium/Cargo.toml"],
            cwd=ROOT / "trillionnium", env=env, timeout=180)
        graph, authority = reader.producer_graph(ROOT, expected_head)
        compat.require_authority(ROOT, graph, authority)
        observed = authority.validate_metadata(ROOT, graph, json.loads(default_metadata.stdout), env["CARGO_HOME"])
        exact(observed, prepared["producer_metadata"], "Actual current default metadata changed after preparation")
        result["actual_current_default_metadata"] = observed
        combined = ",".join("trnm-pon-node/" + COORDINATORS[role]["feature"] for role in selected("verify-dispatch"))
        metadata = inputs.run(output, "combined-registry-metadata", [cargo, "metadata", "--locked", "--offline",
            "--format-version=1", "--manifest-path", ROOT / "trillionnium/Cargo.toml", "--features", combined],
            cwd=ROOT / "trillionnium", env=env, timeout=180)
        registry_metadata = json.loads(metadata.stdout)
        registry_before = registry.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
        inputs.require(registry_before["locked_registry_packages"] == 162
                       and registry_before["active_registry_packages"] == 157,
                       "Combined selection changed the admitted current registry source domain")
        inputs.save(output / "registry-before.json", registry_before)
        inputs.run(output, "fresh-dispatch-component-both-backends", [sys.executable, "-B",
            ROOT / COORDINATORS["dispatch"]["profile"] / "qualify.py", "--output", output / "dispatch-component",
            "--compiler", env["HIA_NATIVE_COMPILER"], "--compiler-sha256", env["HIA_NATIVE_COMPILER_SHA256"]],
            cwd=ROOT, env=env, timeout=1800)
        component = json.loads((output / "dispatch-component/result.json").read_bytes())
        check_component(component, before)
        result["fresh_dispatch_component"] = ordinary(output / "dispatch-component/result.json")
        required, baseline = required_tests(), {}
        result["declared_coordinator_tests"] = required
        for name, backend, mode in CONTEXTS:
            context = output / name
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
                    context, target, backend, mode, before, component, row["suites"], runtime)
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
        complete_contexts(result["contexts"])
        reader.load_inputs(input_receipt, ROOT, expected_head)
        rust_context.check_cargo_context(ROOT / "trillionnium", env)
        result.update(status=SUCCESS, current_complete_active_libraries_qualified=True,
                      current_verify_and_dispatch_composition_qualified=True)
    except BaseException as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        failures = []
        for label, capture, expected in (
                ("source", lambda: inputs.source_snapshot(ROOT, expected_head), before),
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
                          current_complete_active_libraries_qualified=False,
                          current_verify_and_dispatch_composition_qualified=False)
        if result["status"] == SUCCESS:
            result["source_and_registry_intervals_unchanged"] = True
        inputs.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: report[key] for key in ("schema", "status", "expected_head")}))
    return 0 if report["status"] == SUCCESS else 1


if __name__ == "__main__":
    sys.exit(main())
