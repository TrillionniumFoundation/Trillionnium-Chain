"""Launch the original six frozen dyadic simplex groups once on the HeptaRuntime ROG CPU."""
import hashlib, json, os, resource, subprocess, sys, time, zipfile
from pathlib import Path
START = time.perf_counter()
BASE = Path("/home/qian-qi/.local/share/hepta-pft/research-20270102-05110")
SOURCE_ZIP = BASE / "dyadic_simplex_first_source_v1.zip"
SOURCE_ROOT = BASE / "dyadic_simplex_first_source_v1"
OUTPUT = BASE / "dyadic_simplex_first_once_v1"
RESULT = BASE / "PFT_DYADIC_SIMPLEX_FIRST_TASK_RESULT_V1.json"
EVIDENCE = BASE / "PFT_DYADIC_SIMPLEX_FIRST_EVIDENCE_V1.zip"
SOURCE_SHA = "472c41033263d61e79aa2b208a59d6e49b3065ca37cbac1b84daa100e540746e"
RUNNER_FREEZE = "d6a5de6a0e5e31097923b1893d63c0a7c5ceae0597eed452dda670fe9261f261"
EXPECTED = [{"path":"EXPECTED_CALLS.json","bytes":4389,"sha256":"e2603e6702f4fa3531ce8bfe99ab38e31ddfaadcde3031c282906dd171cf23b5"},{"path":"RUNNER_SPEC.md","bytes":6791,"sha256":"e5d09b84ac0bc1f112eaef4ddf23bf0c243dc455ce66da6c3e52fdb498514dc6"},{"path":"RUNNER_STATIC_PARSE.json","bytes":1309,"sha256":"2726ad03f90d27ed3764021762da4b491b7b3c28552c1b1e2cd092391b514fac"},{"path":"RUNNER_STATIC_REVIEW.md","bytes":3632,"sha256":"b829664a205dd129bbb51492954751c438e74c52a3f7310a2cf235139f35be52"},{"path":"check_dyadic_evidence.py","bytes":13004,"sha256":"b7c3975b3ae516f500a6b0d62f20e0ec49bf965ed71465cf2b651f01b24970b3"},{"path":"dyadic_run_budget.py","bytes":7691,"sha256":"729a0b85e2207158af24be3b1267ed27ed70f37da242af77966358bb8d157b49"},{"path":"dyadic_run_journal.py","bytes":12243,"sha256":"3843500d2b00243c91eb72c1db8eb88c518e3ae31e69d1ee5367bd57cc2be727"},{"path":"dyadic_run_suite.py","bytes":9926,"sha256":"1324634c02715bc5d55197a09512834c214aed4d3fbeac97b47e35c57699e0c1"},{"path":"run_dyadic_once.py","bytes":14314,"sha256":"03b3b53af0648bfc5eb08d14e58a7792badf4ffaf8f64c809d0a81401de135ac"},{"path":"stage1_run_storage.py","bytes":12828,"sha256":"7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f"},{"path":"RUNNER_SOURCE_FREEZE.json","bytes":3187,"sha256":"d6a5de6a0e5e31097923b1893d63c0a7c5ceae0597eed452dda670fe9261f261"},{"path":"target/BRIDGE_INTERFACE.md","bytes":3991,"sha256":"2d8a251fc075b10cf7fcdb250142f08f963289f3316f95639df3c42219ceff16"},{"path":"target/SOURCE_FREEZE.json","bytes":2705,"sha256":"06932bcc9ce98e2648315671201cac4e30d81dcb839417afa6c5855aa1ebcfd2"},{"path":"target/SPEC.md","bytes":8671,"sha256":"3d34a57dc1b452539a1c5ffe0834cce9178f85b43407cb1460f947b078e11214"},{"path":"target/STATIC_PARSE.json","bytes":1454,"sha256":"2a2bf4d6cdcde137b436e33a60b46887746708b380846e9794be6557b9c1cb16"},{"path":"target/STATIC_REVIEW.md","bytes":3440,"sha256":"b2eee017ee9b9c13a416c316cb817805c4c1624b6328922a8f64271a6de8393a"},{"path":"target/THEOREM_SOURCE.md","bytes":9077,"sha256":"c01627cafc60bc73c7185ad023998059afe8754a4965b3fc6566f88ad16ee135"},{"path":"target/dyadic_simplex_common.py","bytes":14350,"sha256":"390320be74b29e368b1857d5185d8bafbc8c27fba38c9ffa34885f6a92af0194"},{"path":"target/dyadic_simplex_verifier.py","bytes":12623,"sha256":"6610d30c8fe0f4639dddaacd6d60e308688832eeb65075ba72245152d38c8383"},{"path":"target/dyadic_simplex_writer.py","bytes":7428,"sha256":"ccc63ba58abd21bc7d3cde62de079b192b15bbce5edd61b9948b2c4cf7dd2a82"},{"path":"target/test_dyadic_simplex_v1.py","bytes":10037,"sha256":"324e290e653b309645997080d59775fa23bb717f368485dcea583d71e9b7c4c9"}]
if any(path.exists() for path in (SOURCE_ROOT, OUTPUT, RESULT, EVIDENCE)):
    raise SystemExit("create-only task paths already exist; no execution")
raw = SOURCE_ZIP.read_bytes()
if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
    raise SystemExit("execution source archive identity mismatch")
with zipfile.ZipFile(SOURCE_ZIP) as archive:
    if sorted(archive.namelist()) != sorted(row["path"] for row in EXPECTED):
        raise SystemExit("execution source roster mismatch")
    SOURCE_ROOT.mkdir(exist_ok=False)
    for row in EXPECTED:
        name = row["path"]
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise SystemExit("execution source path")
        if archive.getinfo(name).file_size != row["bytes"]:
            raise SystemExit("execution source size")
        data = archive.read(name)
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise SystemExit("execution source member identity")
        path = SOURCE_ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
command = [sys.executable, "-I", "-B", str(SOURCE_ROOT/"run_dyadic_once.py"),
    "--source-root", str(SOURCE_ROOT/"target"),
    "--output-dir", str(OUTPUT), "--freeze-sha256", RUNNER_FREEZE]
before = resource.getrusage(resource.RUSAGE_CHILDREN)
started = time.perf_counter()
run = subprocess.run(command, capture_output=True, check=False)
wall = time.perf_counter() - started
after = resource.getrusage(resource.RUSAGE_CHILDREN)
report = {"schema": "pft.dyadic-simplex-first.task.v1", "actual_backend": "HeptaRuntime ROG operator CPU",
    "scientific_launches": 1, "automatic_retry": False, "returncode": run.returncode,
    "source_archive_sha256": SOURCE_SHA, "runner_freeze_sha256": RUNNER_FREEZE,
    "source_files": EXPECTED, "command": command, "python": sys.version,
    "complete_supervisor_process_wall_seconds": wall,
    "os_reaped_child_user_cpu_seconds": after.ru_utime-before.ru_utime,
    "os_reaped_child_system_cpu_seconds": after.ru_stime-before.ru_stime,
    "os_reaped_child_peak_rss_kib": after.ru_maxrss,
    "stdout": run.stdout.decode("utf-8", errors="replace"),
    "stderr": run.stderr.decode("utf-8", errors="replace"),
    "native_adoption": False, "additional_consensus_credit": 0}
for name, key in (("FINAL.json","supervisor"), ("worker/WORKER.json","worker")):
    path = OUTPUT/name
    if path.is_file() and path.stat().st_size <= 8*1024**2:
        data = path.read_bytes()
        report[key] = json.loads(data)
        report[key+"_file_sha256"] = hashlib.sha256(data).hexdigest()
    else:
        report[key] = {"status": "missing-or-incomplete"}
files = []
for root, prefix in ((SOURCE_ROOT, "source"), (OUTPUT, "output")):
    if root.exists():
        for path in sorted(root.rglob("*")):
            if path.is_file():
                if path.is_symlink():
                    raise SystemExit("evidence contains symlink")
                files.append((path, prefix+"/"+path.relative_to(root).as_posix()))
if len(files) > 2000 or sum(path.stat().st_size for path,_ in files) > 100*1024**2:
    raise SystemExit("evidence package budget; original output retained")
members = []
with zipfile.ZipFile(EVIDENCE, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for path, name in files:
        data = path.read_bytes()
        archive.writestr(name, data)
        members.append({"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
data = EVIDENCE.read_bytes()
report["archive"] = {"path": str(EVIDENCE), "bytes": len(data),
    "sha256": hashlib.sha256(data).hexdigest(), "files": members}
report["outer_wall_seconds_before_final_receipt_encoding"] = time.perf_counter()-START
report["nested_cpu_observations_overlap"] = True
with RESULT.open("x", encoding="utf-8") as stream:
    json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
    stream.write("\n")
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps({"status": report["supervisor"].get("status"),
    "returncode": run.returncode, "receipt": str(RESULT),
    "archive_bytes": len(data), "archive_sha256": report["archive"]["sha256"]}), flush=True)
raise SystemExit(0 if run.returncode == 0 and report["supervisor"].get("status") == "passed_fixed_suite" else 1)

