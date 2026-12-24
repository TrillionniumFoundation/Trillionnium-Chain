"""Only process/FD transport. It never reads artifact bytes or verifies values."""
from pathlib import Path
import os
import signal
import tempfile
import time


def run_fd(executable, raw, descriptor, timeout=60):
    with tempfile.TemporaryFile() as stdin, tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        stdin.write(raw); stdin.seek(0)
        duplicate = os.dup(descriptor) if descriptor is not None else None
        actions = [(os.POSIX_SPAWN_DUP2,stdin.fileno(),0), (os.POSIX_SPAWN_DUP2,stdout.fileno(),1),
                   (os.POSIX_SPAWN_DUP2,stderr.fileno(),2)]
        if duplicate is not None:
            actions.append((os.POSIX_SPAWN_DUP2,duplicate,3))
        else:
            actions.append((os.POSIX_SPAWN_CLOSE,3))
        try:
            pid = os.posix_spawn(str(executable), [str(executable)], {"PATH":"/usr/bin:/bin"}, file_actions=actions)
        finally:
            if duplicate is not None: os.close(duplicate)
        deadline = time.monotonic()+timeout
        while True:
            done, status = os.waitpid(pid, os.WNOHANG)
            if done: break
            if time.monotonic() >= deadline:
                os.kill(pid,signal.SIGKILL); os.waitpid(pid,0)
                raise TimeoutError("Native/original held descriptor operation exceeded test timeout")
            time.sleep(0.005)
        stdout.seek(0); stderr.seek(0)
        return os.waitstatus_to_exitcode(status), stdout.read(1048577), stderr.read(1048577)


def run_path(executable, raw, path, *, offset=0, flags=os.O_RDONLY):
    fd = os.open(path, flags | os.O_CLOEXEC)
    try:
        if offset: os.lseek(fd,offset,os.SEEK_SET)
        result = run_fd(executable,raw,fd)
        position = os.lseek(fd,0,os.SEEK_CUR)
        return (*result, position)
    finally:
        os.close(fd)
