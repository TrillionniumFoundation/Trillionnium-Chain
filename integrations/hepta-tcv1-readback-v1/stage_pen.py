"""Transfer the unmodified, pinned HCSNPD01 fixture and a data-only profile."""
from contextlib import ExitStack
from hashlib import sha256, sha512
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from compare import expected, require

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
from check_fetch_cell_version import command, serve
from cell_complete_version_vector import framed, h, u16, u32, u64

PEN = '2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74'
FIELDS = ('base', 'parent', 'tokenizer', 'layout', 'runtime')
FAMILY = 'hcsn-pen-local'
CACHE = dict(cache_max_bytes=4 << 20, cache_max_chunks=64,
             cache_max_manifests=8, cache_max_db_bytes=32 << 20)
CHUNK = 16384


def component(runtime, name, data, role, generation):
    """One-file TCD1 and the associated load policy for this example only."""
    context = dict(family=FAMILY, base=PEN, runtime=runtime.hex(),
                   parent=h(b'pen standalone input').hex(),
                   tokenizer=h(b'pen no tokenizer').hex(),
                   layout=h(b'pen HCSNPD01').hex())
    encoded = bytes([len(FAMILY)]) + FAMILY.encode() + b''.join(bytes.fromhex(context[k]) for k in FIELDS)
    require(0 < len(data) <= CHUNK, 'one chunk')
    manifest = (b'TCM1' + encoded + u64(len(data)) + h(data) + u32(CHUNK) + u32(1)
                + u32(len(data)) + h(data))
    mid = h(b'trnm.cell-manifest.v1\0' + manifest)
    release = b'TCR1' + encoded + u32(1) + mid
    profile = h(b'pen independent loader ' + name)
    closure = (b'TCD1' + u64(generation) + profile + framed(release)
               + u16(1) + u16(0) + u16(1) + u16(len(name)) + name
               + bytes([role]) + mid + h(data) + u64(len(data)) + u16(0))
    cid = h(b'trnm.cell-dependency-closure.v1\0' + closure)
    policy = dict(context, closure=cid.hex(), loader_generation=generation,
                  loader_profile=profile.hex(), max_bytes=len(data), max_chunks=1,
                  required_roles=[{1: 'base', 6: 'configuration'}[role]])
    return dict(context=context, policy=policy, cid=cid, closure=closure, mid=mid,
                manifest=manifest, payload=data)


def declare(model):
    require(len(model) == 10664 and model[:8] == b'HCSNPD01' and h(model).hex() == PEN, 'input')
    data = json.dumps(dict(format='HCSNPD01', model_sha256=PEN, host='local-scalar'),
                      sort_keys=True, separators=(',', ':')).encode()
    env = component(h(b'pen host descriptor v1'), b'profile.json', data, 6, 1)
    base = component(env['cid'], b'pen.bin', model, 1, 2)
    root = (b'TMR1' + framed(base['closure']) + h(b'trnm.cell-model-router-roster.v1\0' + u16(0))
            + bytes([0]))
    files = {'model-0': base, 'environment-0': env}
    wire = (b'TCV1' + framed(root) + framed(env['closure']) + u16(2) +
            b''.join(framed(f['manifest']) for f in sorted(files.values(), key=lambda x: x['mid'])))
    plan = dict(model_root=h(b'trnm.cell-model-release-root.v1\0' + root).hex(),
                commitment_sha512=sha512(b'TRNM/Cell/CompleteVersion/v1\0' + wire).hexdigest(),
                model=base['policy'], environment=env['policy'], max_requests=64, max_connections=32,
                max_requests_per_connection=8, max_response_bytes=1 << 20,
                overall_ms=15000, request_ms=5000, **CACHE)
    return files, wire, plan


def checked(*args):
    return json.loads(subprocess.check_output(args, timeout=25))


def exercise(cell, fetch, reader, source, target, work):
    files, wire, plan = declare(source.read_bytes())
    declaration, version = work/'pins.json', work/'version.tcv'
    version.write_bytes(wire)
    declaration.write_text(json.dumps(plan))
    truth = expected(wire)
    require(truth['tcv1_sha256'] == '215ef5fb4c5da61ca09feaa14555baed0f87c9ef0e31d6ebff6705111ccf86eb'
            and truth['groups'][0]['manifest_digest'] ==
            '1081acb0ab4e6ffe3dda1156d30e83a5ce2c70ba547b1fe5a19b6805ed83cf42',
            'frozen vector')
    donors = []
    for filename, item in files.items():
        raw, db = work/filename, work/(filename + '.db')
        raw.write_bytes(item['payload'])
        packed = checked(*command(cell, 'pack', input=raw, store=db, chunk_bytes=CHUNK,
                                  **CACHE, **item['context']))
        raw.unlink()
        require(item['mid'].hex() == packed['manifest'], 'native pack')
        donors.append(db)
    reports = {}
    for mode in ('cold', 'offline'):
        stage = work/mode
        with ExitStack() as stack:
            peers = [serve(stack, cell, d) for d in donors] if mode == 'cold' else []
            report = checked(fetch, declaration, version, work/'cache', stage, *peers)
        require(report['commitment_sha512'] == plan['commitment_sha512'] and
                report['supplying_peers'] == len(peers) and report['cache_only'] == (not peers)
                and report['downloaded_bytes'] == (truth['bytes_read'] if peers else 0)
                and not any(report[k + '_authority'] for k in ('use', 'payment', 'selection')), mode)
        if not peers:
            require(all(report[k] == 0 for k in ('connection_attempts', 'request_attempts',
                                                 'received_response_bytes')), 'offline')
        native = checked(reader, plan['commitment_sha512'], version, stage)
        require(native == truth, 'Hepta readback')
        for filename, item in files.items():
            require((stage/filename).read_bytes() == item['payload'], filename)
        reports[mode] = report
    with target.open('xb') as out:
        require(out.write((work/'offline'/'model-0').read_bytes()) == 10664, 'export')
    require(sha256(target.read_bytes()).hexdigest() == PEN, 'export digest')
    return dict(source_sha256=PEN, exported='offline/model-0', tcv1_bytes=len(wire),
                readback=truth, observations=reports)


if __name__ == '__main__':
    if len(sys.argv) != 6:
        sys.exit('stage_pen.py TRNM_CELL FETCH_CELL_VERSION HEPTA_READER MODEL NEW_FILE')
    with TemporaryDirectory() as tmp:
        result = exercise(*(Path(x).absolute() for x in sys.argv[1:]), Path(tmp))
    print(json.dumps(result, indent=2, sort_keys=True))
