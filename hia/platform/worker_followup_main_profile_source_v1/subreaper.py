"""Rebuild the unchanged subreaper image under the current merged source epoch.

The ordinary 80-source text manifest and Rust loader retain their existing
format. The complete current Worker publication and this new qualification
adapter are verified separately, without projecting an old carrier manifest.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import traceback
from hia.platform.worker_subreaper_consumer_v1 import publish as retained
from . import publish as core
from . import qualify_subreaper as qualification

ROOT = core.ROOT
PREFIX = "hia/platform/worker_followup_main_profile_source_v1/"
SELF = PREFIX + "subreaper.py"
OUTPUTS = retained.OUTPUTS
LOADED = Path(__file__).read_bytes()
need, identity, encoded = core.need, core.identity, core.encoded


def snapshot(root, head, baseline_root, source_parent_root, incoming_root,
             publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    need(Path(__file__).resolve() == Path(root) / SELF
         and core.read(root, SELF)[0] == LOADED,
         "current subreaper publisher must execute its actual source")
    context = qualification.arguments(
        root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    view, worker, captured = qualification.source_snapshot(context)
    need(SELF in captured and not set(OUTPUTS).intersection(captured),
         "complete current publisher source and acyclic output domain required")
    return context, view, worker, captured


def render_files(captured, image):
    native = retained.inspect_image(image)
    sources = {name: core.portable({name: captured[name]})[name] for name in retained.SOURCES}
    manifest = retained.manifest_bytes(sources, image)
    return {OUTPUTS[0]: manifest, OUTPUTS[1]: image.hex().encode() + b"\n"}, native


def _candidate_readback(root, files, captured):
    observed = core.capture(root, OUTPUTS)
    need(all(raw == files[name] and row["mode"] == 0o644
             for name, (raw, row) in observed.items()),
         "complete ordinary-format subreaper output differs")
    # The unchanged data functions retain the original text/image format.
    # Current caller admission is the explicit combined source contract.
    before = retained.capture(root)
    need(set(before) == set(retained.SOURCES) and set(before) <= set(captured),
         "complete original ordinary source denominator required")
    sources = retained.stable_sources(before)
    need(encoded(sources) == encoded({name: core.portable({name: captured[name]})[name]
                                     for name in retained.SOURCES}),
         "ordinary format sources differ from the complete combined capture")
    encoded_image = observed[OUTPUTS[1]][0]
    need(retained.re.fullmatch(rb"[0-9a-f]{81920}\n", encoded_image) is not None,
         "complete canonical original subreaper image encoding required")
    image = bytes.fromhex(encoded_image[:-1].decode())
    need(observed[OUTPUTS[0]][0] == retained.manifest_bytes(sources, image),
         "ordinary text/image binding differs")
    native = retained.inspect_image(image)
    need(retained.capture(root) == before, "ordinary-format source interval changed")
    core.unchanged(root, captured); core.unchanged(root, observed)
    return {"outputs": core.identities(core.portable(observed)),
            "original_format_data_verification": {"sources": sources,
                "source_physical": before, "native": native,
                "source_transition": core.history.CONTRACT_IDENTITY,
                "old_D_current_physical_reader_executed": False},
            "committed_outputs_verified": False}


def verify_existing(root, head, baseline_root, source_parent_root, incoming_root,
                    publication_parent_root, subreaper_root, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    context, view, worker, captured = snapshot(
        root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    observed = core.capture(root, OUTPUTS)
    encoded_image = observed[OUTPUTS[1]][0]
    need(len(encoded_image) == retained.IMAGE_BYTES * 2 + 1
         and encoded_image[-1:] == b"\n"
         and all(char in b"0123456789abcdef" for char in encoded_image[:-1]),
         "canonical complete subreaper image encoding required")
    image = bytes.fromhex(encoded_image[:-1].decode())
    expected, native = render_files(captured, image)
    readback = _candidate_readback(root, expected, captured)
    core.committed_files(root, head, observed)
    core.unchanged(root, captured); core.unchanged(root, observed)
    core.revalidate(context, view)
    sources, outputs = core.portable(captured), core.portable(observed)
    return {
        "schema": "trnm.worker-followup-main-profile-publication-check.v1",
        "status": "PASS_CURRENT_SUBREAPER_WITH_COMPLETE_WORKER_EPOCH",
        "sources": core.identities(sources),
        "source_modes": {name: row["mode"] for name, row in sources.items()},
        "outputs": core.identities(outputs),
        "output_modes": {name: row["mode"] for name, row in outputs.items()},
        "file_count": 2, "native_image_count": 1, "native": native,
        "source_epoch": core.history.CONTRACT_IDENTITY,
        "worker_verification": identity(encoded(worker)),
        "old_text_manifest_and_rust_loader_unchanged": True,
        "old_current_pidfd_qualification_executed": False,
        "native_execution_repeated_by_this_verifier": False,
        "ordinary_dispatch_qualified": False, "whole_chain_native": False,
        "committed_sources_verified": True, "committed_outputs_verified": True,
    }


def build(root, head, baseline_root, source_parent_root, incoming_root,
          publication_parent_root, subreaper_root, output, *, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, predecessor_root):
    context = qualification.arguments(
        root, head, baseline_root, source_parent_root, incoming_root,
        publication_parent_root, subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root, predecessor_root=predecessor_root)
    output = core.context_output(output, context)
    report = {"schema": "trnm.worker-followup-main-profile-publication.v1",
              "status": "FAIL", "installed": False, "committed_outputs_verified": False,
              "ordinary_dispatch_qualified": False, "whole_chain_native": False,
              "old_shared_qualification_claimed": False}
    try:
        context, view, worker, captured = core.context_call(snapshot, context)
        core.put(output, "source-contract.json", encoded(view))
        core.put(output, "current-inputs.json", encoded({n: s for n, (_, s) in captured.items()}))
        result = core.context_call(qualification.run, context, output / "qualification")
        need(result["status"] == "PASS"
             and result["complete_source_interval_unchanged"] is True
             and result["original_9_18_20_denominators_unchanged"] is True
             and len(result["concurrency"]) == 9 and len(result["typed"]) == 18
             and len(result["pidfd_typed"]) == 20
             and all(row["status"] == "PASS"
                     for row in result["concurrency"] + result["typed"] + result["pidfd_typed"]),
             "complete actual original behavior denominator required")
        image_path = Path(result["selected_image_path"])
        need(image_path.is_relative_to(output / "qualification/construction")
             and retained.provenance.pin(image_path) == result["selected_image"],
             "actual freshly constructed complete image changed")
        image = image_path.read_bytes()
        files, native = render_files(captured, image)
        for name, raw in files.items():
            core.put(output / "publication", name, raw, 0o644)
        produced = core.capture(output / "publication", OUTPUTS)
        need(core.identities(core.portable(produced)) == {n: identity(b) for n, b in files.items()},
             "actual complete two-product readback differs")
        core.unchanged(root, captured)
        core.revalidate(context, view)
        report.update(
            status="PASS_CURRENT_PROFILE_SUBREAPER_NATIVE_QUALIFICATION_AND_TWO_PRODUCTS",
            actual_native_construction=True, original_9_18_20_denominators_qualified=True,
            source_count=len(captured), source_map=core.portable(captured),
            files={name: identity(raw) for name, raw in sorted(files.items())},
            file_count=2, native=native, committed_sources_verified=True,
            source_interval_unchanged=True, source_epoch=core.history.CONTRACT_IDENTITY,
            worker_verification=identity(encoded(worker)),
            qualification={"path": str(output / "qualification/report.json"),
                           **identity((output / "qualification/report.json").read_bytes())},
            old_text_manifest_and_rust_loader_unchanged=True,
            old_current_pidfd_qualification_executed=False)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        core.put(output, "result.json", encoded(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "baseline-root", "source-parent-root", "incoming-root",
                 "publication-parent-root", "subreaper-root", "bounded-root", "arm-child-root", "subreaper-parent-root", "node-parent-root", "predecessor-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    result = build(args.root, args.head, args.baseline_root, args.source_parent_root,
                   args.incoming_root, args.publication_parent_root, args.subreaper_root, args.output, bounded_root=args.bounded_root, arm_child_root=args.arm_child_root, subreaper_parent_root=args.subreaper_parent_root, node_parent_root=args.node_parent_root, predecessor_root=args.predecessor_root)
    print(json.dumps({"status": result["status"], "files": 2, "installed": False}))


if __name__ == "__main__":
    main()
