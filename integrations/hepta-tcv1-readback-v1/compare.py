"""Recompute the two native encodings from a complete, trusted TCV1 vector."""
import argparse
from hashlib import sha256, sha512
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

PROFILE = "trnm-hepta-tcv1-readback-v1"


def require(condition, name):
    if not condition:
        raise ValueError(name)


def u64(n):
    return n.to_bytes(8, 'big')


def identifier(name):
    data = name.encode('ascii')
    return u64(len(data)) + data


def expected(raw):
    """Metadata-only cross-check. Payload equality needs the actual native run."""
    src = BytesIO(raw)

    def read(n):
        data = src.read(n)
        require(len(data) == n, "length")
        return data

    def frame():
        return read(int.from_bytes(read(4), 'big'))

    require(read(4) == b'TCV1', 'version')
    model, env = frame(), frame()
    n = int.from_bytes(read(2), 'big')
    require(0 < n <= 512 and model.startswith(b'TMR1') and env.startswith(b'TCD1'), 'roots')
    total = chunks = 0
    entries = []
    last = b''
    for _ in range(n):
        wire = frame()
        require(wire.startswith(b'TCM1'), 'cell')
        mid = sha256(b'trnm.cell-manifest.v1\0' + wire).digest()
        require(mid > last, "order")
        last = mid
        start = 5 + wire[4] + 5*32
        length = wire[start:start+8]
        content = wire[start+8:start+40]
        count = int.from_bytes(wire[start+44:start+48], 'big')
        require(count and start+48+36*count == len(wire), 'chunk spans')
        total += int.from_bytes(length, 'big')
        chunks += count
        entries.append(identifier('artifact:tcm1:' + mid.hex()) + content + sha256(wire).digest()
                       + sha256(PROFILE.encode()).digest() + length)
    require(src.tell() == len(raw), 'end')
    groups = []
    tag = sha256(raw).hexdigest()
    for start in range(0, n, 16):
        selected = entries[start:start+16]
        payload = b''.join(selected)
        name = f'tcv1:{tag}:{start//16}:{(n+15)//16}'
        root = sha256(b'hepta.learning-artifacts.cell-cas-root.v1\0' + payload).digest()
        digest = sha256(b'hepta.learning-artifacts.cell-artifact-manifest.v1\0' + identifier(name)
                        + root + u64(len(selected)) + payload).hexdigest()
        groups.append(dict(id=name, entries=len(selected), cas_root=root.hex(), manifest_digest=digest))
    return dict(profile=PROFILE, tcv1_sha256=tag, groups=groups, manifests=n,
                commitment_sha512=sha512(b'TRNM/Cell/CompleteVersion/v1\0'+raw).hexdigest(),
                environment_closure=sha256(b'trnm.cell-dependency-closure.v1\0'+env).hexdigest(),
                model_root=sha256(b'trnm.cell-model-release-root.v1\0'+model).hexdigest(),
                bytes_read=total, chunks_read=chunks, model_executed=False,
                selection_authority=False, production_activation=False, qualification='HOLD_NO_GO')


def run(binary):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
    from cell_complete_version_vector import vector
    declared = vector()
    raw = bytes.fromhex(declared['wire_hex'])
    with TemporaryDirectory() as directory:
        stage = Path(directory)/'received'
        stage.mkdir()
        version = Path(directory)/'version.tcv'
        version.write_bytes(raw)
        for role, seed in (('environment', 11), ('model', 21)):
            for i in range(2):
                data = bytes((seed+i+j % 251) % 256 for j in range(32769))
                (stage/f'{role}-{i}').write_bytes(data)
        actual = json.loads(subprocess.check_output(
            [binary, declared['commitment_sha512'], version, stage], timeout=30))
    require(actual == expected(raw), 'independent native digest comparison')
    print(json.dumps(actual, sort_keys=True, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    run(parser.parse_args().binary.resolve())
