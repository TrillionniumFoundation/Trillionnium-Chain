"""Diagnostic-only paired native wait4 measurement against the retained owner."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

THIS = Path(__file__).resolve()
HERE = THIS.parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT / "scripts/llm_runtime_kernel_spawn.c"
ORIGINAL_SHA = "aeddc89073342e3a83b78d53711b8347ea9b6e8eadb17189af3e686900cd2595"
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
EXPECTED = {"exit-zero": 0, "exit-seven": 7 << 8, "exit-255": 255 << 8,
            "sigterm": 15, "sigkill": 9}


def need(cond, msg):
    if not cond:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def completion(raw):
    lines = raw.decode("ascii").splitlines()
    need(len(lines) == len(EXPECTED) + 1 and lines[-1] == "nonchild ECHILD",
         "missing external-child or post-wait observations")
    rows = []
    pids = set()
    for (name, want_status), line in zip(EXPECTED.items(), lines):
        parts = line.split(" ")
        need(len(parts) == 10 and parts[0] == name and
             all(re.fullmatch(r"0|[1-9][0-9]*", x) for x in parts[1:]), "wrong exact observed row")
        n = list(map(int, parts[1:]))
        pid, pending, retired, status, user, system, old_user, old_system, again = n
        need(0 < pid <= 2147483647 and pid not in pids and pending >= 1 and retired == 1
             and status == want_status and again == 10, "wrong waited identity or terminal status")
        need((user, system) == (old_user, old_system)
             and max(user, system) < (1 << 64) - 1
             and (not name.startswith("exit-") or user + system > 0), "conversion differs from original")
        pids.add(pid)
        rows.append({"operation": name, "pid": pid, "actual_pending_observations": pending,
                     "actual_terminal_observations": retired, "kernel_wait_status": status,
                     "hia_user_us": user, "hia_system_us": system,
                     "original_user_us": old_user, "original_system_us": old_system,
                     "post_retirement_errno": again})
    return rows


def run(argv, cwd, timeout):
    p = subprocess.run(argv, cwd=cwd, capture_output=True, check=False, timeout=timeout,
                       env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, start_new_session=True)
    need(p.returncode == 0 and not p.stderr, f"operation failed: {argv[0]}: {p.returncode} {p.stderr[:800]!r}")
    need(len(p.stdout) <= 8192, "diagnostic stdout bound exceeded")
    return p.stdout


def qualify(toolchain, compiler, out):
    need(not os.environ.get("LD_PRELOAD") and not os.environ.get("LD_LIBRARY_PATH"),
         "unreviewed loader override")
    need(not out.exists() and ROOT not in out.parents, "new external output directory required")
    need(not ORIGINAL.is_symlink() and sha(ORIGINAL.read_bytes()) == ORIGINAL_SHA,
         "original controller source changed")
    out.mkdir(mode=0o700)
    os.environ["HIA_TOOLCHAIN_ROOT"] = str(toolchain)
    from hia.tools.toolchain import build_native
    source = HERE / "wait4_measurement.hepta"
    harness = HERE / "observe.c"
    inputs = {p: sha(p.read_bytes()) for p in (source, harness, THIS, ORIGINAL)}
    obj = out / "wait4.o"
    build, _ = build_native(source, obj, kind="object", backend="selfhost",
                            compiler=compiler, compiler_sha256=COMPILER_SHA)
    need(build["compiler_sha256"] == COMPILER_SHA and
         set(build["exports"]) == {"wait4_kind", "wait4_time_us"}, "unexpected compiler/ABI profile")
    (out / "retained_original.c").write_bytes(ORIGINAL.read_bytes())
    (out / "observe.c").write_bytes(harness.read_bytes())
    cc = Path(shutil.which("cc", path="/usr/bin:/bin")).resolve(strict=True)
    compiler_identity = sha(cc.read_bytes())
    exe = out / "owner-observation"
    command = [str(cc), "-Wall", "-Wextra", "-Werror", "-O2", "-UNDEBUG",
               str(out / "observe.c"), str(obj), "-Wl,--wrap=wait4", "-o", str(exe)]
    run(command, out, 30)
    executable_bytes = exe.read_bytes()
    need(executable_bytes[:7] == b"\x7fELF\x02\x01\x01" and executable_bytes[18:20] == b"\x3e\x00",
         "actual diagnostic executable is not ELF64 x86-64")
    stdout = run([str(exe)], out, 25)
    (out / "observed.stdout").write_bytes(stdout)
    rows = completion(stdout)
    need(sha((out / "retained_original.c").read_bytes()) == ORIGINAL_SHA
         and sha((out / "observe.c").read_bytes()) == inputs[harness]
         and all(sha(p.read_bytes()) == digest for p, digest in inputs.items())
         and sha(cc.read_bytes()) == compiler_identity and exe.read_bytes() == executable_bytes
         and sha(obj.read_bytes()) == build["artifact_sha256"], "exact inputs or executable drift")
    p = {"schema": "trnm-hia-wait4-owner-observation-v1", "result": "PASS_FINITE_DIAGNOSTIC_ONLY",
         "source": {f.relative_to(ROOT).as_posix(): d for f, d in inputs.items()},
         "compiler": build, "host_c_sha256": compiler_identity, "host_c_link_command": command,
         "image_sha256": sha(executable_bytes), "observed_stdout_sha256": sha(stdout), "children": rows,
         "original_owner_executes_unchanged": True, "same_terminal_receipt_to_both": True,
         "af_unix_or_cgroup_delegation_used": False, "service_budget_or_whole_node_qualified": False,
         "paid_cpu_meter": False, "production": False}
    (out / "report.json").write_text(json.dumps(p, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"result": p["result"], "same_event_terminal_pairs": len(rows),
                      "actual_pending_observations": sum(r["actual_pending_observations"] for r in rows),
                      "post_retirement_echild": len(rows), "nonchild_echild": 1,
                      "image_sha256": p["image_sha256"], "source_stdout_sha256": p["observed_stdout_sha256"]}))
    return p



if __name__ == "__main__":
    arguments = argparse.ArgumentParser()
    arguments.add_argument("toolchain", type=Path)
    arguments.add_argument("compiler", type=Path)
    arguments.add_argument("output", type=Path)
    a = arguments.parse_args()
    qualify(a.toolchain.resolve(strict=True), a.compiler.resolve(strict=True), a.output.resolve())
