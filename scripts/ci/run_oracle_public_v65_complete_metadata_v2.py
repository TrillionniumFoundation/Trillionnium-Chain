#!/usr/bin/env python3
"""Run the original twenty metadata commands and sixteen explicit Oracle selections.

The complete committed reader is admitted before and after real metadata. Each
original timeout, argv and raw stream is retained. Success is metadata-only;
no previous or current native qualification is granted by this entry.
"""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import hia_oracle_public_v65_complete_relation_v2 as relation
import hia_current_cargo_graph_v65_oracle_complete_v2 as current

ROOT = Path(__file__).resolve().parents[2]
RUST = Path("/home/qian-qi/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin")
HOME_CACHE = Path("/home/qian-qi/c48-849732-v63-final-cargo-home-r1")
COMPILER = Path("/home/qian-qi/chain-v48-849732-hepta-f33d8da-r1")
COMPILER_HEAD = "f33d8da316de8fdf27b504371f1a5310997ff548"
EXPLICIT_FEATURE = "trnm-oracle/oracle-observed-outcome-candidate"
ROLES = ("verify", "dispatch", "payment", "settlement")
TOOL_PINS = {
    "cargo": (42185192,"841072d1d92f9e841d9ba5b0814182a0adf064acf4527cd120967b7bc49dcb66"),
    "rustc": (644784,"bff349e72704ff70bc08a234a3847338e797065bbedde5e556808bc87b7bf7c6"),
}
NORMALIZER_PINS = {
    "scripts/ci/hia_exact_ci_graph_v49.py": (21476,"bb8730be6bf5e0be07abf1970cba246d09704e268c85a3f7d0e4fa52b24ba839"),
    "scripts/ci/hia_exact_ci_graph_v50.py": (13601,"f0b7b28ba11206d4cd7a6d4e2f21a6f62f023ea854417d9686d81193994999a1"),
    "scripts/ci/hia_exact_ci_graph_v51.py": (21560,"234979f80bf67d611aa73ecb47b31ed5ca920810a7860d006fbb6e13dcd78a9e"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def git_blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw,
                        usedforsecurity=False).hexdigest()


def physical(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns, s.st_uid, s.st_gid]


def read(path):
    path = Path(path)
    before = path.lstat()
    require(path.is_absolute() and path.resolve(strict=True) == path
            and stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            'nonordinary input: '+str(path))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        require(physical(os.fstat(stream.fileno())) == physical(before), 'FD admission changed')
        raw = stream.read()
        require(physical(os.fstat(stream.fileno())) == physical(before), 'FD input changed')
    require(physical(path.lstat()) == physical(before)
            and path.resolve(strict=True) == path, 'pathname input changed: '+str(path))
    return raw, {**identity(raw), 'physical': physical(before)}


def strict_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def save(base, name, value):
    path = base / name
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2, sort_keys=True)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)


def source_inventory(root):
    result = {}
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(dirs)
        if Path(directory) == root:
            dirs[:] = [d for d in dirs if d != '.git']
        for d in dirs:
            require(not (Path(directory)/d).is_symlink(), 'linked source directory')
        for leaf in sorted(files):
            path = Path(directory)/leaf
            if path == root/'.git':
                continue
            _, result[path.relative_to(root).as_posix()] = read(path)
    return result


def git(root, env, *arguments, allow_detached=False):
    p = subprocess.run(['git','--no-replace-objects',*arguments], cwd=root, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    require(p.returncode == 0 or (allow_detached and p.returncode == 1),
            'Git read failed: '+repr(arguments)+' '+p.stderr.decode(errors='replace'))
    return p.stdout


def git_inventory(root, env, output, label):
    commands = {
        'head': ('rev-parse','HEAD'), 'tree': ('rev-parse','HEAD^{tree}'),
        'branch': ('symbolic-ref','--quiet','HEAD'),
        'stage': ('ls-files','--stage','-z'), 'flags': ('ls-files','-v','-z'),
        'refs': ('for-each-ref','--format=%(refname) %(objectname)'),
        'status': ('status','--porcelain=v1','--untracked-files=all','-z'),
        'tracked_status': ('status','--porcelain=v1','--untracked-files=no','-z'),
    }
    result = {}
    for key, argv in commands.items():
        raw = git(root, env, *argv, allow_detached=key == 'branch')
        result[key] = save(output, label+'/'+key+'.raw', raw)
        if key in ('head','tree','branch'):
            result[key]['value'] = raw.decode().strip()
    index = Path(os.fsdecode(git(root, env, 'rev-parse','--git-path','index')).strip())
    if not index.is_absolute():
        index = root/index
    raw, observed = read(index.resolve(strict=True))
    save(output, label+'/index.raw', raw)
    result['index'] = observed
    return result


def run_command(output, name, argv, cwd, env, timeout):
    directory = output/'commands'/name
    directory.mkdir(parents=True, exist_ok=False)
    row = {'argv': list(map(str,argv)), 'cwd': str(cwd), 'timeout_seconds': timeout,
           'timed_out': False, 'returncode': None}
    save(directory, 'request.json', row)
    start = time.monotonic()
    process = None
    try:
        with (directory/'stdout.raw').open('xb') as out, (directory/'stderr.raw').open('xb') as err:
            process = subprocess.Popen(row['argv'], cwd=cwd, env=env,
                                       stdout=out, stderr=err, start_new_session=True)
            try:
                row['returncode'] = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                row['timed_out'] = True
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=10)
    except BaseException:
        row['error'] = traceback.format_exc()
        raise
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=10)
        row['seconds'] = time.monotonic()-start
        for leaf in ('stdout','stderr'):
            path = directory/(leaf+'.raw')
            if path.exists():
                row[leaf] = identity(read(path)[0])
        save(directory, 'command.json', row)
    require(row['returncode'] == 0 and not row['timed_out'], 'original command failed: '+name)
    return row


def pin(raw, expected, label):
    require(identity(raw) == expected, 'exact byte identity differs: '+label)


def checked_tools():
    result = {}
    for name, (size, digest) in TOOL_PINS.items():
        raw, state = read(RUST/name)
        pin(raw, {'bytes':size,'sha256':digest}, 'actual Rust 1.95 '+name)
        result[name] = {'path':str(RUST/name),**state}
    for name in ('python3','git','bash'):
        resolved = Path(shutil.which(name,path='/usr/bin:/bin')).resolve(strict=True)
        result[name] = {'path':str(resolved),**read(resolved)[1]}
    return result


def locked_archives(v51):
    rows = {}
    for family, path, count in (('workspace','trillionnium/Cargo.lock',162),('fuzz','tests/fuzz/Cargo.lock',142)):
        lock = read(ROOT/path)[0]
        checked = v51.archives(lock, HOME_CACHE, count)
        actual = {}
        for leaf, expected in checked.items():
            candidates = list((HOME_CACHE/'registry/cache').glob('*/'+leaf))
            require(len(candidates) == 1, 'locked archive path is missing or ambiguous')
            raw, state = read(candidates[0])
            pin(raw, expected, leaf)
            actual[leaf] = {'path':str(candidates[0]),**state}
        rows[family] = actual
    union = {}
    for family in rows.values():
        for name, row in family.items():
            require(name not in union or union[name] == row, 'registry archive domain disagrees')
            union[name] = row
    return {'families':rows,'union':union}


def actual_command_readback(output):
    rows = []
    for specification in command_plan():
        directory = output/'commands'/specification['name']
        if not directory.exists():
            continue
        require(directory.is_dir() and not directory.is_symlink(), 'command evidence directory differs')
        requested = strict_json(read(directory/'request.json')[0])
        for key in ('argv','cwd','timeout_seconds'):
            require(requested[key] == specification[key], 'original request contract differs: '+key)
        record = {'name':specification['name'],'requested':identity(read(directory/'request.json')[0]),
                  'started_is_not_assumed':True,'terminal_record_present':False}
        if (directory/'command.json').exists():
            command = strict_json(read(directory/'command.json')[0])
            for key in ('argv','cwd','timeout_seconds'):
                require(command[key] == specification[key], 'original terminal command differs: '+key)
            for stream in ('stdout','stderr'):
                if stream in command:
                    pin(read(directory/(stream+'.raw'))[0],command[stream],specification['name']+'/'+stream)
            record.update(terminal_record_present=True,command=command,
                          command_identity=identity(read(directory/'command.json')[0]),
                          actual_execution_observed=type(command['returncode']) is int or command['timed_out'] is True,
                          succeeded=command['returncode'] == 0 and command['timed_out'] is False)
        rows.append(record)
    save(output,'actual-metadata-command-readback.json',rows)
    return {'requested':len(rows),'executed':sum(r.get('actual_execution_observed',False) for r in rows),
            'succeeded':sum(r.get('succeeded',False) for r in rows),
            'timed_out':sum(r.get('command',{}).get('timed_out',False) for r in rows)}


def original_command_plan(root=ROOT, cargo=RUST/'cargo'):
    rows = []
    for family, manifest in (('workspace','trillionnium/Cargo.toml'),('fuzz','tests/fuzz/Cargo.toml')):
        for mode in ('default','all'):
            argv = ['cargo','metadata','--locked','--offline','--manifest-path',str(root/manifest),'--format-version','1']
            if mode == 'all':
                argv.append('--all-features')
            rows.append({'name':'graph-'+family+'-'+mode,'group':'original-four',
                         'family':family,'mode':mode,'argv':argv,'cwd':str(root),'timeout_seconds':120})
    combinations = [()] + [r for size in range(1,5) for r in itertools.combinations(ROLES,size)]
    for candidate in (False,True):
        for roles in combinations:
            label = 'native-'+'-'.join(roles) if roles else 'default'
            argv = [str(cargo),'metadata','--locked','--offline','--format-version=1']
            if roles:
                argv.append('--no-default-features')
            argv += ['--manifest-path',str(root/'trillionnium/Cargo.toml')]
            features = ['trnm-pon-node/hia-generation-'+role+'-native' for role in roles]
            if candidate:
                features.append(EXPLICIT_FEATURE)
            if features:
                argv += ['--features',','.join(features)]
            rows.append({'name':('candidate-' if candidate else 'original-')+label,
                         'group':'explicit-candidate-sixteen' if candidate else 'original-sixteen',
                         'family':'workspace','roles':list(roles),'candidate_enabled':candidate,
                         'pair':label,'argv':argv,'cwd':str(root/'trillionnium'),'timeout_seconds':60})
    require(len(rows) == 36 and len({r['name'] for r in rows}) == 36, '36 command roster differs')
    return rows

def command_plan():
    return original_command_plan(ROOT, RUST / "cargo")


def normalizers(legacy):
    rows = {}
    for name, (size, sha256) in NORMALIZER_PINS.items():
        raw, state = read(ROOT / name)
        pin(raw, {"bytes": size, "sha256": sha256}, name)
        rows[name] = state
    modules = (legacy.observed.core.v49, legacy.observed.core.prior,
               legacy.observed.core.previous)
    require({Path(module.__file__).resolve(strict=True).relative_to(ROOT).as_posix()
             for module in modules} == set(NORMALIZER_PINS),
            "actual original normalizer module closure differs")
    return legacy.observed.core.v49, legacy.observed.core.previous, rows


def readback_metadata_observations(output, records):
    for row in records:
        spec, command = row['specification'], row['command']
        directory = output/'commands'/spec['name']
        require(strict_json(read(directory/'command.json')[0]) == command,
                'actual command record changed after observation')
        require(command['argv'] == spec['argv'] and command['cwd'] == spec['cwd']
                and command['timeout_seconds'] == spec['timeout_seconds']
                and command['returncode'] == 0 and command['timed_out'] is False,
                'actual original command contract differs')
        for stream in ('stdout','stderr'):
            pin(read(directory/(stream+'.raw'))[0],command[stream],spec['name']+'/'+stream)
        pin(read(output/'normalized'/(spec['name']+'.json'))[0],row['normalized'],spec['name']+'/normalized')



def metadata_observations(output, env, v49, v51):
    metadata, explicit, records = {}, {}, []
    specifications = command_plan()
    save(output, "exact-command-plan.json", specifications)
    for spec in specifications:
        before = checked_tools()
        terminal = run_command(output, spec["name"], spec["argv"], Path(spec["cwd"]),
                               env, spec["timeout_seconds"])
        after = checked_tools()
        require(before == after, "actual metadata tool interval changed")
        raw = read(output / "commands" / spec["name"] / "stdout.raw")[0]
        value = relation.strict_json(raw)
        normalized = (v49.normalize(value, ROOT / "trillionnium", HOME_CACHE)
                      if spec["family"] == "workspace" else
                      v51.normalize_fuzz(value, ROOT, HOME_CACHE))
        row = {"specification": spec, "command": terminal,
               "normalized": save(output, "normalized/" + spec["name"] + ".json", v49.canonical(normalized)),
               "tools_before": before, "tools_after": after}
        if spec["group"] == "original-four":
            key = spec["family"] + "_" + spec["mode"]
            require(key not in metadata, "duplicate original graph")
            metadata[key] = value
        elif spec["group"] == "original-sixteen":
            key = "generation/" + spec["pair"]
            require(key not in metadata, "duplicate original generation graph")
            metadata[key] = value
        else:
            require(spec["group"] == "explicit-candidate-sixteen"
                    and spec["pair"] not in explicit, "unexpected explicit graph")
            explicit[spec["pair"]] = value
        records.append(row)
        save(output, "observations/" + spec["name"] + ".json", row)
    require(set(metadata) == relation.TWENTY and set(explicit) == relation.PAIRS
            and len(records) == 36, "actual complete 20+16 metadata roster differs")
    readback_metadata_observations(output, records)
    save(output, "all-36-actual-observations.json", records)
    return metadata, explicit, records


def main():
    global ROOT, RUST, HOME_CACHE, COMPILER
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--rust-bin", type=Path, default=RUST)
    parser.add_argument("--cargo-home", type=Path, default=HOME_CACHE)
    parser.add_argument("--toolchain-root", type=Path, default=COMPILER)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--public-root", type=Path, required=True)
    args = parser.parse_args()
    ROOT, RUST, HOME_CACHE, COMPILER = args.root, args.rust_bin, args.cargo_home, args.toolchain_root
    require(__debug__ and not os.environ.get("PYTHONOPTIMIZE"), "optimized Python is unsupported")
    output = args.output
    require(output.is_absolute() and output.resolve() == output and not output.exists(),
            "fresh canonical external output required")
    for path in (ROOT, RUST, HOME_CACHE, COMPILER, args.public_root):
        require(path.is_absolute() and path.resolve(strict=True) == path
                and not output.is_relative_to(path) and not path.is_relative_to(output),
                "canonical inputs and independent external output required")
    require(not args.public_root.is_relative_to(ROOT) and not ROOT.is_relative_to(args.public_root),
            "genuine public retained checkout must be independent")
    require(Path(__file__).resolve(strict=True) == ROOT / relation.RUNNER,
            "executing metadata entry belongs to another checkout")
    ancestor = output.parent
    while not ancestor.exists():
        ancestor = ancestor.parent
    require(ancestor.resolve(strict=True) == ancestor, "linked output ancestor is unsupported")
    require(shutil.disk_usage(ancestor).free > 4 << 30, "metadata evidence reserve below 4 GiB")
    os.umask(0o022)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    (output / "tmp").mkdir(mode=0o700)
    (output / "public-v65-admission").mkdir(mode=0o700)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GIT_", "CARGO_", "RUSTUP_"))
           and key not in ("PYTHONHOME", "PYTHONOPTIMIZE", "PYTHONPATH", "LD_PRELOAD", "LD_LIBRARY_PATH",
                           "RUSTC", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "RUSTFLAGS")}
    env.update(PATH=str(RUST) + ":/usr/bin:/bin", CARGO_HOME=str(HOME_CACHE), CARGO_NET_OFFLINE="true",
               HIA_TOOLCHAIN_ROOT=str(COMPILER), RUSTUP_TOOLCHAIN="1.95.0", LANG="C", LC_ALL="C",
               PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(ROOT / "scripts/ci"), TMPDIR=str(output / "tmp"),
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
               HIA_ORACLE_V65_RETAINED_ROOT=str(args.public_root),
               HIA_ORACLE_V65_EVIDENCE_ROOT=str(output / "public-v65-admission"))
    report = {"schema": "trnm.current-oracle-public-v65-complete-metadata36.v2", "status": "FAIL",
              "root": str(ROOT), "expected_head": args.expected_head, "actual_metadata_commands": 0,
              "metadata_execution_qualified": False, "native_execution_qualified": False,
              "historical_native_qualifies_current": False, "production_activation": False,
              "source_modified": False, "preliminary_commands": []}
    before = before_git = tools_before = compiler_before = compiler_git = archive_before = None
    normalizer_before = None
    started = time.monotonic()
    save(output, "controller.py", read(Path(__file__).resolve(strict=True))[0])
    save(output, "environment.json", {key: env[key] for key in (
        "PATH", "CARGO_HOME", "CARGO_NET_OFFLINE", "HIA_TOOLCHAIN_ROOT", "RUSTUP_TOOLCHAIN",
        "LANG", "LC_ALL", "PYTHONDONTWRITEBYTECODE", "PYTHONPATH", "TMPDIR",
        "GIT_NO_LAZY_FETCH", "GIT_NO_REPLACE_OBJECTS", "GIT_OPTIONAL_LOCKS", "GIT_TERMINAL_PROMPT",
        "HIA_ORACLE_V65_RETAINED_ROOT", "HIA_ORACLE_V65_EVIDENCE_ROOT")})
    old_environment = dict(os.environ)
    os.environ.clear()
    os.environ.update(env)
    try:
        require(platform.system() == "Linux" and platform.machine() == "x86_64",
                "original Linux x86_64 metadata tool domain required")
        index = Path(os.fsdecode(git(ROOT, env, "rev-parse", "--path-format=absolute", "--git-path", "index")).strip())
        index_before = read(index)[1]
        before_git = git_inventory(ROOT, env, output, "source-git-before")
        require(before_git["index"] == index_before and before_git["head"]["value"] == args.expected_head
                and before_git["status"]["bytes"] == 0,
                "original source Git read changed index or current source is not committed clean")
        before = source_inventory(ROOT)
        save(output, "source-before.json", before)
        tools_before = checked_tools()
        save(output, "tools-before.json", tools_before)
        compiler_git = git_inventory(COMPILER, env, output, "compiler-git-before")
        require(compiler_git["head"]["value"] == COMPILER_HEAD
                and compiler_git["tracked_status"]["bytes"] == 0,
                "original complete prepared f33 source differs")
        compiler_before = source_inventory(COMPILER)
        save(output, "compiler-source-before.json", compiler_before)
        report["preliminary_commands"].append(run_command(
            output, "preflight", ["bash", "scripts/project-preflight.sh", "--dev"], ROOT, env, 180))
        for name, argv in (("cargo-version", ["cargo", "--version"]), ("rustc-version", ["rustc", "-Vv"])):
            report["preliminary_commands"].append(run_command(output, name, argv, ROOT, env, 15))
        cargo_version = read(output / "commands/cargo-version/stdout.raw")[0].decode()
        rust_version = read(output / "commands/rustc-version/stdout.raw")[0].decode()
        require(cargo_version.split()[:2] == ["cargo", "1.95.0"]
                and "commit-hash: 59807616e1fa2540724bfbac14d7976d7e4a3860" in rust_version
                and "host: x86_64-unknown-linux-gnu" in rust_version, "original actual Rust version differs")
        legacy = current.backends(ROOT)
        v49, v51, normalizer_before = normalizers(legacy)
        save(output, "normalizer-modules-before.json", normalizer_before)
        archive_before = locked_archives(v51)
        save(output, "registry-archives-before.json", archive_before)
        capture = current.admit(ROOT, args.expected_head)
        save(output, "complete-current-admission-before.json", capture)
        metadata, explicit, records = metadata_observations(output, env, v49, v51)
        accepted = current.validate_metadata_set(ROOT, capture, metadata, HOME_CACHE,
                                                 explicit_metadata=explicit)
        save(output, "complete-metadata-acceptance.json", accepted)
        # The new reader never turns comparison into execution. This entry
        # grants metadata-only success after all real command/raw readbacks.
        require(accepted["complete_metadata_comparison_pass"] is True
                and accepted["metadata_execution_qualified"] is False,
                "comparison/actual-execution scope is not separated")
        report.update(status="PASS_ACTUAL_COMMITTED_COMPLETE_ORACLE_V65_METADATA20_PLUS16_NOT_NATIVE",
                      actual_metadata_commands=36, metadata_execution_qualified=True,
                      metadata_acceptance=identity(read(output / "complete-metadata-acceptance.json")[0]),
                      complete_source_count=len(before), production_source_count=capture["production_source_count"],
                      reader_closure_count=capture["complete_source_count"])
    except BaseException:
        report["primary_error"] = traceback.format_exc()
    finally:
        try:
            observed = actual_command_readback(output)
            report["metadata_execution_counts"] = observed
            report["actual_metadata_commands"] = observed["executed"]
            if report["status"].startswith("PASS_"):
                require(observed == {"requested": 36, "executed": 36, "succeeded": 36, "timed_out": 0},
                        "complete actual 36-command/raw readback differs")
        except BaseException:
            report["command_readback_error"] = traceback.format_exc()
            report["status"] = "FAIL"
        for key, action, expected in (
            ("source", lambda: source_inventory(ROOT), before),
            ("git", lambda: git_inventory(ROOT, env, output, "source-git-after"), before_git),
            ("tools", checked_tools, tools_before),
            ("compiler_source", lambda: source_inventory(COMPILER), compiler_before),
            ("compiler_git", lambda: git_inventory(COMPILER, env, output, "compiler-git-after"), compiler_git),
            ("normalizers", lambda: {name: read(ROOT / name)[1] for name in NORMALIZER_PINS}, normalizer_before),
            ("registry_archives", lambda: locked_archives(v51) if archive_before is not None else None, archive_before),
        ):
            try:
                actual = action()
                save(output, "interval-" + key + "-after.json", actual)
                require(expected is not None and actual == expected, "complete input interval differs: " + key)
                report.setdefault("intervals", {})[key] = True
            except BaseException:
                report.setdefault("interval_errors", {})[key] = traceback.format_exc()
                report["status"] = "FAIL"
        if report["status"].startswith("PASS_"):
            try:
                readback_metadata_observations(output, records)
                report["complete_observation_readback"] = {"commands": len(records),
                                                            "normalized_files": len(records)}
            except BaseException:
                report["observation_readback_error"] = traceback.format_exc()
                report["status"] = "FAIL"
        if "primary_error" in report:
            save(output, "primary-failure.txt", report["primary_error"].encode())
            report["status"] = "FAIL"
        if report["status"] == "FAIL":
            report["metadata_execution_qualified"] = False
        report["seconds"] = time.monotonic() - started
        os.environ.clear()
        os.environ.update(old_environment)
        saved = save(output, "result.json", report)
        print(json.dumps({"status": report["status"], "result": str(output / "result.json"),
                          "identity": saved}), flush=True)
    return 0 if report["status"].startswith("PASS_") else 1


if __name__ == "__main__":
    raise SystemExit(main())
