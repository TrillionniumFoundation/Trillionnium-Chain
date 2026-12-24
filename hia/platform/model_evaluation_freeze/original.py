"""Build the complete unchanged original crate and call its actual public API."""
from __future__ import annotations
import json
from pathlib import Path
import shutil
import tomllib
from .source import ROOT, OWNED, base, fence


def evaluate(output: Path, corpus: bytes, inputs: dict, target_dir: Path | None):
    output.mkdir(mode=0o700)
    isolated = output/'original-src'
    target = base.safe_target(target_dir, output, ROOT, output.parent/'native', isolated)
    original = base.original_manifest(ROOT)
    stages = []; tools = {}; artifacts = {}; dependency_bytes = {}; serde = None
    serde_capture = None; expected = None; binary = None; binary_identity = None
    result = None; failure = None; errors = []
    try:
        environment = base.clean_build_environment(); fence(inputs)
        isolated.mkdir(mode=0o700)
        for name, identity in original.items():
            destination = isolated/name; destination.parent.mkdir(parents=True, exist_ok=True)
            with base.canonical_path(ROOT, name).open('rb') as source, destination.open('xb') as copied:
                shutil.copyfileobj(source, copied, 1 << 20)
            base.need(base.file_identity(destination) == identity, 'Original copy changed: ' + name)
        expected = dict(original)
        version, _ = base.run_command(['rustc', '-Vv'], isolated, output, 'rustc-version', stages,
            timeout=15, environment=environment)
        pin = tomllib.loads((ROOT/'rust-toolchain.toml').read_text())['toolchain']['channel']
        base.need(version.decode().split()[:2] == ['rustc', pin]
            and 'host: x86_64-unknown-linux-gnu\n' in version.decode(), 'Actual original Rust pin/target differs')
        raw, _ = base.run_command(['rustc', '--print', 'sysroot'], isolated, output, 'rustc-sysroot', stages,
            timeout=15, environment=environment)
        sysroot = Path(raw.decode().strip()).resolve(strict=True)
        tools = {name: {'path': str((sysroot/'bin'/name).resolve(strict=True)),
            **base.file_identity((sysroot/'bin'/name).resolve(strict=True))} for name in ('rustc', 'cargo', 'rustdoc')}
        environment.update(RUSTC=tools['rustc']['path'], RUSTDOC=tools['rustdoc']['path'],
            CARGO=tools['cargo']['path'], RUSTC_WRAPPER='', RUSTC_WORKSPACE_WRAPPER='')
        exact, _ = base.run_command([tools['rustc']['path'], '-Vv'], isolated, output,
            'selected-rustc-version', stages, timeout=15, environment=environment)
        base.need(exact == version, 'Discovered and bound original compiler differ')
        manifest = isolated/'trillionnium/Cargo.toml'
        metadata, _ = base.run_command([tools['cargo']['path'], 'metadata', '--locked', '--offline',
            '--format-version=1', '--filter-platform', 'x86_64-unknown-linux-gnu', '--manifest-path', manifest],
            isolated, output, 'cargo-metadata', stages, timeout=180, environment=environment)
        serde, serde_capture = base.capture_serde_graph(base.load_json(metadata), isolated, output)
        raw, _ = base.run_command([tools['cargo']['path'], 'build', '--locked', '--offline',
            '--no-default-features', '--lib', '-p', 'trnm-mvcc-fee', '--manifest-path', manifest,
            '--target-dir', target, '--message-format=json'], isolated, output, 'cargo-complete-original',
            stages, timeout=1800, environment=environment)
        events = [base.load_json(line) for line in raw.splitlines() if line.startswith(b'{')]
        base.need(events[-1] == {'reason': 'build-finished', 'success': True}, 'Cargo did not complete the original build')
        for name in ('trnm_mvcc_fee', 'serde_json', 'hex'):
            rows = [r for r in events if r.get('reason') == 'compiler-artifact'
                    and r.get('target', {}).get('name') == name and r['target'].get('kind') == ['lib']]
            base.need(len(rows) == 1, 'Missing/ambiguous actual original library: ' + name)
            row = rows[0]; paths = [Path(p).absolute() for p in row['filenames'] if p.endswith('.rlib')]
            base.need(len(paths) == 1 and paths[0].resolve(strict=True) == paths[0]
                and target in paths[0].parents, 'Unbound Cargo library output')
            artifacts[name] = row; dependency_bytes[str(paths[0])] = base.file_identity(paths[0])
        crate = artifacts['trnm_mvcc_fee']
        base.need(Path(crate['manifest_path']) == isolated/'trillionnium/crates/trnm-mvcc-fee/Cargo.toml'
            and crate['features'] == [], 'Original crate manifest/features differ')
        profile = crate['profile']
        base.need(profile.get('opt_level') == '0' and profile.get('debuginfo') == 2
            and profile.get('debug_assertions') is True and profile.get('overflow_checks') is True
            and profile.get('test') is False, 'Complete original default dev profile differs')
        base.need(artifacts['serde_json']['package_id'] == serde['package']['id']
            and set(artifacts['serde_json']['features']) == {'default', 'std'}, 'Original serde graph differs')
        driver = output/'reference.rs'; driver.write_bytes((ROOT/OWNED/'rust_reference.rs').read_bytes())
        driver_identity = base.file_identity(driver)
        binary = output/'reference'
        externs = []
        for name, row in artifacts.items():
            library = next(p for p in row['filenames'] if p.endswith('.rlib'))
            externs += ['--extern', name+'='+library]
        base.run_command([tools['rustc']['path'], '--edition=2021', '-Dwarnings', '-C', 'debuginfo=2',
            '-L', 'dependency='+str(target/'debug/deps'), *externs, driver, '-o', binary],
            isolated, output, 'link-public-reference', stages, timeout=180, environment=environment)
        binary_identity = base.file_identity(binary)
        path = output/'corpus.jsonl'; path.write_bytes(corpus)
        raw, _ = base.run_command([binary, path], isolated, output, 'actual-public-freeze', stages,
            timeout=300, environment=environment)
        base.need(path.read_bytes() == corpus and base.file_identity(driver) == driver_identity,
            'Actual oracle input/adapter changed')
        result = [base.load_json(line) for line in raw.splitlines()]
        base.need(len(result) > 0 and all(r.get('actual_original_public_freeze') is True for r in result),
            'Actual public freeze outputs missing')
    except BaseException as error:
        import traceback
        failure = {'error': repr(error), 'traceback': traceback.format_exc()}
    finally:
        for label, check in (
            ('freeze-source', lambda: fence(inputs)),
            ('complete-original', lambda: base.need(base.original_manifest(ROOT) == original, 'Original source closure changed')),
        ):
            try: check()
            except BaseException as error: errors.append({'stage': label, 'error': repr(error)})
        if expected is not None:
            try:
                current = {}
                for path in sorted(isolated.rglob('*')):
                    base.need(not path.is_symlink(), 'Symbolic copied original source')
                    if path.is_file(): current[path.relative_to(isolated).as_posix()] = base.file_identity(path)
                base.need(current == expected, 'Complete copied original source changed')
            except BaseException as error: errors.append({'stage': 'isolated-original', 'error': repr(error)})
        for name, row in tools.items():
            try: base.need(base.file_identity(Path(row['path'])) == {k: row[k] for k in ('bytes', 'sha256')}, 'Actual Rust tool changed')
            except BaseException as error: errors.append({'stage': name, 'error': repr(error)})
        for name, identity in dependency_bytes.items():
            try: base.need(base.file_identity(Path(name)) == identity, 'Linked original library changed')
            except BaseException as error: errors.append({'stage': name, 'error': repr(error)})
        if serde_capture is not None:
            try: base.need(serde_capture() == serde['crate_sources'], 'Locked serde source changed')
            except BaseException as error: errors.append({'stage': 'serde', 'error': repr(error)})
        if binary_identity is not None:
            try: base.need(base.file_identity(binary) == binary_identity, 'Actual original reference binary changed')
            except BaseException as error: errors.append({'stage': 'reference', 'error': repr(error)})
        report = {'schema': 'trnm.model-evaluation-freeze-original.v1',
            'status': 'PASS' if failure is None and not errors and result is not None else 'FAIL',
            'failure': failure, 'source_after': {'status': 'PASS' if not errors else 'FAIL', 'errors': errors},
            'original_sources': original, 'actual_rust_tools': tools, 'actual_cargo_artifacts': artifacts,
            'linked_library_bytes': dependency_bytes, 'serde_json_source': serde,
            'reference_binary': binary_identity, 'stages': stages,
            'original_production_bodies_changed': False, 'original_profile_overridden': False,
            'actual_public_function': 'trnm_mvcc_fee::public_evaluation::freeze',
            'observations': result}
        base.write_json(output/'report.json', report)
    base.need(report['status'] == 'PASS', 'Complete original public freeze failed; raw evidence retained')
    return result, report
