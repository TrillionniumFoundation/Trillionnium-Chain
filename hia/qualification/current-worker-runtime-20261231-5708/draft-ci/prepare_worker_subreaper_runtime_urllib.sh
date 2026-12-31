#!/usr/bin/env bash
set -euo pipefail

: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
if ! command -v bwrap >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install --yes --no-install-recommends bubblewrap
fi

python3 -B - <<'PY'
import hashlib
import json
import os
from pathlib import Path
import urllib.request

from hia.tools.worker_runtime_profile import (
    PACKAGE_BYTES, PACKAGE_SHA256, PACKAGE_URL, checked_package,
)

directory = Path(os.environ["RUNNER_TEMP"]) / "hia-observations" / "worker-runtime-package"
directory.mkdir(parents=True, exist_ok=False)
destination = directory / "libc6_2.43-2ubuntu2.9_amd64.deb"
digest, count = hashlib.sha256(), 0
with urllib.request.urlopen(PACKAGE_URL, timeout=60) as response, destination.open("xb") as output:
    while True:
        raw = response.read(65536)
        if not raw:
            break
        count += len(raw)
        if count > PACKAGE_BYTES:
            raise ValueError("Downloaded runtime package exceeds its fixed length")
        digest.update(raw)
        output.write(raw)
    output.flush()
    os.fsync(output.fileno())
if count != PACKAGE_BYTES or digest.hexdigest() != PACKAGE_SHA256:
    raise ValueError("Downloaded runtime package differs from its fixed identity")
identity = checked_package(destination)
record = {"source": PACKAGE_URL, "package": str(destination), "identity": identity,
          "host_libc_installed_or_replaced": False}
(directory / "download.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
print(json.dumps(record, sort_keys=True))
PY
