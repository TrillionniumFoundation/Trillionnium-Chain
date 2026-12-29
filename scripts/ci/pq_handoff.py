"""Run twenty selected, existing release and CLI checks on a disposable Linux host."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic_ns

ROOT = Path(__file__).resolve().parents[2]
SCOPE = Path(__file__).with_name("pq_handoff_cases.json")
MANIFEST = ROOT / "trillionnium/Cargo.toml"
CASES = json.loads(SCOPE.read_bytes())
PACKAGES = {
    "trnm-release-bundle": ("--features", "pq-root-v3", "--lib"),
    "trnm-pon-node": ("--all-features", "--test", "pq_application_local_cli",
                      "--test", "pq_parent_npq6_cli", "--test", "pq_tls_endpoint_cli",
                      "--test", "pq_tls_witness_cli"),
}


def require(check, message):
    if not check:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inputs():
    settings = json.loads((ROOT / "config/pon/pq-release-authority-required-tests-v2.json").read_bytes())
    release = CASES["trnm_release_bundle"]
    native = ROOT / "trillionnium/crates/trnm-pon-node/tests"
    expected = set(PACKAGES["trnm-pon-node"][2::2])
    require(len(release) == len(set(release)) == 15, "release scope")
    require(set(release) <= set(settings["complete_release_tests"]), "release registry")
    require(set(CASES) == {"trnm_release_bundle"} | expected, "harness set")
    require(sum(map(len, CASES.values())) == 20, "test count")
    for name in expected:
        source = (native / (name + ".rs")).read_text()
        for test in CASES[name]:
            require(source.count("fn " + test + "()") == 1, "test declaration")
    ids = {}
    for path in ("trillionnium", "config", "formal/pon-nakamoto-v1/vectors"):
        ids[path] = subprocess.check_output(
            ["git", "rev-parse", "HEAD:" + path], cwd=ROOT, text=True).strip()
    require(ids == {"trillionnium": "30663bb31803fd1fe41c4e4a07c8b8626c3c54cd",
                    "config": "b4eb8cbd6e744b267624edb3116860833052ba65",
                    "formal/pon-nakamoto-v1/vectors": "2d666c244868822cd2ee8851be3f4013f03d8c6a"},
            "unexpected source trees")
    require(digest(MANIFEST.with_name("Cargo.lock")) ==
            "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e", "lockfile")
    return ids


def inspect(result, expected):
    passed = re.findall(rb"^test (\S+) \.\.\. ok$", result.stdout, re.M)
    summary = re.findall(rb"^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; "
                         rb"(\d+) filtered out;", result.stdout, re.M)
    names = sorted(p.decode() for p in passed)
    return dict(passed=names, exact_pass=result.returncode == 0 and names == sorted(expected)
                and len(summary) == 1 and int(summary[0][0]) == len(expected),
                filtered=int(summary[0][1]) if len(summary) == 1 else None,
                exit_code=result.returncode,
                stdout_sha256=hashlib.sha256(result.stdout).hexdigest(),
                stderr_sha256=hashlib.sha256(result.stderr).hexdigest())


def binaries():
    found = {}
    for package, flags in PACKAGES.items():
        cmd = ["cargo", "+1.95.0", "test", "--locked", "--offline", "--no-run", "--message-format=json",
               "--manifest-path", str(MANIFEST), "-p", package, *flags]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, cwd=ROOT, timeout=1200)
        for line in result.stdout.splitlines():
            item = json.loads(line)
            if item["reason"] == "compiler-message" and item["message"]["level"] == "error":
                print(item["message"]["rendered"], file=sys.stderr)
            if item["reason"] != "compiler-artifact" or not item.get("executable"):
                continue
            key = item["target"]["name"]
            if item["profile"]["test"] and key in CASES:
                require(key not in found, "repeated executable")
                found[key] = Path(item["executable"])
        result.check_returncode()
    require(found.keys() == CASES.keys(), "executable census")
    return found


def run(out):
    out.mkdir()
    file = out / "handoff.json"
    status = dict(head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                  stage="initial", cases={}, selection=digest(SCOPE), passed=False,
                  production_activation=False, whole_chain_pq_qualified=False)

    def checkpoint(stage):
        status["stage"] = stage
        file.write_text(json.dumps(status, indent=2, sort_keys=True) + "\n")

    checkpoint("input")
    require(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT) == b"", "dirty tree")
    status["trees"] = inputs()
    provider = Path(os.environ["TRNM_PQ_OPENSSL"])
    status["openssl"] = digest(provider)
    require(status["openssl"] == os.environ["TRNM_PQ_OPENSSL_SHA256"] and
            os.environ["OPENSSL_STATIC"] == "1" and os.environ["TRNM_PQ_OPENSSL_VERSION"] == "3.5.9",
            "expected pinned static provider")
    status["version"] = subprocess.check_output([provider, "version"], text=True).strip()
    require(status["version"].startswith("OpenSSL 3.5.9 "), "provider version")
    checkpoint("build")
    for key, path in binaries().items():
        checkpoint(key)
        linkage = subprocess.check_output(["ldd", path], text=True)
        require("libcrypto.so" not in linkage and "libssl.so" not in linkage, "dynamic provider")
        start = monotonic_ns()
        command = [path, "--exact", "--test-threads=1", *CASES[key]]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=300)
        elapsed = monotonic_ns() - start
        record = inspect(result, CASES[key])
        record.update(ns=elapsed, binary=digest(path))
        status["cases"][key] = record
        print(key, len(record["passed"]), record["exact_pass"], flush=True)
    checkpoint("verify")
    require(inputs() == status["trees"] and subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=ROOT) == b"", "source changes")
    status["passed"] = all(r["exact_pass"] for r in status["cases"].values())
    checkpoint("finished")
    require(status["passed"], "one or more commands incomplete")


if __name__ == "__main__":
    if sys.argv[1:] == ["--inputs"]:
        print(json.dumps(inputs(), sort_keys=True))
    elif len(sys.argv) == 2:
        run(Path(sys.argv[1]).resolve())
    else:
        sys.exit("expected --inputs or a new report directory")
