"""Test-only publication of matching native state and checkpoint under one directory name."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
from shutil import copy
from tempfile import mkdtemp
import time

from capacity_v3_owner_experiment import Probe
from checkpoint_transport import CompareFailed
from public_step import require

FILES = ("journal", ".journal.lock-v2", ".journal.head-v2", "snapshot")
EXITS = {"before-cas": 80, "exit-before-export": 81, "exit-after-export": 82,
         "before-rename": 83, "after-rename": 84, "no-reply": 85}


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Generations:
    """Cooperating clients, fresh synthetic two-step scope. Only the published sequence counts."""

    def __init__(self, binary, base, scope, stage="normal", rank=None):
        require(stage=="normal" or stage in EXITS, "unknown test position")
        self.base = Path(base)
        self.binary = binary
        self.stage = stage
        self.rank = rank
        self.scope = scope
        self.published = self.base/"published"
        self.work = self.base/"work"

    def _call(self, folder, mode, pins, raw=b""):
        probe = Probe(self.binary, self.base)
        probe.log = folder/"journal"
        return probe._call(mode, pins, raw)

    def _read(self, folder, n):
        require(folder.is_dir() and not folder.is_symlink() and
                set(os.listdir(folder))==set(FILES), "incomplete generation")
        for name in FILES:
            path = folder/name
            require(path.is_file() and not path.is_symlink(), "generation file")
        data = (folder/"snapshot").read_bytes()
        require(len(data)==84 and int.from_bytes(data[12:20],"big")==n, "snapshot count")
        value = self._call(folder,"load",(folder/"snapshot",),bytes.fromhex(self.scope))
        require(bool(n)==bool(value), "wrong scope")
        return value or None

    def _exit(self,name):
        if self.stage==name:
            os._exit(EXITS[name])

    def _publish(self, folder, number):
        for name in FILES:
            sync(folder/name)
        sync(folder)
        target = self.published/str(number)
        require(not target.exists(), "generation already published")
        if number:
            self._exit("before-rename")
        os.rename(folder,target)
        if number:
            self._exit("after-rename")
        sync(self.published)
        sync(self.work)

    def register(self):
        for folder in (self.published,self.work,self.base/"objects"):
            folder.mkdir(mode=0o700)
        sync(self.base)
        folder = Path(mkdtemp(dir=self.work))
        self._call(folder,"register",(folder/"snapshot",))
        self._read(folder,0)
        self._publish(folder,0)

    @contextmanager
    def current(self):
        fd = os.open(self.published,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX)
            files = set(os.listdir(fd))
            n = len(files)-1
            require(0<=n<=2 and files=={str(i) for i in range(n+1)}, "generation gap")
            previous = b""
            for i in range(n+1):
                folder = self.published/str(i)
                raw = self._read(folder,i)
                journal = (folder/"journal").read_bytes()
                require(journal.startswith(previous) and (len(journal)>len(previous))==bool(i),
                        "journal prefix")
                previous = journal
            # A prior writer might have exited immediately after rename.
            os.fsync(fd)
            sync(self.work)
            yield n,folder,raw
        finally:
            os.close(fd)

    def load(self, scope):
        require(scope==self.scope,"unexpected scope")
        with self.current() as (_,_,raw):
            return raw

    def count(self):
        with self.current() as (n,_,_):
            return n

    def compare_and_advance(self, expected, target):
        if self.rank is not None:
            (self.base/("ready-"+self.rank)).touch(exist_ok=False)
            deadline = time.monotonic()+15
            while not all((self.base/f"ready-{i}").is_file() for i in (0,1)):
                require(time.monotonic()<deadline,"barrier timeout")
                time.sleep(.005)
        with self.current() as (n,old,observed):
            if observed!=expected:
                raise CompareFailed("predecessor changed")
            require(n<2,"generation limit")
            folder = Path(mkdtemp(dir=self.work))
            for name in FILES:
                copy(old/name,folder/name)
            require(self._read(folder,n)==observed,"copy mismatch")
            self._exit("before-cas")
            mode = self.stage if self.stage.startswith("exit-") else "cas"
            self._call(folder,mode,(folder/"snapshot",folder/"next"),(expected or b"")+target)
            os.replace(folder/"next",folder/"snapshot")
            require(self._read(folder,n+1)==target,"successor readback")
            require((folder/"journal").read_bytes().startswith((old/"journal").read_bytes()),
                    "changed prefix")
            self._publish(folder,n+1)
