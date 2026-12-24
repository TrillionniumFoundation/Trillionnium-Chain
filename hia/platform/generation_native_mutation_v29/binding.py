"""Bind actual dependencies and the unchanged earlier mutation program."""
import hashlib
import json
from pathlib import Path
import stat
from hia.platform.generation_sqlite_readback_recoverable_owner_v20.binding import bind_sources as owned_sources
from hia.platform.generation_sqlite_fenced_prepare_v21.binding import bind_sources as prepare_sources
from hia.platform.generation_owned_mutation_v22.checkpoint_build import bind_sources as checkpoint_sources
from hia.platform.generation_witness_native_stack_v27.binding import bind_sources as witness_sources
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def bind_sources():
    sources = {}
    for collect in (owned_sources, prepare_sources, checkpoint_sources, witness_sources):
        for path, raw in collect().items():
            need(path not in sources or sources[path] == raw, 'Shared mutation input changed: ' + str(path))
            sources[path] = raw
    origin = json.loads((HERE / 'reused-source.json').read_bytes())
    need(origin['schema'] == 'trnm.generation-native-mutation-reused-source.v29'
         and origin['original_git_commit'] == '9b17377f28ed62c2ba2c285c28bbd5c755d152fb'
         and origin['reused_program_bytes_unchanged'] is True
         and origin['historical_execution_recovered'] is False, 'Reused-source boundary differs')
    for name, row in origin['files'].items():
        raw = (HERE / name).read_bytes()
        need(len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
             and hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == row['git_blob'],
             'Reused mutation program changed: ' + name)
    registry = json.loads((ROOT / 'hia/components.json').read_bytes())
    fragment = json.loads((HERE / 'component-fragment.json').read_bytes())
    need(len(fragment) == 3, 'Exactly three additional native mutation sources required')
    for name, includes in fragment.items():
        need(registry['includes'].get(name) == includes, 'Unregistered mutation include closure: ' + name)
    paths = list(HERE.rglob('*'))
    for path in sorted(paths):
        if '__pycache__' in path.parts or not path.is_file():
            continue
        mode = path.lstat()
        need(path.resolve(strict=True) == path and stat.S_ISREG(mode.st_mode) and mode.st_nlink == 1,
             'Canonical single-link mutation source required: ' + str(path))
        raw = path.read_bytes()
        need(path not in sources or sources[path] == raw, 'Native source changed during capture')
        sources[path] = raw
    return sources
