"""Qualification process transport for the actual native held-file owner.

Root inputs are provisioned by the genuine original fixture owner. This module
does not validate a root, hash artifact content, check a signature, or manufacture
a successful observation. It captures the exact built ELF in a sealed memfd.
"""
from dataclasses import dataclass
import fcntl
import hashlib
import os
from pathlib import Path
import struct
from hia.platform.release_held_owner.transport import run_fd
from hia.tests.test_release_pq_signing import pack_signatures


@dataclass(frozen=True)
class InitialOwnerInput:
    root: bytes
    expected_root: bytes
    initialized_at: int
    context: bytes

    @classmethod
    def from_fixture_footer(cls, raw):
        if type(raw) is not bytes or len(raw)<197 or raw[:8]!=b"RHCFR001":
            raise ValueError("Missing full original owner fixture configuration")
        size,=struct.unpack_from("<Q",raw,8)
        if not 104<=size<=352000 or len(raw)!=197+size:
            raise ValueError("Unexpected original root configuration extent")
        initialized,=struct.unpack_from("<Q",raw,48)
        return cls(raw[197:],raw[16:48],initialized,raw[56:197])


@dataclass(frozen=True)
class OwnerResult:
    raw: bytes

    def word(self, offset):
        return struct.unpack_from("<Q",self.raw,offset)[0]

    @property
    def category(self): return self.word(8)
    @property
    def detail(self): return self.word(16)
    @property
    def claim(self): return self.raw[240:453] if self.category==0 else b""
    @property
    def checkpoint(self): return self.raw[128:160]
    @property
    def snapshot_identity(self): return self.raw[456:488] if self.category==0 else b""


class NativeHeldOwner:
    """A fresh native owner per call, never a persistent/production authority."""
    def __init__(self, executable, receipt):
        image=Path(executable).read_bytes()
        if (receipt.get("schema")!="trnm.release-held-owner.native-build.v1"
                or receipt.get("artifact_sha256")!=hashlib.sha256(image).hexdigest()
                or not 4096<len(image)<=2097152):
            raise ValueError("Wrong native owner artifact")
        raw=os.memfd_create("trnm-release-held-qualification",os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
        try:
            position=0
            while position<len(image):
                count=os.write(raw,image[position:])
                if count<=0: raise OSError("Short executable capture")
                position+=count
            os.fchmod(raw,0o500)
            fcntl.fcntl(raw,getattr(fcntl,"F_ADD_SEALS",1033),15)
            # Keep the executable outside the stdin/stdout/stderr/held-FD slots.
            self._fd=fcntl.fcntl(raw,fcntl.F_DUPFD_CLOEXEC,64)
        finally:
            os.close(raw)
        self.receipt=receipt
        self.calls=0
        self.observations=[]

    def __enter__(self): return self
    def __exit__(self,*_): self.close()
    def close(self):
        fd,self._fd=self._fd,None
        if fd is not None: os.close(fd)

    def consume(self, fd, signed, owner, expected_claim, now, max_reads=1, max_bytes=1<<20):
        if self._fd is None: raise ValueError("Native owner transport is closed")
        if type(owner) is not InitialOwnerInput: raise TypeError("Explicit owner startup configuration required")
        bundle,metadata,_borrowed_roster,signatures=signed
        if len(owner.expected_root)!=32 or len(owner.context)!=141 or len(expected_claim)!=213 or len(metadata)<155:
            raise ValueError("Malformed qualification input geometry")
        # Deliberately no borrowed state or offered roster enters the owner ABI.
        wire=(b"RHOFD001"+struct.pack("<7Q",len(owner.root),len(bundle),len(signatures),owner.initialized_at,
            now,max_reads,max_bytes)+owner.expected_root+owner.context+expected_claim+owner.root+bundle
            +metadata[:155]+pack_signatures(signatures))
        code,raw,stderr=run_fd(f"/proc/self/fd/{self._fd}",wire,fd)
        self.calls+=1
        if code or stderr or len(raw)!=512 or raw[:8]!=b"RHORES01":
            raise ValueError(f"Native owner transport/internal refusal: exit={code}, bytes={len(raw)}")
        result=OwnerResult(raw)
        self.observations.append({"wire_sha256":hashlib.sha256(wire).hexdigest(),
            "result_sha256":hashlib.sha256(raw).hexdigest(),"category":result.category,"detail":result.detail,
            "input_hex":wire.hex(),"output_hex":raw.hex(),"process_exit":code,"stderr_hex":stderr.hex(),
            "shared_fd_offset":os.lseek(fd,0,os.SEEK_CUR),
            "actual_read_calls":result.word(24),"actual_read_bytes":result.word(32),"last_actual_request":result.word(488),
            "reads_reserved":result.word(40),"bytes_reserved":result.word(48),"budget_exhausted":result.word(56),
            "duplicated":result.word(72),"duplicate_close_attempted":result.word(80),"initial_offset":result.word(88),
            "initial_checkpoint":raw[96:128].hex(),"current_checkpoint":result.checkpoint.hex(),
            "root_digest":raw[160:192].hex(),"current_version":result.word(192),"current_present":result.word(200),
            "current_content":raw[208:240].hex(),"published":result.category==0,
            "claim_sha256":hashlib.sha256(result.claim).hexdigest() if result.claim else None})
        return result
