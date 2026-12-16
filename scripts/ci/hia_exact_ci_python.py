#!/usr/bin/env python3
"""Enter Linux exact-source CI through the same canonical Python executable.

The command recorder resolves executable paths before starting children.  A
parent reader must use that same spelling without changing its strict recorded
argv checks.  Call this at CLI entry, before starting any qualification work.
"""
import hashlib
import os
from pathlib import Path
import stat
import sys


class InterpreterIdentityError(RuntimeError):
    """The current process cannot prove the requested interpreter identity."""


def _require(condition, reason):
    if not condition:
        raise InterpreterIdentityError(reason)


def _image(path):
    """Read an unchanged regular executable, including its filesystem identity."""
    with Path(path).open('rb') as stream:
        before = os.fstat(stream.fileno())
        _require(stat.S_ISREG(before.st_mode) and before.st_mode & 0o111,
                 'The Python interpreter must be a regular executable')
        digest = hashlib.sha256()
        count = 0
        for block in iter(lambda: stream.read(1 << 20), b''):
            count += len(block)
            digest.update(block)
        after = os.fstat(stream.fileno())
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    first = tuple(getattr(before, field) for field in fields)
    _require(first == tuple(getattr(after, field) for field in fields)
             and count == before.st_size, 'The Python interpreter changed while being read')
    return first, digest.hexdigest()


def reexec_canonical_python():
    """Preserve the original Python invocation under its verified real path.

Linux /proc/self/exe binds both path spellings to the running executable.  This
entry helper does not alter sys.executable, the environment, interpreter flags,
module selection, script arguments, or any qualification-reader comparisons.
"""
    _require(sys.platform == 'linux',
             'Exact Linux CI requires the running interpreter identity from /proc/self/exe')
    executable = sys.executable
    _require(type(executable) is str and executable and '\0' not in executable,
             'The running Python executable path is missing or invalid')
    invoked = Path(executable)
    _require(invoked.is_absolute(), 'The running Python executable path must be absolute')
    original = getattr(sys, 'orig_argv', None)
    _require(type(original) is list and original and original[0]
             and all(type(arg) is str and '\0' not in arg for arg in original),
             'The original Python interpreter arguments are missing or invalid')
    _require(sys.argv and sys.argv[0] not in ('', '-'),
             'A consumed stdin or interactive Python invocation cannot be re-executed')
    arguments = tuple(original[1:])
    canonical = invoked.resolve(strict=True)
    running = _image('/proc/self/exe')
    _require(_image(invoked) == running and _image(canonical) == running,
             'The invoked and canonical paths must identify the running Python executable')
    if executable == str(canonical):
        return str(canonical)
    _require(_image(canonical) == running,
             'The canonical Python executable changed before re-exec')
    os.execv(str(canonical), [str(canonical), *arguments])
    raise InterpreterIdentityError('Canonical Python re-exec unexpectedly returned')
