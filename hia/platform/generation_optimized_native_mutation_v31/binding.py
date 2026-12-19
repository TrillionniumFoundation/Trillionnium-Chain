"""Capture both untouched predecessor closures and the new V31 composition."""
import hashlib
from pathlib import Path
import stat

from hia.platform.generation_native_mutation_v29.binding import bind_sources as mutation_sources
from hia.platform.generation_witness_optimized_native_stack_v30.binding import bind_sources as witness_sources

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def bind_sources():
    sources = {}
    for collect in (mutation_sources, witness_sources):
        for path, raw in collect().items():
            need(path not in sources or sources[path] == raw,
                 'The shared persistent-mutation source changed: ' + str(path))
            sources[path] = raw
    for path in sorted(HERE.rglob('*')):
        if '__pycache__' in path.parts or not path.is_file():
            continue
        info = path.lstat()
        need(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
             'Canonical single-link V31 source required: ' + str(path))
        raw = path.read_bytes()
        need(path not in sources or sources[path] == raw, 'V31 source changed during capture')
        sources[path] = raw
    return sources
