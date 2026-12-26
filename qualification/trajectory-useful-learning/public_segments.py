"""Synthetic local prefix replay with append-only native journal segments."""
from contextlib import contextmanager
import fcntl
import os
import time

from checkpoint_transport import CompareFailed
from public_generation import Generations, sync
from public_step import require

PART = ("suffix","head","snapshot")
RAW = ("journal",".journal.head-v2",".journal.lock-v2","snapshot","next")


class Segments(Generations):
    """Fresh test directory only. Never open a live or previously managed native store."""

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.staged = self.loads = self.journal_bytes = self.calls = 0

    def _put(self,path,raw,append=False):
        fd = os.open(path,os.O_CREAT|os.O_WRONLY|os.O_NOFOLLOW|
                     (os.O_APPEND if append else os.O_TRUNC),0o600)
        with os.fdopen(fd,"ab" if append else "wb") as f:
            require(f.write(raw)==len(raw),"short scratch write")
        self.staged += len(raw)

    def _read(self,folder,n):
        self.loads += 1
        self.journal_bytes += (folder/"journal").stat().st_size
        return super()._read(folder,n)

    def _call(self,*args,**kwargs):
        self.calls += 1
        return super()._call(*args,**kwargs)

    def _check_fresh_scope(self):
        marker = self.base/"segment-study"
        require(marker.is_file() and not marker.is_symlink() and
                marker.read_text()==self.scope+"\n"+str(self.base.resolve()),"not a registered test scope")

    def _clear(self):
        # Only unpublished adapter-owned scratch may be discarded, and only under lock.
        self._check_fresh_scope()
        require(self.work.is_dir() and not self.work.is_symlink(),"wrong scratch root")
        directories = {"native":RAW,"part":PART}
        require(set(os.listdir(self.work))<=set(directories),"unrecognized staging")
        victims = []
        for name,allowed in directories.items():
            folder = self.work/name
            require(not folder.is_symlink(),"invalid scratch path")
            if not folder.exists():
                continue
            require(folder.is_dir() and set(os.listdir(folder))<=set(allowed),"unrecognized contents")
            for path in folder.iterdir():
                require(path.is_file() and not path.is_symlink() and path.stat().st_nlink==1,
                        "unexpected temporary entry")
                victims.append(path)
        for path in victims:
            path.unlink()
        for name in directories:
            folder = self.work/name
            if folder.exists():
                folder.rmdir()

    @contextmanager
    def _scratch(self):
        fd = os.open(self.published,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX)
            self._clear()
            os.fsync(fd)
            sync(self.work)
            folder = self.work/"native"
            folder.mkdir(mode=0o700)
            try:
                yield folder
            finally:
                self._clear()
        finally:
            os.close(fd)

    def _append(self,folder,n,old):
        data = (folder/"journal").read_bytes()
        require(data.startswith(old) and len(data)-len(old)==(1461 if n else 0),"journal framing")
        part = self.work/"part"
        part.mkdir(mode=0o700)
        for name,raw in zip(PART,(data[len(old):],(folder/".journal.head-v2").read_bytes(),
                                (folder/"snapshot").read_bytes()),strict=True):
            self._put(part/name,raw)
            sync(part/name)
        sync(part)
        target = self.published/str(n)
        require(not target.exists(),"existing segment")
        if n:
            self._exit("before-rename")
        os.rename(part,target)
        if n:
            self._exit("after-rename")
        sync(self.published)
        sync(self.work)

    def register(self):
        for folder in (self.published,self.work,self.base/"objects"):
            folder.mkdir(mode=0o700)
        marker = self.base/"segment-study"
        with marker.open("x") as f:
            f.write(self.scope+"\n"+str(self.base.resolve()))
        sync(marker)
        sync(self.base)
        with self._scratch() as raw:
            self._call(raw,"register",(raw/"snapshot",))
            self._read(raw,0)
            self._append(raw,0,b"")

    @contextmanager
    def current(self):
        with self._scratch() as folder:
            entries = set(os.listdir(self.published))
            n = len(entries)-1
            require(0<=n<=32 and entries=={str(i) for i in range(n+1)},"incomplete sequence")
            self._put(folder/".journal.lock-v2",b"")
            for i in range(n+1):
                part = self.published/str(i)
                require(part.is_dir() and not part.is_symlink() and set(os.listdir(part))==set(PART),
                        "incomplete segment")
                for name,size in zip(PART,(1461 if i else 0,84,84),strict=True):
                    path = part/name
                    require(path.is_file() and not path.is_symlink() and path.stat().st_size==size,
                            "invalid segment length")
                self._put(folder/"journal",(part/"suffix").read_bytes(),append=True)
                self._put(folder/".journal.head-v2",(part/"head").read_bytes())
                self._put(folder/"snapshot",(part/"snapshot").read_bytes())
                raw = self._read(folder,i)
            yield n,folder,raw

    def compare_and_advance(self,expected,target):
        if self.rank is not None:
            (self.base/("ready-"+self.rank)).touch(exist_ok=False)
            end = time.monotonic()+20
            while not all((self.base/f"ready-{i}").is_file() for i in (0,1)):
                require(time.monotonic()<end,"writer barrier")
                time.sleep(.005)
        with self.current() as (n,folder,raw):
            if raw!=expected:
                raise CompareFailed("predecessor changed")
            require(n<32,"study limit")
            previous = (folder/"journal").read_bytes()
            self._exit("before-cas")
            mode = self.stage if self.stage.startswith("exit-") else "cas"
            self._call(folder,mode,(folder/"snapshot",folder/"next"),(expected or b"")+target)
            os.replace(folder/"next",folder/"snapshot")
            require(self._read(folder,n+1)==target,"unexpected native successor")
            self._append(folder,n+1,previous)
