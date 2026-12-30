#!/usr/bin/env python3
'Exact current inputs.v12 for the explicit V66 combined graph. Original compiler, Cargo, archive, source interval and native protocols remain unchanged. The actual independent eleven historical roots are part of every prepared receipt.'
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import re
import signal
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import tomllib
import traceback
import types

HEPTA = "f33d8da316de8fdf27b504371f1a5310997ff548"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
RUST = "59807616e1fa2540724bfbac14d7976d7e4a3860"
LOCK = "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f"
ANCHORS = ("d465b6268f0d37063d86bdd972ea6b005ecee0c6",
           "906e6320803fc3218f0f3b87de4d1c714873b2c4",
           "017149cc83a910426d39eda5f1e63e515c7e8e2f")
SCHEMA = "trnm.hia-public-exact-ci-inputs.v12"
BASELINE_ENV = "TRNM_HIA_CURRENT_GRAPH_BASELINE_ROOT"
SOURCE_PARENT_ENV = "TRNM_HIA_CURRENT_GRAPH_SOURCE_PARENT_ROOT"
INCOMING_ENV = "TRNM_HIA_CURRENT_GRAPH_INCOMING_ROOT"
PHASE2_ENV = "TRNM_HIA_CURRENT_GRAPH_PHASE2_ROOT"


def producer_schema(graph):
    require(type(graph) is dict and graph.get("schema")=="trnm.current-native-input-source-graph.v66"
            and graph.get("native_execution_qualified") is False,"Explicit current V66 source graph required")
    return SCHEMA

def _bridge_module(root,expected_head):
    root=Path(root).resolve(strict=True)
    require(type(expected_head) is str and re.fullmatch(r"[0-9a-f]{40}",expected_head)
            and git(root,"rev-parse","HEAD").decode().strip()==expected_head,
            "Current graph admission requires the triggering immutable head")
    script=root/"scripts/ci/hia_exact_ci_inputs_v66.py"
    require(Path(__file__).absolute()==script,"Current input reader came from another checkout")
    def tracked(path):
        info=path.lstat()
        require(path.resolve(strict=True)==path and stat.S_ISREG(info.st_mode) and info.st_nlink==1,
                "Linked or nonregular current input admission source")
        name=path.relative_to(root).as_posix()
        entries=[row for row in git(root,"ls-tree","-z",expected_head,"--",name).split(b"\0") if row]
        require(len(entries)==1,"Missing committed current input admission source")
        header,filename=entries[0].split(b"\t",1);mode,kind,oid=header.decode().split()
        raw=path.read_bytes();after=path.lstat()
        stamp=lambda s:(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        observed=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw,usedforsecurity=False).hexdigest()
        require(stamp(info)==stamp(after) and filename.decode()==name and kind=="blob"
                and mode in ("100644","100755") and observed==oid
                and bool(info.st_mode&0o111)==(mode=="100755"),
                "Current input admission source differs from its real Git object")
        return raw
    own=tracked(script)
    helper=root/"scripts/ci/hia_exact_current_graph_v66.py"
    raw=tracked(helper);module=types.ModuleType("_trnm_current_input_graph_bridge_v66")
    module.__file__=str(helper)
    exec(compile(raw,str(helper),"exec",dont_inherit=True),module.__dict__)
    require(module.__file__==str(helper) and tracked(helper)==raw and tracked(script)==own,
            "Current graph bridge source interval changed")
    return module


def verified_imports(root,expected_head):
    return _bridge_module(root,expected_head).VerifiedImports(root,expected_head)


def producer_graph(root,expected_head=None,baseline_root=None,source_parent_root=None,incoming_root=None,
                   publication_parent_root=None,subreaper_root=None,bounded_root=None,arm_child_root=None,
                   subreaper_parent_root=None,node_parent_root=None,phase2_root=None,predecessor_root=None):
    module=_bridge_module(root,expected_head)
    values=(baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,
            bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root)
    roots=[value if value is not None else os.environ.get(spec[2])for value,spec in zip(values,ROOT_PARAMETERS)]
    require(all(value is not None for value in roots),"Supply all eleven independent genuine historical graph roots")
    return module.bind(root,expected_head,*roots)

def revalidate_producer_graph(root,expected_head,descriptor,baseline_root=None,source_parent_root=None,incoming_root=None,
                             publication_parent_root=None,subreaper_root=None,bounded_root=None,arm_child_root=None,
                             subreaper_parent_root=None,node_parent_root=None,phase2_root=None,predecessor_root=None):
    current,authority=producer_graph(root,expected_head,baseline_root,source_parent_root,incoming_root,
        publication_parent_root,subreaper_root,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root)
    require(same(descriptor,current),"Producer descriptor differs from the fresh complete source binding")
    return authority.revalidate(root,descriptor)

def validate_producer_metadata(root,expected_head,descriptor,metadata,cargo_home,baseline_root=None,
                               source_parent_root=None,incoming_root=None,publication_parent_root=None,subreaper_root=None,
                               bounded_root=None,arm_child_root=None,subreaper_parent_root=None,node_parent_root=None,phase2_root=None,predecessor_root=None):
    current,authority=producer_graph(root,expected_head,baseline_root,source_parent_root,incoming_root,
        publication_parent_root,subreaper_root,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,phase2_root,predecessor_root)
    require(same(descriptor,current),"Producer descriptor differs from the fresh complete source binding")
    return authority.validate_metadata(root,descriptor,metadata,cargo_home)

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def same(left,right):
    return canonical(left)==canonical(right)


def strict_json(raw):
    def pairs(items):
        value={}
        for key,item in items:
            require(key not in value,"Duplicate exact input receipt field")
            value[key]=item
        return value
    def constant(value):
        raise ValueError("Non-finite exact input receipt value: "+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=constant)


def require_graph_receipt(report,graph):
    require(type(report)is dict and type(graph)is dict and same(report.get("producer_graph"),graph)
            and type(report.get("workspace_members"))is int and report["workspace_members"]==graph["workspace_members"],
            "Current graph receipt differs in value or type")
    require(type(report.get("env"))is dict and type(graph.get("historical_roots"))is dict
            and set(graph["historical_roots"])=={row[0]for row in ROOT_PARAMETERS},"Complete actual historical roots")
    for role,argument,env_name in ROOT_PARAMETERS:
        value=report.get("graph_"+argument)
        require(type(value)is str and value==graph["historical_roots"][role]
                and str(Path(value).resolve(strict=True))==value and report["env"].get(env_name)==value,
                "Prepared environment differs from actual historical root: "+role)
    require(report["graph_baseline_root"]==graph["historical_root"],"Actual C1 root differs")

def require_metadata_receipt(report,observed):
    require(type(report) is dict and same(report.get("producer_metadata"),observed),
            "Versioned producer metadata receipt differs in value or type")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    value, size = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            value.update(block)
            size += len(block)
    return {"bytes": size, "sha256": value.hexdigest()}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def run(output, name, argv, *, cwd, env, timeout, check=True):
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", name) is not None, "Noncanonical command name")
    folder = Path(output) / "commands" / name
    folder.mkdir(parents=True, exist_ok=False)
    argv = list(map(str, argv))
    tool = Path(shutil.which(argv[0], path=env.get("PATH")) or argv[0]).resolve(strict=True)
    argv[0] = str(tool)
    before, started, expired = identity(tool), time.monotonic(), False
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        code = process.returncode
    except subprocess.TimeoutExpired:
        expired, code = True, None
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            stdout, stderr = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            stdout, stderr = process.communicate(timeout=5)
    finally:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=5)
    (folder / "stdout.raw").write_bytes(stdout)
    (folder / "stderr.raw").write_bytes(stderr)
    row = {"argv": argv, "cwd": str(cwd), "exit_code": code, "timed_out": expired,
           "timeout_seconds": timeout, "seconds": time.monotonic() - started,
           "tool_before": before, "tool_after": identity(tool),
           "stdout": identity(folder / "stdout.raw"), "stderr": identity(folder / "stderr.raw")}
    save(folder / "command.json", row)
    require(before == row["tool_after"], "Actual command tool changed: " + name)
    if check:
        require(code == 0 and not expired, "Retained command failed: " + str(folder))
    return subprocess.CompletedProcess(argv, code, stdout, stderr)


def environment():
    env = {key: value for key, value in os.environ.items()
           if key not in ("PYTHONPATH", "LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")}
    require(not sys.flags.optimize and not env.get("PYTHONOPTIMIZE"), "Use ordinary Python semantics")
    env.update(PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0", LC_ALL="C", LANG="C", LANGUAGE="C")
    return env


def git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", *map(str, args)],
        cwd=root, env=environment(), stderr=subprocess.PIPE, timeout=60)


def source_snapshot(root, expected_head):
    root = Path(root).resolve(strict=True)
    require(re.fullmatch(r"[0-9a-f]{40}", expected_head) is not None
            and git(root, "rev-parse", "HEAD").decode().strip() == expected_head,
            "Actual source is not the triggering immutable head")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    module = importlib.import_module("hia.platform.worker_private_consumer_v3_qualification.contract")
    require(Path(module.__file__).resolve() == root / "hia/platform/worker_private_consumer_v3_qualification/contract.py",
            "Original source admission came from another checkout")
    return module.capture(root, "reference")


def hepta_snapshot(root):
    root = Path(root).resolve(strict=True)
    require(git(root, "rev-parse", "HEAD").decode().strip() == HEPTA, "Pinned Hepta revision differs")
    require(git(root, "remote", "get-url", "origin").decode().strip() in (
        "https://github.com/TrillionniumFoundation/Hepta", "https://github.com/TrillionniumFoundation/Hepta.git"),
        "Foreign Hepta repository")
    require(not git(root, "status", "--porcelain=v1", "--untracked-files=all")
            and not git(root, "for-each-ref", "--format=%(refname)", "refs/replace/"),
            "Actual Hepta source/history changed")
    graft = Path(git(root, "rev-parse", "--git-path", "info/grafts").decode().strip())
    require(not (graft if graft.is_absolute() else root / graft).exists(), "Grafted Hepta history")
    files = {}
    for entry in git(root, "ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        mode, kind, oid = header.decode().split()
        name, path = name.decode(), root / name.decode()
        if not path.exists() and not path.is_symlink():
            require(not name.startswith(("hepta/", "tools/")), "Missing compiler input: " + name)
            continue
        info = path.lstat()
        require(kind == "blob" and mode in ("100644", "100755")
                and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and path.resolve(strict=True) == path, "Linked Hepta source: " + name)
        raw = path.read_bytes()
        observed = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                                usedforsecurity=False).hexdigest()
        require(observed == oid and bool(info.st_mode & 0o111) == (mode == "100755"),
                "Actual pinned Hepta bytes/mode differ: " + name)
        files[name] = {"blob": oid, "mode": mode, **identity(path)}
    require(all(name in files for name in ("hepta/__init__.py", "tools/qualify_hia_selfhost.py",
        "tools/qualify_hia_selfhost_cli.py", "examples/hia_bootstrap/selfhost.hepta",
        "docs/HIA_SELFHOST_CORE_SUPPORT.json")), "Incomplete compiler source")
    return {"head": HEPTA, "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "files": files, "complete_repository_payload_claimed": False}


def prepare(root, hepta, expected_head, output, inputs, baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, phase2_root, predecessor_root):
    with verified_imports(root,expected_head):
        root, hepta = (Path(path).resolve(strict=True) for path in (root, hepta))
        historical_values = tuple(Path(value) for value in (baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, phase2_root, predecessor_root))
        require(all(p.is_absolute() and p.resolve(strict=True)==p for p in historical_values), "Eleven canonical genuine historical roots required")
        baseline_root, source_parent_root, incoming_root, publication_parent_root, subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root, phase2_root, predecessor_root = historical_values
        output, inputs = Path(output).resolve(), Path(inputs).resolve()
        require(not output.exists() and not inputs.exists()
                and not any(path.is_relative_to(source) for path in (output, inputs) for source in (root, hepta, *historical_values))
                and not output.is_relative_to(inputs) and not inputs.is_relative_to(output),
                "Use fresh independent evidence/runtime directories outside both checkouts")
        output.mkdir(parents=True)
        inputs.mkdir(parents=True)
        result = {"schema": SCHEMA, "status": "FAIL", "expected_head": expected_head,
                  "root": str(root), "hepta": str(hepta),
                  **{"graph_"+row[1]:str(value) for row,value in zip(ROOT_PARAMETERS,historical_values)},
                  "full_cold_qualification": False,
                  "worker_qualification_executed": False, "production_activation": False}
        before = None
        try:
            require(platform.system() == "Linux" and platform.machine() == "x86_64", "Original native ABI host differs")
            env = environment()
            env.update({row[2]:str(value) for row,value in zip(ROOT_PARAMETERS,historical_values)})
            before = source_snapshot(root, expected_head)
            save(output / "source-before.json", before)
            proof = run(output, "producer-preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                        cwd=root, env=env, timeout=30)
            require(json.loads(proof.stdout)["result"] == "PASS" and not proof.stderr, "Actual preflight differs")
            for revision in ANCHORS:
                require(git(root, "cat-file", "-t", revision) == b"commit\n", "Missing original Git anchor: " + revision)
            require(git(root, "rev-parse", ANCHORS[1] + ":trillionnium").decode().strip()
                    == "738781c06b435f19267409b39bbda6eefcc90ca3", "Original Rust tree differs")
            result["original_017_trees"] = {name: git(root, "rev-parse", ANCHORS[2] + ":" + name).decode().strip()
                                            for name in ("trillionnium", "config/pon")}
            # Hydrate only the two genuine original source trees. A whole-commit
            # archive can request unrelated history in a partial clone. The offline
            # reference builder still checks the complete original blob/mode roster.
            # Current config remains bound to the triggering head, separately.
            for prefix in ("trillionnium", "config/pon"):
                run(output, "hydrate-original-017-" + prefix.replace("/", "-"),
                    ["git", "--no-replace-objects", "archive", "--format=tar",
                     "--prefix=" + prefix + "/", ANCHORS[2] + ":" + prefix],
                    cwd=root, env=env, timeout=180)
            graph, graph_module = producer_graph(root, expected_head, *historical_values)
            if graph is not None:
                result.update(schema=producer_schema(graph), producer_graph=graph)
            save(output / "hepta-before.json", hepta_snapshot(hepta))
            for name in ("cc", "ld", "ar", "objcopy", "readelf", "nm"):
                run(output, "tool-" + name, [name, "--version"], cwd=root, env=env, timeout=15)
            rustup = Path(shutil.which("rustup", path=env.get("PATH")) or "").resolve(strict=True)
            cargo_home, rustup_home, temporary = inputs / "cargo-home", inputs / "rustup-home", inputs / "tmp"
            for directory in (cargo_home, rustup_home, temporary):
                directory.mkdir()
            env.update(CARGO_HOME=str(cargo_home), RUSTUP_HOME=str(rustup_home), TMPDIR=str(temporary))
            run(output, "install-exact-rust", [rustup, "toolchain", "install", "1.95.0", "--profile", "minimal",
                "--component", "clippy", "--component", "rustfmt", "--no-self-update"], cwd=root, env=env, timeout=900)
            selected = run(output, "select-real-rustc", [rustup, "which", "--toolchain", "1.95.0", "rustc"],
                           cwd=root, env=env, timeout=30)
            rustc = Path(selected.stdout.decode().strip())
            require(rustc.is_absolute() and rustc.is_file() and not rustc.is_symlink(), "Select the real pinned rustc file")
            env.update(TRNM_HIA_RUSTC=str(rustc), RUSTC=str(rustc), CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0",
                       CARGO_PROFILE_DEV_DEBUG="0", PATH=str(rustc.parent) + ":/usr/bin:/bin")
            for key in ("PYTHONPATH", "LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH"):
                os.environ.pop(key, None)
            os.environ.update({key: env[key] for key in ("CARGO_HOME", "RUSTUP_HOME", "TMPDIR", "TRNM_HIA_RUSTC")})
            rust_tools = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
            cargo, compile_env, _ = rust_tools.toolchain()
            compile_env.update(env)
            rust_tools.check_cargo_context(root / "trillionnium", compile_env)
            require(not any(value for key, value in compile_env.items()
                            if key.startswith("CARGO_SOURCE_") or key.startswith("CARGO_REGISTRIES_")),
                    "Use the original official registry without ambient source overrides")
            version = run(output, "rust-identity", [rustc, "-Vv"], cwd=root, env=compile_env, timeout=15)
            require(("commit-hash: " + RUST + "\n").encode() in version.stdout
                    and b"host: x86_64-unknown-linux-gnu\n" in version.stdout, "Actual Rust identity differs")
            tools = {name: {"path": str(rustc.parent / name), **identity(rustc.parent / name)}
                     for name in ("rustc", "cargo", "rustfmt", "clippy-driver", "cargo-clippy", "rustdoc")}
            run(output, "fetch-original-lock", [cargo, "fetch", "--locked", "--manifest-path",
                root / "trillionnium/Cargo.toml"], cwd=root / "trillionnium",
                env={**compile_env, "CARGO_NET_OFFLINE": "false"}, timeout=900)
            compile_env["CARGO_NET_OFFLINE"] = "true"
            metadata = json.loads(run(output, "locked-offline-metadata", [cargo, "metadata", "--locked", "--offline",
                "--format-version=1", "--manifest-path", root / "trillionnium/Cargo.toml"],
                cwd=root / "trillionnium", env=compile_env, timeout=60).stdout)
            if graph is None:
                require(metadata["workspace_root"] == str(root / "trillionnium")
                        and len(metadata["workspace_members"]) == 28, "Actual original workspace graph differs")
            else:
                result["producer_metadata"] = graph_module.validate_metadata(root, graph, metadata, cargo_home)
            archives = {}
            retained = output / "locked-crates"
            retained.mkdir()
            for package in tomllib.loads((root / "trillionnium/Cargo.lock").read_text())["package"]:
                if "source" not in package:
                    continue
                require(package["source"] == "registry+https://github.com/rust-lang/crates.io-index",
                        "Original lock acquired a foreign dependency source")
                label = package["name"] + "-" + package["version"] + ".crate"
                matches = list((cargo_home / "registry/cache").glob("*/" + label))
                require(len(matches) == 1 and identity(matches[0])["sha256"] == package["checksum"],
                        "Actual official locked archive differs: " + label)
                shutil.copyfile(matches[0], retained / label)
                archives[label] = identity(retained / label)
            save(output / "locked-archives.json", archives)
            with tempfile.TemporaryDirectory(prefix="trnm-worker-v9-normal-space-", dir="/tmp") as probe:
                amount = 64 * 1024 * 1024 + 1
                with (Path(probe) / "ordinary-owned-file").open("xb") as stream:
                    block = bytes(1024 * 1024)
                    for _ in range(64):
                        stream.write(block)
                    stream.write(b"\0")
                    stream.flush()
                    os.fsync(stream.fileno())
                    require(stream.tell() == amount, "Actual /tmp capacity observation is incomplete")
            result["ordinary_tmp_observation"] = {"path": "/tmp", "written_bytes": amount,
                "fsync_succeeded": True, "owned_probe_removed": True, "whole_suite_capacity_proved": False}
            compiler_dir = output / "compiler"
            run(output, "ordinary-exact-compiler", [sys.executable, "-B", Path(__file__).with_name("hia_exact_ci_compiler.py"),
                "--hepta", hepta, "--output", compiler_dir], cwd=root, env=env, timeout=600)
            compiler = json.loads((compiler_dir / "result.json").read_text())
            require(compiler["status"] == "EXACT_COMPILER_RECOVERED" and compiler["source_unchanged"]
                    and compiler["flat_fixed_point"] and compiler["executable_fixed_point"]
                    and not compiler["full_cold_qualification"]
                    and identity(compiler["executable"]) == {"bytes": 673903, "sha256": COMPILER},
                    "Ordinary rebuilt compiler differs from the exact required image")
            selected_env = {key: env[key] for key in ("CARGO_HOME", "RUSTUP_HOME", "TMPDIR", "TRNM_HIA_RUSTC", "RUSTC",
                "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG", "PATH", "LC_ALL", "LANG", "LANGUAGE")}
            selected_env.update({row[2]:str(value) for row,value in zip(ROOT_PARAMETERS,historical_values)})
            selected_env.update(HIA_TOOLCHAIN_ROOT=str(hepta), HIA_NATIVE_COMPILER=compiler["executable"],
                                HIA_NATIVE_COMPILER_SHA256=COMPILER, CARGO_NET_OFFLINE="true", PYTHONDONTWRITEBYTECODE="1")
            result.update(status="PASS", env=selected_env, rust_commit=RUST, tools=tools, compiler=compiler,
                locked_archive_count=len(archives), workspace_members=(28 if graph is None else graph["workspace_members"]),
                registry_sources_checked_by_qualification=False)
        except Exception as error:
            result.update(status="FAIL", failure=repr(error))
            (output / "failure.txt").write_text(traceback.format_exc())
            raise
        finally:
            if before is not None:
                try:
                    after = source_snapshot(root, expected_head)
                    save(output / "source-after.json", after)
                    result["source_unchanged"] = before == after
                    require(before == after, "Actual producer changed during preparation")
                except Exception as error:
                    result.update(status="FAIL", source_failure=repr(error))
            save(output / "inputs.json", result)
        require(result["status"] == "PASS", "Exact public input preparation failed")
        return result


def load_inputs(path, root, expected_head):
    with verified_imports(root,expected_head):
        path, root = Path(path).resolve(strict=True), Path(root).resolve(strict=True)
        report = strict_json(path.read_text())
        graph, graph_module = producer_graph(root, expected_head, *(report.get("graph_"+row[1]) for row in ROOT_PARAMETERS))
        schema = producer_schema(graph)
        require_graph_receipt(report,graph)
        require(report["schema"] == schema
                and report["status"] == "PASS" and report["expected_head"] == expected_head
                and report["root"] == str(root) and report["source_unchanged"] is True and report["rust_commit"] == RUST,
                "Exact input receipt belongs to another source or incomplete preparation")
        require(same(source_snapshot(root, expected_head), strict_json((path.parent / "source-before.json").read_text())),
                "Actual source changed after preparation")
        require(same(hepta_snapshot(Path(report["hepta"])), strict_json((path.parent / "hepta-before.json").read_text())),
                "Actual Hepta source changed after preparation")
        for entry in report["tools"].values():
            require(same(identity(entry["path"]), {key: entry[key] for key in ("bytes", "sha256")}), "Pinned Rust tool changed")
        require(identity(report["env"]["HIA_NATIVE_COMPILER"]) == {"bytes": 673903, "sha256": COMPILER},
                "Actual exact compiler changed after preparation")
        if graph is not None:
            folder = "commands/locked-offline-metadata/"
            stdout = graph_module.read_regular(path.parent, folder + "stdout.raw")
            stderr = graph_module.read_regular(path.parent, folder + "stderr.raw")
            command = strict_json(graph_module.read_regular(path.parent, folder + "command.json"))
            cargo = report["tools"]["cargo"]
            expected_tool = {key: cargo[key] for key in ("bytes", "sha256")}
            expected_argv = [str(Path(cargo["path"]).resolve(strict=True)), "metadata", "--locked", "--offline",
                             "--format-version=1", "--manifest-path", str(root / "trillionnium/Cargo.toml")]
            require(command["argv"] == expected_argv and command["cwd"] == str(root / "trillionnium")
                    and type(command["exit_code"]) is int and command["exit_code"] == 0 and command["timed_out"] is False
                    and same(command["tool_before"],expected_tool) and same(command["tool_after"],expected_tool)
                    and same(command["stdout"],graph_module.identity(stdout))
                    and same(command["stderr"],graph_module.identity(stderr)),
                    "Retained actual Cargo metadata command/output differs")
            observed = graph_module.validate_metadata(root, graph, strict_json(stdout), report["env"]["CARGO_HOME"])
            require_metadata_receipt(report,observed)
        locked = {package["name"] + "-" + package["version"] + ".crate": package["checksum"]
                  for package in tomllib.loads((root / "trillionnium/Cargo.lock").read_text())["package"]
                  if "source" in package}
        archives = strict_json((path.parent / "locked-archives.json").read_text())
        require(set(locked) == set(archives), "Prepared locked archive roster changed")
        cache = Path(report["env"]["CARGO_HOME"]) / "registry/cache"
        for name, expected in archives.items():
            matches = list(cache.glob("*/" + name))
            require(expected["sha256"] == locked[name] and len(matches) == 1
                    and same(identity(matches[0]),expected)
                    and same(identity(path.parent / "locked-crates" / name),expected),
                    "Actual or retained original locked archive changed: " + name)
        return report, {**environment(), **report["env"]}


def archive(output):
    output = Path(output).resolve(strict=True)
    inventory = {}
    for path in sorted(output.rglob("*")):
        info = path.lstat()
        name = path.relative_to(output).as_posix()
        if stat.S_ISREG(info.st_mode):
            inventory[name] = {"kind": "file", **identity(path)}
        elif stat.S_ISLNK(info.st_mode):
            inventory[name] = {"kind": "symlink", "target": os.readlink(path), "dereferenced": False}
        elif not stat.S_ISDIR(info.st_mode):
            inventory[name] = {"kind": "runtime-special-entry", "mode": info.st_mode,
                               "regular_bytes_claimed": False}
    save(output / "artifact-members.json", inventory)
    packed = output.with_name(output.name + ".tar.gz")
    require(not packed.exists(), "Do not replace an existing qualification artifact")
    with tarfile.open(packed, "x:gz", compresslevel=1) as stream:
        stream.dereference = False
        stream.add(output, arcname=output.name, recursive=True)
    record = identity(packed)
    packed.with_suffix(packed.suffix + ".sha256").write_text(record["sha256"] + "  " + packed.name + "\n")
    print(json.dumps({"artifact": str(packed), **record}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    names=("root","hepta","output","inputs",*(row[1].replace("_","-")for row in ROOT_PARAMETERS))
    for name in names:prep.add_argument("--"+name,required=True,type=Path)
    prep.add_argument("--expected-head",required=True)
    pack=commands.add_parser("archive");pack.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    if args.command=="prepare":
        values=[getattr(args,row[1])for row in ROOT_PARAMETERS]
        result=prepare(args.root,args.hepta,args.expected_head,args.output,args.inputs,*values)
        print(json.dumps({key:result[key]for key in("status","expected_head","locked_archive_count")},sort_keys=True))
    else:archive(args.output)


ROOT_PARAMETERS = (
 ("baseline","baseline_root","TRNM_HIA_CURRENT_GRAPH_BASELINE_ROOT"),
 ("source_parent","source_parent_root","TRNM_HIA_CURRENT_GRAPH_SOURCE_PARENT_ROOT"),
 ("incoming","incoming_root","TRNM_HIA_CURRENT_GRAPH_INCOMING_ROOT"),
 ("publication_parent","publication_parent_root","TRNM_HIA_CURRENT_GRAPH_PUBLICATION_PARENT_ROOT"),
 ("subreaper","subreaper_root","TRNM_HIA_CURRENT_GRAPH_SUBREAPER_ROOT"),
 ("T","bounded_root","TRNM_HIA_CURRENT_GRAPH_BOUNDED_ROOT"),
 ("S","arm_child_root","TRNM_HIA_CURRENT_GRAPH_ARM_CHILD_ROOT"),
 ("D","subreaper_parent_root","TRNM_HIA_CURRENT_GRAPH_SUBREAPER_PARENT_ROOT"),
 ("N","node_parent_root","TRNM_HIA_CURRENT_GRAPH_NODE_PARENT_ROOT"),
 ("phase2","phase2_root","TRNM_HIA_CURRENT_GRAPH_PHASE2_ROOT"),
 ("predecessor","predecessor_root","TRNM_HIA_CURRENT_GRAPH_PREDECESSOR_ROOT"),
)

if __name__ == "__main__":
    main()
