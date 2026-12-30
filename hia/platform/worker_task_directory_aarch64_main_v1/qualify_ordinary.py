"""Actual native ARM default, directory and child+directory Worker qualification.

The original 16 scans, two typed conversions, two directory selection methods,
all-targets commands, strict Clippy, six complete ELFs and command budgets are
retained. New current source admission is distinct from the external 16-method
candidate suite. Bounded-read/subreaper activation is outside this qualification.
"""
from __future__ import annotations
import argparse,json,os,platform,re,subprocess,sys,traceback,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
PREFIX="hia/platform/worker_task_directory_aarch64_main_v1/"
FEATURE="worker-task-directory-candidate"
PROFILE="TRNM_WORKER_TASK_DIRECTORY_PROFILE"
NEW_TESTS=("command_runtime_exec::unix::descendant_owner::task_directory_tests::task_directory_native_is_selected_in_the_actual_complete_scan",
"command_runtime_exec::unix::descendant_owner::task_directory_tests::task_directory_expired_deadline_keeps_the_original_error_and_releases_fd")

RETAINED_SUPPORT_SOURCE='import hashlib,io,json,os,re,shutil,stat,subprocess,tarfile,time,tomllib\n\nfrom pathlib import Path\n\nfrom types import SimpleNamespace\n\nFEATURE = "worker-proc-children-candidate"\n\nPROFILE = "TRNM_WORKER_PROC_CHILDREN_PROFILE"\n\nRUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"\n\nANYHOW_SHA = "2a4385e2e34eb35d6b3efe798b9eb88096925d87726c0798709bf56d9ed84af3"\n\ndef need(ok, message):\n    if not ok:\n        raise ValueError("Worker AArch64 child qualification: " + message)\n\ndef state(info):\n    return tuple(getattr(info, name) for name in ("st_dev", "st_ino", "st_mode",\n                 "st_nlink", "st_uid", "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns"))\n\nTEST_PREFIX = "command_runtime_exec::unix::descendant_owner::children_selection_tests::"\n\nADAPTER_TESTS = tuple(TEST_PREFIX + name for name in (\n    "selected_children_preserve_order_duplicates_zero_and_full_unsigned_range",\n    "selected_children_preserve_every_rust_whitespace_and_non_whitespace",\n    "selected_children_keep_complete_utf8_then_original_integer_error_order",\n    "selected_children_integer_refusal_retries_a_complete_scan_without_partial_success",\n    "selected_children_keep_expired_deadline_and_utf8_non_retryable",\n    "selected_children_match_original_at_the_complete_one_mib_reader_bound",\n    "selected_children_real_ordinary_scan_observes_live_unreaped_and_reaped_child",\n    "selected_children_preserve_order_uniqueness_and_error_precedence",\n    "selected_children_preserve_unicode_whitespace",\n    "selected_children_accept_the_complete_original_mebibyte",\n    "selected_children_numeric_error_restarts_the_complete_union",\n    "selected_children_utf8_error_is_not_retryable",\n    "ordinary_children_scan_reads_live_unreaped_and_reaped_children",\n    "ordinary_children_scan_unions_children_from_distinct_tasks",\n    "original_children_reader_bound_and_not_found_precede_native_admission",\n    "ordinary_children_scan_keeps_the_original_expired_deadline",\n))\n\nCONVERSION_TEST = "command_runtime_exec::native_proc_children::tests::children_conversion_keeps_typed_errors_through_original_context"\n\nCONVERSION_TESTS = (CONVERSION_TEST,\n    "command_runtime_exec::native_proc_children::tests::conversion_keeps_standard_errors_visible_through_anyhow_context")\n\ndef rust_observations(raw):\n    rows = re.findall(rb"^test result: ok\\. (\\d+) passed; (\\d+) failed; (\\d+) ignored; (\\d+) measured; (\\d+) filtered out;", raw, re.M)\n    totals = {name: sum(int(row[index]) for row in rows) for index, name in\n              enumerate(("passed", "failed", "ignored", "measured", "filtered"))}\n    names = [name.decode() for name in re.findall(rb"^test ([A-Za-z0-9_:]+) \\.\\.\\.", raw, re.M)]\n    passed = [name.decode() for name in re.findall(rb"^test ([A-Za-z0-9_:]+) \\.\\.\\. ok\\r?$", raw, re.M)]\n    return {**totals, "summary_count": len(rows), "named_test_count": len(names)}, names, passed\n\ndef environment(output, target=None):\n    publish.require(not any(value for key, value in os.environ.items()\n                            if key.startswith("CARGO_TARGET_") and key.endswith("_RUNNER")),\n                    "unbound Cargo test runner override")\n    env = {key: value for key, value in os.environ.items()\n           if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))\n           and key not in {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",\n                           "RUSTC_WORKSPACE_WRAPPER", "RUSTC_BOOTSTRAP", "CARGO_BUILD_TARGET",\n                           "CARGO_BUILD_BUILD_DIR"}}\n    env.update(PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C",\n               CARGO_TARGET_DIR=str(target or output / "cargo-target"), CARGO_BUILD_JOBS="2",\n               RUST_TEST_THREADS="1", CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never",\n               RUST_BACKTRACE="0", RUST_LIB_BACKTRACE="0")\n    return env\n\ndef artifact_identity(path, limit=512 << 20, *, links=1):\n    path = Path(path)\n    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical file required")\n    before = path.lstat()\n    need(stat.S_ISREG(before.st_mode) and before.st_nlink == links and before.st_size <= limit,\n         "bounded regular file with exact link count required")\n    digest = hashlib.sha256()\n    count = 0\n    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:\n        need(state(os.fstat(stream.fileno())) == state(before), "file changed before read")\n        while chunk := stream.read(1 << 20):\n            count += len(chunk)\n            need(count <= limit, "file grew beyond its bound")\n            digest.update(chunk)\n        need(count == before.st_size, "file extent differs from its complete read")\n        need(state(os.fstat(stream.fileno())) == state(before), "file changed during read")\n    need(state(path.lstat()) == state(before), "file path changed during read")\n    return {"path": str(path), "bytes": before.st_size, "sha256": digest.hexdigest(),\n            "device": before.st_dev, "inode": before.st_ino, "mode": stat.S_IMODE(before.st_mode),\n            "uid": before.st_uid, "gid": before.st_gid, "links": before.st_nlink}\n\ndef cargo_identity(path, target):\n    """Bind genuine Cargo ELF aliases without relaxing source-file admission."""\n    path, target = Path(path).absolute(), Path(target).absolute()\n    need(path.resolve(strict=True) == path and target.resolve(strict=True) == target\n         and path.is_relative_to(target), "canonical Cargo artifact required")\n    info = path.lstat()\n    need(info.st_nlink in (1, 2), "unreviewed Cargo artifact aliases")\n    peers = []\n    if info.st_nlink == 2:\n        parts = path.relative_to(target).parts\n        need(parts[0] in ("debug", "release"), "Cargo artifact profile differs")\n        if len(parts) == 2 and parts[1] == "trnm-worker-agent":\n            candidates = (path.parent / "deps").glob("trnm_worker_agent-*")\n            pattern = r"trnm_worker_agent-[0-9a-f]{16}"\n        elif len(parts) == 3 and parts[1] == "deps" and re.fullmatch(r"trnm_worker_agent-[0-9a-f]{16}", parts[2]):\n            candidates, pattern = [path.parent.parent / "trnm-worker-agent"], r"trnm-worker-agent"\n        elif len(parts) == 4 and parts[1] == "build" and re.fullmatch(r"trnm-worker-agent-[0-9a-f]{16}", parts[2]):\n            need(re.fullmatch(r"(?:build-script-build|build_script_build-[0-9a-f]{16})", parts[3]),\n                 "unknown Cargo build-script artifact name")\n            if parts[3] == "build-script-build":\n                candidates = path.parent.glob("build_script_build-*")\n                pattern = r"build_script_build-[0-9a-f]{16}"\n            else:\n                candidates, pattern = [path.parent / "build-script-build"], r"build-script-build"\n        else:\n            raise ValueError("Worker proc qualifier: unknown Cargo artifact hardlink shape")\n        for peer in candidates:\n            if peer == path or not re.fullmatch(pattern, peer.name) or peer.is_symlink():\n                continue\n            other = peer.lstat()\n            if (other.st_dev, other.st_ino) == (info.st_dev, info.st_ino):\n                need(peer.resolve(strict=True) == peer and state(other) == state(info), "Cargo alias differs")\n                peers.append(peer)\n        need(len(peers) == 1, "both exact Cargo hardlink names must be observed")\n    result = artifact_identity(path, limit=2 << 30, links=info.st_nlink)\n    for peer in peers:\n        need(state(peer.lstat()) == state(path.lstat()), "Cargo alias changed during read")\n    return result | {"cargo_hardlink_peer": str(peers[0]) if peers else None}\n\ndef anyhow_inputs(home):\n    packages = [row for row in tomllib.loads(publish.read_file(ROOT / "trillionnium/Cargo.lock").decode())["package"]\n                if row["name"] == "anyhow"]\n    need(len(packages) == 1 and packages[0]["version"] == "1.0.103"\n         and packages[0]["checksum"] == ANYHOW_SHA, "ordinary anyhow lock identity differs")\n    archives = list(Path(home).glob("registry/cache/*/anyhow-1.0.103.crate"))\n    need(len(archives) == 1, "one exact cached anyhow archive required")\n    archive = archives[0]; raw = publish.read_file(archive)\n    need(publish.identity(raw)["sha256"] == ANYHOW_SHA, "locked anyhow archive bytes differ")\n    source = Path(home) / "registry/src" / archive.parent.name / "anyhow-1.0.103"\n    files = {}\n    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as bundle:\n        for member in bundle.getmembers():\n            if member.isdir():\n                continue\n            name = Path(member.name)\n            need(member.isfile() and not name.is_absolute() and ".." not in name.parts\n                 and name.parts[0] == "anyhow-1.0.103" and len(name.parts) > 1,\n                 "nonregular or noncanonical anyhow source entry")\n            relative = Path(*name.parts[1:]).as_posix()\n            need(relative not in files, "duplicate anyhow source entry")\n            content = bundle.extractfile(member).read()\n            need(publish.read_file(source / relative) == content, "cached anyhow source differs: " + relative)\n            files[relative] = publish.identity(content)\n    need("src/error.rs" in files and "Cargo.toml" in files, "actual anyhow implementation absent")\n    return {"version": "1.0.103", "archive": {"path": str(archive), **publish.identity(raw)},\n            "source_root": str(source), "files": files}\n\ndef command_runner(output, report, environment):\n    def command(name, argv, *, selected=None, expected_error=None, cwd=ROOT, extra=None,\n                timeout=2400, required_passed=(), expected_names=None):\n        env = dict(environment)\n        if selected is not None:\n            env[PROFILE] = selected\n        if extra:\n            env.update(extra)\n        argv = list(map(str, argv)); started = time.monotonic(); timed_out = False\n        try:\n            process = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=timeout)\n        except subprocess.TimeoutExpired as error:\n            timed_out = True\n            process = SimpleNamespace(returncode=None, stdout=error.stdout or b"", stderr=error.stderr or b"")\n        except OSError as error:\n            process = SimpleNamespace(returncode=None, stdout=b"", stderr=(repr(error) + "\\n").encode())\n        row = {"name": name, "argv": argv, "cwd": str(cwd), "returncode": process.returncode,\n               "elapsed_seconds": time.monotonic() - started, "timed_out": timed_out,\n               "profile": selected, "expected_error": expected_error, "extra_environment": extra or {}}\n        for stream in ("stdout", "stderr"):\n            raw = getattr(process, stream); path = name + "." + stream + ".raw"\n            with (output / path).open("xb") as file:\n                file.write(raw)\n            row[stream] = {"path": path, **publish.identity(raw)}\n        row["passed"] = (not timed_out and type(process.returncode) is int\n                         and (process.returncode == 0 if expected_error is None else\n                              process.returncode != 0 and expected_error.encode() in process.stdout + process.stderr))\n        if Path(argv[0]).name == "cargo" and len(argv) > 1 and argv[1] == "test" and expected_error is None:\n            totals, names, passed = rust_observations(process.stdout)\n            row["rust_execution"] = totals; row["required_passed_tests"] = list(required_passed)\n            row["passed"] = row["passed"] and totals["passed"] > 0 and totals["failed"] == 0\n            row["passed"] = row["passed"] and set(required_passed) <= set(passed)\n            if expected_names is not None:\n                row["expected_test_names"] = list(expected_names)\n                row["passed"] = (row["passed"] and sorted(names) == sorted(expected_names)\n                                 and totals["passed"] == len(expected_names) and totals["ignored"] == 0)\n        report["commands"].append(row)\n        (output / "report.json").write_bytes(publish.encoded(report))\n        need(row["passed"], "command failed its precise expectation; retained streams: " + name)\n        return process.stdout\n    return command\n\ndef compiler_inputs(env, command):\n    tools = {}\n    for name, selected in (("cargo", "cargo"), ("rustc", env.get("RUSTC", "rustc"))):\n        found = shutil.which(selected, path=env["PATH"])\n        need(found is not None, "required compiler tool unavailable: " + name)\n        path = Path(found).resolve(strict=True)\n        need(path.name == name, "use the actual pinned compiler, not a toolchain proxy")\n        tools[name] = path\n    env["RUSTC"] = str(tools["rustc"])\n    # Cargo test children may execute rustc; its driver lives outside rustlib.\n    library = tools["rustc"].parent.parent / "lib"\n    need(library.resolve(strict=True) == library, "canonical compiler library directory required")\n    env["LD_LIBRARY_PATH"] = str(library) + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")\n    drivers = tuple(library.glob("librustc_driver-*.so"))\n    need(len(drivers) == 1, "one actual compiler driver required")\n    tools["driver"] = drivers[0]\n    pins = {name: artifact_identity(path) for name, path in tools.items()}\n    cargo = command("cargo-version", [tools["cargo"], "--version"], timeout=30).decode()\n    rustc = command("rust-version", [tools["rustc"], "-Vv"], timeout=30).decode()\n    need(cargo.split()[:2] == ["cargo", "1.95.0"] and "release: 1.95.0\\n" in rustc\n         and "commit-hash: " + RUST_COMMIT + "\\n" in rustc\n         and "host: aarch64-unknown-linux-gnu\\n" in rustc, "qualified Rust/Cargo 1.95.0 native AArch64 required")\n    sysroot = Path(command("rust-sysroot", [tools["rustc"], "--print", "sysroot"], timeout=30).decode().strip())\n    need(sysroot.resolve(strict=True) == sysroot and library == sysroot / "lib", "actual Rust sysroot differs")\n    need({name: artifact_identity(path) for name, path in tools.items()} == pins,\n         "actual compiler or driver changed during version checks")\n    return tools, pins, {"cargo": cargo, "rustc": rustc}\n\ndef retained_copy(path, target, destination):\n    original = cargo_identity(path, target)\n    before = state(Path(path).lstat())\n    with Path(path).open("rb") as incoming, Path(destination).open("xb") as outgoing:\n        while chunk := incoming.read(1 << 20):\n            outgoing.write(chunk)\n        outgoing.flush()\n        os.fchmod(outgoing.fileno(), 0o755)\n        os.fsync(outgoing.fileno())\n    retained = artifact_identity(destination, limit=2 << 30)\n    need({k: retained[k] for k in ("bytes", "sha256")} ==\n         {k: original[k] for k in ("bytes", "sha256")}\n         and state(Path(path).lstat()) == before\n         and cargo_identity(path, target) == original,\n         "entire actual Cargo ELF differs from its independent retained copy")\n    return original, retained\n\ndef profile_refusals(command, cargo):\n    cases = (\n        ("feature-without-profile", ["--features", FEATURE], None,\n         "worker-proc-children-candidate requires TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost without fallback"),\n        ("profile-without-feature", [], "selfhost",\n         "TRNM_WORKER_PROC_CHILDREN_PROFILE requires worker-proc-children-candidate"),\n        ("unsupported-profile", ["--features", FEATURE], "direct",\n         "worker-proc-children-candidate requires TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost without fallback"),\n        ("noncanonical-profile", ["--features", FEATURE], "selfhost ",\n         "worker-proc-children-candidate requires TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost without fallback"),\n        ("arm-profile-without-feature", [], "aarch64-direct",\n         "Worker ARM children requires worker-proc-children-candidate"),\n        ("arm-profile-noncanonical", ["--features", FEATURE], "aarch64-direct ",\n         "worker-proc-children-candidate requires TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost without fallback"),\n        ("retained-selfhost-on-arm", ["--features", FEATURE], "selfhost",\n         "Worker proc children host"),\n    )\n    for name, features, profile, diagnostic in cases:\n        command(name, [cargo, "check", "--locked", "--offline", "-p", "trnm-worker-agent", *features],\n                selected=profile, expected_error=diagnostic, cwd=ROOT / "trillionnium")\n    return len(cases)\n'
RETAINED_SUPPORT_NAMES=('need', 'state', 'rust_observations', 'environment', 'artifact_identity', 'cargo_identity', 'anyhow_inputs', 'command_runner', 'compiler_inputs', 'retained_copy', 'profile_refusals', 'FEATURE', 'PROFILE', 'RUST_COMMIT', 'ANYHOW_SHA', 'TEST_PREFIX', 'ADAPTER_TESTS', 'CONVERSION_TEST', 'CONVERSION_TESTS')

def retained_support(module):
 if module.ROOT!=ROOT or Path(module.__file__).resolve(strict=True)!=ROOT/PREFIX/"publish.py":
  raise ValueError("actual main TaskDirectory publisher required by private retained helpers")
 scope={"__name__":__name__+".retained_support","__file__":__file__,"ROOT":ROOT,"publish":module}
 exec(compile(RETAINED_SUPPORT_SOURCE,__file__,"exec",dont_inherit=True),scope)
 return types.SimpleNamespace(**{name:scope[name] for name in RETAINED_SUPPORT_NAMES})

def own_publisher(root,head):
 root=Path(root);path=root/PREFIX/"publish.py"
 if root!=ROOT or Path(__file__).resolve()!=root/PREFIX/"qualify_ordinary.py" or path.resolve()!=path:raise ValueError("actual committed ordinary source path")
 raw=path.read_bytes()
 env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
 env.update(GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1",GIT_OPTIONAL_LOCKS="0",GIT_TERMINAL_PROMPT="0")
 p=subprocess.run(["git","--no-replace-objects","--no-lazy-fetch","-C",str(root),"show",head+":"+PREFIX+"publish.py"],env=env,capture_output=True,timeout=120)
 if p.returncode or p.stderr or p.stdout!=raw:raise ValueError("committed own ordinary publisher")
 module=types.ModuleType("_current_arm_directory_ordinary_publisher");module.__file__=str(path)
 exec(compile(raw,str(path),"exec",dont_inherit=True),module.__dict__)
 c=module.own_contract(root,head);c.committed(root,head,PREFIX+"qualify_ordinary.py")
 return module,c

def artifact(command_name,args,env,cwd,output,c):
 exception=None
 try:p=subprocess.run(list(map(str,args)),cwd=cwd,env=env,capture_output=True,timeout=900);rc,out,err=p.returncode,p.stdout,p.stderr
 except subprocess.TimeoutExpired as e:rc,out,err=None,e.stdout or b"",e.stderr or b"";exception="TimeoutExpired"
 except OSError as e:rc,out,err=None,b"",str(e).encode();exception=type(e).__name__
 return {"name":command_name,"argv":list(map(str,args)),"cwd":str(cwd),"timeout_seconds":900,"returncode":rc,"exception":exception,
         "stdout":c.save(output/(command_name+".stdout.raw"),out),"stderr":c.save(output/(command_name+".stderr.raw"),err)},out

def loader_controls(c,gate,root,head,executable,output,command,target,*,child):
 names=c.SOURCES+c.OUTPUTS;original={name:c.read(root/name)[0] for name in names}
 held=gate.cargo_identity(executable,target);role="child" if child else "directory";hex_name,manifest,binding=c.OUTPUT_GROUPS[role]
 source_cases=({"source":c.CRATE+"src/command_runtime_exec.rs",
 "source-binding":"hia/platform/worker_proc_children_consumer_v1/binding.rs",
 "source-adapter":c.CRATE+"src/command_runtime_proc_children_hia.rs",
 "source-tests":c.CRATE+"src/command_runtime_proc_children_tests.rs",
 "source-coexist-producer":"hia/platform/worker_proc_children_consumer_v1/coexist.py",
 "source-coexist-tests":"hia/tests/test_worker_proc_children_coexist.py"} if child else {
 "source-owner":c.CRATE+"src/command_runtime_exec.rs",
 "source-adapter":c.CRATE+"src/command_runtime_task_directory_aarch64_hia.rs",
 "source-representation":c.PREFIX+"directory.rs",
 "source-step":c.NATIVE_PREFIX+"segmented_step.hepta",
 "source-transport":c.NATIVE_PREFIX+"linux_aarch64.S",
 "source-tests":c.PREFIX+"test_source.py"})
 cases=(("accepted",*source_cases,"crlf","uppercase-hex","hex-whitespace","archive-byte","self-consistent-archive","hardlink","symlink","missing-source","missing-row","trailing-row","wrong-host","wrong-target","wrong-endian","wrong-width") if child else
 ("accepted",*source_cases,"manifest-byte","manifest-trailing","archive-byte","hex-whitespace","uppercase-hex","hardlink","symlink","missing-source","source-mode","wrong-host","wrong-target"))
 records=[]
 for name in cases:
  folder=output/name;fixture=folder/"source";out=folder/"out";fixture.mkdir(parents=True);out.mkdir()
  files=dict(original);extra={PROFILE:"aarch64-direct","CARGO_MANIFEST_DIR":str(fixture/c.CRATE),"OUT_DIR":str(out),
   "HOST":"aarch64-unknown-linux-gnu","TARGET":"aarch64-unknown-linux-gnu","CARGO_CFG_TARGET_ENDIAN":"little","CARGO_CFG_TARGET_POINTER_WIDTH":"64"}
  if child:extra[gate.PROFILE]="aarch64-direct";extra["CARGO_FEATURE_WORKER_PROC_CHILDREN_CANDIDATE"]="1"
  error=None
  if name in source_cases:files[source_cases[name]]+=b"\n";error="Worker task directory source binding changed: "+source_cases[name]
  elif name=="manifest-byte":
   v=bytearray(files[manifest]);v[-2]^=1;files[manifest]=bytes(v);error="task-directory complete manifest binding"
  elif name in ("manifest-trailing","trailing-row"):files[manifest]+=b"\n";error="task-directory complete manifest extent"
  elif name=="crlf":files[manifest]=files[manifest].replace(b"\n",b"\r\n");error="task-directory complete manifest extent"
  elif name=="missing-row":files[manifest]=b"\n".join(files[manifest].split(b"\n")[:-2])+b"\n";error="task-directory complete manifest extent"
  elif name in ("archive-byte","self-consistent-archive"):
   v=bytearray.fromhex(files[hex_name].decode());v[-1]^=1;files[hex_name]=v.hex().encode();error="Worker task directory qualified archive identity changed"
   if name=="self-consistent-archive":
    old=c.CHILD_ARCHIVE if child else c.DIRECTORY_ARCHIVE
    a=("archive "+str(old["bytes"])+" "+old["sha256"]+"\n").encode()
    b=("archive "+str(len(v))+" "+c.identity(v)["sha256"]+"\n").encode()
    c.require(files[manifest].count(a)==1,"one exact archive row")
    files[manifest]=files[manifest].replace(a,b);error="task-directory complete manifest binding"
  elif name=="hex-whitespace":files[hex_name]+=b"\n";error="Worker task directory archive hex geometry"
  elif name=="uppercase-hex":files[hex_name]=files[hex_name].upper();error="noncanonical Worker task directory archive hex"
  elif name=="wrong-host":extra["HOST"]="x86_64-unknown-linux-gnu";error="Worker task directory host"
  elif name=="wrong-target":extra["TARGET"]="x86_64-unknown-linux-gnu";error="Worker task directory target"
  elif name=="wrong-endian":extra["CARGO_CFG_TARGET_ENDIAN"]="big";error="Worker task directory endian"
  elif name=="wrong-width":extra["CARGO_CFG_TARGET_POINTER_WIDTH"]="32";error="Worker task directory width"
  for relative,raw in files.items():
   path=fixture/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);path.chmod(c.SOURCE_MODES.get(relative,0o644))
  source=fixture/(c.CRATE+"src/command_runtime_exec.rs")
  if name=="hardlink":os.link(source,folder/"alias");error="Worker task directory source is nonregular, multiply linked or oversized"
  elif name=="symlink":moved=folder/"linked-input";source.rename(moved);source.symlink_to(moved);error="noncanonical Worker task directory source"
  elif name=="missing-source":source.unlink();error="noncanonical Worker task directory source"
  elif name=="source-mode":source.chmod(0o600);error="Worker task directory source mode changed"
  command(role+"-loader-"+name,[executable],extra=extra,expected_error=error,cwd=fixture/c.CRATE,timeout=60)
  produced={path.name:c.identity(c.read(path)[0]) for path in out.iterdir()}
  expected={"libtrnm_worker_task_directory_aarch64.a":c.DIRECTORY_ARCHIVE}
  if child:expected["libtrnm_worker_proc_children_hia.a"]=c.CHILD_ARCHIVE
  c.require(produced==(expected if error is None else {}),"complete accepted output or empty refusal: "+name)
  records.append({"name":name,"expected_error":error,"outputs":produced})
 c.require(gate.cargo_identity(executable,target)==held,"actual Cargo loader physical interval")
 return {"accepted":1,"refused":len(cases)-1,"cases":records,"actual_cargo_loader":held}

def run(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,*,bounded_root,arm_child_root,subreaper_parent_root,node_parent_root,predecessor_root,task_directory_parent_root,output,target):
 root,parent_root,output,target=map(Path,(root,task_directory_parent_root,output,target))
 publish,c=own_publisher(root,head)
 c.require(platform.system()=="Linux" and platform.machine()=="aarch64","actual native Linux AArch64 ordinary execution")
 context=c.context_arguments(root,head,baseline_root,source_parent_root,incoming_root,publication_parent_root,subreaper_root,bounded_root=bounded_root,arm_child_root=arm_child_root,subreaper_parent_root=subreaper_parent_root,node_parent_root=node_parent_root,predecessor_root=predecessor_root)
 before=c.context_call(publish.verify_existing,context)
 parent_admission=c.execution_parent(parent_root,context)
 physical=c.full_physical(root,head);parent_physical=c.full_physical(parent_root,c.PARENT)
 c.require(output.is_absolute() and output.resolve(strict=False)==output and not output.exists() and all(not output.is_relative_to(p) and not p.is_relative_to(output) for p in (context[0],*context[2:],parent_root)),"fresh external ordinary output")
 c.require(target.is_absolute() and target.resolve(strict=False)==target and all(not target.is_relative_to(p) and not p.is_relative_to(target) for p in (context[0],*context[2:],parent_root)),"independent canonical Cargo target")
 output.mkdir(mode=0o700);c.save(output/"source-before.json",c.encoded(physical));c.save(output/"genuine-parent-before.json",c.encoded(parent_physical))
 gate=retained_support(publish)
 report={"schema":"trnm.worker-task-directory.aarch64-main-ordinary.v1","status":"FAIL","head":head,"genuine_parent":c.PARENT,"commands":[],"source_before":before,"genuine_execution_parent_admission":parent_admission,
 "whole_worker_qualified":False,"production_activation":False,"other_hia_profiles_qualified":False,"original_scan_tests":list(gate.ADAPTER_TESTS),"original_conversion_tests":list(gate.CONVERSION_TESTS)}
 env=gate.environment(output,target);env.update(CARGO_INCREMENTAL="0",CARGO_PROFILE_DEV_DEBUG="0",CARGO_PROFILE_TEST_DEBUG="0")
 command=gate.command_runner(output,report,env);tools={};pins={};tool_states={};anyhow=None
 try:
  command("preflight",["bash","scripts/project-preflight.sh","--dev"],cwd=root,timeout=120)
  command("committed-source-controls",[sys.executable,"-I","-B","-S",root/PREFIX/"test_source.py",*c.context_cli(context),"--task-directory-parent-root",parent_root,"--stage","committed","--output",output/"source-controls"],cwd=root,timeout=7200)
  control=json.loads(c.read(output/"source-controls/report.json")[0]);c.require(control["tests_run"]==22 and control["failures"]==control["errors"]==control["skipped"]==0,"19 explicitly versioned data plus 3 real main-source controls")
  tools,pins,versions=gate.compiler_inputs(env,command);tool_states={name:gate.state(path.lstat()) for name,path in tools.items()}
  anyhow=gate.anyhow_inputs(Path(env["CARGO_HOME"]));report.update(tool_versions=versions,anyhow_before=anyhow,tools_before=pins)
  native=c.load(root,head,c.NATIVE_PREFIX+"contract.py");proof=c.load(root,head,c.PROOF);reader=c.load(root,head,c.ARCHIVES)
  child_qualifier=c.load(root,head,c.CHILD_PREFIX+"qualify.py");child_producer=c.load(root,head,c.CHILD_PREFIX+"static_build.py")
  directory_members=reader.archive_members(bytes.fromhex(c.read(root/c.OUTPUT_GROUPS["directory"][0])[0].decode()))
  child_members=reader.archive_members(bytes.fromhex(c.read(root/c.OUTPUT_GROUPS["child"][0])[0].decode()))
  variants=(("default",(),False),("directory",(FEATURE,),False),("dual",(FEATURE,gate.FEATURE),True))
  artifacts={};loaders={}
  for label,features,child in variants:
   selected=bool(features);extra={PROFILE:"aarch64-direct"} if selected else {}
   flags=["--features",",".join(features)] if features else []
   required=(*gate.ADAPTER_TESTS,*(NEW_TESTS if selected else ()),*(gate.CONVERSION_TESTS if child else ()))
   command(label+"-all-targets",[tools["cargo"],"test","--locked","--offline","-p","trnm-worker-agent","--all-targets",*flags],selected="aarch64-direct" if child else None,extra=extra,cwd=root/"trillionnium",required_passed=required)
   totals=report["commands"][-1]["rust_execution"]
   c.require(totals["failed"]==totals["ignored"]==totals["filtered"]==totals["measured"]==0,"complete unfiltered all-targets suite")
   command(label+"-strict-clippy",[tools["cargo"],"clippy","--locked","--offline","-p","trnm-worker-agent","--all-targets",*flags,"--","-D","warnings"],selected="aarch64-direct" if child else None,extra=extra,cwd=root/"trillionnium")
   artifacts[label]={}
   for test in (False,True):
    name=label+("-test-artifacts" if test else "-cli-artifacts")
    argv=[tools["cargo"],"test" if test else "build","--locked","--offline","-p","trnm-worker-agent","--bin","trnm-worker-agent",*flags,"--message-format=json"]
    if test:argv.insert(2,"--no-run")
    actual_env=dict(env);actual_env.update(extra)
    if child:actual_env[gate.PROFILE]="aarch64-direct"
    row,raw=artifact(name,argv,actual_env,root/"trillionnium",output,c);report["commands"].append(row)
    c.require(row["returncode"]==0 and row["exception"] is None,"actual complete Cargo artifact build")
    chosen=[];scripts=[];anyhow_rows=[]
    for line in raw.splitlines():
     value=json.loads(line)
     if value.get("reason")!="compiler-artifact":continue
     if value.get("target",{}).get("name")=="anyhow" and "lib" in value.get("target",{}).get("kind",[]):
      c.require(value.get("manifest_path")==str(Path(anyhow["source_root"])/"Cargo.toml"),"actual locked anyhow artifact");anyhow_rows.append(value)
     if value.get("manifest_path")!=str(root/c.CRATE/"Cargo.toml"):continue
     c.require(sorted(value["features"])==sorted(features),"exact ordinary feature roster")
     if value["target"]["kind"]==["custom-build"]:scripts.extend(Path(v) for v in value["filenames"])
     if value["target"]["kind"]==["bin"] and value.get("executable"):chosen.append(Path(value["executable"]))
    c.require(len(chosen)==len(scripts)==len(anyhow_rows)==1,"one actual Worker ELF, loader and locked anyhow")
    path=chosen[0];retained=output/(name+".elf");held,copy=gate.retained_copy(path,target,retained)
    image=proof.elf_parts(proof.regular(retained));linkage={"executable_policy":proof.executable_policy(retained)}
    for symbol,present in ((c.PUBLIC,selected),(c.STEP,selected),(c.BORROWED,selected),(c.CHILD_PUBLIC,child),(c.CHILD_BORROWED,child)):
     symbols=[s for s in image["symbols"] if s["name"]==symbol and s["index"]>0]
     c.require(len(symbols)==int(present),"exact ordinary native symbol selection: "+symbol)
    if selected:
     specifications=((native.MEMBERS[0],native.BORROWED,{"abort"},{native.BORROWED,native.STEP}),(native.MEMBERS[1],native.STEP,{native.BORROWED},{native.BORROWED,native.STEP}),(native.MEMBERS[2],native.PUBLIC,{native.STEP},{native.BORROWED,native.STEP}))
     linkage["directory"]={member:native.bind_object(proof,directory_members[member],retained,symbol,imports,private) for member,symbol,imports,private in specifications}
    if child:
     linkage["child_hia"]=child_qualifier.bind_child_step(proof,child_members["child-arm.o"],retained,c.CHILD_BORROWED)
     linkage["child_adapter"]=child_qualifier.bind_adapter(child_producer,proof,child_members["child-abi.o"],retained)
    c.require(gate.cargo_identity(path,target)==held,"whole actual Cargo ELF interval")
    artifacts[label]["test" if test else "cli"]={"cargo_artifact":held,"complete_retained_elf":copy,"linkage":linkage,"anyhow_artifact":anyhow_rows[0]}
    if selected:loaders[label]=scripts[0]
  report["artifacts"]=artifacts
  report["directory_loader_controls"]=loader_controls(c,gate,root,head,loaders["directory"],output/"directory-loader-controls",command,target,child=False)
  report["child_loader_controls"]=loader_controls(c,gate,root,head,loaders["dual"],output/"child-loader-controls",command,target,child=True)
  cases=(("feature-without-profile",[FEATURE],None),("profile-without-feature",[],"selfhost"),("unsupported-profile",[FEATURE],"direct"),("noncanonical-profile",[FEATURE],"selfhost "))
  for name,features,profile in cases:
   flags=["--features",",".join(features)] if features else []
   error=(PROFILE+" requires "+FEATURE) if not features else (FEATURE+" requires "+PROFILE+"=selfhost without fallback")
   command("directory-"+name,[tools["cargo"],"check","--locked","--offline","-p","trnm-worker-agent",*flags],extra={} if profile is None else {PROFILE:profile},expected_error=error,cwd=root/"trillionnium")
  report["retained_child_profile_refusals"]=gate.profile_refusals(command,tools["cargo"])
  report.update(status="PASS_ORDINARY_AARCH64_DIRECTORY_AND_CHILD_COMPOSITION",original_scan_count=16,original_conversion_count=2,original_directory_selection_count=2,directory_profile_refusals=4,complete_worker_elf_count=6,ordinary_aarch64_directory_qualified=True,ordinary_aarch64_child_composition_qualified=True)
  return report
 except BaseException:report["error"]=traceback.format_exc();raise
 finally:
  try:
   c.require(c.context_call(publish.verify_existing,context)==before and c.execution_parent(parent_root,context)==parent_admission and c.full_physical(root,head)==physical and c.full_physical(parent_root,c.PARENT)==parent_physical,"full current/historical/source/output physical interval")
   if tools:c.require({n:gate.artifact_identity(p) for n,p in tools.items()}==pins and {n:gate.state(p.lstat()) for n,p in tools.items()}==tool_states,"complete Rust tool interval")
   if anyhow is not None:c.require(gate.anyhow_inputs(Path(env["CARGO_HOME"]))==anyhow,"locked anyhow full source interval")
   for row in report["commands"]:
    for stream in ("stdout","stderr"):
     record=row[stream];path=Path(record["path"]);path=path if path.is_absolute() else output/path
     c.require(path.resolve(strict=True).is_relative_to(output) and publish.identity(publish.read_file(path,128<<20))=={k:record[k] for k in ("bytes","sha256")},"complete original command stream readback")
   report["complete_physical_interval_unchanged"]=True
  except BaseException:report["interval_error"]=traceback.format_exc();report["status"]="FAIL";raise
  finally:(output/"report.json").write_bytes(c.encoded(report))

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 for name in ("root","head","baseline-root","source-parent-root","incoming-root","publication-parent-root","subreaper-root","bounded-root","arm-child-root","subreaper-parent-root","node-parent-root","predecessor-root","task-directory-parent-root","output","target-dir"):parser.add_argument("--"+name,required=True)
 a=parser.parse_args();_,c=own_publisher(a.root,a.head);context=c.parsed_context(a)
 r=c.context_call(run,context,task_directory_parent_root=a.task_directory_parent_root,output=a.output,target=a.target_dir)
 print(json.dumps({"status":r["status"],"output":a.output}))
if __name__=="__main__":main()
