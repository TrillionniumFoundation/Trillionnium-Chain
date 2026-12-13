#!/usr/bin/env python3
"""Freeze locked real dependency graph after verified archive acquisition."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tarfile
import time
import tomllib
import traceback

ROOT=Path('/home/qian-qi/trnm-6e512-integration-bridge-01')
INPUTS=Path('/home/qian-qi/trnm-6e512-integration-inputs-01')
PREFIX=Path('integrations/hepta-selected-cell-source-v1')
HELPER_SHA='480853be1ad3655a5cab112d1f7ef5443063b09b13137764c1d17d963b344c0c'

def main():
    helper=INPUTS/'prepare_base.py'
    if hashlib.sha256(helper.read_bytes()).hexdigest()!=HELPER_SHA:raise ValueError('helper identity')
    s=importlib.util.spec_from_file_location('prepare_base',helper);base=importlib.util.module_from_spec(s);s.loader.exec_module(base)
    base.PROCESS_DEADLINE=time.monotonic()+550
    evidence=ROOT/'final-freeze-evidence';evidence.mkdir(exist_ok=False)
    manifest=json.loads((ROOT/'source-manifest.json').read_text())
    allowed=json.loads((ROOT/'registry-allowlist.json').read_text())
    checkout=ROOT/'checkout';integration=checkout/PREFIX
    state={'schema':'trnm.integration.final-freeze.v1','status':'RUNNING','phase':'exact_inputs','tests_executed':0,'qualification':False,
           'seed_kind':'unaltered_upstream_chain_Cargo.lock','prior_failure_retained':True,'registry_index_mutated':False,'network_downloads':False,'graph_filter_platform':'x86_64-unknown-linux-gnu'}
    formatted=False
    binaries={}
    try:
        initial=base.input_inventory(ROOT,manifest)
        expected={p:{k:r[k] for k in ('bytes','sha256')} for p,r in manifest['entries'].items()}
        if initial!=expected:raise ValueError('source changed since preparation')
        base.save(evidence/'initial-input-readback.json',initial)
        binaries=json.loads((ROOT/'prepare-evidence/toolchain-binary-identities.json').read_text())
        for name,r in binaries.items():
            if base.digest(Path(r['path']))!={k:r[k] for k in ('bytes','sha256')}:raise ValueError('toolchain changed')
        env={k:v for k,v in os.environ.items() if not k.startswith('CARGO_')}
        for k in ('RUSTC','RUSTDOC','RUSTFMT','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER','RUSTFLAGS','RUSTDOCFLAGS','RUSTC_BOOTSTRAP','RUSTUP_TOOLCHAIN'):
            env.pop(k,None)
        env.update(CARGO_HOME=str(ROOT/'cargo-home'),CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='2',
                   CARGO_TARGET_DIR=str(ROOT/'target'),RUSTUP_TOOLCHAIN='1.96.0',CARGO_REGISTRIES_CRATES_IO_PROTOCOL='sparse',
                   CARGO_TERM_COLOR='never',RUSTC=binaries['rustc']['path'],RUSTFMT=binaries['rustfmt']['path'],
                   PATH=str(Path(binaries['cargo']['path']).parent)+':/usr/bin:/bin')
        base.run(evidence,'project-preflight',['bash','scripts/project-preflight.sh'],checkout,env,30)
        locked=integration/'Cargo.lock'
        if base.digest(locked)['sha256']!='abae3c91c4ec1a498ead142b8afa925ef5a14ed0c6eaf9971e6910ff2bf1d350':raise ValueError('reviewed combined lock drift')
        base.save(evidence/'reviewed-combined-lock.json',base.digest(locked))
        state['phase']='cargo_locked_metadata'
        cargo=[binaries['cargo']['path']]
        metadata=json.loads(base.run(evidence,'offline-metadata-resolve',cargo+['metadata','--locked','--offline','--format-version','1','--filter-platform','x86_64-unknown-linux-gnu'],integration,env,180))
        lock=tomllib.loads((integration/'Cargo.lock').read_text());base.validate_lock(lock,allowed)
        base.save(evidence/'lock-validation.json',{'status':'PASS','packages':len(lock['package']),'lock':base.digest(integration/'Cargo.lock'),'resolution_performed_by_cargo':True})
        expected_local={
            'trnm-hepta-selected-cell-source-v1':integration/'Cargo.toml',
            'trnm-data-availability':checkout/'trillionnium/crates/trnm-data-availability/Cargo.toml',
            'trnm-crypto-primitives':checkout/'trillionnium/crates/trnm-crypto-primitives/Cargo.toml',
            'trnm-protocol':checkout/'trillionnium/crates/trnm-protocol/Cargo.toml',
            'codex-hepta-learning-artifacts':ROOT/'hepta-private-ci/codex-rs/hepta-learning-artifacts/Cargo.toml',
            'codex-hepta-types':ROOT/'hepta-private-ci/codex-rs/hepta-types/Cargo.toml',
            'curve25519-dalek':ROOT/'hepta-private-ci/codex-rs/third_party/curve25519-dalek-4.1.3/Cargo.toml'}
        actual={p['name']:Path(p['manifest_path']).resolve() for p in metadata['packages'] if p['source'] is None}
        if actual!=expected_local:raise ValueError('actual path graph differs')
        roots=[p for p in metadata['packages'] if p['id'] in metadata['workspace_members']]
        if len(roots)!=1 or roots[0]['name']!='trnm-hepta-selected-cell-source-v1':raise ValueError('expanded workspace')
        ed={p['version'] for p in metadata['packages'] if p['name']=='ed25519-dalek'}
        curve={p['version'] for p in metadata['packages'] if p['name']=='curve25519-dalek'}
        if '2.2.0' not in ed or not any(v.startswith('3.') for v in ed) or '4.1.3' not in curve or not any(v.startswith('5.') for v in curve):raise ValueError('original crypto dependency separation missing')
        base.save(evidence/'graph-validation.json',{'status':'PASS','packages':len(metadata['packages']),'local_packages':{k:str(v) for k,v in actual.items()},'no_mocks':True})
        base.run(evidence,'offline-metadata-locked',cargo+['metadata','--offline','--locked','--format-version','1','--filter-platform','x86_64-unknown-linux-gnu'],integration,env,60)
        state['phase']='candidate_format'
        formatted=True
        base.run(evidence,'candidate-format',[binaries['rustfmt']['path'],'--edition','2024','src/lib.rs','tests/source_root.rs'],integration,env,60)
        frozen=base.input_inventory(ROOT,manifest);base.save(evidence/'formatted-input-readback.json',frozen)
        state.update(status='PREPARED_PENDING_NATIVE',lock=base.digest(integration/'Cargo.lock'),frozen_source=base.digest(evidence/'formatted-input-readback.json'))
    except Exception as e:
        state.update(status='RESOLUTION_FAILED',error=repr(e),failure_phase=state['phase'])
        (evidence/'exception.txt').write_text(traceback.format_exc())
    finally:
        terminal=base.terminal_source_readback(ROOT,manifest,formatted);base.save(evidence/'terminal-original-input-readback.json',terminal)
        state['source_readback']={k:terminal[k] for k in ('status','attempted_files','unexpected_changes','formatting_changes','errors')}
        if terminal['status']!='PASS_EXACT_OR_PERMITTED_FORMAT_PATHS':state['status']='FAILED_SOURCE_IDENTITY'
        tool_final={}
        for name,row in binaries.items():
            try:tool_final[name]={'unchanged':base.digest(Path(row['path']))=={k:row[k] for k in ('bytes','sha256')}}
            except Exception as e:tool_final[name]={'unchanged':False,'error':repr(e)}
        base.save(evidence/'terminal-toolchain-readback.json',tool_final)
        if not all(r['unchanged'] for r in tool_final.values()):state['status']='FAILED_TOOLCHAIN_IDENTITY'
        state['reviewed_lock_unchanged']=base.digest(integration/'Cargo.lock')['sha256']=='abae3c91c4ec1a498ead142b8afa925ef5a14ed0c6eaf9971e6910ff2bf1d350'
        if not state['reviewed_lock_unchanged']:state['status']='FAILED_LOCK_IDENTITY'
        base.save(evidence/'result.json',state)
        archive=ROOT/'final-freeze-result.tar.gz'
        with tarfile.open(archive,'w:gz') as out:
            out.add(evidence,arcname='final-freeze-evidence')
            for p in sorted(integration.rglob('*')):
                if p.is_file():out.add(p,arcname='formatted-candidate/'+p.relative_to(integration).as_posix())
        print(json.dumps({'result':state,'archive':str(archive),'archive_identity':base.digest(archive)}))
    return 0 if state['status']=='PREPARED_PENDING_NATIVE' else 2

if __name__=='__main__':sys.exit(main())
