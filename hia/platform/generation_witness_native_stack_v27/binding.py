"""Complete build-source capture for the V24/V25/V26 native composition."""
from pathlib import Path
import stat
from hia.platform.generation_witness_owned_transport_v25.binding import (
    bind_sources as typed_sources, identity, need)
from hia.platform.generation_witness_linux_io_v26.build import sources as physical_sources

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def bind_sources():
    captured = typed_sources()
    paths = [ROOT / name for name in physical_sources()]
    for directory in (HERE, ROOT / 'hia/platform/pq_sign_matrix_cache_v24'):
        paths.extend(path for path in directory.rglob('*')
                     if path.is_file() and '__pycache__' not in path.parts)
    for path in sorted(set(paths)):
        info = path.lstat()
        need(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
             and info.st_nlink == 1, 'Canonical single-link composition source required: ' + str(path))
        raw = path.read_bytes()
        need(path not in captured or captured[path] == raw, 'Composition source changed during capture')
        captured[path] = raw
    return captured
