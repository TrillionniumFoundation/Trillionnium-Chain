"""Current clock owner with the exact 30-member audit; retained owner unchanged."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess

from hia.platform.build import new_output
from .clock_preflight_v2 import capture_roster, read_source, run_audit
from hia.platform.worker_journal_next_task.contract import verify_renamed_object
from hia.platform.worker_journal_write.contract import elf
from hia.tests.native_support import NativeModule
from hia.tools.toolchain import HIA_ROOT, build_native, pinned_toolchain
from hia.tools.generate_worker_clock_millis import generate as conversion
from hia.platform.worker_clock.authoring.generate_emitter import REQUEST, generate, reference
from hia.platform.worker_clock.elf_profile import inspect_owned_shared_elf

HERE = Path(__file__).resolve().parents[1] / "worker_clock"
ROOT = HIA_ROOT.parent
SOURCE = ROOT / "hia/src/worker_agent/clock_millis.hepta"
PUBLIC = ("trnm_worker_now_ms_v1",)


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def require(value, message):
    if not value:
        raise ValueError(message)


def sources():
    paths = {p for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    paths.update(ROOT / p for p in (
        "hia/src/worker_agent/clock_millis.hepta", "hia/src/worker_agent/clock_millis.md",
        "hia/tools/generate_worker_clock_millis.py", "hia/tools/generate_worker_commitment_hash.py",
        "hia/tools/toolchain.py", "hia/tests/native_support.py", "hia/tests/test_worker_clock.py",
        "hia/platform/worker_journal_next_task/contract.py", "hia/platform/worker_journal_write/contract.py",
        "hia/platform/worker_proc_identity/authoring/generate_emitter.py", "hia/platform/elf_object_storage.py",
        "hia/platform/qualification_preflight.py", "hia/components.json", "hia/toolchain.lock.json",
        "rust-toolchain.toml", "trillionnium/crates/trnm-worker-agent/src/main.rs",
        "hia/platform/build.py", "hia/tools/ml_dsa_original.py",
        "hia/tests/test_worker_audit_active_scope.py",
        "hia/tests/test_worker_clock_preflight.py", "hia/tests/worker_retry_main_original.py",
        "hia/tests/worker_active_retry_original.py", "hia/tests/worker_error_truncate_main_original.py",
        "hia/tests/worker_active_error_truncate_original.py",
        "hia/tests/worker_clock_main_original.py", "hia/tests/test_worker_clock_main_original.py",
        "hia/tests/worker_numeric_config_original.py", "hia/tests/worker_numeric_config_main_original.py",
        "trillionnium/crates/trnm-worker-agent/src/tests_numeric_config.rs"))
    paths.add(Path(__file__).resolve())
    paths.add(ROOT / "hia/tests/test_worker_clock_preflight_v2.py")
    paths.update(ROOT / name for name in capture_roster(ROOT)["source"])
    result = {}
    for path in sorted(paths):
        name = str(path.relative_to(ROOT))
        raw = read_source(ROOT, name)
        result[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    return result


def inspect_product(library, converted):
    raw = Path(library).read_bytes()
    profile = inspect_owned_shared_elf(raw, PUBLIC)
    _, sections, symbols, _ = elf(raw)
    imports = sorted({x["name"] for x in symbols(".dynsym") if x["name"] and not x["section"]})
    require(imports == ["__errno_location", "clock_gettime"], "Exact clock OS imports differ")
    _, original, _, _ = elf(Path(converted).read_bytes())
    rows = [s for s in symbols(".symtab") if s["name"] == "wnow_millis_hia" and s["section"]]
    require(len(rows) == 1, "Missing genuine HIA millis entry")
    at = rows[0]["value"] - sections[".text"]["address"] + sections[".text"]["offset"]
    body = original[".text"]["data"]
    require(raw[at:at + len(body)] == body, "Linking changed genuine HIA conversion instructions")
    return {"profile": profile, "imports": imports, "genuine_hia_text_bytes": len(body),
            "genuine_hia_text_sha256": hashlib.sha256(body).hexdigest()}


def build(output):
    out = new_output(Path(output))
    pinned_toolchain()
    before = sources()
    save(out / "source-before.json", before)
    for name in before:
        dst = out / "source" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, dst)
    audit = run_audit(ROOT, out / "preflight")
    require(SOURCE.read_text() == conversion(), "Genuine conversion source differs")
    original = out / "conversion.o"
    receipt, core = build_native(SOURCE, original, byte_exports=("f0",), kind="object", backend="selfhost",
                                compiler=os.environ["HIA_NATIVE_COMPILER"],
                                compiler_sha256=os.environ["HIA_NATIVE_COMPILER_SHA256"])
    save(out / "conversion-receipt.json", receipt)
    save(out / "conversion-core.json", core)
    renamed = out / "conversion-renamed.o"
    subprocess.run(["/usr/bin/objcopy", "--redefine-sym", "f0=wnow_millis_hia", str(original), str(renamed)],
                   check=True, capture_output=True, timeout=30)
    rename = verify_renamed_object(original.read_bytes(), renamed.read_bytes(), "f0", "wnow_millis_hia")
    expect = reference(out / "platform-reference")
    require((HERE / "emitter.hepta").read_bytes() == generate(), "Clock constructor source differs")
    observations = []
    with NativeModule(HERE / "emitter.hepta", backend="selfhost", byte_exports=("f0",)) as module:
        for label, request, capacity in (("exact", REQUEST, len(expect) + 17), ("short", REQUEST, len(expect) - 1),
                                         ("wrong", b"wrongtag", len(expect)), ("empty", b"", len(expect))):
            args = [request, b"\xa7" * capacity, b"clock-constructor-preserved"]
            got = module.call("f0", args, timeout=60).require_returned()
            if label == "exact":
                require(got.value == len(expect) and got.arguments == [request, expect + b"\xa7" * 17, args[2]],
                        "Actual clock constructor output differs")
                (out / "adapter.o").write_bytes(expect)
            else:
                require(got.value == 0xfffffffe and got.arguments == args, "Clock constructor refusal mutated arguments")
            observations.append({"label": label, "status": got.value})
        save(out / "constructor-receipt.json", module.receipt)
        shutil.copy2(module.library, out / "constructor.so")
    shutil.copy2(HERE / "owned.map", out / "owned.map")
    library = out / "owner.so"
    argv = ["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack", "-z", "relro",
            "-z", "now", "--build-id=none", "--hash-style=both", "-Bsymbolic-functions",
            "--version-script=" + str(out / "owned.map"), str(out / "adapter.o"), str(renamed), "-lc", "-t", "-o", str(library)]
    process = subprocess.run(argv, capture_output=True, timeout=30, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    (out / "link.stdout.raw").write_bytes(process.stdout)
    (out / "link.stderr.raw").write_bytes(process.stderr)
    require(process.returncode == 0 and not process.stderr, "Actual clock library link failed")
    shape = inspect_product(library, renamed)
    after = sources()
    save(out / "source-after.json", after)
    require(before == after, "Clock source changed during actual build")
    proof = {"schema": "trnm.worker-clock-build.v3", "status": "PASS", "source": before,
             "preflight": audit, "constructor": observations, "renaming": rename, "library": identity(library),
             "shape": shape, "genuine_object": identity(original), "link_argv": argv,
             "platform_isa_boundary": True, "whole_worker_native": False, "panic_unwind_equivalence": False}
    save(out / "build.json", proof)
    return library, proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    library, proof = build(args.output)
    print(json.dumps({"library": str(library), "status": proof["status"], "identity": proof["library"]}))
