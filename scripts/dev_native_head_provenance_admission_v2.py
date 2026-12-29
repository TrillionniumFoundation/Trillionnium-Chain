#!/usr/bin/env python3
"""Explicit research-only strict provenance admission around the unchanged V1 runner.

This checks declared input multiplicity, not provenance truth or model usefulness.
It does not run a collector while preparing a profile and grants no owner authority.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

import dev_native_head_evaluation as native

PROFILE = "trnm-native-head-provenance-admission-v2"
PLAN = "trnm-native-head-provenance-component-plan-v2"
GUARD = "trnm-native-head-provenance-dispatch-guard-v2"
COMPLETION = "trnm-native-head-provenance-completion-v2"
SCOPE = "local-research-strict-declared-provenance"
RULE = "one-row-per-transitive-cluster-event-outcome-component"
BASELINE = "b5a8c4b0008c5edbda7e9388089b24716eccae2d"
ENTRYPOINT = "dev_native_head_provenance_admission_v2.py"
BASELINE_SOURCES = {
    "dev_native_head_evaluation.py": "ec485a427d19ad837f7dc111f3549f7127947e32c03344f0042667276c61b082",
    "dev_owned_evaluation.py": "280e4d127f2168ca085e540ebc95f608fc35768d09df463f921303393c775d81",
}
FALSE_FLAGS = dict(native.FALSE_FLAGS, provenance_authenticated=False,
                   component_independence_established=False)
FINISH = "PROVENANCE_COMPLETION.json"
FAILURE = "PROVENANCE_EXECUTION_FAILURE.json"
IDENTITIES = ("cluster_id", "source_event_sha256", "outcome_receipt_sha256")


def _source_bytes():
    base = Path(__file__).resolve().parent
    native.require(Path(native.__file__).resolve() == base / "dev_native_head_evaluation.py"
                   and Path(native.owned.__file__).resolve() == base / "dev_owned_evaluation.py",
                   "V2 reader imports must use the pinned adjacent V1 sources")
    result = {name: native.owned.read_bytes(base / name, 2 * 1024 * 1024)
              for name in (ENTRYPOINT, *BASELINE_SOURCES)}
    for name, expected in BASELINE_SOURCES.items():
        native.require(native.sha(result[name]) == expected, "V2 exact V1 baseline source differs")
    return result


def component_plan(admission):
    """Input-only topology; labels, features, weights and scored outputs are absent.

    The caller validates the complete V1 admission first. Training declarations
    retain V1's permission to refer to the same teacher event more than once.
    Every evaluated/next-use row must instead be its own provenance component.
    """
    rows = []
    for split in ("evaluation", "next_use"):
        for row in admission[split + "_rows"]:
            partition = row["partition"] if split == "evaluation" else "next_use"
            rows.append(dict(split=split, partition=partition, task_id=row["task_id"],
                             **{key: row[key] for key in IDENTITIES}))
    parents = list(range(len(rows)))

    def find(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    seen = {}
    for index, row in enumerate(rows):
        for field in IDENTITIES:
            key = field, row[field]
            if key in seen:
                parents[find(index)] = find(seen[key])
            else:
                seen[key] = index
    groups = {}
    for index, row in enumerate(rows):
        groups.setdefault(find(index), []).append(row)
    components = []
    for members in groups.values():
        native.require(len({(row["split"], row["partition"]) for row in members}) == 1,
                       "V2 provenance component crosses evaluation partitions or next-use")
        native.require(len(members) == 1,
                       "V2 requires one row per declared provenance component; aliases/shared sources refuse")
        row = members[0]
        identities = [[field, row[field]] for field in IDENTITIES]
        components.append(dict(component_sha256=native.digest(dict(schema=PLAN, identities=identities)),
                               **row))
    return dict(schema=PLAN, grouping_rule=RULE, protected_splits=["evaluation", "next_use"],
                components=sorted(components, key=lambda row: (row["split"], row["partition"], row["task_id"])))


def plan(admission_raw, expected_admission_sha256):
    native.hex_pin(expected_admission_sha256, "independent V1 admission")
    native.require(native.sha(admission_raw) == expected_admission_sha256,
                   "V2 original admission bytes differ")
    admission = native.validate_admission(native.owned.decode(admission_raw))
    components = component_plan(admission)
    sources = _source_bytes()
    return dict(schema=PROFILE, scope=SCOPE, baseline_commit=BASELINE,
                inner_admission_schema=native.ADMISSION,
                inner_admission_sha256=expected_admission_sha256,
                reader_source_sha256={name: native.sha(raw) for name, raw in sources.items()},
                component_plan=components, **FALSE_FLAGS)


def validate_profile(admission_raw, expected_admission_sha256, profile_raw, expected_profile_sha256):
    native.hex_pin(expected_profile_sha256, "independent V2 profile")
    native.require(native.sha(profile_raw) == expected_profile_sha256, "V2 profile bytes differ")
    expected = plan(admission_raw, expected_admission_sha256)
    native.require(native.canonical(native.owned.decode(profile_raw)) == native.canonical(expected),
                   "V2 frozen input-only profile differs")
    return expected


def _guard(profile, profile_raw, build_raw):
    return dict(schema=GUARD, scope=SCOPE, status="FROZEN_BEFORE_LOCAL_DISPATCH",
                profile_sha256=native.sha(profile_raw),
                admission_sha256=profile["inner_admission_sha256"],
                build_manifest_sha256=native.sha(build_raw), **FALSE_FLAGS)


def _review(root, expected_admission_sha256, expected_profile_sha256, *, completed):
    root = Path(root).absolute()
    before = native.inventory(root, excluded=(FINISH,))
    native.require(FAILURE not in before, "failed V2 execution cannot qualify as NoUpdate")
    admission_raw = native.owned.read_bytes(root / "V1_ADMISSION.json", native.MAX_JSON)
    profile_raw = native.owned.read_bytes(root / "V2_PROFILE.json", native.MAX_JSON)
    profile = validate_profile(admission_raw, expected_admission_sha256,
                               profile_raw, expected_profile_sha256)
    admission = native.validate_admission(native.owned.decode(admission_raw))
    build_raw = native.owned.read_bytes(root / "BUILD_MANIFEST.json", native.MAX_JSON)
    native.validate_build(build_raw, admission)
    native.require(native.canonical(native.owned.read_json(root / "DISPATCH_GUARD.json")) ==
                   native.canonical(_guard(profile, profile_raw, build_raw)), "V2 dispatch guard differs")
    for name, expected in _source_bytes().items():
        native.require(native.owned.read_bytes(root / "guard-sources" / name, 2 * 1024 * 1024) == expected,
                       "V2 retained reader source differs")
    original = root / "native-v1"
    native.require(native.owned.read_bytes(original / "ADMISSION.json", native.MAX_JSON) == admission_raw
                   and native.owned.read_bytes(original / "BUILD_MANIFEST.json", native.MAX_JSON) == build_raw,
                   "V2 inner frozen input bytes differ")
    result = native.review(original, expected_admission_sha256)
    for key in native.FALSE_FLAGS:
        native.require(result[key] is False, "V2 inner authority promotion")
    native.require(native.inventory(root, excluded=(FINISH,)) == before,
                   "V2 archive changed during readback")
    report = dict(schema=COMPLETION, scope=SCOPE, status="COMPLETED_LOCAL_RESEARCH_PROVENANCE_V2",
                  admission_sha256=expected_admission_sha256, profile_sha256=expected_profile_sha256,
                  native_completion_sha256=before["native-v1/COMPLETION.json"]["sha256"],
                  local_decision=result["selection"]["decision"], selection=result["selection"],
                  next_use=result["next_use"], cost_scope=result["cost_scope"],
                  total_owned_cpu_ns=result["total_owned_cpu_ns"],
                  total_owned_wall_ns=result["total_owned_wall_ns"],
                  component_plan=profile["component_plan"], artifacts=before, **FALSE_FLAGS)
    if completed:
        native.require(native.canonical(native.owned.read_json(root / FINISH)) == native.canonical(report),
                       "V2 completion replay differs")
    return report


def review(root, expected_admission_sha256, expected_profile_sha256):
    return _review(root, expected_admission_sha256, expected_profile_sha256, completed=True)


def execute(admission_path, build_manifest_path, profile_path, output,
            expected_admission_sha256, expected_profile_sha256):
    # All admission/plan checks precede archive creation and any native dispatch.
    admission_raw = native.owned.read_bytes(admission_path, native.MAX_JSON)
    profile_raw = native.owned.read_bytes(profile_path, native.MAX_JSON)
    profile = validate_profile(admission_raw, expected_admission_sha256,
                               profile_raw, expected_profile_sha256)
    admission = native.validate_admission(native.owned.decode(admission_raw))
    build_raw = native.owned.read_bytes(build_manifest_path, native.MAX_JSON)
    native.validate_build(build_raw, admission)
    sources = _source_bytes()
    native.require({name: native.sha(raw) for name, raw in sources.items()} == profile["reader_source_sha256"],
                   "V2 source changed before freezing")
    root = Path(output).absolute()
    native.require(".." not in root.parts and root.parent.resolve() == root.parent,
                   "unredirected V2 output parent required")
    root.mkdir(mode=0o700, exist_ok=False)
    try:
        (root / "guard-sources").mkdir(mode=0o700)
        native.write_raw_new(root / "V1_ADMISSION.json", admission_raw)
        native.write_raw_new(root / "V2_PROFILE.json", profile_raw)
        native.write_raw_new(root / "BUILD_MANIFEST.json", build_raw)
        for name, raw in sources.items():
            native.write_raw_new(root / "guard-sources" / name, raw)
        native.write_new(root / "DISPATCH_GUARD.json", _guard(profile, profile_raw, build_raw))
        # The unchanged V1 runner rechecks the independently pinned captured bytes.
        # It never receives the original caller paths after this freeze.
        native.execute(root / "V1_ADMISSION.json", root / "BUILD_MANIFEST.json",
                       root / "native-v1", expected_admission_sha256)
        result = _review(root, expected_admission_sha256, expected_profile_sha256, completed=False)
        native.write_new(root / FINISH, result)
        return result
    except BaseException as error:
        native.write_new(root / FAILURE, dict(schema=COMPLETION + "/failure", scope=SCOPE,
                         status="FAILED_OR_UNKNOWN_NOT_NOUPDATE", error_type=type(error).__name__,
                         error_message=str(error)[:1024], **FALSE_FLAGS))
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("plan")
    prepare.add_argument("--admission", required=True, type=Path)
    prepare.add_argument("--private-output", required=True, type=Path)
    run = commands.add_parser("execute")
    run.add_argument("--admission", required=True, type=Path)
    run.add_argument("--build-manifest", required=True, type=Path)
    run.add_argument("--profile", required=True, type=Path)
    run.add_argument("--output", required=True, type=Path)
    read = commands.add_parser("review")
    read.add_argument("--output", required=True, type=Path)
    for command in (prepare, run, read):
        command.add_argument("--admission-sha256", required=True)
    for command in (run, read):
        command.add_argument("--profile-sha256", required=True)
    args = parser.parse_args(argv)
    if args.command == "plan":
        raw = native.owned.read_bytes(args.admission, native.MAX_JSON)
        profile = plan(raw, args.admission_sha256)
        path = args.private_output.absolute()
        native.require(".." not in path.parts and path.parent.resolve() == path.parent,
                       "unredirected private profile parent required")
        pin = native.write_new(path, profile)
        result = dict(schema=PROFILE, status="PREPARED_DECLARED_PROVENANCE_PROFILE",
                      profile_sha256=pin, **FALSE_FLAGS)
    elif args.command == "execute":
        result = execute(args.admission, args.build_manifest, args.profile, args.output,
                         args.admission_sha256, args.profile_sha256)
    else:
        result = review(args.output, args.admission_sha256, args.profile_sha256)
    print(native.canonical({key: value for key, value in result.items()
                            if key in {"schema", "status", "profile_sha256", "local_decision", *FALSE_FLAGS}}).decode())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, OSError, KeyError) as error:
        print(native.canonical(dict(schema=PROFILE + "/refusal", scope=SCOPE,
                                    status="REFUSED_OR_FAILED_NOT_NOUPDATE",
                                    error_type=type(error).__name__, error_message=str(error)[:1024],
                                    **FALSE_FLAGS)).decode(), file=sys.stderr)
        raise SystemExit(1) from error
