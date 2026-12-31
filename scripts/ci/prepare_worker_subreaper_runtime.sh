#!/usr/bin/env bash
set -euo pipefail

: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
if ! command -v bwrap >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install --yes --no-install-recommends bubblewrap
fi

python3 -B - <<'PY'
import json
import os
from pathlib import Path
import subprocess

from hia.tools.worker_runtime_profile import (
    PACKAGE_BYTES, PACKAGE_SHA256, PACKAGE_URL, checked_package,
)

directory = Path(os.environ["RUNNER_TEMP"]) / "hia-observations" / "worker-runtime-package"
directory.mkdir(parents=True, exist_ok=False)
destination = directory / "libc6_2.43-2ubuntu2.9_amd64.deb"
subprocess.run(["curl", "--fail", "--location", "--connect-timeout", "20", "--max-time", "300",
                "--retry", "1", "--retry-delay", "2", "--retry-max-time", "600",
                "--max-filesize",
                str(PACKAGE_BYTES), "--proto", "=https", "--proto-redir", "=https",
                "--output", str(destination), PACKAGE_URL], check=True, timeout=625)
identity = checked_package(destination)
record = {"source": PACKAGE_URL, "package": str(destination), "identity": identity,
          "host_libc_installed_or_replaced": False}
(directory / "download.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
print(json.dumps(record, sort_keys=True))
PY

export HIA_WORKER_SUBREAPER_LIBC_DEB="$RUNNER_TEMP/hia-observations/worker-runtime-package/libc6_2.43-2ubuntu2.9_amd64.deb"
export HIA_WORKER_RUNTIME_PROFILE_EVIDENCE="$RUNNER_TEMP/hia-observations/worker-runtime-controls"
