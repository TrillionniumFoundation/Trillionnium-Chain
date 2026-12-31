"""Publish freshly qualified native Subreaper products for the current source.

The machine ABI and its eighty-source loader format are unchanged. The current
publisher additionally binds its own source and tests. Publication never installs
into the worktree and component comparison is not ordinary Worker qualification.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import traceback

from hia.platform.worker_subreaper_consumer_v1 import publish as historical
from hia.platform.worker_subreaper_consumer_v1 import provenance
from . import source_contract as source

ROOT = source.ROOT
OUTPUTS = historical.OUTPUTS
IMAGE_SHA256 = historical.IMAGE_SHA256
inspect_image = historical.inspect_image
manifest_bytes = historical.manifest_bytes
stable_sources = historical.stable_sources


def save(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def loader_sources(physical):
    source.require(set(historical.SOURCES) <= set(physical), "complete native loader inputs absent")
    return stable_sources({name: physical[name] for name in historical.SOURCES})


def verify_candidate(root=ROOT):
    root = source.canonical_root(root)
    relationship = source.verify(root)
    before = source.capture(root)
    historical.source_names(root)
    outputs = {name: provenance.pin(root / name) for name in OUTPUTS}
    source.require(all(pin["mode"] == 0o644 for pin in outputs.values()), "native product mode differs")
    encoded = (root / OUTPUTS[1]).read_bytes()
    source.require(re.fullmatch(rb"[0-9a-f]{81920}\n", encoded) is not None,
                   "native image hex is noncanonical")
    image = bytes.fromhex(encoded[:-1].decode("ascii"))
    source.require((root / OUTPUTS[0]).read_bytes() == manifest_bytes(loader_sources(before), image),
                   "installed native source/image binding differs")
    source.unchanged(root, before)
    source.unchanged(root, outputs)
    return {
        "schema": "trnm.worker-subreaper-current-publication-readback.v2",
        "status": "PASS_CURRENT_SOURCE_IMAGE_BINDING",
        "sources": stable_sources(before), "source_physical": before, "outputs": outputs,
        "native": inspect_image(image), "source_relationship": relationship,
        "committed_source_verified": False, "ordinary_dispatch_qualified": False,
        "historical_guard_executed_as_current": False, "whole_chain_native": False,
    }


def verify_existing(root, head):
    source.require(type(head) is str and re.fullmatch(r"[0-9a-f]{40}", head) is not None,
                   "literal committed publication head required")
    root = Path(root)
    names = (*source.SOURCES, *OUTPUTS)
    before = source.committed(root, head, names)
    result = verify_candidate(root)
    source.require(source.committed(root, head, names) == before,
                   "committed publication interval changed")
    return {**result, "committed_source_verified": True, "head": head}


def build(output):
    from . import qualify

    out = Path(output).absolute()
    source.require(out.resolve() == out and not out.exists() and not out.is_relative_to(ROOT),
                   "fresh canonical external publication output required")
    out.mkdir(parents=True)
    report = {
        "schema": "trnm.worker-subreaper-current-publication.v2", "status": "FAIL",
        "installed": False, "committed_source_verified": False,
        "ordinary_dispatch_qualified": False, "whole_worker_native": False,
        "whole_chain_native": False, "historical_guard_executed_as_current": False,
    }
    try:
        relationship = source.verify()
        before = source.capture(ROOT)
        historical.source_names(ROOT)
        qualified = qualify.run(out / "qualification")
        source.require(qualified["status"] == "PASS" and qualified["source_before"] == before
                       and qualified["source_after"] == before,
                       "actual complete qualification differs")
        source.require(qualify.complete_cases(qualified["concurrency"], qualified["typed"],
                                              qualified["pidfd_typed"]),
                       "complete named runtime denominator differs")
        image_path = Path(qualified["selected_image_path"])
        source.require(image_path.is_relative_to(out / "qualification/construction")
                       and provenance.pin(image_path) == qualified["selected_image"],
                       "actual freshly emitted image changed")
        image = image_path.read_bytes()
        native = inspect_image(image)
        files = {
            OUTPUTS[0]: manifest_bytes(loader_sources(before), image),
            OUTPUTS[1]: image.hex().encode() + b"\n",
        }
        directory = out / "publication"
        directory.mkdir()
        outputs = {}
        for name, raw in files.items():
            path = directory / Path(name).name
            with path.open("xb") as handle:
                handle.write(raw)
            path.chmod(0o644)
            pin = provenance.pin(path)
            source.require({key: pin[key] for key in ("bytes", "sha256")} == source.identity(raw),
                           "candidate publication readback differs")
            outputs[name] = {"path": str(path), **pin}
        source.unchanged(ROOT, before)
        report.update(
            status="PASS", source_relationship=relationship,
            source_before=before, source_after=source.capture(ROOT),
            native=native, outputs=outputs,
            qualification=provenance.pin(out / "qualification/report.json"),
            concurrency_cases=9, typed_boundary_cases=18, selected_pidfd_cases=20,
        )
    except BaseException as error:
        report.update(error={"type": type(error).__name__, "message": str(error)},
                      traceback=traceback.format_exc())
    save(out / "report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    result = build(parser.parse_args().output)
    print(json.dumps({"status": result["status"], "installed": False,
                      "ordinary_dispatch_qualified": False}))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
