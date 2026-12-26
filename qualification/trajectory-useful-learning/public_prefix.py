"""One unchanged native load after matching *all* sidecars on a synthetic single scope."""
from contextlib import contextmanager
from hashlib import sha256
import os

from public_segments import Segments, PART
from public_step import require

PREFIX = b"trnm.external-node-checkpoint."
HEAD = (b"TRNMCPA2",2,b"anchor.v2")
EXPORT = (b"TRNMCPX1",1,b"journal-export.v1")


def encoded(form,n,root):
    magic,version,tag = form
    body = magic+bytes((version,0,0,0))+n.to_bytes(8,"big")+root
    return body+sha256(PREFIX+tag+b"\0"+len(body).to_bytes(8,"big")+body).digest()


def check(n,scope,record,head,snapshot):
    require(len(scope)==32 and len(record)==(1461 if n else 0),"scope or record size")
    if n:
        require(record[20:52]==scope,"single synthetic scope only")
    root = record[-32:] if n else bytes(32)
    require(head==encoded(HEAD,n,root),"stored local head disagrees")
    require(snapshot==encoded(EXPORT,n,root),"stored export disagrees")
    # Only a structural check. The full native replay below must validate the record itself.


class Single(Segments):
    @contextmanager
    def current(self):
        with self._scratch() as folder:
            entries = set(os.listdir(self.published))
            n = len(entries)-1
            require(0<=n<=32 and entries=={str(i) for i in range(n+1)},"incomplete sequence")
            self._put(folder/".journal.lock-v2",b"")
            scope = bytes.fromhex(self.scope)
            for i in range(n+1):
                d = self.published/str(i)
                require(d.is_dir() and not d.is_symlink() and set(os.listdir(d))==set(PART),
                        "incomplete segment")
                chunk = []
                for name,length in zip(PART,(1461 if i else 0,84,84),strict=True):
                    f = d/name
                    require(f.is_file() and not f.is_symlink() and f.stat().st_size==length,
                            "invalid segment length")
                    chunk.append(f.read_bytes())
                record,head,snapshot = chunk
                check(i,scope,record,head,snapshot)
                self._put(folder/"journal",record,append=True)
            self._put(folder/".journal.head-v2",head)
            self._put(folder/"snapshot",snapshot)
            raw = self._read(folder,n)
            yield n,folder,raw
