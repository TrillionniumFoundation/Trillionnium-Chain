"""Read the exact retained read-only project preflight used by qualifications."""
from pathlib import Path
import hashlib
import json


COMMAND = ["bash", "scripts/project-preflight.sh", "--audit"]


def require_audit(directory, *, prefix=""):
    directory = Path(directory)
    def read(name):
        path = directory / (prefix + name)
        if not path.is_file() or any(item.is_symlink() for item in (path, *path.parents)):
            raise ValueError("Nonregular audit preflight evidence: " + str(path))
        return path.read_bytes()
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("Duplicate audit preflight JSON key")
            value[key] = item
        return value
    def document(name):
        return json.loads(read(name), object_pairs_hook=unique)
    receipt = document("receipt.json")
    if (receipt.get("argv") != COMMAND or receipt.get("timeout_seconds") != 30
            or type(receipt.get("exit_code")) is not int or receipt["exit_code"] != 0
            or receipt.get("timed_out", False) is not False):
        raise ValueError("Read-only audit preflight command, deadline or success differs")
    for stream in ("stdout", "stderr"):
        raw = read(stream + ".raw")
        if receipt.get(stream) != {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}:
            raise ValueError("Audit preflight raw stream binding differs")
    result = document("stdout.raw")
    if (result.get("result") != "PASS" or result.get("mode") != "--audit"
            or result.get("project") != "trillionnium-chain" or result.get("packages") != 28
            or result.get("remote_policy_mutated") is not False or read("stderr.raw")):
        raise ValueError("Read-only project audit preflight result differs")
    return {"status": "PASS", "mode": "--audit", "timeout_seconds": 30}
