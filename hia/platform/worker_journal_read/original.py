"""Compile unchanged complete journal read bodies with the exact locked libraries."""
from pathlib import Path
import os
import re
import shutil
import tomllib

from hia.platform.worker_journal_file import original as file_original
from hia.platform.worker_journal_file.original import (
    ROOT, ORIGINAL, ORIGINAL_SHA256, digest, execute, identity, require, save,
    dependencies, build_dependencies,
)
from hia.tools import ml_dsa_original

HERE = Path(__file__).resolve().parent
DECLARATIONS = (*file_original.DECLARATIONS, 'read_locked', 'read_raw')
CONSTANTS = ('MAX_LOG_BYTES', 'MAX_LOG_RECORDS')


def fixture_source():
    raw = ORIGINAL.read_bytes()
    require(digest(raw) == ORIGINAL_SHA256, 'Complete original journal source changed')
    driver = (HERE / 'rust_reference.rs').read_bytes()
    declarations = {}
    for name in DECLARATIONS:
        found = re.findall(rb'(?ms)^(?:pub\(crate\) )?fn ' + name.encode() + rb'\(.*?^\}\n', raw)
        marker = ('include_original_' + name + '!();').encode()
        require(len(found) == 1 and driver.count(marker) == 1, 'Ambiguous unchanged read declaration: ' + name)
        driver = driver.replace(marker, found[0])
        declarations[name] = digest(found[0])
    for name in CONSTANTS:
        found = re.findall(rb'(?m)^pub\(crate\) const ' + name.encode() + rb':[^\n]*\n', raw)
        marker = ('include_original_' + name + '!();').encode()
        require(len(found) == 1 and driver.count(marker) == 1, 'Ambiguous unchanged read constant: ' + name)
        driver = driver.replace(marker, found[0])
        declarations[name] = digest(found[0])
    file_driver, _ = file_original.fixture_source()
    marker = b'include_original_file_module!();'
    require(driver.count(marker) == 1, 'Missing complete file observer composition')
    driver = driver.replace(marker, b'mod file_original {\n' + file_driver + b'\n}\n')
    return driver, declarations


def compile_original(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    guard = ml_dsa_original.check_environment(ROOT, os.environ)
    driver, declarations = fixture_source()
    source = directory / 'journal-read-reference.rs'
    source.write_bytes(driver)
    rustc_name, cargo_name = os.environ.get('RUSTC', 'rustc'), os.environ.get('CARGO', 'cargo')
    rustc = Path(shutil.which(rustc_name) or rustc_name).resolve(strict=True)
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
    full_lock, packages = dependencies.locked_packages()
    deps, closure, construction, cargo_commands = build_dependencies(directory, rustc, cargo, full_lock, packages)
    externs = []
    for name in ('anyhow', 'rustix'):
        candidates = list(deps.glob('lib' + name + '-*.rlib'))
        require(len(candidates) == 1, 'Ambiguous exact original library: ' + name)
        externs += ['--extern', name + '=' + str(candidates[0])]
    commands, artifacts = [], {}
    for kind, filename in (('bin', 'journal-read-reference'), ('cdylib', 'journal-read-reference.so')):
        target = directory / filename
        command = [rustc, '--edition=2021', '-Dwarnings', '--crate-type=' + kind, source,
                   '-L', 'dependency=' + str(deps), *externs, '-o', target]
        receipt, stdout, stderr = execute(command, directory, kind)
        commands.append(receipt)
        require(receipt['exit_code'] == 0 and not receipt['timed_out'] and not stdout and not stderr,
                'Unchanged original journal read compilation failed: ' + kind)
        require(target.read_bytes().startswith(b'\x7fELF\x02\x01'), 'Original output is not ELF64')
        artifacts[kind] = {'filename': filename, **identity(target)}
    require(digest(ORIGINAL.read_bytes()) == ORIGINAL_SHA256 and fixture_source()[0] == driver,
            'Original read source changed during compilation')
    require(all(identity(p)['sha256'] == value for p, value in closure.items()), 'Original library input changed')
    require(all(identity(Path(row['path'])) == {k: row[k] for k in ('bytes', 'sha256')}
                for row in tools.values()), 'Original compiler changed')
    proof = {'status': 'PASS', 'executed_directory': str(directory), 'source_root': str(ROOT),
             'source_sha256': ORIGINAL_SHA256, 'declarations_sha256': declarations,
             'driver_sha256': digest(driver), 'rustc_version': version.splitlines()[0],
             'tools': tools, 'environment_guard': guard, 'dependency_construction': construction,
             'dependency_commands': cargo_commands, 'compiler_commands': commands, 'artifacts': artifacts,
             'retained_dependency_inputs': {p.relative_to(directory).as_posix(): value for p, value in closure.items()},
             'original_operation_bodies_unchanged': True, 'original_complete_worker_suite_run': False,
             'original_internal_read_calls_are_uninstrumented': True,
             'composed_file_driver_sha256': digest(file_original.fixture_source()[0])}
    save(directory / 'original-build.json', proof)
    return {kind: directory / row['filename'] for kind, row in artifacts.items()}, proof
