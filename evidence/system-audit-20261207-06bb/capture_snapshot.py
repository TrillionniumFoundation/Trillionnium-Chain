#!/usr/bin/env python3
"""Capture selected immutable Git source facts; does not execute/qualify the node."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
BASE = 'a1ec973d8be0927f2ad3ee877074f67cc8e27770'
PATHS = [
    'README.md', 'AGENTS.md', 'trillionnium/Cargo.toml', 'trillionnium/Cargo.lock',
    'config/consensus-mainline.json', 'config/portability-inventory-v1.json',
    'config/pon/module-maturity-v1.json', 'config/pon/performance-six-axis-v1.json',
    'config/pon-nakamoto-v1.json', 'docs/README.md',
    'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
    'docs/architecture/CURRENT_IMPLEMENTATION.md',
    'docs/protocol/pon-nakamoto-v1/CONSENSUS.md',
    'docs/protocol/pon-nakamoto-v1/details/WORK_PROFILE.md',
    'docs/protocol/pon-nakamoto-v1/details/PERFORMANCE_ACCEPTANCE.md',
    'trillionnium/crates/trnm-pon-node/src/consensus.rs',
    'trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs',
    'trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/parallel.rs',
    'scripts/ci/chain_hepta_qualification.py',
]


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def blob(path):
    return git('show', f'{BASE}:{path}')


def main():
    files = git('ls-tree', '-r', '--name-only', '-z', BASE).decode().split('\0')[:-1]
    maturity = json.loads(blob('config/pon/module-maturity-v1.json'))
    inventory = json.loads(blob('config/portability-inventory-v1.json'))
    plan = blob('docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md')
    result = {
        'schema': 'trnm-system-audit-selected-source-snapshot-20261207-v1',
        'review_base_commit': BASE,
        'review_base_tree': git('rev-parse', BASE + '^{tree}').decode().strip(),
        'scope': 'Tracked paths and selected immutable blobs, not exhaustive line-by-line review, test execution, release acceptance or current deployment discovery.',
        'source_refs': {
            'chain_main': '59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88',
            'chain_bt_candidate': BASE,
            'chain_hia_candidate': '66b8702b492fcc531df32f48cb316931c4a4cdf9',
            'hepta_main': '494689d10dde0883f9140b9ed6c42f1c97833fac',
            'hepta_live_owned_target_candidate': 'b1b0bf48c0b37cd2c115c8c8fadb3a444013794d',
        },
        'tracked_entries': len(files),
        'docs_entries': sum(p.startswith('docs/') for p in files),
        'docs_markdown_entries': sum(p.startswith('docs/') and p.endswith('.md') for p in files),
        'development_plan': {'bytes': len(plan), 'lines': len(plan.splitlines()),
                             'headings': sum(line.startswith(b'#') for line in plan.splitlines())},
        'packages': [{'name': p['package'], 'module': p['module'], 'role': p['role']}
                     for p in inventory['packages']],
        'maturity_counts': {key: sum(m[key] is True for m in maturity['modules'])
                            for key in ['documented', 'has_native_component', 'has_executable_contract',
                                        'native_product_integrated', 'independent_accepted']},
        'maturity_modules': len(maturity['modules']),
        'consensus_mainline': json.loads(blob('config/consensus-mainline.json')),
        'selected_files': [],
    }
    for path in PATHS:
        data = blob(path)
        result['selected_files'].append({'path': path, 'bytes': len(data),
            'git_blob': git('rev-parse', f'{BASE}:{path}').decode().strip(),
            'sha256': hashlib.sha256(data).hexdigest()})
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
