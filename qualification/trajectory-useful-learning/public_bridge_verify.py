"""Check source, dependency and native test observations for three isolated bridge builds."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import tomllib

import public_bridge_candidate as b


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_repo(folder, revision):
    require(b.git(folder, "rev-parse", "HEAD").decode().strip() == revision, "revision")
    require(not b.git(folder, "status", "--porcelain", "--untracked-files=all"), "dirty source")


def graph(folder, cache):
    chain = folder / "Trillionnium-Chain"
    check_repo(chain, b.CHAIN)
    lock = chain / b.PROFILE / "Cargo.lock"
    packages = tomllib.loads(lock.read_text())["package"]
    hashes = {(item["name"], item["version"]): item["checksum"]
              for item in packages if "checksum" in item}
    metadata = json.loads((folder / "meta.json").read_bytes())
    paths, archives = {}, {}
    for item in metadata["packages"]:
        name, version = item["name"], item["version"]
        if item["source"] is None:
            paths[name] = str(Path(item["manifest_path"]).resolve().relative_to(folder))
        else:
            key = f"{name}-{version}.crate"
            actual = sha256((cache / key).read_bytes()).hexdigest()
            require(actual == hashes[name, version] and key not in archives, "registry archive")
            archives[key] = actual
    require(len(paths) == 7 and len(archives) == 90 and len(packages) == 142, "graph size")
    return dict(paths=paths, lock_records=len(packages), archives_verified=len(archives),
                registry_sha256=sha256(json.dumps(archives, sort_keys=True).encode()).hexdigest(),
                profile_lock_sha256=sha256(lock.read_bytes()).hexdigest())


def passed(log, expected, ignored=0):
    entries = re.findall(r"^test (\S+) \.\.\. ok$", log, flags=re.MULTILINE)
    results = re.findall(r"^test result: ok\. (\d+) passed; 0 failed; (\d+) ignored; "
                         r"0 measured; 0 filtered out;", log, flags=re.MULTILINE)
    require(not re.search(r"^error|FAILED", log, re.MULTILINE), "test failure")
    require(len(entries) == len(set(entries)) == expected == sum(int(n) for n, _ in results)
            and sum(int(n) for _, n in results) == ignored, "test accounting")
    return set(entries)


def rejection(log):
    missing = re.findall(r"^error\[E0599\]: no method named `(\w+)` found for struct "
                         r"`LearningArtifactOwnerService`", log, flags=re.MULTILINE)
    require(sorted(missing) == ["prepare_dataset_revocation"] + ["publish_dataset_revocation"] * 2
            and len(re.findall(r"^error\[", log, flags=re.MULTILINE)) == 3, "unexpected diagnostic")
    return sorted(missing)


def report(original, main, candidate, cache):
    check_repo(original / "hepta-private-ci", b.REVOKE)
    check_repo(main / "hepta-private-ci", b.MAIN)
    graph_data = graph(original, cache)
    require(graph(main, cache) == graph(candidate, cache) == graph_data, "dependency drift")
    source = json.loads((candidate / "src.json").read_bytes())
    base = b.pinned_files(main / "hepta-private-ci", b.MAIN, b.INPUTS)
    donor = b.pinned_files(original / "hepta-private-ci", b.REVOKE, (b.ART,))
    merged = b.candidate(base, donor)
    expected_files = b.manifest({p: v for p, v in merged.items() if base.get(p) != v})
    require(source["candidate_sha256"] == b.stamp(merged)
            and source["changed"] == expected_files
            and source["base_sha256"] == b.stamp(base)
            and source["upstream_artifacts_sha256"] == b.stamp(donor)
            and source["profile_lock_sha256"] == graph_data["profile_lock_sha256"]
            and (source["chain"], source["hepta_main"], source["revocation_source"]) ==
                (b.CHAIN, b.MAIN, b.REVOKE), "source manifest")
    root = candidate / "hepta-private-ci"
    files = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    require(files == merged, "candidate source drift")
    for ext in ("toml", "lock"):
        harness = (candidate / "owner-tests" / ("Cargo." + ext)).read_bytes()
        require(harness == (b.HERE / ("public_bridge_owner." + ext)).read_bytes() and
                sha256(harness).hexdigest() == source["owner_" + ext + "_sha256"], "owner harness")
    baseline = passed((original / "test.log").read_text(), 24)
    actual = passed((candidate / "test.log").read_text(), 24)
    subset = passed((main / "subset.log").read_text(), 23)
    errors = rejection((main / "test.log").read_text())
    revocation = "authorized_durable_dataset_revocation_closes_original_selected_cell_owner"
    require(baseline == actual and baseline - subset == {revocation} and
            "nine_real_tcp_members_reach_complete_readback_and_exact_sealed_fds" in actual,
            "missing original integration test")
    owner = passed((candidate / "owner-tests.log").read_text(), 200, ignored=2)
    for name in ("bridge_drain_blocks_preparation_and_publication_even_after_restart",
                 "bridge_retry_checks_the_original_registry_and_witness_files",
                 "owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen",
                 "durable_revocation_resumes_each_explicit_commit_boundary",
                 "revocation_requires_installed_matching_notice_before_any_checkpoint"):
        require(any(test.endswith("::" + name) for test in owner), "missing owner test")
    return dict(source=source, dependencies=graph_data, original_passed=len(baseline),
                main_subset_passed=len(subset), main_e0599=errors, candidate_passed=len(actual),
                bridge_tests=sorted(actual), owner_passed=len(owner), owner_ignored_workers=2,
                owner_test_names_sha256=sha256("\n".join(sorted(owner)).encode()).hexdigest(),
                consensus=False, production=False, user_trajectories=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("original", "main", "candidate", "cache"):
        parser.add_argument(arg, type=lambda p: Path(p).resolve(strict=True))
    args = parser.parse_args()
    print(json.dumps(report(**vars(args)), sort_keys=True, indent=2))
