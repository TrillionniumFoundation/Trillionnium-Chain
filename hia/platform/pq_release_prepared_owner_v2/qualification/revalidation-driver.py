"""Run one authorized PQ v2 phase and persist exact receipts immediately."""
from __future__ import annotations
import hashlib, json, os, shutil, subprocess, sys, time, zipfile
from pathlib import Path

SOURCE = Path("/tmp/chain-hia-8163ac-pq-v2-source")
ROOT = Path("/tmp/chain-hia-8163ac/Trillionnium-Chain")
OUTPUT = Path("/dev/shm/chain-hia-8163ac-pq-v2-revalidation")
CHECKPOINTS = Path("/workspace/scratch/8163ac201bee/checkpoints")

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

def persist(phase, report, logs, artifact):
    destination = SOURCE / "qualification" / "revalidated" / phase
    destination.mkdir(parents=True, exist_ok=False)
    for path in sorted(logs.iterdir()):
        if path.is_file():
            shutil.copyfile(path, destination / path.name)
    if artifact and artifact.is_file():
        shutil.copyfile(artifact, destination / artifact.name)
    if phase.endswith("-build") and artifact and artifact.is_file():
        data = json.loads(artifact.read_bytes())
        names = [kind + suffix for kind in ("lifetime", "bundle_bridge")
                 for suffix in ("_emitter.so", "-owner.o", "-reference.o")]
        available = [artifact.parent / name for name in names
                     if (artifact.parent / name).is_file()]
        if available:
            bundle = destination / "native-emission-raw.zip"
            with zipfile.ZipFile(bundle, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                for path in available:
                    z.writestr(path.name, path.read_bytes())
            with zipfile.ZipFile(bundle) as z:
                assert all(z.read(path.name) == path.read_bytes() for path in available)
            save(destination / "native-emission-index.json", {
                "schema": "trnm.pq-prepared-native-emission-raw.v2",
                "archive": identity(bundle.read_bytes()),
                "files": {p.name: identity(p.read_bytes()) for p in available},
                "build_status": data.get("status"),
                "complete_new_objects_retained": len(available) == 6,
            })
    checkpoint = CHECKPOINTS / ("pq-v2-revalidated-" + phase + ".zip")
    files = {p.relative_to(SOURCE).as_posix(): p.read_bytes()
             for p in sorted(SOURCE.rglob("*")) if p.is_file()}
    with zipfile.ZipFile(checkpoint, "x", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, raw in files.items():
            i = zipfile.ZipInfo("hia/platform/pq_release_prepared_owner_v2/" + name,
                                (1980, 1, 1, 0, 0, 0))
            i.compress_type = zipfile.ZIP_DEFLATED
            i.external_attr = 0o100644 << 16
            z.writestr(i, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(checkpoint) as z:
        assert len(z.namelist()) == len(files)
        assert all(z.read("hia/platform/pq_release_prepared_owner_v2/" + n) == raw
                   for n, raw in files.items())
    return {"path": str(checkpoint), **identity(checkpoint.read_bytes()),
            "members": len(files), "members_revalidated": True}

def main():
    phase = sys.argv[1]
    python = [sys.executable, "-B"]
    retained = OUTPUT / "retained-inputs"
    if phase == "derive-check":
        command = [*python, str(SOURCE / "derive.py"), "--check"]
        artifact = None
    elif phase == "retain-inputs":
        command = [*python, str(ROOT / "hia/platform/pq_release_prepared_owner_v1/retain_normal_inputs.py"),
                   "--output", str(retained)]
        artifact = retained / "input-receipt.json"
    elif phase in ("selfhost-build", "direct-build"):
        backend = phase.split("-")[0]
        directory = OUTPUT / backend
        command = [*python, str(SOURCE / "build.py"), "--backend", backend,
                   "--output", str(directory)]
        if backend == "selfhost":
            command += ["--compiler", "/dev/shm/chain-hia-8163ac-compiler/E3.elf"]
        artifact = directory / "build.json"
    elif phase in ("selfhost-normal", "direct-normal"):
        backend = phase.split("-")[0]
        directory = OUTPUT / (backend + "-normal")
        command = [*python, str(SOURCE / "observe_normal.py"),
                   "--library", str(OUTPUT / backend / "pq-prepared-owner-v2.so"),
                   "--corpus", str(retained / "corpus.json"),
                   "--original-observations", str(retained / "original"),
                   "--output", str(directory)]
        artifact = directory / "result.json"
    else:
        raise ValueError("Unknown execution phase")
    logs = OUTPUT / (phase + "-driver")
    logs.mkdir(parents=True, exist_ok=False)
    (OUTPUT / "tmp").mkdir(exist_ok=True)
    environment = os.environ.copy()
    environment.update(TRNM_PQ_V2_SOURCE_ROOT=str(ROOT),
                       HIA_TOOLCHAIN_ROOT="/tmp/chain-hia-8163ac/Hepta-toolchain",
                       PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(OUTPUT / "tmp"),
                       GIT_SSL_CAINFO="/opt/codex/browser-runtime/acs-proxy-ca-bundle.pem")
    report = {"phase": phase, "argv": command, "cwd": str(ROOT),
              "driver": identity(Path(__file__).read_bytes()), "status": "STARTED"}
    save(logs / "command.json", report)
    started = time.monotonic()
    with (logs / "stdout.raw").open("wb") as stdout, (logs / "stderr.raw").open("wb") as stderr:
        result = subprocess.run(command, cwd=ROOT, env=environment,
                                stdout=stdout, stderr=stderr)
    report.update(exit_code=result.returncode, seconds=time.monotonic() - started,
                  status="COMPLETED")
    save(logs / "command.json", report)
    checkpoint = persist(phase, report, logs, artifact)
    print(json.dumps({"command": report, "checkpoint": checkpoint}, sort_keys=True))
    print((logs / "stdout.raw").read_text()[-4000:])
    print((logs / "stderr.raw").read_text()[-3000:])
    raise SystemExit(result.returncode)

if __name__ == "__main__":
    main()
