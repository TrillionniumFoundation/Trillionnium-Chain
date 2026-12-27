"""Independent byte reconstruction and optional ML-DSA-65 public verification."""
from hashlib import sha256,sha512
import json
from build import HERE,check,sha,encode
from exercise import KEY

PREFIX=b"TRNM/Release/PQ/ML-DSA-65/v1\0"
NETWORK=bytes([12])*32
ZERO=bytes(32)
KEYID=b"TRNM/PoN/PQKey/v1\0"
CONTENT=bytes.fromhex(KEY)


def word(k):
    return k.to_bytes(8,"big")


def root(groups,generation,previous):
    check(len(groups)==5,"root roles")
    body=PREFIX+b"\0"+NETWORK+word(generation)+word(1000)+previous
    ids=set()
    for i,group in enumerate(groups):
        if i:
            body+=bytes([i])
        check(len(group)==2 and group==sorted(group),"two ordered test keys")
        body+=b"\0\x02"+word(2)
        for id_hex,spki_hex in group:
            der=bytes.fromhex(spki_hex)
            check(len(der)==1974 and sha256(KEYID+der).hexdigest()==id_hex,"SPKI ID")
            ids.add(id_hex)
            body+=bytes.fromhex(id_hex)+word(len(der))+der
    check(len(ids)==10,"separate keys")
    return PREFIX+b"\0"+sha512(body).digest()


def release(generation,role,prior):
    expiry=800 if role==3 else 900
    previous=b"\0"+ZERO if generation==1 else b"\1"+CONTENT
    return (PREFIX+bytes([role])+NETWORK+word(generation)+word(generation)+word(expiry)
            +prior+previous+CONTENT+b"\0")


def signature_list(keys,sigs,message,checker):
    check([k[0]for k in keys]==[s[0]for s in sigs],"signer roster")
    for (_,der),(_,sig)in zip(keys,sigs,strict=True):
        check(len(bytes.fromhex(sig))==3309,"signature size")
        if checker:
            checker(bytes.fromhex(der),message,bytes.fromhex(sig))


def reconstruct(checker=None):
    f=HERE/"public.json"
    check(sha(f)=="c7cf2ce94ae39f2b1458363ef4024259f985ef933955a3148fb42b63ab124922","test transcript")
    rows=json.loads(f.read_bytes())
    check(encode(rows)==f.read_bytes(),"canonical")
    a,b=rows[0],rows[3][0]
    check(not {k for g in a for k,_ in g}.intersection(k for g in b for k,_ in g),"second roster")
    out=[]
    digest=checkpoint=ZERO
    for i,(entry,now) in enumerate(zip(rows,[10,20,21,30,31,32],strict=True)):
        if i in (0,3):
            msg=root(a if i==0 else b,1 if i==0 else 2,digest)
            digest=sha256(msg).digest()
            if i:
                signature_list(a[0],entry[1],msg,checker)
                signature_list(b[0],entry[2],msg,checker)
        else:
            role=3 if i in (1,4)else 4
            msg=release(1 if i<3 else 2,role,checkpoint)
            signature_list((a if i<3 else b)[role],entry,msg,checker)
        checkpoint=sha256(b"TRNM/Release/PQ/Checkpoint/v1\0"+checkpoint+word(now)+word(len(msg))+msg).digest()
        out.append(dict(root=digest.hex(),checkpoint=checkpoint.hex(),message=sha256(msg).hexdigest(),
                        length=len(msg),signatures=[0,2,2,4,2,2][i],at=now))
    return out


def verify():
    import cryptography
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import mldsa
    from cryptography.hazmat.backends.openssl.backend import backend
    check(cryptography.__version__=="50.0.2","pinned independent verifier")
    seen=[]
    def checker(der,message,sig):
        pub=serialization.load_der_public_key(der)
        check(isinstance(pub,mldsa.MLDSA65PublicKey),"ML-DSA-65")
        pub.verify(sig,message,context=b"")
        seen.append(sha256(der).hexdigest())
    rows=reconstruct(checker)
    check(len(set(seen))==len(seen)==12,"unique verifying keys")
    return dict(cryptography=cryptography.__version__,backend=backend.openssl_version_text(),
                events=rows,verified=len(seen),activation=False)


if __name__=="__main__":
    print(encode(verify()).decode(),end="")
