"""Transport-only setup and original Direct PQ v2 validation on the owned host."""
from __future__ import annotations
import hashlib, io, json, os, shutil, subprocess, sys, tarfile, time, traceback, zipfile
from pathlib import Path

COMMON = Path("/var/tmp/trnm-hia-8163ac.7orqat23")
ROOT = COMMON / "Trillionnium-Chain"
TOOLCHAIN = COMMON / "Hepta-toolchain"
WORK = COMMON / "builds/pq-v2"
SOURCE = WORK / "source"
INPUTS = WORK / "inputs"
Q = SOURCE / "qualification/ai395-direct"
ANCHOR = "19e2d770576b0cd4fe9d9060b4a6493c88f92667"
TREE = "440f9dbfd7adb6d48543ff84595f88cc25841f86"
PIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
PREFIX = "hia/platform/pq_release_prepared_owner_v2/"
ARCHIVES = {
    "pq-v2-selfhost.zip": (131691, "ca8dc3efe6247dc7d34273d12a898ae22a9732b4814be99a54e9d76a7db9ac01"),
    "pq-v2-inputs.tar.gz": (98029, "3fc3dc3a3e8d243561e7fb7db5b71094391666acefff18447d468738a0d7a074"),
}
NORMAL_FILES = {
    "corpus.json": "f263391e60acb90719218f478fb072927274bf1d7a3a80e2e80ac83ce61a71b3",
    "original/observations.json": "448b3bf8fa8f47b6f7917cfa3277eac605b6753286d7d0f002bcd7b84e548c82",
    "original/receipt.json": "f01c94e015a2fd570def2e19561ec4afcf14dab5562b055f6de372b0aff8e158",
}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

def setup():
    raw = {}
    for name, (size, sha) in ARCHIVES.items():
        data = (COMMON / "staging" / name).read_bytes()
        assert identity(data) == {"bytes": size, "sha256": sha}
        raw[name] = data
    WORK.mkdir(mode=0o700, exist_ok=False)
    SOURCE.mkdir()
    INPUTS.mkdir()
    (WORK / "tmp").mkdir()
    with zipfile.ZipFile(io.BytesIO(raw["pq-v2-selfhost.zip"])) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == 33
        for info in archive.infolist():
            assert info.filename.startswith(PREFIX) and not info.is_dir()
            tail = Path(info.filename[len(PREFIX):])
            assert tail.parts and not tail.is_absolute() and ".." not in tail.parts
            assert ((info.external_attr >> 16) & 0o170000) in (0, 0o100000)
            path = SOURCE / tail
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as out:
                out.write(archive.read(info))
    with tarfile.open(fileobj=io.BytesIO(raw["pq-v2-inputs.tar.gz"]), mode="r:gz") as archive:
        assert set(archive.getnames()) == {*NORMAL_FILES, "input-receipt.json"}
        for member in archive:
            assert member.isfile()
            data = archive.extractfile(member).read()
            if member.name in NORMAL_FILES:
                assert identity(data)["sha256"] == NORMAL_FILES[member.name]
            path = INPUTS / member.name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as out:
                out.write(data)
    runner = Path(__file__).read_bytes()
    (WORK / "runner.py").write_bytes(runner)
    (SOURCE / "qualification/ai395-direct-driver.py").write_bytes(runner)
    save(SOURCE / "qualification/cloud-direct-interruption.json", {
        "schema": "trnm.pq-prepared-owner-interrupted-phase.v2",
        "phase": "cloud Direct revalidation after published 19e2d770 fetch",
        "status": "UNKNOWN", "exit_code": None,
        "reason": "The fourth VM reset lost the in-progress Direct session and temporary files.",
        "session_id": 30050, "native_result_observed": False,
        "normal_observation_executed": False,
        "selfhost_raw_receipts_preserved": True,
        "separate_remote_direct_execution_required": True,
    })
    report = {"status": "DATA_PREPARED", "host": "ai395", "work": str(WORK),
              "archives": {name: identity(data) for name, data in raw.items()},
              "runner": identity(runner), "compiled": False,
              "archived_native_code_executed": False}
    save(WORK / "setup.json", report)
    print(json.dumps(report, sort_keys=True))

def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args], text=True).strip()

def command(name, argv, environment):
    logs = Q / name
    logs.mkdir(parents=True, exist_ok=False)
    report = {"argv": argv, "cwd": str(ROOT), "status": "STARTED"}
    save(logs / "command.json", report)
    started = time.monotonic()
    try:
        with (logs / "stdout.raw").open("wb") as stdout, (logs / "stderr.raw").open("wb") as stderr:
            p = subprocess.run(argv, cwd=ROOT, env=environment, stdout=stdout, stderr=stderr)
        report.update(status="COMPLETED", exit_code=p.returncode)
        print(json.dumps({"phase": name, "exit_code": p.returncode}), flush=True)
        if p.returncode:
            raise RuntimeError("Original phase failed: " + name)
    except BaseException:
        report["exception"] = traceback.format_exc()
        raise
    finally:
        report["seconds"] = time.monotonic() - started
        save(logs / "command.json", report)

def retain_build():
    path = WORK / "direct/build.json"
    if not path.is_file():
        return
    build = json.loads(path.read_bytes())
    destination = Q / "build"
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, destination / "build.json")
    names = [kind + suffix for kind in ("lifetime", "bundle_bridge")
             for suffix in ("_emitter.so", "-owner.o", "-reference.o")]
    available = [path.parent / name for name in names if (path.parent / name).is_file()]
    if not available:
        return
    packed = destination / "native-emission-raw.zip"
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for item in available:
            archive.writestr(item.name, item.read_bytes())
    with zipfile.ZipFile(packed) as archive:
        assert all(archive.read(p.name) == p.read_bytes() for p in available)
    save(destination / "native-emission-index.json", {
        "archive": identity(packed.read_bytes()),
        "files": {p.name: identity(p.read_bytes()) for p in available},
        "complete_new_objects_retained": len(available) == 6,
        "build_status": build.get("status"),
    })

def pack():
    output = WORK / "pq-v2-direct-review-ready.zip"
    files = {p.relative_to(SOURCE).as_posix(): p.read_bytes()
             for p in sorted(SOURCE.rglob("*")) if p.is_file()}
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in files.items():
            entry = zipfile.ZipInfo(PREFIX + name, (1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(files)
        assert all(archive.read(PREFIX + name) == raw for name, raw in files.items())
    return {"path": str(output), **identity(output.read_bytes()), "members": len(files)}

def run():
    Q.mkdir(parents=True, exist_ok=False)
    environment = os.environ.copy()
    environment.update(TRNM_PQ_V2_SOURCE_ROOT=str(ROOT),
                       HIA_TOOLCHAIN_ROOT=str(TOOLCHAIN),
                       PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(WORK / "tmp"))
    rust = COMMON / "rust/prefix/bin"
    environment["PATH"] = str(rust) + os.pathsep + environment.get("PATH", "")
    result = {"schema": "trnm.pq-prepared-owner-ai395-direct.v2", "status": "FAIL",
              "host": "ai395", "source_root": str(ROOT), "work": str(WORK),
              "runner": identity(Path(__file__).read_bytes()),
              "fresh_original_rust_execution": False, "whole_owner_gate": False,
              "constant_time_qualified": False, "all_error_equivalence_qualified": False,
              "retirement_accepted": False, "production_activation": False}
    started = time.monotonic()
    try:
        assert os.uname().sysname == "Linux" and os.uname().machine == "x86_64"
        assert git(ROOT, "rev-parse", "HEAD") == ANCHOR
        assert git(ROOT, "rev-parse", "HEAD^{tree}") == TREE
        assert git(ROOT, "status", "--porcelain=v1") == ""
        assert git(TOOLCHAIN, "rev-parse", "HEAD") == PIN
        assert git(TOOLCHAIN, "status", "--porcelain=v1") == ""
        result["head"] = ANCHOR
        result["tree"] = TREE
        result["toolchain"] = PIN
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"], environment)
        command("build", [sys.executable, "-B", str(SOURCE / "build.py"),
                         "--backend", "direct", "--output", str(WORK / "direct")], environment)
        retain_build()
        command("normal", [sys.executable, "-B", str(SOURCE / "observe_normal.py"),
                          "--library", str(WORK / "direct/pq-prepared-owner-v2.so"),
                          "--corpus", str(INPUTS / "corpus.json"),
                          "--original-observations", str(INPUTS / "original"),
                          "--output", str(WORK / "direct-normal")], environment)
        build = json.loads((WORK / "direct/build.json").read_bytes())
        normal = json.loads((WORK / "direct-normal/result.json").read_bytes())
        prior = json.loads((SOURCE / "qualification/revalidated/selfhost-normal/result.json").read_bytes())
        assert build["status"] == "LINKED_NOT_EXECUTED"
        assert build["c_runtime_bridges_linked"] is False and build["authored_isa_emitted_by_hia"]
        assert len(build["phases"]) == 20 and len(build["exports"]) == 112
        assert set(build["platform_tools"]) == {"as", "ld", "objcopy", "readelf"}
        assert normal["status"] == prior["status"] == "NORMAL_DOMAIN_PASS"
        for name in ("rows", "cache_snapshots", "shared_material_reference_observations"):
            assert normal[name] == prior[name]
        assert normal["shared_material_reference_observations"] == [3, 2, 1]
        assert normal["live_public_handles_remaining"] == 0
        old_raw = (SOURCE / "qualification/revalidated/selfhost-build/native-emission-raw.zip").read_bytes()
        with zipfile.ZipFile(io.BytesIO(old_raw)) as archive:
            for name in ("lifetime-owner.o", "bundle_bridge-owner.o"):
                assert archive.read(name) == (WORK / "direct" / name).read_bytes()
        assert git(ROOT, "rev-parse", "HEAD") == ANCHOR
        assert git(ROOT, "status", "--porcelain=v1") == ""
        assert git(TOOLCHAIN, "rev-parse", "HEAD") == PIN
        assert git(TOOLCHAIN, "status", "--porcelain=v1") == ""
        result.update(status="DIRECT_NORMAL_DOMAIN_PASS",
                      image=build["image"], build_receipt=identity((WORK / "direct/build.json").read_bytes()),
                      normal_receipt=identity((WORK / "direct-normal/result.json").read_bytes()),
                      same_call_accepted=normal["same_call_accepted"],
                      ordinary_accepted=normal["ordinary_accepted"], root_rotations=normal["root_rotations"],
                      original_native_recoveries=normal["original_native_recoveries"],
                      public_states_compared=normal["public_states_compared"],
                      public_return_projections_compared=normal["public_return_projections_compared"],
                      root_return_projections_compared=normal["root_return_projections_compared"],
                      cross_backend_public_rows_equal=True,
                      cross_backend_cache_snapshot_identities_equal=True,
                      cross_backend_new_native_object_bytes_equal=True,
                      shared_material_reference_observations=normal["shared_material_reference_observations"],
                      live_public_handles_remaining=normal["live_public_handles_remaining"])
    except BaseException:
        result["traceback"] = traceback.format_exc()
        raise
    finally:
        retain_build()
        normal_path = WORK / "direct-normal/result.json"
        if normal_path.is_file():
            destination = Q / "normal"
            destination.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(normal_path, destination / "result.json")
        result["seconds"] = time.monotonic() - started
        save(Q / "summary.json", result)
        package = pack()
        save(WORK / "package.json", package)
        print(json.dumps({"qualification": result["status"], "package": package}, sort_keys=True), flush=True)

if __name__ == "__main__":
    if sys.argv[1:] == ["setup"]:
        setup()
    elif sys.argv[1:] == ["run"]:
        run()
    else:
        raise SystemExit("Expected setup or run")
