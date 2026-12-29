"""Offline-compatible transfer of a pinned HCSNPD01 readout change on loopback."""
from contextlib import ExitStack
from hashlib import sha512
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from stage_pen import (CACHE, CHUNK, FAMILY, FIELDS, PEN, checked, command,
                       component, declare, expected, framed, h, require, serve,
                       u16, u32)
from cell_complete_version_vector import closure

OFFSET = 8704
TOTAL = 10664
PROFILE = 17


def slice_record(ctx, data):
    require(0 < len(data) <= CHUNK, 'single chunk')
    wire = b'TCM1' + ctx + len(data).to_bytes(8, 'big') + h(data) + u32(CHUNK)
    wire += u32(1) + u32(len(data)) + h(data)
    return dict(wire=wire, id=h(b'trnm.cell-manifest.v1\0' + wire),
                payload=h(data), size=len(data))


def split(cell, work, data, previous, generation):
    """The caller supplies complete authenticated inputs before this local exercise."""
    directory = work / str(generation)
    directory.mkdir()
    descriptor = dict(format='HCSNPD01', host='local-scalar',
                      prefix_sha256=h(data[:OFFSET]).hex(), readout_bytes=TOTAL-OFFSET)
    profile = json.dumps(descriptor, sort_keys=True, separators=(',', ':')).encode()
    env = component(h(b'pen split host v1'), b'profile.json', profile, 6, 1)
    parent = h(b'trnm.cell-model-release-root.v1\0' + previous.read_bytes())
    context = dict(family=FAMILY, base=PEN, parent=parent.hex(),
                   tokenizer=h(b'pen no tokenizer').hex(),
                   layout=h(b'pen HCSNPD01 split v1').hex(), runtime=env['cid'].hex())
    ctx = bytes([len(FAMILY)]) + FAMILY.encode() + b''.join(bytes.fromhex(context[k]) for k in FIELDS)
    parts = [data[:OFFSET], data[OFFSET:]]
    head, tail = [slice_record(ctx, b) for b in parts]
    body = closure(ctx, generation, PROFILE, [1], [
        ('prefix.bin', 1, head, []), ('readout.bin', 1, tail, [0])])
    cid = h(b'trnm.cell-dependency-closure.v1\0' + body)
    policy = dict(context, closure=cid.hex(), loader_generation=generation,
                  loader_profile=bytes([PROFILE]).hex()*32, max_bytes=TOTAL,
                  max_chunks=2, required_roles=['base'])
    (directory/'split.tcd').write_bytes(body)
    path = directory/'split.tmr'
    prepared = checked(*command(cell, 'prepare-model-root', closure_file=directory/'split.tcd',
                                closure=cid.hex(), parent_root_files=previous, output=path))
    root = (b'TMR1' + framed(body) + h(b'trnm.cell-model-router-roster.v1\0' + u16(0))
            + bytes([1]) + parent)
    root_id = h(b'trnm.cell-model-release-root.v1\0' + root).hex()
    require(root == path.read_bytes() and prepared['model_root'] == root_id, 'native lineage')
    members = [(env['mid'], env['manifest'], env['context'], profile),
               (head['id'], head['wire'], context, parts[0]),
               (tail['id'], tail['wire'], context, parts[1])]
    wire = (b'TCV1' + framed(root) + framed(env['closure']) + u16(3) +
            b''.join(framed(item[1]) for item in sorted(members, key=lambda row: row[0])))
    plan = dict(model_root=root_id,
                commitment_sha512=sha512(b'TRNM/Cell/CompleteVersion/v1\0' + wire).hexdigest(),
                model=policy, environment=env['policy'], max_requests=64, max_connections=32,
                max_requests_per_connection=8, max_response_bytes=1 << 20,
                overall_ms=15000, request_ms=5000, **CACHE)
    (directory/'pins.json').write_text(json.dumps(plan))
    (directory/'version.tcv').write_bytes(wire)
    for i, (mid, _, fields, raw) in enumerate(members):
        source = directory/'input'
        source.write_bytes(raw)
        actual = checked(*command(cell, 'pack', store=work/f'publisher-{i}', input=source,
                                  chunk_bytes=CHUNK, **fields, **CACHE))
        require(mid.hex() == actual['manifest'], 'native pack')
        source.unlink()
    return path, dict(pins=plan, readback=expected(wire), tcv1_bytes=len(wire))


def exercise(cell, fetch, reader, source, candidate, pin, target, work):
    base, updated = source.read_bytes(), candidate.read_bytes()
    _, original, origin = declare(base)
    require(len(updated) == TOTAL and h(updated).hex() == pin and pin != PEN
            and updated[:OFFSET] == base[:OFFSET], 'independent child and unchanged backbone')
    previous = work/'origin.tmr'
    previous.write_bytes(original[8:8+int.from_bytes(original[4:8], 'big')])
    require(h(b'trnm.cell-model-release-root.v1\0' + previous.read_bytes()).hex()
            == origin['model_root'], 'origin')
    versions = {}
    for generation, data in [(3, base), (4, updated)]:
        previous, versions[generation] = split(cell, work, data, previous, generation)
    observations = {}
    for mode, generation in [('cold', 3), ('switch', 4), ('offline', 4), ('reopen_parent', 3)]:
        plan = versions[generation]['pins']
        directory = work/str(generation)
        wire = directory/'version.tcv'
        stage = work/mode
        online = mode in ('cold', 'switch')
        with ExitStack() as stack:
            peers = [serve(stack, cell, work/f'publisher-{i}') for i in range(3)] if online else []
            result = checked(fetch, directory/'pins.json', wire, work/'cache', stage, *peers)
        truth = versions[generation]['readback']
        require(checked(reader, plan['commitment_sha512'], wire, stage) == truth, 'native receipt')
        require(result['commitment_sha512'] == truth['commitment_sha512']
                and result['cache_only'] == (not online)
                and not any(result[k + '_authority'] for k in ('use', 'payment', 'selection')),
                'authority and origin')
        payload = {'cold': truth['bytes_read'], 'switch': TOTAL-OFFSET}.get(mode, 0)
        require(result['downloaded_bytes'] == payload, 'transfer size')
        if not online:
            require(all(result[k] == 0 for k in ('connection_attempts', 'request_attempts',
                                                 'received_response_bytes')), 'offline')
        data = (stage/'model-0').read_bytes() + (stage/'model-1').read_bytes()
        require(data == (base if generation == 3 else updated), 'reassembled bytes')
        observations[mode] = result
    with target.open('xb') as out:
        for member in ('model-0', 'model-1'):
            raw = (work/'offline'/member).read_bytes()
            require(out.write(raw) == len(raw), 'export')
    require(h(target.read_bytes()).hex() == pin, 'final child')
    return dict(origin=origin['model_root'], candidate_sha256=pin, versions=versions,
                observations=observations, model_selected=False, model_executed=False)


if __name__ == '__main__':
    if len(sys.argv) != 8:
        sys.exit('stage_pen_update.py TRNM_CELL FETCH_CELL_VERSION READER ORIGIN CHILD CHILD_SHA256 NEW_FILE')
    with TemporaryDirectory() as tmp:
        result = exercise(*(Path(x).absolute() for x in sys.argv[1:6]),
                          sys.argv[6], Path(sys.argv[7]).absolute(), Path(tmp))
    print(json.dumps(result, indent=2, sort_keys=True))
