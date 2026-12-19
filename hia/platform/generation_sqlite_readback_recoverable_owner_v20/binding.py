"""Bind additive recoverable ownership to the unchanged V18 runtime inputs."""
import hashlib
import json
from pathlib import Path
from hia.platform.generation_sqlite_readback_owned_witness_v18.binding import bind_sources as predecessor_sources

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def need(ok, why):
    if not ok:
        raise ValueError(why)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and path.is_file() and not path.is_symlink(),
         'Canonical regular V20 source required: ' + str(path))
    return path.read_bytes()


def bind_sources():
    inputs = predecessor_sources()
    frozen = json.loads(read(HERE / 'source-inputs.json'))
    need(frozen['schema'] == 'trnm.generation-recoverable-owner-source-inputs.v20',
         'Wrong recoverable-owner input schema')
    for relative, expected in frozen['unchanged_predecessor_sources'].items():
        path = ROOT / relative
        raw = read(path)
        need(identity(raw) == expected, 'Frozen predecessor changed: ' + relative)
        need(path not in inputs or inputs[path] == raw, 'Predecessor interval changed')
        inputs[path] = raw
    predecessor = read(ROOT / 'hia/platform/generation_sqlite_readback_owned_witness_v18/carrier_linux_x64.S')
    current = read(HERE / 'carrier_linux_x64.S')
    normal = current.replace(b'trnm_generation_recoverable_owner_v20_', b'trnm_generation_owned_witness_v18_')
    normal = normal.replace(b'GC20_', b'GC18_').replace(b'gc20_', b'gc18_')
    normal = normal.replace(b'0x2131563032524347', b'0x2131563831435747')
    marker = b'.globl trnm_generation_owned_witness_v18_new\n'
    def constructor_checks(raw):
        return raw.split(marker, 1)[1].split(b'\n.Lnew_fail:\n', 1)[0]
    need(constructor_checks(normal) == constructor_checks(predecessor),
         'Original constructor checks or rejection priority changed')
    for path in HERE.rglob('*'):
        if path.is_file() and '__pycache__' not in path.parts:
            inputs[path] = read(path)
    for name in ('test_settlement_generation_sqlite_readback_recoverable_owner_v20.py',
                 'c_generation_recoverable_owner_v20_fault.c'):
        path = ROOT / 'hia/tests' / name
        inputs[path] = read(path)
    return inputs
