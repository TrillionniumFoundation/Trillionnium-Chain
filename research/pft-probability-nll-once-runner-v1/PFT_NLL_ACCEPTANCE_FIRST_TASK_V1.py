"""Launch the frozen new NLL six-group suite once on the HeptaRuntime ROG CPU."""
import hashlib, json, os, resource, subprocess, sys, time, zipfile
from pathlib import Path
START = time.perf_counter()
BASE = Path("/home/qian-qi/.local/share/hepta-pft/research-20270102-05110")
SOURCE_ZIP = BASE / "nll_acceptance_first_source_v1.zip"
SOURCE_ROOT = BASE / "nll_acceptance_first_source_v1"
OUTPUT = BASE / "nll_acceptance_first_once_v1"
RESULT = BASE / "PFT_NLL_ACCEPTANCE_FIRST_TASK_RESULT_V1.json"
EVIDENCE = BASE / "PFT_NLL_ACCEPTANCE_FIRST_EVIDENCE_V1.zip"
SOURCE_SHA = "8816a52811c3b91e8cbc8ded663862dd94eadd047f732fbb9cb931624b977d66"
RUNNER_FREEZE = "35534583eb379dee9f720ed2010aca5ea449b33b84b09241ee0360878c31063e"
EXPECTED = [{"bytes":10930,"path":"source/pft_probability_nll_runtime_v1.py","sha256":"e8d46d525cb8ced06d7d93c9c846d705f3b2ea6547c7d3cac93a50d646136db4"},{"bytes":15825,"path":"source/pft_probability_nll_exact_v1.py","sha256":"4e04aaea87299ea5522f0b72630ec048b45e06fffa6f18de23295d23d9f3a1f7"},{"bytes":13957,"path":"source/pft_probability_nll_acceptance_v1.py","sha256":"bb2676829bb0be8132b2974b62b21b5b48e0f8d826542b2d716ba2498f51b60c"},{"bytes":12385,"path":"source/test_pft_probability_nll_acceptance_v1.py","sha256":"65487978c3407dd7990a34b70d1133b036df775a727c3e3bd747aba65d791a8f"},{"bytes":12790,"path":"source/PFT_PROBABILITY_NLL_ACCEPTANCE_V1.md","sha256":"0056c4e076cd6cbaf11b351ec11ecbf3d82d42524e3a55d200702c4b3a9b994a"},{"bytes":2520,"path":"source/STATIC_REVIEW.md","sha256":"d1961720575fb081cb5ee8675531f9ba9d07fd5c64007106b0264208cf9c792b"},{"bytes":1621,"path":"source/acceptance_profile_v1.json","sha256":"099abf676ff97abd47364b41356f78b868bcb3ce3fdde5c5e7da18f4b1d7efaa"},{"bytes":1621,"path":"source/STATIC_PARSE.json","sha256":"04ac85921985abf63354dcf9f81e73a856ef49e644cc226f58582491c4f48e25"},{"bytes":8312,"path":"source/SOURCE_FREEZE.json","sha256":"eb026077d18342cf988bcdd0a9651c8da423d1327795cfe1ca275c22418d98ba"},{"bytes":9563,"path":"source/dependencies/stage1/scripts/pft_probability_types_v1.py","sha256":"15dc9379456bed3e493d8f75f037b8a2d53d7c024f35fad575fcac8f551354f6"},{"bytes":12802,"path":"source/dependencies/stage1/scripts/pft_probability_contract_v1.py","sha256":"a3223dcf3d039124839c9bdca821c7919c93b184de5fd04e00d50dce90bfe0bc"},{"bytes":9317,"path":"source/dependencies/stage1/scripts/pft_probability_arithmetic_v1.py","sha256":"8710023b0fa1c8f51d78f6faf159d65949ed07864b669d1d4c91120c620c0630"},{"bytes":8330,"path":"source/dependencies/stage1/scripts/pft_probability_adapter_v1.py","sha256":"0a08dc6f318e7127b15f6a1f613042e6c7bba3496716d801ec7173bb76a76bb5"},{"bytes":8679,"path":"source/dependencies/stage1/scripts/pft_probability_reports_v1.py","sha256":"b6ca138420287b6046db3879c979e0069df9bd0038b463f0356bd2e1d40c9a60"},{"bytes":13876,"path":"source/dependencies/stage1/scripts/pft_probability_scalar_v1.py","sha256":"0fc6940ac56330468b6b1b17d7b0ea8693fd6e548800aaf104e65a738c7c5d30"},{"bytes":10478,"path":"source/dependencies/stage1/scripts/pft_probability_task_v1.py","sha256":"d88e7d0d704f38771dd738dc365e3cf0be1c747ba9391fe9e5fc5a2e71a94009"},{"bytes":12714,"path":"source/dependencies/stage1/scripts/test_pft_probability_task_v1.py","sha256":"4a8f33476a60eef9dfcd6b6eccd2061bb9a05bd0e31aa4a0128f9db41df40bb3"},{"bytes":2386,"path":"source/dependencies/stage1/config/pon/pft-probability-field-task-profile-v1.json","sha256":"cf0db65a20ffa463004467eeb05cb6df665b51471e6de48e276f53e806647d1c"},{"bytes":12466,"path":"source/dependencies/stage1/docs/development/PFT_PROBABILITY_FIELD_TASK_V1.md","sha256":"6d43f8eb253556b514183c652136df800335e1bc02155fd5f6192789288c3a35"},{"bytes":4195,"path":"source/dependencies/stage1/research/pft-probability-field-task-stage1-v1/STATIC_REVIEW.md","sha256":"af0c4f7187209032e8941898e679bdfbabded6de61124db740b50e6ac9acbbc5"},{"bytes":3130,"path":"source/dependencies/stage1/research/pft-probability-field-task-stage1-v1/STATIC_PARSE.json","sha256":"079d63c1cf9e0b42771403e8bde85c0700a4455766957c5537820769b13f187f"},{"bytes":9368,"path":"source/dependencies/stage1/research/pft-probability-field-task-stage1-v1/SOURCE_FREEZE.json","sha256":"31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491"},{"bytes":7369,"path":"source/dependencies/probability_interval_acceptance.py","sha256":"15ad7b27cfd70838770e2fe47c38624948d0c035b7ca2eb452f4b5903c3e33ba"},{"bytes":11882,"path":"source/dependencies/gaussian_decoupling_field.py","sha256":"a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad"},{"bytes":19338,"path":"source/dependencies/gaussian_probability_field.py","sha256":"b5ca7e5c9374ca30d13074b6492c43d1a3fa5a6354455e2c303e71614daeaa67"},{"bytes":17578,"path":"runner/run_nll_once.py","sha256":"2a53de7f5c4ef9422ae26515f2f4232c580d2c9860e7ff61b3e8bca3690d46c3"},{"bytes":16162,"path":"runner/stage1_run_audit.py","sha256":"16019150e529e0fc76b7be6ed01b6232012259e932195ba7a74abf6b252921e3"},{"bytes":12828,"path":"runner/stage1_run_storage.py","sha256":"7a4171314f24e2b86494a811a312485bfb6230062c3c2ac50ffcf3f79509da3f"},{"bytes":3293,"path":"runner/RUNNER_SPEC.md","sha256":"67a0fa4e6f5fd7d93a97b39482624f2537e94f3d3a3eb4fc74effd5ee3b17d9d"},{"bytes":7152,"path":"runner/RUNNER_SOURCE_FREEZE.json","sha256":"35534583eb379dee9f720ed2010aca5ea449b33b84b09241ee0360878c31063e"}]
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
command = [sys.executable, "-I", "-B", str(SOURCE_ROOT/"runner/run_nll_once.py"),
    "--source-root", str(SOURCE_ROOT/"source"),
    "--output", str(OUTPUT), "--freeze-sha256", RUNNER_FREEZE]
before = resource.getrusage(resource.RUSAGE_CHILDREN)
started = time.perf_counter()
run = subprocess.run(command, capture_output=True, check=False)
wall = time.perf_counter() - started
after = resource.getrusage(resource.RUSAGE_CHILDREN)
report = {"schema": "pft.reference-nll-first.task.v1", "actual_backend": "HeptaRuntime ROG operator CPU",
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
