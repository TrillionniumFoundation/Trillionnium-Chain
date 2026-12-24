"""Retain a real dlopen pathname-alias counterexample and isolated-loader checks."""
from __future__ import annotations
import argparse
import ctypes
import errno
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def child(plan):
    helper = HERE.parent / "paired_probe.py"
    assert identity(helper.read_bytes())["sha256"] == plan["helper_sha256"]
    spec = importlib.util.spec_from_file_location("real_paired_loader", helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    libraries, contexts, rows = [], [], []
    try:
        for image in plan["images"]:
            raw = Path(image["path"]).read_bytes()
            assert identity(raw)["sha256"] == image["sha256"]
            if plan["mode"] == "legacy-close":
                descriptor = os.memfd_create("v28-loader-counterexample", os.MFD_ALLOW_SEALING)
                assert os.write(descriptor, raw) == len(raw)
                fcntl.fcntl(descriptor, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
                loader_path = "/proc/self/fd/" + str(descriptor)
                library = ctypes.CDLL(loader_path)
                os.close(descriptor)
                libraries.append(library)
                function = library.f0
                function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
                function.restype = ctypes.c_uint64
                binding = {"loader_path": loader_path, "library_handle": library._handle,
                           "f0_address": ctypes.cast(function, ctypes.c_void_p).value}
            else:
                context = module.image_context(image["path"], image["sha256"])
                contexts.append(context)
                function, binding = context["function"], context["load_binding"]
                try:
                    os.write(context["descriptor"], b"x")
                    raise AssertionError("A sealed image unexpectedly accepted a write")
                except OSError as error:
                    assert error.errno == errno.EPERM
                assert identity(os.pread(context["descriptor"], len(raw), 0)) == identity(raw)
            actual = int(function(None, 0, None, 0, None, 0))
            rows.append({"expected": image["return"], "actual": actual, "sha256": image["sha256"],
                         "binding": binding})
        if plan["mode"] == "fixed":
            try:
                module.image_context(plan["images"][0]["path"], "0" * 64)
                raise AssertionError("A false source identity was accepted")
            except ValueError as error:
                assert "identity differs" in str(error)
        return {"mode": plan["mode"], "observations": rows,
                "sealed_write_refused": plan["mode"] == "fixed",
                "wrong_source_sha_refused": plan["mode"] == "fixed"}
    finally:
        for context in contexts:
            ctypes.memset(context["owner"], 0, 98304)
            ctypes.memset(context["work"], 0, 162088)
            os.close(context["descriptor"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        print(json.dumps(child(json.load(sys.stdin)), sort_keys=True))
        return 0
    out = args.output
    assert out and out.is_absolute() and not out.exists() and not out.is_relative_to(ROOT)
    out.mkdir()
    report = {"schema": "trnm.v28.real-loader-controls.v1", "status": "FAIL",
              "native_crypto_calls": 0, "fixture_only": True, "commands": []}
    helper = HERE.parent / "paired_probe.py"
    before = {p: p.read_bytes() for p in (helper, Path(__file__).resolve())}
    for p, raw in before.items():
        target = out / "inputs" / p.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    def execute(label, argv, incoming=b""):
        folder = out / label
        folder.mkdir()
        (folder / "stdin.raw").write_bytes(incoming)
        completed = subprocess.run(list(map(str, argv)), cwd=ROOT, input=incoming,
                                   capture_output=True, timeout=30)
        (folder / "stdout.raw").write_bytes(completed.stdout)
        (folder / "stderr.raw").write_bytes(completed.stderr)
        row = {"argv": list(map(str, argv)), "returncode": completed.returncode,
               "stdin": identity(incoming), "stdout": identity(completed.stdout),
               "stderr": identity(completed.stderr)}
        (folder / "command.json").write_text(json.dumps(row, sort_keys=True, indent=2) + "\n")
        report["commands"].append(row)
        assert completed.returncode == 0, completed.stderr.decode()
        return completed.stdout

    try:
        execute("preflight", ["/usr/bin/bash", "scripts/project-preflight.sh"])
        images = []
        for label, expected in (("a", 17), ("b", 29)):
            source = out / (label + ".c")
            source.write_text("#include <stdint.h>\n"
                              "uint64_t f0(void *a, uint64_t b, void *c, uint64_t d, void *e, uint64_t f)"
                              "{(void)a;(void)b;(void)c;(void)d;(void)e;(void)f;return "
                              + str(expected) + ";}\n")
            image = out / (label + ".so")
            execute("compile-" + label, ["/usr/bin/cc", "-O2", "-fPIC", "-shared",
                    "-Wall", "-Wextra", "-Werror", "-Wl,-z,defs", "-Wl,-z,noexecstack",
                    "-Wl,--build-id=none", source, "-o", image])
            images.append({"path": str(image), "sha256": identity(image.read_bytes())["sha256"],
                           "return": expected})
        observations = {}
        for mode in ("legacy-close", "fixed"):
            plan = {"mode": mode, "images": images, "helper_sha256": identity(before[helper])["sha256"]}
            raw = execute(mode, [sys.executable, "-I", "-S", "-B", __file__, "--child"],
                          json.dumps(plan, sort_keys=True).encode())
            observations[mode] = json.loads(raw)
        old, new = observations["legacy-close"]["observations"], observations["fixed"]["observations"]
        assert [r["actual"] for r in old] == [17, 17]
        assert old[0]["binding"] == old[1]["binding"] and old[0]["sha256"] != old[1]["sha256"]
        assert [r["actual"] for r in new] == [17, 29]
        for key in ("descriptor", "loader_path", "library_handle", "f0_address", "mapped_inode"):
            assert new[0]["binding"][key] != new[1]["binding"][key]
        assert all(p.read_bytes() == raw for p, raw in before.items())
        report.update(status="LOADER_ISOLATION_CONTROLS_PASS", observations=observations,
                      legacy_counterexample_reproduced=True, actual_distinct_returns_checked=True,
                      changed_source_rejected=True, sealed_mutation_rejected=True,
                      helper_sha256=identity(before[helper])["sha256"], source_interval_unchanged=True)
    except BaseException:
        report["traceback"] = traceback.format_exc()
        (out / "failure.txt").write_text(report["traceback"])
        raise
    finally:
        (out / "result.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
