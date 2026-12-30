"""Current pidfd qualification with the original subreaper behavior denominator.

The original constructor, nine concurrency cases, eighteen typed scenarios,
twenty callback scenarios, Rust oracle and ABI are unchanged. Only the current
pidfd publication reader is a new explicit source-domain adapter.
"""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import os
import re
import sys
import traceback
from hia.platform.worker_subreaper_consumer_v1 import qualify as original
from hia.platform.worker_subreaper_consumer_v1 import publish as retained_subreaper
from hia.platform.worker_subreaper_consumer_v1 import provenance, source_contract, libc_profile
from hia.platform.worker_proc_children_consumer_v1 import coexist as retained_pidfd
from . import publish as upstream

ROOT = upstream.ROOT
PREFIX = "hia/platform/worker_followup_main_profile_source_v1/"
SELF = PREFIX + "qualify_subreaper.py"
ASSETS = ROOT / "hia/platform/worker_subreaper_consumer_v1"
LOADED = Path(__file__).read_bytes()
need, identity, encoded = upstream.need, upstream.identity, upstream.encoded
save, execute, clean_env = original.save, original.execute, original.clean_env
oracle = original.oracle


def arguments(root, head, baseline_root, source_parent_root, incoming_root,
              publication_parent_root, subreaper_root, *, bounded_root, arm_child_root,
              subreaper_parent_root, node_parent_root, predecessor_root):
    context = upstream.context_arguments(
        root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root,
        arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root,
        node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    need(context[0] == ROOT and Path(__file__).resolve() == ROOT / SELF
         and upstream.read(ROOT, SELF)[0] == LOADED
         and Path(original.__file__).resolve() == ASSETS / "qualify.py",
         "actual original/new qualification modules required")
    return context


def current_pidfd(context):
    worker = upstream.context_call(upstream.verify_existing, context)
    need(type(worker["native_archive_count"]) is int and worker["native_archive_count"] == 18
         and type(worker["file_count"]) is int and worker["file_count"] == 56
         and worker["committed_sources_verified"] is True
         and worker["committed_outputs_verified"] is True,
         "complete current committed Worker publication required")
    groups = [row for row in retained_pidfd.GROUPS if row[0] == "pidfd"]
    need(len(groups) == 1, "one original pidfd carrier required")
    group = groups[0]
    names = retained_pidfd.output_names(group)
    need(len(names) == 3 and set(names) <= set(worker["outputs"]),
         "actual pidfd triple must belong to the complete Worker publication")
    current = upstream.capture(context[0], names)
    for name, (raw, row) in current.items():
        need(identity(raw) == worker["outputs"][name]
             and type(row["mode"]) is int and row["mode"] == worker["output_modes"][name] == 0o644,
             "current pidfd output changed")
    encoded_archive = current[names[1]][0]
    historical = upstream.read(context[6], names[1])
    need(encoded_archive == historical[0] and len(encoded_archive) == group[6] * 2 + 1
         and re.fullmatch(rb"[0-9a-f]+\n", encoded_archive) is not None,
         "complete current machine differs from genuine qualified V")
    archive = bytes.fromhex(encoded_archive[:-1].decode())
    need(identity(archive) == {"bytes": group[6], "sha256": group[7]},
         "complete original pidfd machine identity differs")
    members = retained_pidfd.archive_members(archive)
    need(tuple(members) == group[8], "complete original pidfd member roster differs")
    manifest = upstream.canonical_json(current[names[0]][0])
    need(manifest["schema"] == upstream.SCHEMA
         and encoded(manifest["scope"]) == encoded(upstream.SCOPE)
         and encoded(manifest["source_transition"]) == encoded(
             {"path": upstream.history.CONTRACT, **upstream.history.CONTRACT_IDENTITY}),
         "explicit current merged subreaper source epoch differs")
    upstream.committed_files(context[0], context[1], current)
    upstream.unchanged(context[0], current)
    need(upstream.read(context[6], names[1]) == historical, "genuine V archive interval changed")
    return {"schema": "trnm.current-subreaper-pidfd-reader.v1", "status": "PASS",
            "worker_verification": identity(encoded(worker)),
            "outputs": {name: worker["outputs"][name] for name in names},
            "output_modes": {name: worker["output_modes"][name] for name in names},
            "archive": identity(archive), "members": {name: identity(raw) for name, raw in members.items()},
            "public_symbols": list(group[9]), "whole_archive_matches_genuine_v": True,
            "typed_binding_verified_by_complete_current_publication": True,
            "old_current_carrier_reader_executed": False}


def source_snapshot(context):
    view = upstream.context_call(upstream.history.prepare_record, context)
    worker = upstream.context_call(upstream.verify_existing, context)
    names = set(retained_subreaper.source_names(context[0])) | set(upstream.history.source_names(context[0]))
    names |= set(worker["sources"]) | set(worker["outputs"]) | {SELF}
    need(not names.intersection(retained_subreaper.OUTPUTS),
         "subreaper qualification cannot consume its own products")
    captured = upstream.capture(context[0], names)
    upstream.committed_files(context[0], context[1], captured)
    rows = upstream.portable(captured)
    for field, mode_field in (("sources", "source_modes"), ("outputs", "output_modes")):
        need(encoded({name: rows[name] for name in worker[field]}) == encoded({
            name: {**row, "mode": worker[mode_field][name]} for name, row in worker[field].items()}),
            "complete Worker source/output interval differs")
    return view, worker, captured


def compile_pidfd_fixture(out,deps,image,context):
    """Use the current committed pidfd triple and exact original ordinary callback."""
    from hia.platform.worker_proc_children_consumer_v1 import coexist
    root_out=Path(out);directory=root_out/"pidfd-selected";directory.mkdir()
    group=next(row for row in coexist.GROUPS if row[0]=="pidfd")
    before=current_pidfd(context)
    output_names=coexist.output_names(group)
    archive=bytes.fromhex((ROOT/output_names[1]).read_text())
    archive_path=directory/"libtrnm_worker_pidfd.a";archive_path.write_bytes(archive)
    adapter=ROOT/"trillionnium/crates/trnm-worker-agent/src/command_runtime_subreaper_hia.rs"
    source=adapter.read_bytes()
    pattern=rb'(?ms)^pub\(super\) unsafe extern "C" fn ordinary_pidfd_open\(pid: u32\) -> i64 \{\n.*?^\}\n'
    selected=re.findall(pattern,source)
    if len(selected)!=1:raise ValueError("one complete fixed ordinary pidfd callback required")
    callback=selected[0]
    pidfd_source=ROOT/"trillionnium/crates/trnm-worker-agent/src/command_runtime_pidfd_hia.rs"
    appendix=("\n#[path="+json.dumps(str(pidfd_source))+"] mod native_pidfd;\nmod ordinary_adapter {\n").encode()+callback+b"\n}\nuse ordinary_adapter::ordinary_pidfd_open;\n"
    for name in ("original.rs","binding.rs"):
        (directory/name).write_bytes((root_out/name).read_bytes())
    (directory/"main.rs").write_bytes((ASSETS/"rust_boundary.rs").read_bytes()+appendix)
    rustc=Path(os.environ["RUSTC"]).resolve(strict=True);externs=[];dependencies=set()
    for name in ("anyhow","rustix","sha2"):
        found=list(deps.glob("lib"+name+"-*.rlib"))
        if len(found)!=1:raise ValueError("ambiguous actual callback dependency "+name)
        dependencies.add(found[0]);externs+=["--extern",name+"="+str(found[0])]
    metadata=json.loads((deps.parents[2]/"metadata.stdout.raw").read_bytes())
    root_id=metadata["resolve"]["root"]
    for line in (deps.parents[2]/"dependencies.stdout.raw").read_bytes().splitlines():
        row=json.loads(line)
        if row.get("reason")=="compiler-artifact" and row.get("package_id")!=root_id:
            if not row["package_id"].startswith("registry+"):raise ValueError("unexpected callback dependency")
            dependencies|={Path(name) for name in row["filenames"] if name.endswith(".rlib")}
    inputs=dependencies|{rustc,archive_path,directory/"main.rs",directory/"binding.rs",
                         directory/"original.rs",adapter,pidfd_source,image,Path(__file__)}
    observed=provenance.capture(inputs);save(directory/"compiler-inputs-before.json",observed)
    env=clean_env();env["TRNM_WORKER_SUBREAPER_IMAGE"]=str(image)
    execute([rustc,"--edition=2021","-Dwarnings","-Cpanic=unwind",*oracle.CHECK_CFG,
             "--check-cfg=cfg(worker_subreaper_pidfd_probe)","--cfg","worker_subreaper_probe",
             "--cfg","worker_subreaper_pidfd_probe","-L","dependency="+str(deps),*externs,
             "-L","native="+str(directory),"-l","static=trnm_worker_pidfd",
             directory/"main.rs","-o",directory/"typed-boundary"],
            directory,"compile-selected-pidfd",60,env)
    after=current_pidfd(context)
    if after!=before:raise ValueError("actual current pidfd carrier changed during callback build")
    result={"status":"COMPILED_ACTUAL_PIDFD_CALLBACK","current_profile_carrier":before,
            "callback_source":{"path":str(adapter),"bytes":len(callback),
                               "sha256":hashlib.sha256(callback).hexdigest()},
            "callback_declaration_copied_literally":True,
            "original_pidfd_module_unchanged":True,"original_default_oracle_unchanged":True,
            "inputs_before":observed,"inputs_after":provenance.verify(observed),
            "archive":provenance.pin(archive_path),"executable":provenance.pin(directory/"typed-boundary")}
    save(directory/"compiler-inputs-after.json",result["inputs_after"])
    save(directory/"build-report.json",result)
    return result


def run(root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, output, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    context = arguments(root, head, baseline_root, source_parent_root, incoming_root,
                        publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    out = upstream.context_output(output, context)
    report = {"schema": "trnm.worker-followup-main-profile-qualification.v1",
              "status": "FAIL", "ordinary_dispatch_qualified": False,
              "whole_worker_native": False, "old_shared_qualification_claimed": False,
              "original_current_pidfd_reader_executed": False}
    try:
        execute(["bash", "scripts/project-preflight.sh", "--dev"], out, "preflight", 60)
        view, worker, captured = source_snapshot(context)
        relationship = upstream.ordinary_relationship(context, view, captured)
        before = {name: provenance.pin(ROOT / name) for name in source_contract.SOURCES}
        save(out / "source-before.json", before)
        save(out / "complete-source-before.json", {n: s for n, (_, s) in captured.items()})
        save(out / "source-contract.json", view)
        save(out / "worker-verification.json", worker)
        libc = libc_profile.current()
        status = source_contract.git(ROOT, "status", "--porcelain=v1", "--untracked-files=all")
        deps, dependency = original.prepare_dependencies(out / "dependency-build")
        construction = original.constructor.build(out / "construction")
        image = Path(construction["selected_image"]["path"])
        need(construction["selected_image"]["sha256"] == original.verification.IMAGE_SHA256
             and set(construction["initial_sources"]) <= set(before),
             "actual original image or complete constructor input scope differs")
        prior, artifacts = original.compile_fixtures(out, deps, image)
        concurrency = original.run_concurrency(out, image, artifacts["original-default.so"]["sha256"])
        typed = original.run_typed(out)
        pidfd_build = compile_pidfd_fixture(out, deps, image, context)
        pidfd_typed = original.run_typed(out / "pidfd-selected", original.PIDFD_SCENARIOS)
        after = {name: provenance.pin(ROOT / name) for name in source_contract.SOURCES}
        need(encoded(before) == encoded(after), "complete original consumer source interval changed")
        provenance.verify(dependency["inputs"])
        for name, pin in artifacts.items():
            need(provenance.pin(out / name) == pin, "actual executed compiler output changed")
        provenance.verify(pidfd_build["inputs_before"])
        need(provenance.pin(out / "pidfd-selected/typed-boundary") == pidfd_build["executable"],
             "actual current pidfd callback executable changed")
        libc_profile.require_current(libc)
        upstream.unchanged(ROOT, captured)
        upstream.revalidate(context, view)
        need(source_contract.git(ROOT, "rev-parse", "HEAD").decode().strip() == head
             and source_contract.git(ROOT, "status", "--porcelain=v1", "--untracked-files=all") == status,
             "actual current Git interval changed")
        passed = (len(concurrency) == 9 and all(row["status"] == "PASS" for row in concurrency)
                  and len(typed) == 18 and all(row["status"] == "PASS" for row in typed)
                  and len(pidfd_typed) == 20 and all(row["status"] == "PASS" for row in pidfd_typed))
        save(out / "source-after.json", after)
        save(out / "complete-source-after.json", {n: s for n, (_, s) in captured.items()})
        report.update(status="PASS" if passed else "FAIL", head=head,
                      source_contract=relationship, source_before=before, source_after=after,
                      current_source_epoch=upstream.history.CONTRACT_IDENTITY,
                      complete_source_count=len(captured), complete_source_interval_unchanged=True,
                      libc=libc, original=prior, artifacts=artifacts, concurrency=concurrency,
                      typed=typed, pidfd_typed=pidfd_typed, pidfd_callback_build=pidfd_build,
                      actual_existing_pidfd_adapter_qualified=passed,
                      construction_report=provenance.pin(out / "construction/report.json"),
                      dependency_report=provenance.pin(out / "dependency-build/dependency-report.json"),
                      selected_image=provenance.pin(image), selected_image_path=str(image),
                      native_panic_payload_type_and_message_qualified=passed,
                      native_result_released_before_panic_hook=passed,
                      original_and_native_same_process_typed_comparison=True,
                      original_9_18_20_denominators_unchanged=True)
    except BaseException as error:
        report.update(error={"type": type(error).__name__, "message": str(error)},
                      traceback=traceback.format_exc())
    save(out / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "baseline-root", "source-parent-root", "incoming-root",
                 "publication-parent-root", "subreaper-root", "bounded-root", "arm-child-root", "subreaper-parent-root", "node-parent-root", "predecessor-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    result = run(args.root, args.head, args.baseline_root, args.source_parent_root,
                 args.incoming_root, args.publication_parent_root, args.subreaper_root, args.output, bounded_root=args.bounded_root, arm_child_root=args.arm_child_root, subreaper_parent_root=args.subreaper_parent_root, node_parent_root=args.node_parent_root, predecessor_root=args.predecessor_root)
    print(json.dumps({"status": result["status"], "ordinary_dispatch_qualified": False}))
    raise SystemExit(0 if result["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
