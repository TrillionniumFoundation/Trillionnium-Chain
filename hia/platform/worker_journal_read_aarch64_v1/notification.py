"""Original owned-thread notification installation with Linux AArch64 syscall ABI."""
import ctypes,struct
from hia.platform.worker_journal_file_aarch64_v1.observe import LIBC
from hia.platform.worker_journal_read.original import require

class Filter(ctypes.Structure):
    _fields_=[('code',ctypes.c_ushort),('jt',ctypes.c_ubyte),('jf',ctypes.c_ubyte),('k',ctypes.c_uint)]

class Program(ctypes.Structure):
    _fields_=[('length',ctypes.c_ushort),('filter',ctypes.POINTER(Filter))]

def install_filter(rows,flags=0):
    storage=(Filter*len(rows))(*(Filter(*row) for row in rows));program=Program(len(rows),storage)
    require(LIBC.prctl(38,1,0,0,0)==0,'Actual NO_NEW_PRIVS failed')
    result=LIBC.syscall(277,1,flags,ctypes.byref(program))
    require(result>=0,'Actual seccomp filter failed: '+str(ctypes.get_errno()))
    return result,b''.join(struct.pack('<HBBI',*row) for row in rows)
