"""Run the retained basename CLI against actual Rust and two native HIA builds."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import traceback

CLI = "hia/tests/test_bench_profile_epoch_basename_differential.py"
HELPER = "hia/tests/bench_epoch_basename_unittest_v1.py"
ORIGINAL_CLI = (4158, "b4d08e094d3cf540c27918535c066830a2f31c3f4de87b0e06b9bb344fe95629")
CLI_SUFFIX = b"\n\n# Exact discovery bridge; the original CLI above remains byte-for-byte intact.\nif __name__ != \"__main__\":\n    import copy as _copy\n    import unittest as _unittest\n\n    class BenchProfileEpochBasenameDifferential(_unittest.TestCase):\n        @classmethod\n        def setUpClass(cls):\n            from hia.tests import bench_epoch_basename_unittest_v1 as bridge\n            cls.bridge = bridge\n            cls.values = corpus()\n            cls.receipt = bridge.execute_original_cli(Path(__file__), cls.values)\n\n        def test_original_cli_runs_both_real_native_backends(self):\n            self.assertEqual(self.receipt[\"status\"], \"PASS_REAL_ORIGINAL_CLI_BOTH_NATIVE_BACKENDS\")\n            self.bridge.validate_report(self.receipt[\"differential\"], self.values,\n                                        self.receipt[\"artifacts\"])\n            self.assertEqual(set(self.receipt[\"builds\"]), {\"direct\", \"selfhost\"})\n\n        def test_exact_original_cli_prefix_and_discovery_suffix_are_bound(self):\n            raw = Path(__file__).read_bytes()\n            self.bridge.checked_cli(raw)\n            for invalid in (b\"\\n\" + raw, raw + b\"\\n\", raw.replace(b\"def corpus():\", b\"def changed_corpus():\", 1)):\n                with self.subTest(bytes=len(invalid)), self.assertRaises(ValueError):\n                    self.bridge.checked_cli(invalid)\n\n        def test_real_report_refuses_missing_duplicate_or_relabelled_observations(self):\n            changes = (\n                lambda value: value[\"backends\"].pop(\"direct\"),\n                lambda value: value[\"backends\"].__setitem__(\"foreign\", value[\"backends\"][\"direct\"]),\n                lambda value: value[\"backends\"][\"direct\"].__setitem__(\"matched\", value[\"cases\"] - 1),\n                lambda value: value[\"backends\"][\"selfhost\"].__setitem__(\"abi_refusals\", 0),\n                lambda value: value[\"backends\"][\"direct\"].__setitem__(\"artifact_sha256\", \"0\" * 64),\n                lambda value: value.__setitem__(\"cases\", True),\n                lambda value: value.__setitem__(\"original_executable_sha256\", \"0\" * 64),\n                lambda value: value.__setitem__(\"original_input_sha256\", \"0\" * 64),\n                lambda value: value.__setitem__(\"production_activation\", True),\n            )\n            for index, change in enumerate(changes):\n                value = _copy.deepcopy(self.receipt[\"differential\"])\n                change(value)\n                with self.subTest(mutation=index), self.assertRaises(ValueError):\n                    self.bridge.validate_report(value, self.values, self.receipt[\"artifacts\"])\n"
SOURCE_PINS = {
    "hia/tests/rust_bench_profile_epoch_basename_reference.rs":
        (326, "aedf3392a9da3ae98c377a6b37b89673ebfd3988641971849533ad32d6fe0e7d"),
    "hia/src/bench/text.hepta":
        (15039, "70ece596e813feb515afe8c3abd08122fe6c44ef85bc80f47d17bc071ec5350d"),
    "hia/tools/toolchain.py":
        (14370, "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"),
    "hia/toolchain.lock.json":
        (221, "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"),
    "hia/components.json":
        (1100655, "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"),
}


COMPONENTS_CURRENT = (1101952, "65c47ce849d9fada10aee343630ea9155b3e7dbc3cc8dda8071ec0fcb6236ab8")
COMPONENTS_ORIGINAL_BLOB = "c90fc158da92ac97bf57b749a66a949882e62005"
COMPONENTS_PROFILE_KEY = "src/executor/profile.hepta"
COMPONENTS_PROFILE_INSERTION = b"    \"src/executor/profile.hepta\": [\n      {\n        \"functions\": [\n          \"bprof_sat\",\n          \"bprof_lead\",\n          \"bprof_dominant\",\n          \"bprof_entropy_term\"\n        ],\n        \"source\": \"src/bench/profile.hepta\"\n      },\n      {\n        \"functions\": [\n          \"bench_read\",\n          \"bench_get\",\n          \"bench_put\"\n        ],\n        \"source\": \"src/bench/workload.hepta\"\n      },\n      {\n        \"functions\": [\n          \"bench_ln\",\n          \"blog_phase\",\n          \"blog_atanh\",\n          \"blog_fraction\",\n          \"blog_copy\",\n          \"blog_fixed_mul\",\n          \"blog_small_mul\",\n          \"blog_div_small\",\n          \"blog_combine\",\n          \"blog_nonzero\",\n          \"blog_bits\",\n          \"blog_getbit\",\n          \"blog_sticky\",\n          \"blog_round\"\n        ],\n        \"source\": \"src/bench/logarithm.hepta\"\n      },\n      {\n        \"functions\": [\n          \"fp64_read\",\n          \"fp64_put\",\n          \"fp64_valid\",\n          \"fp64_jam\",\n          \"fp64_mantissa\",\n          \"fp64_exponent\",\n          \"fp64_pack\",\n          \"fp64_from_u64\",\n          \"fp64_add\",\n          \"fp64_product_low\",\n          \"fp64_product_high\",\n          \"fp64_mul\",\n          \"fp64_div\",\n          \"fp64_ratio\"\n        ],\n        \"source\": \"src/math/binary64.hepta\"\n      }\n    ],\n"
COMPONENTS_PROFILE_INCLUDE = [
    {
        "functions": [
            "bprof_sat",
            "bprof_lead",
            "bprof_dominant",
            "bprof_entropy_term"
        ],
        "source": "src/bench/profile.hepta"
    },
    {
        "functions": [
            "bench_read",
            "bench_get",
            "bench_put"
        ],
        "source": "src/bench/workload.hepta"
    },
    {
        "functions": [
            "bench_ln",
            "blog_phase",
            "blog_atanh",
            "blog_fraction",
            "blog_copy",
            "blog_fixed_mul",
            "blog_small_mul",
            "blog_div_small",
            "blog_combine",
            "blog_nonzero",
            "blog_bits",
            "blog_getbit",
            "blog_sticky",
            "blog_round"
        ],
        "source": "src/bench/logarithm.hepta"
    },
    {
        "functions": [
            "fp64_read",
            "fp64_put",
            "fp64_valid",
            "fp64_jam",
            "fp64_mantissa",
            "fp64_exponent",
            "fp64_pack",
            "fp64_from_u64",
            "fp64_add",
            "fp64_product_low",
            "fp64_product_high",
            "fp64_mul",
            "fp64_div",
            "fp64_ratio"
        ],
        "source": "src/math/binary64.hepta"
    }
]


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def stamp(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def read_source(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         "Bench CLI input path is not canonical")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and not stat.S_IMODE(before.st_mode) & 0o7022,
         "Bench CLI input is not one safe regular file")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        need(stamp(os.fstat(fd)) == stamp(before), "Bench CLI source changed while opening")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(16 << 20)
            need(not stream.read(1), "Bench CLI source exceeds its read bound")
        need(stamp(os.fstat(fd)) == stamp(before), "Bench CLI source changed while reading")
    finally:
        os.close(fd)
    need(stamp(path.lstat()) == stamp(before), "Bench CLI source interval changed")
    return raw, stamp(before)


def checked_cli(raw):
    need(type(raw) is bytes and raw.endswith(CLI_SUFFIX), "Bench CLI discovery extension differs")
    original = raw[:-len(CLI_SUFFIX)]
    need((len(original), hashlib.sha256(original).hexdigest()) == ORIGINAL_CLI,
         "Original complete Bench CLI bytes differ")
    return original


def strict_json(raw):
    def pairs(rows):
        value = {}
        for key, item in rows:
            need(key not in value, "Duplicate Bench CLI report field")
            value[key] = item
        return value
    def nonfinite(value):
        raise ValueError("Nonfinite Bench CLI report value: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite)


def checked_components(raw):
    """Admit only the original registry or its one exact Profile include insertion."""
    need(type(raw) is bytes, "Bench components must be actual bytes")
    observed = (len(raw), hashlib.sha256(raw).hexdigest())
    parent = SOURCE_PINS["hia/components.json"]
    if observed == parent:
        original = raw
        successor = False
    else:
        need(observed == COMPONENTS_CURRENT, "Unreviewed current Bench components identity")
        need(raw.count(COMPONENTS_PROFILE_INSERTION) == 1,
             "Exact single Profile include insertion differs")
        original = raw.replace(COMPONENTS_PROFILE_INSERTION, b"", 1)
        need((len(original), hashlib.sha256(original).hexdigest()) == parent,
             "Profile inverse does not recover the exact original components")
        before, after = strict_json(original), strict_json(raw)
        need(type(before) is dict and type(after) is dict and set(before) == set(after)
             and "includes" in before and type(before["includes"]) is dict
             and type(after["includes"]) is dict,
             "Profile components document structure differs")
        need(COMPONENTS_PROFILE_KEY not in before["includes"]
             and set(after["includes"]) == set(before["includes"]) | {COMPONENTS_PROFILE_KEY},
             "Profile components added or removed another include")
        expected = dict(before["includes"])
        expected[COMPONENTS_PROFILE_KEY] = COMPONENTS_PROFILE_INCLUDE
        encode = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"),
                                          ensure_ascii=True, allow_nan=False).encode()
        need(encode(after["includes"]) == encode(expected)
             and encode({key: value for key, value in after.items() if key != "includes"}) ==
                 encode({key: value for key, value in before.items() if key != "includes"}),
             "Profile components changed an existing include or another top-level value")
        successor = True
    original_blob = hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original,
                                usedforsecurity=False).hexdigest()
    need(original_blob == COMPONENTS_ORIGINAL_BLOB, "Original components Git blob differs")
    return {"schema": "trnm.bench-basename-components-transition.v1",
            "kind": "exact-profile-includes-successor" if successor else "exact-original",
            "original": {**identity(original), "git_blob": original_blob},
            "current": identity(raw), "profile_include_added": successor,
            "insertion": identity(COMPONENTS_PROFILE_INSERTION) if successor else None,
            "inverse_recovers_exact_original": True,
            "existing_includes_unchanged": True, "current_source_used_by_build": True}


def validate_report(value, values, artifacts):
    need(type(value) is dict and set(value) == {
        "schema", "cases", "distinct_values", "original_input_sha256",
        "original_output_bytes", "original_output_sha256", "original_executable_sha256",
        "backends", "filesystem_authority", "production_activation"},
        "Bench CLI report fields differ")
    need(type(values) in (list, tuple) and len(values) == 18732
         and all(type(item) is int and 0 <= item < (1 << 64) for item in values),
         "Bench CLI original corpus differs")
    request = "".join(str(item) + "\n" for item in values).encode()
    expected = "".join("executor-profile-summary-" + str(item) + ".txt\n"
                       for item in values).encode()
    need(value["schema"] == "trnm.bench.profile-epoch-basename.differential.v1"
         and type(value["cases"]) is int and value["cases"] == len(values)
         and type(value["distinct_values"]) is int and value["distinct_values"] == len(set(values))
         and value["original_input_sha256"] == identity(request)["sha256"]
         and type(value["original_output_bytes"]) is int and value["original_output_bytes"] == len(expected)
         and value["original_output_sha256"] == identity(expected)["sha256"]
         and value["original_executable_sha256"] == artifacts["original"]["sha256"],
         "Bench CLI original execution binding differs")
    need(value["filesystem_authority"] is False and value["production_activation"] is False,
         "Bench CLI result expands its authority")
    need(type(value["backends"]) is dict and set(value["backends"]) == {"direct", "selfhost"},
         "Bench CLI actual backend roster differs")
    for name, record in value["backends"].items():
        need(type(record) is dict and set(record) == {
            "matched", "abi_refusals", "oversize_raw_status", "alignment_residues",
            "input_output_scratch_guarded", "artifact_sha256"},
            "Bench CLI backend result fields differ")
        need(type(record["matched"]) is int and record["matched"] == len(values)
             and type(record["abi_refusals"]) is int and record["abi_refusals"] == 8
             and type(record["oversize_raw_status"]) is int and record["oversize_raw_status"] in (0, 1)
             and type(record["alignment_residues"]) is int and record["alignment_residues"] == 8
             and record["input_output_scratch_guarded"] is True
             and record["artifact_sha256"] == artifacts[name]["sha256"],
             "Bench CLI real backend execution differs: " + name)
    return value


def evidence_directory(root):
    configured = os.environ.get("HIA_BENCH_EPOCH_BASENAME_EVIDENCE")
    if configured:
        output = Path(configured).absolute()
    else:
        runner = os.environ.get("RUNNER_TEMP")
        if runner:
            parent = Path(runner).resolve(strict=True) / "hia-observations"
            parent.mkdir(exist_ok=True)
            need(parent.resolve(strict=True) == parent, "Bench observation parent is aliased")
            output = Path(tempfile.mkdtemp(prefix="bench-epoch-basename-", dir=parent)) / "run"
        else:
            output = Path(tempfile.mkdtemp(prefix="bench-epoch-basename-")) / "run"
    need(output.resolve() == output and not output.is_relative_to(root)
         and not output.exists() and not output.is_symlink(),
         "Bench CLI observations require a fresh external directory")
    output.mkdir()
    return output


def execute_original_cli(cli, values):
    cli = Path(cli).absolute()
    root = Path(__file__).resolve().parents[2]
    need(cli == root / CLI, "Bench CLI entry belongs to another checkout")
    output = evidence_directory(root)
    report = {"schema": "trnm.bench-epoch-basename-unittest.v1", "status": "RUNNING",
              "started_ns": time.time_ns(), "output": str(output), "commands": [],
              "whole_chain_native": False, "filesystem_authority": False,
              "production_activation": False}

    def save():
        (output / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")

    def command(label, argv, *, timeout=60):
        result = subprocess.run([str(item) for item in argv], cwd=root,
                                capture_output=True, timeout=timeout, check=False)
        refs = {}
        for stream, raw in (("stdout", result.stdout), ("stderr", result.stderr)):
            path = output / (label + "." + stream + ".raw")
            path.write_bytes(raw)
            refs[stream] = {"path": path.name, **identity(raw)}
        report["commands"].append({"label": label, "argv": [str(item) for item in argv],
                                   "returncode": result.returncode, **refs})
        save()
        need(result.returncode == 0, "Real Bench CLI command failed: " + label)
        return result

    save()
    try:
        source_names = sorted({CLI, HELPER, *SOURCE_PINS})
        before = {name: read_source(root / name) for name in source_names}
        checked_cli(before[CLI][0])
        for name, expected in SOURCE_PINS.items():
            raw = before[name][0]
            if name == "hia/components.json":
                report["components_source_transition"] = checked_components(raw)
            else:
                need((len(raw), hashlib.sha256(raw).hexdigest()) == expected,
                     "Pinned original Bench input differs: " + name)
        report["sources_before"] = {
            name: {**identity(raw), "stamp": list(value)} for name, (raw, value) in before.items()}
        compiler_name = os.environ.get("HIA_NATIVE_COMPILER")
        compiler_sha = os.environ.get("HIA_NATIVE_COMPILER_SHA256")
        need(type(compiler_name) is str and type(compiler_sha) is str
             and re.fullmatch("[0-9a-f]{64}", compiler_sha) is not None,
             "Bench selfhost qualification requires the explicit native compiler and SHA256")
        compiler = Path(compiler_name).resolve(strict=True)
        compiler_capture = read_source(compiler)
        need(identity(compiler_capture[0])["sha256"] == compiler_sha,
             "Bench native compiler differs from its explicit pin")
        report["compiler"] = {"path": str(compiler), **identity(compiler_capture[0])}
        rustc = shutil.which("rustc")
        need(rustc is not None, "Bench original Rust compiler is unavailable")
        command("rustc-version", [rustc, "-Vv"])
        original = output / "original"
        command("original-build", [rustc, "--edition=2021", "-O",
                                  root / "hia/tests/rust_bench_profile_epoch_basename_reference.rs",
                                  "-o", original])
        from hia.tools.toolchain import build_native
        builds = {}
        for backend in ("direct", "selfhost"):
            target = output / (backend + ".so")
            options = {} if backend == "direct" else {
                "compiler": compiler, "compiler_sha256": compiler_sha}
            receipt, _ = build_native(root / "hia/src/bench/text.hepta", target,
                                      byte_exports=("f0",), kind="shared", backend=backend, **options)
            need(receipt["chain_migration"]["backend"] == backend,
                 "Bench build backend receipt differs")
            builds[backend] = receipt
            report["builds"] = builds
            save()
        need(builds["direct"]["chain_migration"]["inputs"]
             == builds["selfhost"]["chain_migration"]["inputs"],
             "Bench direct/selfhost source inputs differ")
        artifacts = {
            name: {"path": str(path), **identity(read_source(path)[0])}
            for name, path in (("original", original), ("direct", output / "direct.so"),
                               ("selfhost", output / "selfhost.so"))}
        report["artifacts"] = artifacts
        destination = output / "original-cli-differential.json"
        observed = command("original-cli", [sys.executable, "-I", "-B", cli,
            "--original", original, "--direct", output / "direct.so",
            "--selfhost", output / "selfhost.so", "--output", destination], timeout=120)
        differential = strict_json(read_source(destination)[0])
        need(strict_json(observed.stdout) == differential, "Bench CLI stdout/readback differ")
        validate_report(differential, values, artifacts)
        need({name: read_source(root / name) for name in source_names} == before,
             "Bench source interval changed during real execution")
        need(read_source(compiler) == compiler_capture, "Bench native compiler changed during execution")
        for name, record in artifacts.items():
            need(identity(read_source(Path(record["path"]))[0]) ==
                 {"bytes": record["bytes"], "sha256": record["sha256"]},
                 "Bench executed artifact changed: " + name)
        for entry in builds["direct"]["chain_migration"]["inputs"]:
            need(identity(read_source(root / "hia" / entry["path"])[0])["sha256"] == entry["sha256"],
                 "Bench composed source changed after execution")
        report.update(status="PASS_REAL_ORIGINAL_CLI_BOTH_NATIVE_BACKENDS",
                      differential=differential, sources_after=report["sources_before"],
                      source_interval_unchanged=True)
    except BaseException as error:
        report.update(status="FAIL", error={"type": type(error).__name__, "message": str(error)})
        (output / "failure.raw").write_text(traceback.format_exc())
        raise
    finally:
        report["finished_ns"] = time.time_ns()
        save()
        print("Bench original CLI evidence: " + json.dumps(
            {"status": report["status"], "output": str(output),
             "report": identity((output / "report.json").read_bytes())}, sort_keys=True),
            file=sys.stderr, flush=True)
    return report
