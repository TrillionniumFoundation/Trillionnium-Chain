"""Read unchanged builders in a real reference process; never patch module ROOT."""
from hashlib import sha256
import argparse
import importlib
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-root", type=Path, required=True)
    root = parser.parse_args().reference_root.resolve(strict=True)
    if Path.cwd().resolve() != root:
        raise ValueError("Run the reference probe inside the actual reference checkout")
    sys.path.insert(0, str(root))
    owner = importlib.import_module("hia.platform.worker_private_automatic_submission_v2.static_owner")
    if owner.ROOT != root:
        raise ValueError("Static builder did not resolve its actual reference source root")
    sources = owner.sources()
    bindings = {}
    for kind, module in (
        ("task_lock", "hia.platform.worker_task_lock.static_build"),
        ("ack_append", "hia.platform.worker_journal_ack_append.static_build"),
        ("log_append", "hia.platform.worker_journal_log_append.static_build"),
    ):
        helper = importlib.import_module(module)
        if helper.ROOT != root:
            raise ValueError("Historical binding generator resolved another source root")
        native = root / "trillionnium/crates/trnm-worker-task-state-boundary/native"
        raw = (native / (kind + "_source.json")).read_bytes()
        binding = helper.rust_binding(json.loads(raw), raw)
        if binding != (native / (kind + "_binding.rs")).read_bytes():
            raise ValueError("Raw historical typed binding is not exactly reproducible: " + kind)
        bindings[kind] = {"bytes": len(binding), "sha256": sha256(binding).hexdigest()}
    imports = {}
    for name, module in list(sys.modules.items()):
        path = getattr(module, "__file__", None)
        if path is not None:
            path = Path(path).resolve()
            if path.is_relative_to(root) and path.is_file():
                raw = path.read_bytes()
                imports[path.relative_to(root).as_posix()] = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    print(json.dumps({"schema": "trnm.worker-private-reference-probe.v2", "root": str(root),
                      "unchanged_static_builder_sources": sources,
                      "actual_imported_reference_sources": dict(sorted(imports.items())),
                      "raw_historical_typed_bindings_reproduced": bindings,
                      "root_override_used": False}, sort_keys=True))


if __name__ == "__main__":
    main()
