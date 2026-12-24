"""Independent original/default/native producers and current-ready comparison.

The frozen original graph remains exact; the two current profiles share one
actual reviewed current serde157 Cargo.lock. Historical original uses its exact serde149 lock. All three producer bundles are independently
admitted before any of their Node executables run in the comparison stage.
"""
from __future__ import annotations
import argparse
import errno
import json
import os
from pathlib import Path
import shutil
import subprocess

from hia.platform.node_authenticated_ingress import qualify as legacy
from hia.platform.node_authenticated_ingress import ready_current_dependency_v2 as dependency
from hia.platform.node_authenticated_ingress.ready_build_v1 import build as ready_build
from hia.platform.node_authenticated_ingress.ready_current_support import (
    ROOT, NAMES, NATIVE, READY_FILES, READY_MANIFEST, CURRENT_QUALIFIER, CURRENT_SUPPORT,
    exact_current_copy, exact_hook, require, verify_ready_publication, verify_workers,
)

PROFILE_NAMES = (
    "TRNM_NODE_INIT_IO_PROFILE", "TRNM_TCP_FRAME_PROFILE",
    "TRNM_SOCKET_NONBLOCKING_PROFILE", "TRNM_SOCKET_NODELAY_PROFILE",
    "TRNM_SOCKET_PEER_ADDR_PROFILE", "TRNM_SOCKET_TIMEOUT_PROFILE",
    "TRNM_SQLITE_RESERVE_GROWTH_PROFILE", "TRNM_MEMPOOL_QOS_PROFILE",
)
UNSELECTED_MARKET_PROFILE = "TRNM_MARKET_REPUTATION_PROFILE"
UNSELECTED_PROFILES = (UNSELECTED_MARKET_PROFILE, "TRNM_REQUEST_STATUS_PROFILE", "TRNM_WORKER_JOURNAL_READ_FRAMING_PROFILE")
NATIVE_PROFILES = dict.fromkeys(PROFILE_NAMES, "selfhost")
OLD_LOCK = {"bytes": 42397, "sha256": "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f"}
PRODUCER_SCHEMA = "trnm.node-ingress-entry-ready-producer.v2"
CURRENT_QUALIFIER_V2 = "hia/platform/node_authenticated_ingress/ready_v2.py"
CURRENT_DEPENDENCY_V2 = "hia/platform/node_authenticated_ingress/ready_current_dependency_v2.py"


def manifest_digest(rows):
    return legacy.identity(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())["sha256"]


def profile_map(profile):
    return NATIVE_PROFILES.copy() if profile == "native" else dict.fromkeys(PROFILE_NAMES)


class Qualification(legacy.Qualification):
    def command(self, label, argv, cwd, *, env=None, timeout=180):
        raw, receipt = super().command(label, argv, cwd, env=env, timeout=timeout)
        if label in {"compile-original", "compile-default", "compile-native"}:
            used = env or self.env
            receipt["native_compile_profiles"] = {name: used.get(name) for name in PROFILE_NAMES}
            legacy.write_json(self.stages / label / "receipt.json", receipt)
        return raw, receipt

    def compile(self, label, tree_label, features):
        before = {name: self.env.pop(name, None) for name in (*PROFILE_NAMES, *UNSELECTED_PROFILES)}
        require(not any(value is not None for value in before.values()),
                "unexpected inherited selected x64 compile profile")
        if label == "native":
            self.env.update(NATIVE_PROFILES)
        try:
            if label == "original":
                require(legacy.file_identity(self.trees[tree_label]["path"] / "trillionnium/Cargo.lock") == OLD_LOCK,
                        "historical original exact lock differs")
                return super().compile(label, tree_label, features)
            return dependency.compile_current(self, label, tree_label, features)
        finally:
            for name in PROFILE_NAMES:
                self.env.pop(name, None)


def context(repository, output):
    actual = output / "native-rebuild"
    ready = ready_build(actual)
    verify_ready_publication(repository, actual, ready)
    original = output / "original-source"
    frozen = legacy.original_copy(repository, original)
    current = output / "current-source"
    current_inputs, missing = exact_current_copy(repository, current, ready)
    locks = {"historical": legacy.file_identity(original / "trillionnium/Cargo.lock"),
             "current": legacy.file_identity(current / "trillionnium/Cargo.lock")}
    require(locks["historical"] == OLD_LOCK, "historical original lock changed")
    require(locks["current"] == dependency.require_current_lock(repository) == dependency.require_current_lock(current),
            "current locked graph changed")
    hooks = {"original": exact_hook(original, legacy.regular(repository, legacy.REFERENCE)),
             "current": exact_hook(current)}
    owned = dict(ready["source_inputs"])
    for name in (CURRENT_QUALIFIER, CURRENT_SUPPORT, CURRENT_QUALIFIER_V2, CURRENT_DEPENDENCY_V2):
        current_identity = legacy.file_identity(repository / name)
        require(name in current_inputs and current_inputs[name] == current_identity, "current versioned qualification source closure differs")
        owned[name] = current_identity
    return ready, owned, frozen, original, current, current_inputs, missing, locks, hooks


def check_current(repository, owned, current_inputs, lock):
    legacy.check_current(repository, owned, current_inputs)
    require(dependency.require_current_lock(repository) == lock,
            "current locked graph changed")


def binary_images(binary, profile, repository, ready):
    raw = binary.read_bytes()
    images = {}
    for name in NAMES:
        source = legacy.regular(repository, NATIVE + name + "_ready_v1.elf")
        require(legacy.file_identity(source) == ready["images"][name]["ready"], "ready source differs")
        count = raw.count(source.read_bytes())
        require(count == (1 if profile == "native" else 0),
                "unexpected complete ready image in actual linked " + profile + ": " + name)
        images[name] = count
    return images


def producer(output, profile, repository=ROOT, *, target=None, compiled_source_cache=None):
    legacy.validate_environment(os.environ)
    require(profile in ("original", "default", "native"), "unknown actual producer profile")
    roots = [repository, output / "original-source", output / "current-source"]
    if compiled_source_cache is not None:
        roots.append(compiled_source_cache)
    legacy.validate_cargo_configuration(os.environ, roots)
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=repository, check=True)
    output.mkdir(mode=0o700)
    ready, owned, frozen, original, current, current_inputs, missing, locks, hooks = context(repository, output)
    q = Qualification(repository, output, target)
    reconstructed = original if profile == "original" else current
    expected = legacy.snapshot(reconstructed)
    tree = reconstructed
    materialization = "fresh_independent_snapshot"
    if compiled_source_cache is not None:
        cache = compiled_source_cache.absolute()
        require(cache.resolve(strict=True) == cache and cache.is_dir()
                and legacy.snapshot(cache) == expected,
                "read-only compile source cache differs from independent reconstruction")
        tree, materialization = cache, "verified_readonly_source_cache"
    q.bind_tree(profile, tree)
    built = q.compile(profile, profile, ["--all-features"] if profile == "native" else [])
    require(built["process"]["native_compile_profiles"] == profile_map(profile),
            "actual native compile profile scope differs")
    listing_raw, listing = q.invoke(profile, "list", ["--list"], timeout=20)
    names = legacy.check_names(profile, listing_raw)
    images = binary_images(q.binaries[profile]["path"], profile, repository, ready)
    q.check_tree(profile)
    check_current(repository, owned, current_inputs, locks["current"])
    report = {
        "schema": PRODUCER_SCHEMA, "status": "BUILT_RUNTIME_NOT_RUN",
        "profile": profile, "baseline": legacy.BASELINE, "original": frozen,
        "source_inputs": owned, "current_source_inputs": current_inputs,
        "sparse_omitted_paths": missing, "locked_graphs": locks,
        "historical_and_current_locks_equal": locks["historical"] == locks["current"],
        "reference_hooks": hooks, "compiled_source_inputs": q.trees[profile]["manifest"],
        "compiled_source_root": str(tree), "native_rebuild": ready,
        "source_materialization": {"kind": materialization,
            "independent_reconstruction": str(reconstructed),
            "compiled_manifest_sha256": manifest_digest(expected)},
        "compiler": q.compiler, "build": built, "available_test_names": names,
        "list_process": listing, "complete_ready_images": images,
        "production_activation": False,
    }
    legacy.write_json(output / "producer.json", report)
    bundle = legacy.pack_bundle(output, profile, report)
    require(legacy.file_identity(bundle / "node-tests") == built["binary"],
            "produced Node binary changed during publication")
    q.check_tree(profile)
    check_current(repository, owned, current_inputs, locks["current"])
    return report


def admit_bundle(bundle, profile, q, ready, owned, frozen, current_inputs, missing, locks, hooks, repository):
    require(locks == {"historical": OLD_LOCK, "current": dependency.CURRENT_LOCK},
            "exact V2 historical/current dependency lock authority differs")
    manifest, observed = legacy.bundle_contents(bundle, profile)
    require(observed.get("schema") == PRODUCER_SCHEMA and observed.get("status") == "BUILT_RUNTIME_NOT_RUN"
            and observed.get("profile") == profile and observed.get("baseline") == legacy.BASELINE
            and observed.get("production_activation") is False, "wrong entry-ready producer result")
    require(observed["source_inputs"] == owned and observed["current_source_inputs"] == current_inputs
            and observed["sparse_omitted_paths"] == missing,
            "producer and consumer did not capture the same current candidate")
    require(manifest["current_source_set_sha256"] == manifest_digest(current_inputs)
            and observed["original"] == frozen and observed["reference_hooks"] == hooks,
            "producer and consumer frozen/current source identities differ")
    require(observed["locked_graphs"] == locks
            and observed["historical_and_current_locks_equal"] == (locks["historical"] == locks["current"]),
            "producer substituted historical/current locked graph")
    require(observed["native_rebuild"] == ready, "producer ready native reconstruction differs")
    actual = bundle / "native-rebuild"
    verify_ready_publication(repository, actual, ready)
    for name, path in (
        ("authenticated_request", "original/native/request.elf"),
        ("test_only_hang", "original/test-only-hang.elf"),
        ("test_only_io", "original/test-only-io.elf"),
    ):
        require(legacy.file_identity(legacy.regular(actual, path)) == ready["images"][name]["original"],
                "producer supplied different historical native executable bytes")
    tree_label = "original" if profile == "original" else "current"
    if profile == "original":
        require(locks["historical"] == OLD_LOCK, "historical original exact lock differs")
        built = legacy.validate_build_report(profile, observed, bundle, q.trees[tree_label]["manifest"], q.compiler)
    else:
        built = dependency.validate_current_build_report(profile, observed, bundle, q.trees[tree_label]["manifest"], q.compiler)
    require(built["process"]["native_compile_profiles"] == profile_map(profile),
            "producer actual native compile profile scope differs")
    executable = q.output / ("node-tests-" + profile)
    require(not executable.exists(), "producer executable already admitted")
    binary = legacy.regular(bundle, "node-tests")
    images = binary_images(binary, profile, repository, ready)
    require(images == observed["complete_ready_images"], "producer complete ready image inventory differs")
    shutil.copyfile(binary, executable)
    executable.chmod(0o700)
    require(legacy.file_identity(executable) == built["binary"], "imported Node executable changed")
    q.binaries[profile] = {"path": executable, "identity": built["binary"], "tree": tree_label}
    return {"bundle_manifest": manifest, "producer": observed}


def integrity_controls(bundle, q, ready, owned, frozen, current_inputs, missing, locks, hooks, repository):
    directory = q.output / "integrity-controls"
    directory.mkdir(mode=0o700)
    observations = []
    before = {name: legacy.file_identity(row["path"]) for name, row in q.binaries.items()}

    def clone(source, destination):
        if Path(source).name == "node-tests":
            try:
                return os.link(source, destination)
            except OSError as error:
                if error.errno != errno.EXDEV:
                    raise
        return shutil.copyfile(source, destination)

    for label, expected in (
        ("native-image-byte", "Producer artifact bytes differ"),
        ("current-source", "same current candidate"),
        ("frozen-original", "frozen/current source identities differ"),
        ("locked-graph", "substituted historical/current locked graph"),
        ("ready-identity", "ready native reconstruction differs"),
        ("relaxed-profile", "relaxed the original Node test profile"),
        ("native-compile-profile", "actual native compile profile scope differs"),
    ):
        where = directory / label
        where.mkdir()
        fixture = where / "bundle"
        shutil.copytree(bundle, fixture, copy_function=clone)
        descriptor = legacy.read_json(fixture / "bundle.json")
        observed = legacy.read_json(fixture / "producer.json")
        changed = []
        if label == "native-image-byte":
            name = "native-rebuild/authenticated_request_ready_v1.elf"
            path = fixture / name
            raw = bytearray(path.read_bytes())
            raw[-1] ^= 1
            path.write_bytes(raw)
            changed.append(name)
            # Deliberately retain the old bundle SHA.
        else:
            if label == "current-source":
                observed["source_inputs"][legacy.INGRESS]["sha256"] = "0" * 64
            elif label == "frozen-original":
                observed["original"]["source_inputs"][legacy.INGRESS]["git_blob"] = "0" * 40
            elif label == "locked-graph":
                observed["locked_graphs"]["historical"] = {"bytes": 0, "sha256": "0" * 64}
            elif label == "ready-identity":
                observed["native_rebuild"]["images"]["authenticated_request"]["ready"]["sha256"] = "0" * 64
            elif label == "native-compile-profile":
                process_name = "stages/compile-native/receipt.json"
                process = legacy.read_json(fixture / process_name)
                process["native_compile_profiles"][PROFILE_NAMES[0]] = None
                legacy.write_json(fixture / process_name, process)
                observed["build"]["process"] = process
                changed.append(process_name)
            else:
                raw_name = "stages/compile-native/stdout.raw"
                process_name = "stages/compile-native/receipt.json"
                raw_path = fixture / raw_name
                events = [json.loads(line) for line in raw_path.read_bytes().splitlines()]
                artifacts = [row for row in events if row.get("reason") == "compiler-artifact"]
                selected = [row for row in artifacts if row["target"]["name"] == "trnm_pon_node"
                            and row.get("executable") and row["profile"].get("test")]
                require(len(selected) == 1, "wrong actual producer control input")
                selected[0]["profile"]["debuginfo"] = 0
                raw_path.write_bytes(b"".join(json.dumps(row,separators=(",",":")).encode()+b"\n" for row in events))
                process = legacy.read_json(fixture / process_name)
                process["stdout"] = legacy.file_identity(raw_path)
                legacy.write_json(fixture / process_name, process)
                observed["build"]["artifact"] = selected[0]
                observed["build"]["cargo_artifacts"] = artifacts
                observed["build"]["process"] = process
                changed.extend((raw_name, process_name))
            legacy.write_json(fixture / "producer.json", observed)
            changed.append("producer.json")
            for name in changed:
                descriptor["files"][name] = legacy.file_identity(fixture / name)
            legacy.write_json(fixture / "bundle.json", descriptor)
        try:
            admit_bundle(fixture, "native", q, ready, owned, frozen, current_inputs, missing, locks, hooks, repository)
        except ValueError as error:
            require(expected in str(error), "integrity control failed differently: " + label + ": " + str(error))
            record = {"name": label, "refused": True, "error": str(error), "actual_node_processes": 0,
                      "mutated_files": {n: legacy.file_identity(fixture / n) for n in changed}}
            legacy.write_json(where / "observation.json", record)
            observations.append(record)
        else:
            raise ValueError("current consumer accepted damaged producer evidence: " + label)
        for name in changed:
            dest = where / "changed" / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(fixture / name, dest)
        shutil.rmtree(fixture)
        require({n: legacy.file_identity(r["path"]) for n,r in q.binaries.items()} == before,
                "integrity control changed admitted executable")
    return observations


def compare(output, bundles, repository=ROOT):
    legacy.validate_environment(os.environ)
    require(set(bundles) == {"original","default","native"}
            and len({p.resolve(strict=True) for p in bundles.values()}) == 3,
            "compare requires three distinct actual producer bundles")
    output.mkdir(mode=0o700)
    ready, owned, frozen, original, current, current_inputs, missing, locks, hooks = context(repository, output)
    q = Qualification(repository, output, None)
    q.bind_tree("original", original)
    q.bind_tree("current", current)
    report = {"schema": "trnm.node-authenticated-ingress-entry-ready-qualification.v2",
              "status": "IN_PROGRESS", "original": frozen, "current_source_inputs": current_inputs,
              "source_inputs": owned, "sparse_omitted_paths": missing, "locked_graphs": locks,
              "historical_and_current_locks_equal": locks["historical"] == locks["current"],
              "reference_hooks": hooks, "native_rebuild": ready, "compiler": q.compiler,
              "compiled_source_inputs": {k:v["manifest"] for k,v in q.trees.items()},
              "producers": {}, "retained_tests": {}, "comparisons": {}, "fault_tests": None,
              "production_activation": False, "real_socket_replay_dispatch_owner": "retained Rust Node"}
    for profile in ("original","default","native"):
        report["producers"][profile] = admit_bundle(
            bundles[profile],profile,q,ready,owned,frozen,current_inputs,missing,locks,hooks,repository)
    report["integrity_controls"] = integrity_controls(
        bundles["native"],q,ready,owned,frozen,current_inputs,missing,locks,hooks,repository)
    report["environment_controls"] = legacy.environment_controls(q)
    report["configuration_controls"] = legacy.configuration_controls(q)
    report["retained_execution_controls"] = legacy.retained_execution_controls(q)
    legacy.write_json(output / "progress.json",report)
    size = ready["images"]["authenticated_request"]["ready"]["bytes"]
    for profile in ("original","default","native"):
        names,_ = q.invoke(profile,"list-again",["--list"],timeout=20)
        legacy.check_names(profile,names)
        report["retained_tests"][profile] = []
        for i,name in enumerate(legacy.RETAINED):
            raw,receipt = q.invoke(profile,"retained-"+str(i),["--exact",name,"--nocapture","--test-threads=1"])
            verify_workers(profile,receipt,size)
            report["retained_tests"][profile].append({**legacy.retained_observation(name,raw),"process":receipt})
        report["comparisons"][profile] = {}
        for mode in ("authentication","sockets","recovery"):
            raw,receipt = q.invoke(profile,"compare-"+mode,["--exact",legacy.TEST,"--nocapture","--test-threads=1"],mode=mode)
            rows = legacy.records(raw)
            require(rows and len({r["name"] for r in rows})==len(rows),"missing or duplicate observations")
            verify_workers(profile,receipt,size,require_worker=profile=="native")
            if profile != "original":
                require(rows==report["comparisons"]["original"][mode]["rows"],
                        "actual historical and candidate owner observations differ: "+profile+"/"+mode)
            if profile == "native":
                require(rows==report["comparisons"]["default"][mode]["rows"],
                        "actual same-current-graph default and ready observations differ: "+mode)
            report["comparisons"][profile][mode]={"rows":rows,"process":receipt}
        if profile=="native":
            raw,receipt=q.invoke(profile,"fault-tests",[legacy.FAULT_PREFIX,"--nocapture","--test-threads=1"],timeout=120)
            for name in legacy.FAULTS:
                require(("test "+legacy.FAULT_PREFIX+name+" ... ok").encode() in raw,
                        "fault method not actually executed: "+name)
            require(b"7 passed; 0 failed" in raw,"unexpected actual fault test count")
            sizes={r["ready"]["bytes"] for r in ready["images"].values()}
            require(all(r["image_bytes"] in sizes for r in receipt["actual_native_workers"]),
                    "fault path executed an unreviewed ready image")
            report["fault_tests"]={"names":list(legacy.FAULTS),"process":receipt}
        legacy.write_json(output / "progress.json",report)
    check_current(repository,owned,current_inputs,locks["current"])
    q.check_tree("original")
    q.check_tree("current")
    report["status"]="PASS"
    report["scope"]="exact historical original and same-current-graph default/entry-ready selected owner"
    report["native_worker_count"]=(sum(len(r["process"]["actual_native_workers"]) for r in report["comparisons"]["native"].values())
        +sum(len(r["process"]["actual_native_workers"]) for r in report["retained_tests"]["native"])
        +len(report["fault_tests"]["process"]["actual_native_workers"]))
    legacy.write_json(output / "qualification.json",report)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage",required=True,choices=("original","default","native","compare"))
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--cargo-target",type=Path)
    parser.add_argument("--original-bundle",type=Path)
    parser.add_argument("--default-bundle",type=Path)
    parser.add_argument("--native-bundle",type=Path)
    parser.add_argument("--compiled-source-cache",type=Path)
    a=parser.parse_args()
    output=a.output.absolute()
    require(not output.exists() and not output.resolve().is_relative_to(ROOT),"fresh external output required")
    supplied={"original":a.original_bundle,"default":a.default_bundle,"native":a.native_bundle}
    if a.stage=="compare":
        require(not a.cargo_target and not a.compiled_source_cache and all(supplied.values()),
                "compare requires all three independent producer bundles and no Cargo compilation")
        r=compare(output,{k:p.absolute() for k,p in supplied.items()})
        print(json.dumps({"status":r["status"],"baseline":legacy.BASELINE,
                          "native_image":r["native_rebuild"]["images"]["authenticated_request"]["ready"],
                          "profile_count":len(r["producers"]),
                          "retained_test_invocations":sum(map(len,r["retained_tests"].values())),
                          "fault_method_count":len(r["fault_tests"]["names"]),
                          "actual_native_workers":r["native_worker_count"],
                          "locked_graphs":r["locked_graphs"]},sort_keys=True))
    else:
        require(not any(supplied.values()),"producer cannot consume prebuilt Node artifacts")
        r=producer(output,a.stage,target=a.cargo_target,compiled_source_cache=a.compiled_source_cache)
        print(json.dumps({"status":r["status"],"profile":r["profile"],"binary":r["build"]["binary"],
                          "available_test_names":len(r["available_test_names"])},sort_keys=True))

if __name__=="__main__":
    main()
