"""One byte transport for both actual processes; no verification decisions."""
from __future__ import annotations
import os,selectors,subprocess,time
from pathlib import Path
from hia.platform.build import sealed_executable
from hia.platform.execution_state.native_io import Session as NativeSession
from .build import identity

class OriginalSession(NativeSession):
    """Use the same framed-pipe observer with the actual original executable."""
    def __init__(self,executable,environment,output,*,seconds=240):
        raw=Path(executable).read_bytes()
        self.output=Path(output);self.output.mkdir(mode=0o700)
        self.elf_identity=identity(raw);self.started=time.monotonic_ns()
        self.deadline=time.monotonic()+seconds;self.seconds=seconds
        self.stdin_log=(self.output/'stdin.raw').open('xb')
        self.stdout_log=(self.output/'stdout.raw').open('xb')
        self.stderr_log=(self.output/'stderr.raw').open('xb')
        self.attempted=0;self.written=0;self.received=0;self.stderr_bytes=0
        self.buffer=bytearray();self.sequence=0;self.commands=[]
        self.closed=False;self.finished=False;self.cleanup=None;self.failure=None
        self.instrumentation={'engine':'byte-identical-original-root-v3','trace':False,
                              'mremap_errno_injected':False}
        fd=sealed_executable(raw,'original-root-v3-owner')
        try:
            self.process=subprocess.Popen(['/proc/self/fd/'+str(fd)],stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=self.output,env=environment,
                pass_fds=(fd,),start_new_session=True,umask=0o077,bufsize=0)
        finally:os.close(fd)
        for stream in (self.process.stdin,self.process.stdout,self.process.stderr):
            os.set_blocking(stream.fileno(),False)
        self.selector=selectors.DefaultSelector()
        self.selector.register(self.process.stdout,selectors.EVENT_READ,'stdout')
        self.selector.register(self.process.stderr,selectors.EVENT_READ,'stderr')
