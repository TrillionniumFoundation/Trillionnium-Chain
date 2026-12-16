"""Capture the unchanged Witness dependencies and explicit V28 authority inputs."""
from pathlib import Path
import stat
from hia.platform.generation_witness_native_stack_v27.binding import (
    bind_sources as frozen_sources, identity, need)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def bind_sources():
    captured = frozen_sources()
    directories = (HERE, *(ROOT / 'hia/platform' / name for name in
        ('pq_sign_scalar_inline_v28', 'pq_sign_twiddle_v28', 'pq_sign_optimized_v28')))
    for directory in directories:
        for path in sorted(directory.rglob('*')):
            if not path.is_file() or '__pycache__' in path.parts:
                continue
            info = path.lstat()
            need(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)
                 and info.st_nlink == 1, 'Canonical single-link optimized source required: ' + str(path))
            raw = path.read_bytes()
            need(path not in captured or captured[path] == raw, 'Source changed during capture')
            captured[path] = raw
    return captured
