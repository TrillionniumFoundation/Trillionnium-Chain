"""Regenerate actual Task slices and run the unchanged native static owner."""
from pathlib import Path
import argparse
import json
import traceback

from hia.platform.worker_task_lock_aarch64_v1 import borrowed_extents
from . import task_static_build as static_build
from . import task_binding as wide_path_binding
from hia.platform.worker_collector_aarch64_v1 import support as s

PLATFORM = {"bytes": 23496, "sha256": "297812e7c7e3f46f8757164a66d67bd3934753cfbb1c0e0ef6d6510e7d021c77"}
JOURNAL = {"bytes": 20480, "sha256": "a6067e5a2165f8cc3ec4540861a7338b1ff631fef9ec7ab097e3b4faa6fa9d28"}


def build(output, compiler, platform_object, journal_image):
    observed = s.native()
    output = Path(output).resolve()
    s.need(not output.exists() and not output.is_relative_to(s.ROOT), "fresh external Task qualification output")
    output.mkdir(parents=True, mode=0o700)
    before = static_build.sources()
    s.save(output / "source-before.json", before)
    evidence = {"schema": "trnm.worker-collector-current-arm-task.v1", "status": "FAIL",
                "native_host": observed, "whole_worker_qualified": False,
                "historical_validators_changed": False, "production_activation": False}
    try:
        api, state = s.direct_api(compiler)
        platform_object, journal_image = Path(platform_object).resolve(), Path(journal_image).resolve()
        s.need(s.identity(s.read(platform_object)[0]) == PLATFORM
               and s.identity(s.read(journal_image)[0]) == JOURNAL,
               "exact retained original Task platform and journal images")
        paths = output / "actual-path"
        paths.mkdir()
        current, core, bounded = borrowed_extents.build(
            api, s.ROOT / "hia/src/worker_agent/task_lock_path.hepta",
            paths / "program.o", paths / "bounded-program.o", compiler)
        for name, value in (("receipt.json", current), ("core.json", core),
                            ("bounded-receipt.json", bounded)):
            s.save(paths / name, value)
        binding = wide_path_binding.verify(
            s.read(paths / "program.o")[0], s.read(paths / "receipt.json")[0],
            s.read(paths / "core.json")[0], s.read(paths / "bounded-program.o")[0],
            s.read(paths / "bounded-receipt.json")[0])
        s.save(paths / "unchanged-original-binding.json", binding)
        result = static_build.package(
            output / "native-package", platform_object, paths / "program.o", journal_image,
            path_receipt=paths / "receipt.json", path_core=paths / "core.json",
            bounded_path_object=paths / "bounded-program.o",
            bounded_path_receipt=paths / "bounded-receipt.json")
        s.need(static_build.sources() == before, "Task current source interval changed")
        evidence.update(status="PASS_CURRENT_NATIVE_TASK_OWNER", compiler_state=state,
                        platform=s.ref(platform_object), journal=s.ref(journal_image),
                        path_binding=binding, native_package=result, source_unchanged=True,
                        source_count=len(before), native_execution_qualified=True)
        return evidence
    except BaseException:
        evidence["error"] = traceback.format_exc()
        raise
    finally:
        s.save(output / "source-after.json", static_build.sources())
        s.save(output / "result.json", evidence)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--platform-object", type=Path, required=True)
    parser.add_argument("--journal-image", type=Path, required=True)
    args = parser.parse_args()
    result = build(args.output, args.compiler, args.platform_object, args.journal_image)
    print(json.dumps({"status": result["status"], "output": str(args.output),
                      "whole_worker_qualified": False}, sort_keys=True))
