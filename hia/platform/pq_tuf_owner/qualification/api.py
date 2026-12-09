"""Test-only public ABI declarations; no TUF or ML-DSA business implementation."""
from pathlib import Path
import ctypes as C,fcntl,hashlib,os
from hia.platform.pq_auth.qualification.api import Result,View,P,U,SIGNATURES,buffer,data
TUF={
"value_from_jvt1":(Result,P,U),"value_jvt1":(View,P),"kind":(U,P),"drop":(U,P),
"sign_v1":(Result,P,P,U,P),"verify_borrowed_v1":(Result,P,P,U,P,P,U),
"verify_owned_v1":(Result,P,P,U,P,P,U),"signature_bytes":(View,P),
"observation_signed_value":(P,P),"observation_signer_key_id":(View,P),
"error_code":(U,P),"crypto_error_code":(U,P),"crypto_error_detail_a":(U,P),"crypto_error_detail_b":(U,P),
"error_display":(Result,P),"error_text_bytes":(View,P)}
assert len(TUF)==16
def load(path,expected_sha256):
    raw=Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==expected_sha256
    fd=os.memfd_create("tuf-pq-public",os.MFD_ALLOW_SEALING)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:]);assert n>0;at+=n
        fcntl.fcntl(fd,getattr(fcntl,"F_ADD_SEALS",1033),15)
        library=C.CDLL("/proc/self/fd/"+str(fd))
    finally:os.close(fd)
    tables=[]
    for prefix,signatures in (("trnm_pq_",SIGNATURES),("trnm_tuf_",TUF)):
        functions={}
        for name,types in signatures.items():
            f=getattr(library,prefix+name)
            f.restype=types[0];f.argtypes=list(types[1:]);functions[name]=f
        tables.append(functions)
    return library,*tables
