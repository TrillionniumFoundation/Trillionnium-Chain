"""Isolated transport for each exact sealed native append artifact."""
import importlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
CARRIERS = {
    "plain": "hia.platform.generation_sqlite_append_v2.fixture_host",
    "fenced": "hia.platform.generation_sqlite_fenced_append_v2.fixture_host",
    "reopen": "hia.platform.generation_sqlite_reopen_append_v2.fixture_host",
}


def run_isolated(profile, module, provider, provider_sha, directory, db, inputs, **options):
    request = {"profile": profile, "image": str(module.library),
               "image_sha": module.artifact_sha256, "provider": str(provider),
               "provider_sha": provider_sha, "directory": str(directory), "database": str(db),
               "inputs": inputs.hex(), "options": options}
    result = subprocess.run([sys.executable, "-B", "-m", "hia.tests.generation_sqlite_append_transport"],
                            cwd=ROOT, input=json.dumps(request), text=True,
                            capture_output=True, timeout=40, check=True)
    if result.stderr:
        raise ValueError(f"Unexpected disposable append carrier stderr: {result.stderr}")
    status, output, trace = json.loads(result.stdout)
    return status, None if output is None else bytes.fromhex(output), [tuple(row) for row in trace]


def main():
    request = json.load(sys.stdin)
    handler = importlib.import_module(CARRIERS[request["profile"]]).run_native
    image = SimpleNamespace(library=request["image"], artifact_sha256=request["image_sha"])
    # dlopen may reuse a library loaded under the same /proc/self/fd/N pathname
    # even when that pathname now points at another sealed object. This fresh
    # process loads exactly one native append image (plus the provider).
    status, output, trace = handler(
        image, Path(request["provider"]), request["provider_sha"], Path(request["directory"]),
        Path(request["database"]), bytes.fromhex(request["inputs"]), **request["options"])
    json.dump([status, None if output is None else output.hex(), trace], sys.stdout)


if __name__ == "__main__":
    main()
