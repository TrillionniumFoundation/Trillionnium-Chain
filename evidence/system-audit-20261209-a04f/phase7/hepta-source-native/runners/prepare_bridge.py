#!/usr/bin/env python3
"""Prepare exact sibling-source bridge in a new private root; no compilation."""
import base64
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tarfile
import time
import tomllib
import traceback

ROOT = Path('/home/qian-qi/trnm-6e512-integration-bridge-01')
OLD = Path('/home/qian-qi/chain-hepta-source-v1-20261210-a04f')
INPUTS = Path('/home/qian-qi/trnm-6e512-integration-inputs-01')
SPEC_SHA = '674175163ec0bb166278c0ee4f59e988391f67e5db41b888d73af1c7f2b24eb1'
HELPER_SHA = '480853be1ad3655a5cab112d1f7ef5443063b09b13137764c1d17d963b344c0c'
PREFIX = Path('integrations/hepta-selected-cell-source-v1')

def verify_bytes(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError('input identity mismatch: ' + str(path))
    return data

def safe_relative(value):
    p = PurePosixPath(value)
    if p.is_absolute() or not p.parts or any(x in ('.', '..') for x in p.parts):
        raise ValueError('invalid relative path')
    return Path(*p.parts)

def main():
    verify_bytes(INPUTS / 'prepare_base.py', HELPER_SHA)
    raw = gzip.decompress(verify_bytes(INPUTS / 'source-spec.json.gz', SPEC_SHA))
    if len(raw) > 8 << 20:
        raise ValueError('source specification bound')
    spec = json.loads(raw)
    if spec['remote_root'] != str(ROOT) or spec['old_source_root'] != str(OLD):
        raise ValueError('root identity mismatch')
    module_spec = importlib.util.spec_from_file_location('prepare_base', INPUTS / 'prepare_base.py')
    base = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(base)
    base.PROCESS_DEADLINE = time.monotonic() + 550
    base.APPROVED_BASE = ROOT
    ROOT.mkdir(mode=0o700, exist_ok=False)
    evidence = ROOT / 'prepare-evidence'
    evidence.mkdir()
    manifest = spec['manifest']
    state = {'schema':'trnm.integration.bridge-prepare.v1','status':'RUNNING','phase':'source_projection',
             'chain_commit':manifest['chain_commit'],'hepta_commit':manifest['hepta_commit'],
             'source_scope':manifest['scope'],'tests_planned':22,'tests_executed':0,
             'production_activation':False,'final_use_authority':False,'network_downloads':False}
    formatted = False
    binaries = {}
    try:
        old_manifest = OLD / '_inputs/source-inputs.json'
        verify_bytes(old_manifest, spec['old_source_manifest_sha256'])
        total = 0
        for name, row in manifest['entries'].items():
            target = ROOT / safe_relative(name)
            if name in spec['delta_base64']:
                data = base64.b64decode(spec['delta_base64'][name], validate=True)
            else:
                source = OLD / safe_relative(row['source_path'])
                data = base.bounded_bytes(source, 32 << 20)
            total += len(data)
            if total > 64 << 20 or len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
                raise ValueError('source identity/budget mismatch: ' + name)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as out:
                out.write(data)
            target.chmod(int(row['mode'],8) & 0o777)
        base.save(ROOT/'source-manifest.json',manifest)
        base.save(ROOT/'registry-allowlist.json',spec['allowlist'])
        initial = base.input_inventory(ROOT,manifest)
        base.save(evidence/'initial-input-readback.json',initial)
        expected = {p:{k:r[k] for k in ('bytes','sha256')} for p,r in manifest['entries'].items()}
        if initial != expected:
            raise ValueError('source projection readback mismatch')
        checkout = ROOT/'checkout'
        integration = checkout/PREFIX
        home = ROOT/'cargo-home'
        base.save(evidence/'cargo-configuration-boundary.json',base.reject_cargo_configuration(checkout,home))
        state['phase']='private_cache_seed'
        base.seed_private_cargo_home(home,spec['allowlist'],evidence)
        env={k:v for k,v in os.environ.items() if not k.startswith('CARGO_')}
        for k in ('RUSTC','RUSTDOC','RUSTFMT','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','RUSTFLAGS','RUSTDOCFLAGS','RUSTC_BOOTSTRAP','RUSTUP_TOOLCHAIN'):
            env.pop(k,None)
        env.update(CARGO_HOME=str(home),CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='2',
                   CARGO_TARGET_DIR=str(ROOT/'target'),RUSTUP_TOOLCHAIN='1.96.0',
                   CARGO_REGISTRIES_CRATES_IO_PROTOCOL='sparse',CARGO_TERM_COLOR='never')
        base.run(evidence,'git-init',['git','init','--quiet','--initial-branch=fix/chain-hepta-bridge-6e512'],checkout,env,20)
        base.run(evidence,'git-origin',['git','remote','add','origin','https://github.com/TrillionniumFoundation/Trillionnium-Chain.git'],checkout,env,20)
        base.run(evidence,'project-preflight',['bash','scripts/project-preflight.sh'],checkout,env,30)
        rustup='/home/qian-qi/.cargo/bin/rustup'
        inventory=base.run(evidence,'toolchain-inventory',[rustup,'toolchain','list'],integration,env,20)
        if not any(line.startswith('1.96.0-') for line in inventory.splitlines()):
            raise RuntimeError('required installed Rust 1.96.0 absent')
        state['phase']='exact_toolchain'
        for name in ('rustc','cargo','rustfmt','clippy-driver'):
            located=base.run(evidence,'which-'+name,[rustup,'which','--toolchain','1.96.0',name],integration,env,20).strip()
            path=Path(located)
            if not path.is_absolute() or len(located.splitlines())!=1:
                raise ValueError('invalid toolchain executable path')
            path=path.resolve(strict=True)
            binaries[name]={'path':str(path),**base.digest(path)}
        base.save(evidence/'toolchain-binary-identities.json',binaries)
        env.update(RUSTC=binaries['rustc']['path'],RUSTFMT=binaries['rustfmt']['path'],
                   PATH=str(Path(binaries['cargo']['path']).parent)+':/usr/bin:/bin')
        for name in ('rustc','cargo','rustfmt'):
            text=base.run(evidence,name+'-version',[binaries[name]['path'],'-Vv' if name!='rustfmt' else '-V'],integration,env,20)
            if name in ('rustc','cargo') and not text.startswith(name+' 1.96.0 '):
                raise ValueError('toolchain version mismatch')
        cargo=[binaries['cargo']['path']]
        state['phase']='workspace_ownership'
        for label,directory,expected_path in (
            ('integration',integration,integration/'Cargo.toml'),
            ('hepta-artifacts',ROOT/'hepta-private-ci/codex-rs/hepta-learning-artifacts',ROOT/'hepta-private-ci/codex-rs/Cargo.toml'),
            ('hepta-types',ROOT/'hepta-private-ci/codex-rs/hepta-types',ROOT/'hepta-private-ci/codex-rs/Cargo.toml')):
            located=json.loads(base.run(evidence,'locate-'+label,cargo+['locate-project','--workspace','--offline','--message-format','json'],directory,env,20))
            if Path(located['root']).resolve()!=expected_path.resolve():
                raise ValueError('unexpected owning workspace '+label)
        state['phase']='offline_lock_resolution'
        base.run(evidence,'offline-lock-resolution',cargo+['generate-lockfile','--offline'],integration,env,180)
        lock=tomllib.loads((integration/'Cargo.lock').read_text())
        base.validate_lock(lock,spec['allowlist'])
        base.save(evidence/'lock-validation.json',{'status':'PASS','packages':len(lock['package']),'lock':base.digest(integration/'Cargo.lock')})
        state['phase']='offline_metadata'
        metadata=json.loads(base.run(evidence,'offline-metadata',cargo+['metadata','--locked','--offline','--format-version','1'],integration,env,180))
        local={p['name']:Path(p['manifest_path']).resolve() for p in metadata['packages'] if p['source'] is None}
        expected_local={
            'trnm-hepta-selected-cell-source-v1':integration/'Cargo.toml',
            'trnm-data-availability':checkout/'trillionnium/crates/trnm-data-availability/Cargo.toml',
            'trnm-crypto-primitives':checkout/'trillionnium/crates/trnm-crypto-primitives/Cargo.toml',
            'trnm-protocol':checkout/'trillionnium/crates/trnm-protocol/Cargo.toml',
            'codex-hepta-learning-artifacts':ROOT/'hepta-private-ci/codex-rs/hepta-learning-artifacts/Cargo.toml',
            'codex-hepta-types':ROOT/'hepta-private-ci/codex-rs/hepta-types/Cargo.toml',
            'curve25519-dalek':ROOT/'hepta-private-ci/codex-rs/third_party/curve25519-dalek-4.1.3/Cargo.toml'}
        if local!=expected_local:
            raise ValueError('unexpected actual local dependency graph')
        roots=[p for p in metadata['packages'] if p['id'] in metadata['workspace_members']]
        if len(roots)!=1 or roots[0]['name']!='trnm-hepta-selected-cell-source-v1':
            raise ValueError('integration root expanded default workspace')
        ed={p['version'] for p in metadata['packages'] if p['name']=='ed25519-dalek'}
        curve={p['version'] for p in metadata['packages'] if p['name']=='curve25519-dalek'}
        if '2.2.0' not in ed or not any(v.startswith('3.') for v in ed) or '4.1.3' not in curve or not any(v.startswith('5.') for v in curve):
            raise ValueError('independent original crypto implementations absent')
        base.save(evidence/'graph-validation.json',{'status':'PASS','packages':len(metadata['packages']),'local_packages':{k:str(v) for k,v in local.items()},'no_mocks':True})
        state['phase']='candidate_format'
        formatted=True
        base.run(evidence,'candidate-format',[binaries['rustfmt']['path'],'--edition','2024','src/lib.rs','tests/source_root.rs'],integration,env,60)
        frozen=base.input_inventory(ROOT,manifest)
        base.save(evidence/'formatted-input-readback.json',frozen)
        state.update(status='PREPARED_PENDING_NATIVE',lock=base.digest(integration/'Cargo.lock'),
                     frozen_source=base.digest(evidence/'formatted-input-readback.json'))
    except Exception as e:
        state.update(status='PREPARATION_FAILED',error=repr(e),failure_phase=state['phase'])
        (evidence/'exception.txt').write_text(traceback.format_exc())
    finally:
        terminal=base.terminal_source_readback(ROOT,manifest,formatted)
        base.save(evidence/'terminal-original-input-readback.json',terminal)
        state['source_readback']={k:terminal[k] for k in ('status','attempted_files','unexpected_changes','formatting_changes','errors')}
        if terminal['status']!='PASS_EXACT_OR_PERMITTED_FORMAT_PATHS':state['status']='PREPARATION_FAILED_SOURCE_IDENTITY'
        if binaries:
            actual={name:{'unchanged':base.digest(Path(row['path']))=={k:row[k] for k in ('bytes','sha256')}} for name,row in binaries.items()}
            base.save(evidence/'terminal-toolchain-readback.json',actual)
            if not all(row['unchanged'] for row in actual.values()):state['status']='PREPARATION_FAILED_TOOLCHAIN_IDENTITY'
        base.save(evidence/'result.json',state)
        archive=ROOT/'prepare-result.tar.gz'
        with tarfile.open(archive,'w:gz') as out:
            out.add(evidence,arcname='prepare-evidence')
            integration=ROOT/'checkout'/PREFIX
            for p in sorted(integration.rglob('*')):
                if p.is_file():out.add(p,arcname='formatted-candidate/'+p.relative_to(integration).as_posix())
        print(json.dumps({'result':state,'archive':str(archive),'archive_identity':base.digest(archive)},ensure_ascii=False))
    return 0 if state['status']=='PREPARED_PENDING_NATIVE' else 2

if __name__=='__main__':
    sys.exit(main())
