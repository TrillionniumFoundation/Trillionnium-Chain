"""Normal, non-adversarial filelock compatibility controls; private owned scratch only."""
import argparse
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import filelock


def child(args):
    cls = getattr(filelock, args.kind)
    try:
        with cls(args.path, timeout=0.2, poll_interval=0.01):
            print(json.dumps({"outcome": "acquired", "class": args.kind}))
            return 0
    except filelock.Timeout:
        print(json.dumps({"outcome": "timeout", "class": args.kind}))
        return 3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--child", action="store_true")
    parser.add_argument("--kind")
    parser.add_argument("--path")
    args = parser.parse_args()
    if args.child:
        return child(args)
    checks = []
    records = []
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="chain-filelock-normal-") as temp:
        os.chmod(temp, 0o700)
        for name in ("FileLock", "SoftFileLock"):
            cls = getattr(filelock, name)
            path = str(Path(temp) / (name + ".lock"))
            lock = cls(path, timeout=1)
            with lock:
                assert lock.is_locked and lock.lock_counter == 1
                with lock:
                    assert lock.lock_counter == 2
                assert lock.is_locked and lock.lock_counter == 1
                argv = [sys.executable, "-I", str(Path(__file__).resolve()), "--child", "--kind", name, "--path", path]
                result = subprocess.run(argv, capture_output=True, text=True, timeout=5, check=False)
                records.append({"class": name, "held": True, "exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr})
                assert result.returncode == 3 and json.loads(result.stdout)["outcome"] == "timeout", records[-1]
            assert not lock.is_locked and lock.lock_counter == 0
            result = subprocess.run(argv, capture_output=True, text=True, timeout=5, check=False)
            records.append({"class": name, "held": False, "exit": result.returncode, "stdout": result.stdout, "stderr": result.stderr})
            assert result.returncode == 0 and json.loads(result.stdout)["outcome"] == "acquired", records[-1]
            checks.extend([name + ":nested-reentrant", name + ":ordinary-contention-times-out", name + ":release-reacquire"])
    print(json.dumps({"status": "PASS", "python": sys.version, "platform": platform.platform(), "filelock": filelock.__version__, "seconds": time.monotonic()-start, "checks": checks, "subprocess_records": records, "scope": "normal API compatibility only; no shared hostile directory, planted paths, exploit, model dependencies, model load, GPU, or full runtime qualification"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
