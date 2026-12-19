"""Run the complete original TUF body with an append-only test observer."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import time
import traceback

from hia.platform.execution_state import rust_oracle as base
from hia.platform.pq_tuf import contract
from hia.tools.ml_dsa_original import check_environment, TEST_PROFILE

HOOK = "trillionnium/crates/trnm-crypto-primitives/src/pq_auth/hia_tuf_oracle.rs"
DECLARATION = b'\n#[cfg(test)]\n#[path = "hia_tuf_oracle.rs"]\nmod hia_tuf_oracle;\n'
OBSERVER = "pq_auth::tuf::hia_tuf_oracle::emit_presigning_observations"

def run(output, corpus, rust_bin, provider_environment):
    contract.require_source_pins()
    check_environment(contract.ROOT, os.environ)
    out = Path(output).absolute()
    if out.exists() or out.is_symlink() or out != out.resolve():
        raise ValueError("Use a fresh nonsymbolic original TUF observation directory")
    out.mkdir(mode=0o700)
    isolated = out / "isolated-source"
    isolated.mkdir(mode=0o700)
    rust = Path(rust_bin).absolute()
    provider = Path(provider_environment).absolute()
    corpus = Path(corpus).absolute()
    report = {"schema": "trnm.pq-tuf-original-observer.v1", "status": "FAIL",
              "native_executed": False, "whole_ci": False, "stages": []}
    def save():
        (out / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    environment = dict(os.environ)
    environment.update(PATH=str(rust) + ":" + environment["PATH"],
                       CARGO_HOME=os.environ.get("CARGO_HOME", str(Path.home() / ".cargo")),
                       CARGO_TARGET_DIR=str(out / "target"), CARGO_INCREMENTAL="0",
                       CARGO_BUILD_JOBS="8", CARGO_NET_OFFLINE="true",
                       RUSTC=str(rust / "rustc"), RUSTDOC=str(rust / "rustdoc"),
                       TRNM_HIA_TUF_CORPUS=str(corpus))
    for line in provider.read_text().splitlines():
        key, value = line.split("=", 1)
        if key not in {"OPENSSL_DIR", "OPENSSL_STATIC", "TRNM_PQ_OPENSSL",
                       "TRNM_PQ_OPENSSL_SHA256", "TRNM_PQ_OPENSSL_VERSION",
                       "OPENSSL_CONF", "OPENSSL_MODULES"}:
            raise ValueError("Unbound original TUF provider environment key")
        environment[key] = value
    if (environment["TRNM_PQ_OPENSSL_VERSION"] != "3.5.9"
            or contract.file_identity(Path(environment["TRNM_PQ_OPENSSL"]))["sha256"]
            != environment["TRNM_PQ_OPENSSL_SHA256"]):
        raise ValueError("Actual original TUF provider differs")
    def command(label, args, cwd=isolated, timeout=180):
        raw, receipt = base.run_command(list(map(str, args)), cwd, out, label,
                                        report["stages"], timeout=timeout,
                                        environment=environment)
        save()
        print(json.dumps({"stage": label, "status": receipt["status"],
                          "elapsed_ns": receipt["elapsed_ns"]}), flush=True)
        return raw
    originals = {}
    copied = {}
    tools = {}
    serde_capture = None
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                cwd=contract.ROOT)
        originals = base.original_manifest(contract.ROOT)
        for name in ("rust-toolchain.toml", "tests/fixtures/cpq1-content-v1/vectors.json"):
            originals[name] = contract.file_identity(contract.ROOT / name)
        if originals[contract.ORIGINAL]["sha256"] != contract.ORIGINAL_SHA256:
            raise ValueError("Complete original TUF body differs")
        for name, expected in originals.items():
            src = base.canonical_path(contract.ROOT, name)
            raw = src.read_bytes()
            if contract.identity(raw) != expected:
                raise ValueError("Original input changed while copying: " + name)
            target = isolated / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(raw)
        copied = dict(originals)
        hook = (contract.HERE / "rust_reference.rs").read_bytes()
        target = isolated / HOOK
        with target.open("xb") as stream:
            stream.write(hook)
        original = (isolated / contract.ORIGINAL).read_bytes()
        if b"hia_tuf_oracle" in original:
            raise ValueError("Unexpected observer already present in original TUF")
        with (isolated / contract.ORIGINAL).open("ab") as stream:
            stream.write(DECLARATION)
        copied[contract.ORIGINAL] = contract.identity(original + DECLARATION)
        copied[HOOK] = contract.identity(hook)
        for name in ("rustc", "cargo", "rustdoc"):
            path = (rust / name).resolve(strict=True)
            tools[name] = {"path": str(path), **contract.file_identity(path)}
        corpus_identity = contract.file_identity(corpus)
        report.update(original_source=originals, isolated_source=copied,
                      actual_rust_tools=tools, corpus=corpus_identity,
                      original_production_bytes_preserved=True,
                      append_only_test_module=HOOK, appended_declaration_hex=DECLARATION.hex(),
                      hook=contract.identity(hook), provider_environment=contract.file_identity(provider))
        save()
        version = command("rustc-version", [tools["rustc"]["path"], "-Vv"])
        if b"release: 1.95.0\n" not in version or b"host: x86_64-unknown-linux-gnu\n" not in version:
            raise ValueError("Original TUF observer requires the qualified Rust 1.95.0 target")
        metadata = command("metadata", [tools["cargo"]["path"], "metadata", "--locked", "--offline",
                              "--all-features", "--format-version=1",
                              "--manifest-path", isolated / "trillionnium/Cargo.toml"])
        serde, serde_capture = base.capture_serde_graph(json.loads(metadata), isolated, out)
        report["serde_graph"] = serde
        built = command("original-build", [tools["cargo"]["path"], "test", "--locked", "--offline",
                            "-p", "trnm-crypto-primitives", "--all-features", "--lib",
                            "--test", "tuf_tap21", "--no-run", "--message-format=json",
                            "--manifest-path", isolated / "trillionnium/Cargo.toml"], timeout=480)
        events = [json.loads(line) for line in built.splitlines() if line.startswith(b"{")]
        binaries = [row for row in events if row.get("reason") == "compiler-artifact"
                    and row.get("executable") and row.get("profile", {}).get("test")]
        if {row["target"]["name"] for row in binaries} != {"trnm_crypto_primitives", "tuf_tap21"}:
            raise ValueError("Actual original TUF test artifacts differ")
        retained = []
        observations = []
        for row in binaries:
            if row["profile"] != TEST_PROFILE:
                raise ValueError("Original TUF test compilation profile changed")
            name = row["target"]["name"]
            binary = Path(row["executable"])
            expected = contract.file_identity(binary)
            path = out / ("original-" + name)
            shutil.copyfile(binary, path)
            path.chmod(0o500)
            if contract.file_identity(path) != expected:
                raise ValueError("Independent original test executable copy differs")
            listed = command("list-" + name, [path, "--list", "--format=terse"])
            roster = [line[:-6].decode() for line in listed.splitlines() if line.endswith(b": test")]
            if (name == "tuf_tap21" and len(roster) != 8
                    or name == "trnm_crypto_primitives" and OBSERVER not in roster):
                raise ValueError("Required retained original TUF tests are absent")
            raw = command("execute-" + name, [path, "--test-threads=1", "--nocapture"], timeout=360)
            outcomes = re.findall(
                rb"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", raw)
            if len(outcomes) != 1 or tuple(map(int, outcomes[0])) != (len(roster), 0, 0, 0, 0):
                raise ValueError("Original retained test roster was not fully executed")
            for line in raw.splitlines():
                at = line.find(b"TUF_ORIGINAL:")
                if at >= 0:
                    observations.append(json.loads(line[at + len(b"TUF_ORIGINAL:"):]))
            retained.append({"target": row["target"], "profile": row["profile"],
                             "features": row["features"], "binary": expected,
                             "retained": path.name, "roster": roster})
        rows = [json.loads(line) for line in corpus.read_bytes().splitlines()]
        if [row["name"] for row in rows] != [row["name"] for row in observations] or len(rows) != 206:
            raise ValueError("Original TUF case roster differs")
        if not all(row["status"] in range(5)
                   and len(bytes.fromhex(row["message_hex"])) == (68 if row["status"] == 0 else 0)
                   for row in observations):
            raise ValueError("Malformed actual original observation")
        if sum(row["public_sign_verify_crosschecked"] for row in observations) != 3:
            raise ValueError("Original public sign/verify and borrowed identity crosschecks are missing")
        for origin, expected in ((contract.ROOT, originals), (isolated, copied)):
            for name, value in expected.items():
                if contract.file_identity(origin / name) != value:
                    raise ValueError("Original source fence changed: " + name)
        for value in tools.values():
            if contract.file_identity(Path(value["path"])) != {k: value[k] for k in ("bytes", "sha256")}:
                raise ValueError("Original Rust tool changed")
        if (contract.file_identity(corpus) != corpus_identity
                or (contract.HERE / "rust_reference.rs").read_bytes() != hook
                or serde_capture() != serde["crate_sources"]):
            raise ValueError("Original TUF corpus, observer or actual serde source changed")
        (out / "observations.json").write_text(json.dumps(observations, sort_keys=True, indent=2) + "\n")
        report.update(status="PASS", binaries=retained, original_cases=len(observations),
                      public_sign_verify_crosschecks=3, source_after="PASS",
                      observation_file=contract.file_identity(out / "observations.json"),
                      whole_tuf_native_complete=False)
        save()
        return observations, report
    except BaseException as error:
        report.update(error=repr(error), traceback=traceback.format_exc())
        save()
        raise
