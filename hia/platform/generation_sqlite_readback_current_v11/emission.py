"""Actual native HIA carrier emission and independent ISA-object comparison."""
import json
import os
from pathlib import Path
import subprocess
import sys

from hia.platform.generation_sqlite_readback_current_v11.binding import need, sha
from hia.tools.toolchain import HIA_ROOT, build_native

HERE = Path(__file__).resolve().parent


def build_carrier(backend, observed, output, inputs, report, tools):
    need(observed is False, "v11 has one callback-observable carrier, no C observer profile")
    def recorded(name, args, raw=None):
        argv = [str(value) for value in args]
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C",
               "HIA_TOOLCHAIN_ROOT": os.environ["HIA_TOOLCHAIN_ROOT"]}
        if "TMPDIR" in os.environ:
            env["TMPDIR"] = os.environ["TMPDIR"]
        if raw is not None:
            (output / (name + ".stdin")).write_bytes(raw)
        try:
            done = subprocess.run(argv, input=raw, capture_output=True,
                                  env=env, timeout=40, check=False)
        except subprocess.TimeoutExpired as error:
            streams = {}
            for key in ("stdout", "stderr"):
                value = getattr(error, key, None) or b""
                streams[key] = value.encode() if isinstance(value, str) else value
                (output / (name + "." + key)).write_bytes(streams[key])
            report["stages"].append({
                "name": name, "argv": argv, "exit_code": None, "timed_out": True,
                "stdin_sha256": None if raw is None else sha(raw),
                "stdout_sha256": sha(streams["stdout"]), "stderr_sha256": sha(streams["stderr"]),
            })
            raise
        (output / (name + ".stdout")).write_bytes(done.stdout)
        (output / (name + ".stderr")).write_bytes(done.stderr)
        report["stages"].append({
            "name": name, "argv": argv, "exit_code": done.returncode,
            "stdin_sha256": None if raw is None else sha(raw),
            "stdout_sha256": sha(done.stdout), "stderr_sha256": sha(done.stderr),
        })
        need(done.returncode == 0 and not done.stderr, "Carrier stage failed: " + name)
        return done.stdout

    recorded("check-carrier-authoring", [
        sys.executable, "-I", "-S", "-B", HERE / "authoring/generate_carrier.py",
        "--check", "--receipt", output / "carrier-authoring.json"])
    authoring = json.loads((output / "carrier-authoring.json").read_text())
    profile = authoring["profiles"]["observed" if observed else "plain"]
    source = HERE / ("carrier_observed_emitter.hepta" if observed else "carrier_emitter.hepta")
    emitter_image = output / "carrier-emitter.so"
    options = {} if backend == "direct" else {
        "compiler": os.environ.get("HIA_NATIVE_COMPILER"),
        "compiler_sha256": os.environ.get("HIA_NATIVE_COMPILER_SHA256"),
    }
    receipt, program = build_native(source, emitter_image, kind="shared",
                                     byte_exports=("f0",), backend=backend, **options)
    need(not receipt.get("claims", {}).get("fallback_used"), "Carrier emitter fallback refused")
    for captured in receipt["chain_migration"]["inputs"]:
        path = HIA_ROOT / captured["path"]
        value = path.read_bytes()
        need(sha(value) == captured["sha256"] and
             (path not in inputs or inputs[path] == value), "Carrier compiler source changed")
        inputs[path] = value
    carrier = output / "carrier.o"
    request = {"image": str(emitter_image), "sha256": sha(emitter_image.read_bytes()),
               "object_bytes": profile["object_bytes"], "output": str(carrier)}
    emission = json.loads(recorded("execute-native-carrier-emitter", [
        sys.executable, "-I", "-S", "-B", HERE / "emit_host.py"],
        json.dumps(request, sort_keys=True).encode()))
    reference = output / "carrier-reference.o"
    flags = ["--defsym", "TRNM_GENERATION_READBACK_V9_OBSERVED=1"] if observed else []
    recorded("independent-assembler-reference", [
        tools["as"], "--64", *flags, HERE / "carrier_linux_x64.S", "-o", reference])
    raw = carrier.read_bytes()
    need(emission["status"] == "PASS" and emission["host_compiler_modules_loaded"] == []
         and emission["input_and_output_guards"] is True
         and emission["object_bytes"] == len(raw)
         and emission["object_sha256"] == sha(raw) == profile["object_sha256"]
         and reference.read_bytes() == raw,
         "Actual HIA emission differs from the independently assembled carrier source")
    recorded("inspect-carrier-relocations", [tools["readelf"], "-rW", carrier])
    recorded("inspect-carrier-instructions", [tools["objdump"], "-dr", "-Mintel", carrier])
    report["carrier_emitter"] = {
        "receipt": receipt, "functions": len(program["functions"]),
        "authoring": profile, "native_execution": emission,
        "emitted_object_sha256": sha(raw),
        "reference_object_sha256": sha(reference.read_bytes()),
        "actual_native_execution": True, "reference_object_linked": False,
    }
    return carrier
