"""Isolated imports for merged-source qualification tests; no product execution."""
from __future__ import annotations
from contextlib import contextmanager
import importlib.util
from pathlib import Path
import stat
import sys

ALIASES = ("node_init_elf", "directory_archive", "source_census", "merged_projection",
           "qualification_common", "qualify", "qualification_controller")
RETAINED_INPUTS = ("hia/platform/node_init_schema_validation_v1/node_init_elf.py",
                   "hia/platform/node_marker_metadata_statx_v1/node_init_elf.py",
                   "hia/platform/node_marker_open_v1/node_init_elf.py",
                   "hia/platform/node_path_metadata_statx_v1/node_init_elf.py")
MISSING = object()

def read(path):
    path = Path(path)
    if path.resolve() != path or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("test source path is not canonical")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("test source is not one regular file")
    raw = path.read_bytes()
    def frame(st):
        return st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns
    if frame(before) != frame(path.stat()):
        raise ValueError("test source changed while reading")
    return raw, frame(before)

@contextmanager
def loaded_modules(root):
    root = Path(root)
    directory = root / "hia/platform/node_initialization_current_v1"
    saved = {name: sys.modules.get(name, MISSING) for name in ALIASES}
    original_path = list(sys.path)
    captured = {name: read(directory / (name + ".py")) for name in ALIASES}
    retained = {name: read(root / name) for name in RETAINED_INPUTS}
    modules = {}
    try:
        sys.path.insert(0, str(directory))
        for name in ALIASES:
            sys.modules.pop(name, None)
        for name in ALIASES:
            path = directory / (name + ".py")
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            modules[name] = module
        yield modules
    finally:
        sys.path[:] = original_path
        for name, value in saved.items():
            if value is MISSING:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = value
        if any(sys.modules.get(name, MISSING) is not value for name, value in saved.items()):
            raise ValueError("qualification test module aliases were not restored")
        if any(read(directory / (name + ".py")) != captured[name] for name in ALIASES):
            raise ValueError("qualification source changed during finite tests")
        if any(read(root / name) != expected for name, expected in retained.items()):
            raise ValueError("retained initialization reader changed during finite tests")
