"""Positive loopback and offline checks of the small, independent TCV1 vector."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from cell_complete_version_vector import vector


def require(ok, label):
    if not ok:
        raise ValueError(label)


def context(runtime):
    fields = ('base', 'parent', 'tokenizer', 'layout')
    return dict(family='complete-version-test', runtime=runtime,
                **{key: ('%02x' % i) * 32 for i, key in enumerate(fields, 1)})


def command(cell, verb, **options):
    return [cell, verb] + [part for k, v in options.items() for part in ('--'+k.replace('_', '-'), str(v))]


def serve(stack, cell, db):
    args = command(cell, 'serve', bind='127.0.0.1:0', store=db, bounded_workers=2,
                   max_served_bytes=1 << 20, request_ms=5000, max_connections=64,
                   max_requests=200, max_requests_per_connection=8, seconds=20,
                   announce_ready='true', transport='persistent-rarest-v3')
    p = stack.enter_context(subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE))
    stack.callback(lambda: p.kill() if p.poll() is None else None)
    address = json.loads(p.stdout.readline())['address']
    require(address.startswith('127.0.0.1:') and json.loads(p.stdout.readline()) == dict(
        schema='trnm.cell.ready.v1', address=address), 'server ready')
    return address


def run(cell, tool, directory):
    wire = vector()
    raw = bytes.fromhex(wire['wire_hex'])
    p = 8 + int.from_bytes(raw[4:8], 'big')
    model_closure = sha256(b'trnm.cell-dependency-closure.v1\0' + raw[16:16+int.from_bytes(raw[12:16], 'big')])
    require(raw[p+4:p+8] == b'TCD1', 'environment framing')
    cache = dict(cache_max_bytes=4 << 20, cache_max_chunks=64, cache_max_manifests=8, cache_max_db_bytes=32 << 20)
    attrs = dict(max_bytes=65538, max_chunks=6)
    model = context(wire['environment_closure'])
    env = context('05' * 32)
    plan = dict(commitment_sha512=wire['commitment_sha512'], model_root=wire['model_root'],
                model=dict(model, closure=model_closure.hexdigest(), loader_profile='07'*32,
                           loader_generation=2, required_roles=['base', 'tokenizer'], **attrs),
                environment=dict(env, closure=wire['environment_closure'], loader_profile='06'*32,
                                 loader_generation=1, required_roles=['configuration'], **attrs),
                request_ms=5000, overall_ms=20000, max_requests=256, max_requests_per_connection=8,
                max_connections=64, max_response_bytes=1 << 20, **cache)
    declaration, version = directory/'pins.json', directory/'version.tcv'
    declaration.write_text(json.dumps(plan))
    version.write_bytes(raw)
    expected = {}
    donors = [directory/'d0', directory/'d1']
    for scope, ctx, first in (('environment', env, 11), ('model', model, 21)):
        for i in range(2):
            data = bytes((first+i+j % 251) % 256 for j in range(32769))
            expected[f'{scope}-{i}'] = data
            member = directory/'source.bin'
            member.write_bytes(data)
            args = command(cell, 'pack', store=donors[i], input=member, chunk_bytes=16384, **ctx, **cache)
            subprocess.run(args, check=True, capture_output=True, timeout=20)
            member.unlink()
    report = []
    for mode in ('cold', 'offline'):
        stage = directory/mode
        with ExitStack() as stack:
            peers = [serve(stack, cell, db) for db in donors] if mode == 'cold' else []
            result = subprocess.run([tool, declaration, version, directory/'cache', stage, *peers],
                                    check=True, capture_output=True, timeout=30)
        observed = json.loads(result.stdout)
        require(observed['commitment_sha512'] == plan['commitment_sha512']
                and observed['model_root'] == plan['model_root']
                and observed['environment_closure'] == wire['environment_closure']
                and observed['manifests'] == 4 and observed['chunks'] == 12
                and observed['payload_bytes'] == 4*32769 and observed['supplying_peers'] == len(peers)
                and observed['cache_only'] == (mode == 'offline')
                and observed['downloaded_bytes'] == (4*32769 if peers else 0)
                and all(not observed[flag+'_authority'] for flag in ('payment', 'use', 'selection')),
                mode+' observed')
        require({f.name: f.read_bytes() for f in stage.iterdir()} == expected, mode+' data')
        report.append({k: observed[k] for k in ('cache_only', 'connection_attempts', 'request_attempts',
                       'downloaded_bytes', 'received_response_bytes', 'cached_chunks')})
    print(json.dumps(dict(commitment_sha512=plan['commitment_sha512'], checks=report), indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cell', required=True, type=Path)
    parser.add_argument('--tool', required=True, type=Path)
    options = parser.parse_args()
    with TemporaryDirectory() as temp:
        run(options.cell.resolve(), options.tool.resolve(), Path(temp))
