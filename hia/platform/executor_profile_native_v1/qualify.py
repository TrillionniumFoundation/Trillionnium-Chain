"""Execute the profile static ABI and all 50 original public methods."""
from __future__ import annotations
import argparse
import ctypes
import ctypes.util
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import re
import signal
import struct
import subprocess
import traceback

from . import build as b
from . import original_oracle as oracle

U64 = (1 << 64) - 1
PREFIX = "hia/platform/executor_profile_native_v1/"
LOADED = {PREFIX + "qualify.py": Path(__file__).read_bytes(),
          PREFIX + "original_oracle.py": Path(oracle.__file__).read_bytes()}
INTEGER_METRICS = (8, 16, 35, 38, 39, 42, 45)
OVERFLOW_METRICS = frozenset((34, 37, *range(38, 48), 49))


def source_names(root=b.ROOT):
    paths = set(b.INPUTS)
    paths.update(PREFIX + name for name in ("bridge.rs", "rust_consumer.rs", "c_consumer.c",
        "oracle.rs", "original_oracle.py", "qualify.py", "README.md"))
    paths.update(("hia/tests/test_executor_profile_native.py", "trillionnium/Cargo.toml",
                  "trillionnium/Cargo.lock", "trillionnium/crates/trnm-executor/Cargo.toml",
                  "trillionnium/crates/trnm-executor/src/lib.rs"))
    for name in ("trnm-types",):
        folder = root / "trillionnium/crates" / name
        paths.add((folder / "Cargo.toml").relative_to(root).as_posix())
        paths.update(path.relative_to(root).as_posix() for path in folder.rglob("*.rs"))
    return tuple(sorted(paths))


class Commands:
    def __init__(self, output, env, report):
        self.output, self.env, self.report = output, env, report
        self.index = 0

    def __call__(self, label, argv, *, env=None, input=None, timeout=120):
        self.index += 1
        name = f"{self.index:03d}-{label}"
        folder = self.output / "commands" / name
        folder.mkdir(parents=True)
        argv = list(map(str, argv))
        row = {"name": name, "argv": argv, "cwd": str(b.ROOT), "timeout": timeout}
        if input is not None:
            (folder / "stdin.raw").write_bytes(input)
            row["stdin"] = b.identity(input)
        self.report["commands"].append(row)
        process = subprocess.Popen(argv, cwd=b.ROOT, env=env or self.env,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)
        try:
            stdout, stderr = process.communicate(input, timeout=timeout)
        except subprocess.TimeoutExpired:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(process.pid, sig)
                except ProcessLookupError:
                    pass
                if sig == signal.SIGTERM:
                    try:
                        process.communicate(timeout=0.5)
                    except subprocess.TimeoutExpired:
                        pass
            stdout, stderr = process.communicate(timeout=10)
            for stream, raw in (("stdout", stdout), ("stderr", stderr)):
                (folder / (stream + ".raw")).write_bytes(raw)
                row[stream] = b.identity(raw)
            row["timed_out"] = True
            (folder / "command.json").write_bytes(b.encoded(row))
            raise
        value = subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)
        for stream in ("stdout", "stderr"):
            raw = getattr(value, stream)
            (folder / (stream + ".raw")).write_bytes(raw)
            row[stream] = b.identity(raw)
        row["returncode"] = value.returncode
        (folder / "command.json").write_bytes(b.encoded(row))
        b.require(value.returncode == 0, name + " failed; retain original stderr")
        return value.stdout


def profiles():
    rng = random.Random(0x4558504D)
    result = [[0] * 17, [1] * 17, [U64] * 17]
    edges = (0, 1, 2, 3, 7, 255, 256, (1 << 32) - 1, 1 << 32,
             (1 << 53) - 1, 1 << 53, (1 << 53) + 1, (1 << 63) - 1,
             1 << 63, U64 - 1, U64)
    for index in range(17):
        for value in edges:
            words = [1] * 17
            words[index] = value
            result.append(words)
    for _ in range(256):
        words = [rng.getrandbits(64) for _ in range(17)]
        result.append(words)
    for _ in range(96):
        words = [rng.randrange(1 << 52) for _ in range(17)]
        words[12], words[14], words[16] = [rng.randrange(1 << 48) for _ in range(3)]
        result.append(words)
    for stages in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1),
                   (7, 7, 0), (7, 0, 7), (0, 7, 7), (7, 7, 7),
                   (U64, 1, 0), (U64 - 1, 1, 1), (U64, U64, U64),
                   (U64, 3, 1), (U64, U64, 4), (1, U64, 3),
                   (0x633db7805e7b0042, 0x0b3ec0778c0e0c34, 0xbe2e5d8161a9cd09)):
        words = [17] * 17
        words[12], words[14], words[16] = stages
        result.append(words)
    words = [0] * 17
    words[0], words[10] = U64, 1
    result.append(words)
    return [tuple(words) for words in dict.fromkeys(map(tuple, result))]


def frame(metric, policy, words):
    return b"EXPM0001" + struct.pack("<19Q", metric, policy, *words)


def status(raw, output, scratch):
    if len(raw) != 160:
        return 1
    if raw[:8] != b"EXPM0001":
        return 2
    if output < 24 or scratch < 2048:
        return 3
    metric, policy, *words = struct.unpack("<19Q", raw[8:])
    if metric >= 50:
        return 4
    if policy > 1:
        return 5
    if policy:
        if metric == 14 and max(words[0] - words[1], 0) + words[10] > U64:
            return 6
        if metric in OVERFLOW_METRICS and words[12] + words[14] + words[16] > U64:
            return 6
    return 0


def cases(values):
    result = []
    for index, words in enumerate(values):
        for metric in range(50):
            for policy in (0, 1):
                n = len(result)
                result.append({"input": frame(metric, policy, words), "output": 24 + n % 17,
                    "scratch": 2048 + n % 33, "residues": (n % 8, (n * 3) % 8, (n * 5) % 8),
                    "profile": index, "metric": metric, "policy": policy})
    good = frame(49, 1, (0,) * 17)
    def add(raw, output=24, scratch=2048, residues=(0, 0, 0)):
        result.append({"input": raw, "output": output, "scratch": scratch, "residues": residues})
    for size in (*range(160), 161, 162, 168, 192):
        add((good + bytes(32))[:size], 0, 0)
    for bit in range(64):
        raw = bytearray(good); raw[bit // 8] ^= 1 << (bit % 8)
        add(bytes(raw), 0, 0)
    for output in range(24):
        add(good, output)
    for scratch in (0, 1, 8, 64, 512, 1023, 1159, 2047):
        add(good, scratch=scratch)
    for metric in (50, 51, U64):
        for policy in (0, 1, 2, U64):
            add(frame(metric, policy, (U64,) * 17))
    for policy in (2, 3, 1 << 63, U64):
        add(frame(14, policy, (U64,) * 17))
    for a in range(8):
        for o in range(8):
            for s in range(8):
                add(good, 41, 2081, (a, o, s))
    return result


def request(rows):
    output = bytearray(b"EXABI001" + struct.pack("<4Q", len(rows),
        max(len(row["input"]) for row in rows), max(row["output"] for row in rows),
        max(row["scratch"] for row in rows)))
    for row in rows:
        output += struct.pack("<7Q", len(row["input"]), row["output"], row["scratch"],
                              2048, *row["residues"]) + row["input"]
    return bytes(output)


def parse_reply(raw, rows):
    b.require(raw[:8] == b"EXRES001" and len(raw) >= 16
              and struct.unpack_from("<Q", raw, 8)[0] == len(rows), "actual consumer response header differs")
    at, result = 16, []
    for row in rows:
        b.require(at + 40 <= len(raw), "truncated actual consumer response")
        code, flags, length, *addresses = struct.unpack_from("<II4Q", raw, at)
        at += 40
        b.require(length == row["output"] and at + length <= len(raw), "actual output extent differs")
        data = raw[at:at + length]; at += length
        expected = status(row["input"], row["output"], row["scratch"])
        b.require(code == expected and flags & 239 == 239, "native status or complete span canary differs")
        b.require(tuple(value % 8 for value in addresses) == row["residues"], "actual pointer residues differ")
        if code:
            b.require(flags == 255 and data == b"\xa7" * length, "rejection changed mutable spans")
            result.append((code, None))
        else:
            b.require(data[:8] == b"EXPMOUT1" and data[24:] == b"\xa7" * (length - 24),
                      "success header or mutable output tail differs")
            metric, bits = struct.unpack("<2Q", data[8:24])
            b.require(metric == struct.unpack_from("<Q", row["input"], 8)[0], "output metric differs")
            result.append((code, bits))
    b.require(at == len(raw), "trailing actual consumer bytes")
    return result


def inspect_consumer(path, native, command, label):
    raw = b.read_file(path)
    b.require(raw[:7] == b"\x7fELF\x02\x01\x01" and len(raw) >= 64, "actual x86-64 ELF required")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    b.require(head[1:4] == (3, 62, 1) and head[9] == 56 and head[10] > 0,
              "actual PIE program headers required")
    b.require(raw.count(native) == 1, "complete qualified native text must occur exactly once")
    position = raw.index(native)
    executable, stacks = [], []
    for index in range(head[10]):
        at = head[5] + 56 * index
        b.require(at + 56 <= len(raw), "program header outside image")
        kind, flags, offset, _, _, size, _, _ = struct.unpack_from("<II6Q", raw, at)
        b.require(not (kind == 1 and flags & 3 == 3), "writable executable load segment")
        if kind == 1 and offset <= position and position + len(native) <= offset + size:
            executable.append(flags)
        if kind == 0x6474E551:
            stacks.append(flags)
    b.require(executable == [5] and len(stacks) == 1 and not stacks[0] & 1,
              "complete native image must have one RX mapping and NX stack")
    symbols = command("symbols-" + label, ["nm", "-S", "--defined-only", path]).decode()
    b.require(len(re.findall(r"(?m)^[0-9a-f]+ [0-9a-f]+ T " + b.SYMBOL + r"$", symbols)) == 1,
              "actual public native symbol required")
    dynamic = command("dynamic-" + label, ["readelf", "-lW", "-dW", path])
    b.require(b"GNU_RELRO" in dynamic and b"BIND_NOW" in dynamic, "actual RELRO and NOW required")
    b.require(b.read_file(path) == raw, "actual consumer changed during ELF inspection")
    return {"path": str(path), **b.identity(raw), "complete_native_text": b.identity(native),
            "exact_occurrences": 1, "rx": True, "nx_stack": True, "relro": True, "bind_now": True}


def compile_consumers(output, archive, command, env):
    values = {}
    for optimization in ("0", "2"):
        for language, compiler, standard in (("c", "cc", "c11"), ("c++", "c++", "c++17")):
            name = standard + "-O" + optimization
            path = output / name
            command("compile-" + name, [compiler, "-std=" + standard, "-O" + optimization,
                "-Wall", "-Wextra", "-Werror", "-fPIE", "-pie", "-x", language,
                b.ROOT / PREFIX / "c_consumer.c", "-x", "none", archive,
                "-Wl,-z,relro,-z,now,-z,noexecstack", "-o", path])
            values[name] = path
    for optimization in ("0", "3"):
        name = "rust-O" + optimization
        path = output / name
        command("compile-" + name, [env["RUSTC"], "--edition=2021", "-Dwarnings",
            "-C", "opt-level=" + optimization, "-C", "link-arg=-Wl,-z,relro,-z,now,-z,noexecstack",
            b.ROOT / PREFIX / "rust_consumer.rs", "-L", "native=" + str(archive.parent),
            "-l", "static=trnm_executor_profile_v1", "-o", path])
        values[name] = path
    return values


def parse_original(raw, count):
    lines = raw.decode("ascii").splitlines()
    b.require(len(lines) == count, "actual original method observation count differs")
    values = []
    for line in lines:
        parts = line.split()
        b.require(len(parts) == 2 and parts[0] in ("ok", "panic"), "actual original result grammar differs")
        if parts[0] == "ok":
            b.require(re.fullmatch("[0-9a-f]{16}", parts[1]) is not None, "original result bits differ")
            values.append((0, int(parts[1], 16)))
        else:
            b.require(parts[1] == b"attempt to add with overflow".hex(),
                      "unexpected actual original panic payload")
            values.append((6, None))
    return values


def original_math_environment():
    """Record the actual original Rust logarithm target, never a native fallback."""
    class DlInfo(ctypes.Structure):
        _fields_ = [("fname", ctypes.c_char_p), ("base", ctypes.c_void_p),
                    ("sname", ctypes.c_char_p), ("saddr", ctypes.c_void_p)]
    library = ctypes.CDLL(ctypes.util.find_library("m"))
    library.log.argtypes = [ctypes.c_double]
    library.log.restype = ctypes.c_double
    loader = ctypes.CDLL(None)
    info = DlInfo()
    b.require(loader.dladdr(ctypes.cast(library.log, ctypes.c_void_p), ctypes.byref(info)) != 0,
              "actual original logarithm library is unavailable")
    path = Path(os.fsdecode(info.fname)).resolve(strict=True)
    raw = b.read_file(path)
    probe = 0x4001c6360a639264
    value = library.log(struct.unpack("<d", struct.pack("<Q", probe))[0])
    return {"system": platform.system(), "machine": platform.machine(),
            "libc": os.confstr("CS_GNU_LIBC_VERSION"),
            "libm": {"path": str(path), **b.identity(raw)},
            "round_mode": library.fegetround(),
            "log_regression_input": format(probe, "016x"),
            "log_regression_result": format(struct.unpack("<Q", struct.pack("<d", value))[0], "016x"),
            "scope": "Only the recorded target; no equality claim for other libc implementations."}


def run(output, *, compiler=None):
    out = b.fresh_output(output)
    out.mkdir(parents=True)
    for name, raw in LOADED.items():
        b.require(b.read_file(b.ROOT / name) == raw, "loaded qualification source changed")
    names = source_names()
    before, modes = b.capture(b.ROOT, names), b.source_modes(b.ROOT, names)
    env = dict(os.environ)
    for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"):
        b.require(not env.get(key), "unqualified inherited Rust compilation option: " + key)
    env.update(PYTHONDONTWRITEBYTECODE="1", CARGO_TERM_COLOR="never", RUST_TEST_THREADS="1",
               LC_ALL="C", CARGO_NET_OFFLINE="true")
    b.require(Path(env.get("RUSTC", "")).is_file(), "explicit actual Rust compiler required")
    math_environment = original_math_environment()
    report = {"schema": "trnm.executor-profile.native-qualification.v1", "status": "FAIL",
              "commands": [], "sources": before, "source_modes": modes,
              "ordinary_executor_selected": False, "whole_chain_native": False,
              "original_math_environment": math_environment}
    command = Commands(out, env, report)
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"])
        command("rustc", [env["RUSTC"], "-vV"])
        native = b.build(out / "native", compiler)
        report["native"] = native["native"]
        archive = Path(native["archive_path"])
        text = b.native_text(b.archive_member(b.read_file(archive)))
        original = oracle.compile_oracles(out, command, env, out / "cargo-target")
        report["original"] = original
        values = profiles()
        original_input = "".join(f"{metric:x} " + " ".join(f"{word:016x}" for word in words) + "\n"
                                 for words in values for metric in range(50)).encode()
        originals = {}
        for name, info in original["oracles"].items():
            actual = command("actual-original-" + name, [info["path"]], input=original_input, timeout=240)
            originals[name] = parse_original(actual, len(values) * 50)
        b.require(originals["debug"] == originals["release-checked"],
                  "original checked behavior changed with debug assertions")
        b.require(originals["release"] == originals["debug-wrapping"],
                  "original wrapping behavior changed with debug assertions")
        rows = cases(values)
        expected = []
        for row in rows:
            if "profile" in row:
                name = "debug" if row["policy"] else "release"
                value = originals[name][row["profile"] * 50 + row["metric"]]
                b.require(value[0] == status(row["input"], row["output"], row["scratch"]),
                          "native frame model differs from actual original overflow")
                expected.append(value)
            else:
                code = status(row["input"], row["output"], row["scratch"])
                expected.append((code, None) if code else originals["debug"][49])
        consumers = compile_consumers(out, archive, command, env)
        report["consumers"] = {}
        for name, path in consumers.items():
            image = inspect_consumer(path, text, command, name)
            observed = []
            for start in range(0, len(rows), 16000):
                subset = rows[start:start + 16000]
                raw = command(name + f"-{start:06d}", [path], input=request(subset), timeout=240)
                observed.extend(parse_reply(raw, subset))
            differences = [{"index": i, "actual": actual, "original": want}
                           for i, (actual, want) in enumerate(zip(observed, expected)) if actual != want]
            (out / (name + "-differences.json")).write_bytes(b.encoded(differences))
            b.require(len(observed) == len(expected) and not differences,
                      name + " differs from actual original public methods")
            b.require(b.identity(b.read_file(path)) == {key: image[key] for key in ("bytes", "sha256")},
                      "complete consumer changed during execution")
            report["consumers"][name] = {"image": image, "actual_calls": len(observed),
                "public_method_cases": len(values) * 50 * 2,
                "frame_capacity_alignment_controls": len(rows) - len(values) * 50 * 2,
                "checked_overflow_rejections": sum(code == 6 for code, _ in observed),
                "byte_exact_original_comparison": True}
        control_env = dict(env, TRNM_EXECUTOR_PROFILE_ARCHIVE=str(archive),
                           TRNM_EXECUTOR_PROFILE_CONTROL_OUTPUT=str(out / "typed-controls"))
        command("archive-and-source-controls", ["/usr/bin/python3", "-B", "-m", "unittest",
                "hia.tests.test_executor_profile_native", "-v"], env=control_env, timeout=240)
        control_name = report["commands"][-1]["name"]
        control_log = b.read_file(out / "commands" / control_name / "stderr.raw")
        b.require(re.search(rb"(?m)^Ran 8 tests in ", control_log) is not None
                  and re.search(rb"(?m)^OK$", control_log) is not None
                  and b"skipped" not in control_log, "eight actual non-skipped controls required")
        report["source_archive_control_methods"] = 8
        report["typed_bridge_tests"] = 3
        (out / "original-observations.json.gz").write_bytes(gzip.compress(
            b.encoded({"profiles": values, "observations": originals}), mtime=0))
        b.require(b.capture(b.ROOT, names) == before and b.source_modes(b.ROOT, names) == modes,
                  "profile qualification source interval changed")
        b.require(original_math_environment() == math_environment,
                  "actual original logarithm target changed during qualification")
        report.update(status="SELFHOST_PROFILE_50_ORIGINAL_METHODS_AND_ABI_PASS",
            profiles=len(values), methods=50, original_configurations=4, actual_consumer_count=len(consumers),
            total_native_calls=len(rows) * len(consumers), source_interval_unchanged=True)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        try:
            report["source_after_equal_before"] = b.capture(b.ROOT, names) == before
            report["source_modes_after_equal_before"] = b.source_modes(b.ROOT, names) == modes
        except BaseException:
            report["source_after_equal_before"] = False
            report["source_modes_after_equal_before"] = False
            report["source_interval_error"] = traceback.format_exc()
        final_source_ok = report["source_after_equal_before"] and report["source_modes_after_equal_before"]
        if not final_source_ok:
            report["status"] = "FAIL"
        (out / "result.json").write_bytes(b.encoded(report))
        b.require(final_source_ok, "final complete qualification source interval changed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    result = run(args.output, compiler=args.compiler)
    print(json.dumps({key: result[key] for key in ("status", "profiles", "methods",
                     "original_configurations", "actual_consumer_count", "total_native_calls")}))
