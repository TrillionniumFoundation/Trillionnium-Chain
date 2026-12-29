"""Compare checked-out inputs with exact reference Git trees before building."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
CHAIN = HERE.parents[1]
sys.path.insert(0, str(CHAIN / 'scripts/ci/cell_bridge_pair'))
import native_pair as pair

EXPECTED = {
    pair.CHAIN: (352, 'd767994b7181822a46bde1ade7bf014e5cbdff9fd7718a8104c75ababef356ee'),
    pair.HEPTA: (168, '446f91d7e44e252a185b8a87af1b9be770999e0c6d98bdd9a7fa9955ec513a6b'),
}


def inspect(name, root, repo, ref):
    table = pair.tree(repo, ref)
    entries = {p: v for p, v in table.items() if pair.selected(name, p)}
    digest = pair.table_id(entries)
    pair.require((len(entries), digest) == EXPECTED[name], 'source inventory: ' + name)
    for rel, (_, oid) in entries.items():
        path = root / rel
        pair.require(path.is_file() and not path.is_symlink()
                     and pair.object_id('blob', path.read_bytes()) == oid, rel)
    return dict(ref=ref, paths=len(entries), inventory=digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hepta-git', type=Path, default=CHAIN.parent / pair.HEPTA)
    args = parser.parse_args()
    meta = pair.toml(HERE / 'Cargo.toml')['package']['metadata']['trnm']
    result = {
        pair.CHAIN: inspect(pair.CHAIN, CHAIN, CHAIN, meta['chain_source']),
        pair.HEPTA: inspect(pair.HEPTA, CHAIN.parent / pair.HEPTA, args.hepta_git, meta['hepta_source']),
    }
    records = pair.toml(HERE / 'Cargo.lock')['package']
    base = pair.toml(CHAIN / 'trillionnium/Cargo.lock')['package']
    def pin(p):
        return p['name'], p['version'], p['source'], p['checksum']
    upstream = {pin(p) for p in base if 'source' in p}
    registry = {pin(p) for p in records if 'source' in p}
    local = sorted(p['name'] for p in records if 'source' not in p)
    pair.require(len(records) == 121 and len(registry) == 114 and registry <= upstream,
                 'registry lock set')
    pair.require(local == ['codex-hepta-learning-artifacts', 'codex-hepta-types', 'getrandom',
                           'trnm-crypto-primitives', 'trnm-data-availability',
                           'trnm-hepta-tcv1-readback-v1', 'trnm-protocol'], 'path packages')
    print(json.dumps(dict(source_inputs=result, local=local, registry=len(registry)), indent=2))


if __name__ == '__main__':
    main()
