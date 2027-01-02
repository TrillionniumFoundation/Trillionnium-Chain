"""Launch the frozen Stage1 suite with buffered observer v2 once on the HeptaRuntime ROG CPU."""
import hashlib, json, os, resource, subprocess, sys, time, zipfile
from pathlib import Path
START = time.perf_counter()
BASE = Path("/home/qian-qi/.local/share/hepta-pft/research-20270102-05110")
SOURCE_ZIP = BASE / "chain_probability_stage1_source_v2.zip"
SOURCE_ROOT = BASE / "chain_probability_stage1_source_v2"
OUTPUT = BASE / "chain_probability_stage1_once_v2"
RESULT = BASE / "PFT_CHAIN_PROBABILITY_STAGE1_TASK_RESULT_V2.json"
EVIDENCE = BASE / "PFT_CHAIN_PROBABILITY_STAGE1_EVIDENCE_V2.zip"
SOURCE_SHA = "8376a48aef10e5d74777a7142a99bba893e56e95546a7dfd29800f98179a2853"
RUNNER_FREEZE = "1ff9f0a405acf1a87e30751f18190acfb81bc94e73ad689e6a4a81e37d1b14db"
EXPECTED = [{"path":"dependencies/gaussian_decoupling_field.py","bytes":11882,"sha256":"a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad"},{"path":"dependencies/gaussian_probability_field.py","bytes":19338,"sha256":"b5ca7e5c9374ca30d13074b6492c43d1a3fa5a6354455e2c303e71614daeaa67"},{"path":"runner/RUNNER_SOURCE_FREEZE.json","bytes":6048,"sha256":"1ff9f0a405acf1a87e30751f18190acfb81bc94e73ad689e6a4a81e37d1b14db"},{"path":"runner/RUNNER_SPEC.md","bytes":10509,"sha256":"c3b6640c48dc9a0728935efd51f6aaa368c18d04c264218e6eb4b6be20e99947"},{"path":"runner/RUNNER_STATIC_PARSE.json","bytes":2059,"sha256":"d3f90f2cbde3f3722fff5071e6d2fa37572858d695034d129f533db4be8a3b1a"},{"path":"runner/RUNNER_STATIC_REVIEW.md","bytes":2571,"sha256":"3e1c019f8634151de63303e350def05afff4ba6394303dd0381f1e5fa07b49e3"},{"path":"runner/run_stage1_cold.py","bytes":6500,"sha256":"f84e50db1d9c26a0ac140831e1175512c88cc88a9ec663d89ef21da3b777257c"},{"path":"runner/run_stage1_once.py","bytes":20344,"sha256":"88fce2e5ecacf715f037dbcf72316eb0b67fe636c1da9fc2ba45aa40184129db"},{"path":"runner/stage1_run_audit.py","bytes":16162,"sha256":"16019150e529e0fc76b7be6ed01b6232012259e932195ba7a74abf6b252921e3"},{"path":"runner/stage1_run_storage.py","bytes":12828,"sha256":"7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f"},{"path":"runner/stage1_run_support.py","bytes":10988,"sha256":"e848b2af0fe4219fa00281e83d2144a55a98360baff09784902220b6ef1131fc"},{"path":"runner/test_stage1_buffered_observer_v2.py","bytes":8050,"sha256":"b1df87a6edfac2877221c6770c1a5f34f14d8de6b8b7a65dcbc254aa888c89ca"},{"path":"stage1/config/pon/pft-probability-field-task-profile-v1.json","bytes":2386,"sha256":"cf0db65a20ffa463004467eeb05cb6df665b51471e6de48e276f53e806647d1c"},{"path":"stage1/docs/development/PFT_PROBABILITY_FIELD_TASK_V1.md","bytes":12466,"sha256":"6d43f8eb253556b514183c652136df800335e1bc02155fd5f6192789288c3a35"},{"path":"stage1/research/pft-probability-field-task-stage1-v1/SOURCE_FREEZE.json","bytes":9368,"sha256":"31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491"},{"path":"stage1/research/pft-probability-field-task-stage1-v1/STATIC_PARSE.json","bytes":3130,"sha256":"079d63c1cf9e0b42771403e8bde85c0700a4455766957c5537820769b13f187f"},{"path":"stage1/research/pft-probability-field-task-stage1-v1/STATIC_REVIEW.md","bytes":4195,"sha256":"af0c4f7187209032e8941898e679bdfbabded6de61124db740b50e6ac9acbbc5"},{"path":"stage1/scripts/pft_probability_adapter_v1.py","bytes":8330,"sha256":"0a08dc6f318e7127b15f6a1f613042e6c7bba3496716d801ec7173bb76a76bb5"},{"path":"stage1/scripts/pft_probability_arithmetic_v1.py","bytes":9317,"sha256":"8710023b0fa1c8f51d78f6faf159d65949ed07864b669d1d4c91120c620c0630"},{"path":"stage1/scripts/pft_probability_contract_v1.py","bytes":12802,"sha256":"a3223dcf3d039124839c9bdca821c7919c93b184de5fd04e00d50dce90bfe0bc"},{"path":"stage1/scripts/pft_probability_reports_v1.py","bytes":8679,"sha256":"b6ca138420287b6046db3879c979e0069df9bd0038b463f0356bd2e1d40c9a60"},{"path":"stage1/scripts/pft_probability_scalar_v1.py","bytes":13876,"sha256":"0fc6940ac56330468b6b1b17d7b0ea8693fd6e548800aaf104e65a738c7c5d30"},{"path":"stage1/scripts/pft_probability_task_v1.py","bytes":10478,"sha256":"d88e7d0d704f38771dd738dc365e3cf0be1c747ba9391fe9e5fc5a2e71a94009"},{"path":"stage1/scripts/pft_probability_types_v1.py","bytes":9563,"sha256":"15dc9379456bed3e493d8f75f037b8a2d53d7c024f35fad575fcac8f551354f6"},{"path":"stage1/scripts/test_pft_probability_task_v1.py","bytes":12714,"sha256":"4a8f33476a60eef9dfcd6b6eccd2061bb9a05bd0e31aa4a0128f9db41df40bb3"}]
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
command = [sys.executable, "-I", "-B", str(SOURCE_ROOT/"runner/run_stage1_once.py"),
    "--stage1-root", str(SOURCE_ROOT/"stage1"),
    "--base-module", str(SOURCE_ROOT/"dependencies/gaussian_decoupling_field.py"),
    "--probability-module", str(SOURCE_ROOT/"dependencies/gaussian_probability_field.py"),
    "--output", str(OUTPUT), "--freeze-sha256", RUNNER_FREEZE]
before = resource.getrusage(resource.RUSAGE_CHILDREN)
started = time.perf_counter()
run = subprocess.run(command, capture_output=True, check=False)
wall = time.perf_counter() - started
after = resource.getrusage(resource.RUSAGE_CHILDREN)
report = {"schema": "pft.chain-probability-stage1.task.v2", "actual_backend": "HeptaRuntime ROG operator CPU",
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
for name, key in (("SUPERVISOR_RESULT.json","supervisor"), ("WORKER_RESULT.json","worker")):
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
if len(files) > 20000 or sum(path.stat().st_size for path,_ in files) > 600*1024**2:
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
raise SystemExit(0 if run.returncode == 0 and report["supervisor"].get("status") == "passed" else 1)
