"""Build exact original complete journal path-lock bodies with the retained locked libraries."""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import tomllib

from hia.platform.worker_subreaper_install import original as dependencies
from hia.platform.worker_pipe_drain.original import build_dependencies
from hia.tools import ml_dsa_original

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT / 'trillionnium/crates/trnm-worker-agent/src/worker_journal.rs'
ORIGINAL_SHA256 = '7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08'
DECLARATIONS = ('parent', 'open_regular', 'try_lock', 'lock_for_io', 'check_named_file',
                'try_lock_path', 'lock_snapshot')
STD_SOURCE_SHA256 = {
    'fs.rs': 'bac06d50380e9bc8e7a95a89d209cd9aabe0970e4ec589e5d265ccc44a70f9c4',
    'path.rs': '2c41294523392663a73fa3da08864427a05bdd8ff0fff0bd157c0236680593bf',
    'sys/fs/unix.rs': '77c6419ee048c348d9ed4bef226ce6ceb735d6077d0eb9f6bcac0ef46fa7b86d',
    'sys/helpers/small_c_string.rs': '6f8b59e7841fcd20e24809e2f182b7120e4c2edff2917877e6de2a5cf5436a73',
    'sys/io/error/unix.rs': '3007a63d24d2730a86de4e811c88d4cfd4dce37d5400057578b642786c5657a2',
}


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    path = Path(path)
    require(path.is_file() and not any(p.is_symlink() for p in (path, *path.parents)),
            'Missing or linked input: ' + str(path))
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': digest(raw)}


def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def execute(argv, directory, stem, *, stdin=b'', timeout=30, cwd=ROOT, env=None,
            stdout_fd=None, stdout_sink=None, stdin_fd=None, stdin_source=None,
            closed_standard_fds=()):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    require((stdout_fd is None) == (stdout_sink is None), 'Redirected stdout requires an explicit sink record')
    require((stdin_fd is None) == (stdin_source is None), 'Redirected stdin requires an explicit source record')
    require(all(type(fd) is int and fd in (0, 1, 2) for fd in closed_standard_fds)
            and len(set(closed_standard_fds)) == len(closed_standard_fds),
            'Only distinct standard descriptors may be closed in an owned child')
    def close_standard_fds():
        for fd in closed_standard_fds:
            os.close(fd)
    (directory / (stem + '.stdin.raw')).write_bytes(stdin)
    start = time.monotonic()
    try:
        process = subprocess.run(list(map(str, argv)),
                                 **({'input': stdin} if stdin_fd is None else {'stdin': stdin_fd}),
                                 stdout=subprocess.PIPE if stdout_fd is None else stdout_fd,
                                 stderr=subprocess.PIPE, restore_signals=True,
                                 preexec_fn=close_standard_fds if closed_standard_fds else None,
                                 cwd=cwd, env=env, timeout=timeout)
        stdout, stderr, code, timed_out = process.stdout or b'', process.stderr, process.returncode, False
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timed_out = error.stdout or b'', error.stderr or b'', None, True
    (directory / (stem + '.stdout.raw')).write_bytes(stdout)
    (directory / (stem + '.stderr.raw')).write_bytes(stderr)
    receipt = {'argv': list(map(str, argv)), 'cwd': str(cwd), 'timeout_seconds': timeout,
               'seconds': time.monotonic() - start, 'exit_code': code, 'timed_out': timed_out,
               **{k + '_sha256': digest(v) for k, v in (('stdin', stdin), ('stdout', stdout), ('stderr', stderr))}}
    if stdout_sink is not None:
        receipt.update(stdout_sink=stdout_sink, restore_signals=True,
                       stdout_was_captured=False, empty_stdout_raw_is_capture_placeholder=True)
    if stdin_source is not None:
        receipt.update(stdin_source=stdin_source, empty_stdin_raw_is_capture_placeholder=True)
    if closed_standard_fds:
        receipt.update(closed_standard_fds_before_exec=list(closed_standard_fds), restore_signals=True)
    save(directory / (stem + '.command.json'), receipt)
    return receipt, stdout, stderr


def fixture_source():
    raw = ORIGINAL.read_bytes()
    require(digest(raw) == ORIGINAL_SHA256, 'The complete original journal source changed')
    driver = (HERE / 'rust_reference.rs').read_bytes()
    declarations = {}
    for name in DECLARATIONS:
        pattern = rb'(?ms)^(?:pub\(crate\) )?fn ' + name.encode() + rb'\(.*?^\}\n'
        found = re.findall(pattern, raw)
        marker = ('include_original_' + name + '!();').encode()
        require(len(found) == 1 and driver.count(marker) == 1,
                'Ambiguous complete original declaration: ' + name)
        driver = driver.replace(marker, found[0])
        declarations[name] = digest(found[0])
    return driver, declarations


def compile_original(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    guard = ml_dsa_original.check_environment(ROOT, os.environ)
    driver, declarations = fixture_source()
    source = directory / 'journal-lock-reference.rs'
    source.write_bytes(driver)
    rustc_name = os.environ.get('RUSTC', 'rustc')
    rustc = Path(shutil.which(rustc_name) or rustc_name).resolve(strict=True)
    cargo_name = os.environ.get('CARGO', 'cargo')
    cargo = Path(shutil.which(cargo_name) or cargo_name).resolve(strict=True)
    require(rustc.parent == cargo.parent, 'Original Rust and Cargo tool families differ')
    pin = tomllib.loads((ROOT / 'rust-toolchain.toml').read_text())['toolchain']['channel']
    receipt, stdout, stderr = execute([rustc, '--version', '--verbose'], directory, 'rustc-version', timeout=10)
    version = stdout.decode()
    require(receipt['exit_code'] == 0 and not receipt['timed_out'] and not stderr
            and version.startswith('rustc ' + pin + ' ') and 'release: ' + pin + '\n' in version
            and 'host: x86_64-unknown-linux-gnu\n' in version, 'Exact original Rust compiler required')
    tools = {name: {'path': str(path), **identity(path)} for name, path in (('rustc', rustc), ('cargo', cargo))}
    for name, row in tools.items():
        shutil.copyfile(row['path'], directory / (name + '-retained'))
    std_root = rustc.parent.parent / 'lib/rustlib/src/rust/library/std/src'
    std_sources = {}
    for name, value in STD_SOURCE_SHA256.items():
        path = std_root / name
        row = identity(path)
        require(row['sha256'] == value, 'Pinned original directory/path std source differs: ' + name)
        target = directory / 'rust-std-source' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
        std_sources[name] = row
    full_lock, packages = dependencies.locked_packages()
    deps, closure, construction, cargo_commands = build_dependencies(directory, rustc, cargo, full_lock, packages)
    externs = []
    for name in ('anyhow', 'rustix'):
        candidates = list(deps.glob('lib' + name + '-*.rlib'))
        require(len(candidates) == 1, 'Ambiguous exact original library: ' + name)
        externs += ['--extern', name + '=' + str(candidates[0])]
    commands, artifacts = [], {}
    for kind, filename in (('bin', 'journal-lock-reference'), ('cdylib', 'journal-lock-reference.so')):
        target = directory / filename
        command = [rustc, '--edition=2021', '-Dwarnings', '--crate-type=' + kind, source,
                   '-L', 'dependency=' + str(deps), *externs, '-o', target]
        receipt, stdout, stderr = execute(command, directory, kind)
        commands.append(receipt)
        require(receipt['exit_code'] == 0 and not receipt['timed_out'] and not stdout and not stderr,
                'Unchanged original journal fixture compilation failed: ' + kind)
        require(target.read_bytes().startswith(b'\x7fELF\x02\x01'), 'Original output is not ELF64')
        artifacts[kind] = {'filename': filename, **identity(target)}
    require(digest(ORIGINAL.read_bytes()) == ORIGINAL_SHA256 and fixture_source()[0] == driver,
            'Original journal source changed during compilation')
    require(all(identity(p)['sha256'] == value for p, value in closure.items()), 'Original library input changed')
    require(all(identity(Path(row['path'])) == {k: row[k] for k in ('bytes', 'sha256')}
                for row in tools.values()), 'Original compiler changed')
    require(all(identity(std_root / name) == row for name, row in std_sources.items()),
            'Original directory/path standard library source changed')
    proof = {'status': 'PASS', 'executed_directory': str(directory), 'source_root': str(ROOT),
             'source_sha256': ORIGINAL_SHA256, 'declarations_sha256': declarations,
             'driver_sha256': digest(driver), 'rustc_version': version.splitlines()[0],
             'tools': tools, 'environment_guard': guard, 'dependency_construction': construction,
             'dependency_commands': cargo_commands, 'compiler_commands': commands, 'artifacts': artifacts,
             'retained_dependency_inputs': {p.relative_to(directory).as_posix(): value for p, value in closure.items()},
             'original_operation_bodies_unchanged': True, 'original_complete_worker_suite_run': False,
             'rust_std_sources': std_sources, 'rust_std_sources_recompiled': False,
             'snapshot_metadata_is_observation_after_original_operation': True,
             'original_internal_lock_retry_count_is_uninstrumented': True}
    save(directory / 'original-build.json', proof)
    return {kind: directory / row['filename'] for kind, row in artifacts.items()}, proof
