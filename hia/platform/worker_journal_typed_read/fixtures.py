"""Ordinary journal fixtures for both closed typed read routes."""
from pathlib import Path
import hashlib
import json
import os
from hia.platform.worker_journal_ack_decode.qualification import cases as ack_cases
from hia.platform.worker_journal_ingress_decode.qualification import cases as ingress_cases

LIMIT = 64 << 20
WHITE = "\t\n\v\f\r \u0085\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"
ACK = b'{"ts_unix_ms":1,"task_id":2,"status":"ok"}'
INGRESS = ingress_cases.encoded(ingress_cases.BASE)

def physical_spans(raw):
    """Independent inert metadata check with Rust's Unicode White_Space set."""
    text=raw.decode("utf-8")
    assert not raw or raw.endswith(b"\n")
    at=0;rows=[]
    for number,line in enumerate(raw.split(b"\n")[:-1],1):
        content=line[:-1] if line.endswith(b"\r") else line
        if content.decode("utf-8").strip(WHITE):
            rows.append((number,at,len(content)))
        at+=len(line)+1
    return rows

def ordinary_cases():
    for kind,good in ((1,ACK),(2,INGRESS)):
        prefix="ack-" if kind==1 else "ingress-"
        for name,raw in (
            ("empty",b""),("all-unicode-blank",WHITE.encode()+b"\n"),
            ("minimal",good+b"\n"),("crlf",good+b"\r\n"),
            ("mixed",b"\xe3\x80\x80\r\n\n"+good+b"\r\n"+good+b"\n"),
            ("double-cr",good+b"\r\r\n"),("many-blank",b"\n"*100002),
            ("unicode-around-json",b"\xc2\xa0"+good+b"\xc2\xa0\n"),
            ("feff-not-blank",b"\xef\xbb\xbf\n"),("nul-not-blank",b"\0\n"),
            ("empty-object",b"{}\n"),("first-typed-error",good+b"\n{}\n[]\n"),
            ("late-typed-error",good+b"\n"*2+good+b"\n{}\n"),
            ("invalid-utf8-precedes-typed",b"{}\n\xff\n"),
            ("incomplete-precedes-utf8",b"{}\n\xff"),
            ("incomplete-after-typed",b"{}\n"+good),
            ("incomplete-valid",good),("utf8-short",b"\xe2\x82\n"),
            ("utf8-error-width",b" \xe0\xa0x\n"),
            ("ignored-overflow",good[:-1]+b',"ignored":1e400}\n'),
            ("ignored-surrogate",good[:-1]+b',"ignored":"\\ud800"}\n'),
            ("ignored-depth10000",good[:-1]+b',"ignored":'+b"["*10000+b"0"+b"]"*10000+b"}\n"),
            ("ignored-object3000",good[:-1]+b',"ignored":'+b'{"x":'*3000+b'"\\ud800"'+b"}"*3000+b"}\n"),
        ):
            yield {"name":prefix+name,"kind":kind,"group":"ordinary","raw":raw,
                   **({"expected_error_physical_line":2} if name=="first-typed-error" else {})}
        for mode in ("missing","directory","symlink","hardlink","other-writable","fifo","nul-path","non-utf8-path","locked"):
            yield {"name":prefix+"filesystem-"+mode,"kind":kind,"group":"filesystem",
                   "mode":mode,"raw":good+b"\n"}
        for length in range(16):
            if kind==1:
                raw=b'{"ts_unix_ms":340282366920938463463374607431768211455,"task_id":18446744073709551615,"status":"'+b"x"*length+b'","commit_tx_hash":"","run_id":"r"}'
            else:
                raw=ingress_cases.encoded({**ingress_cases.FULL,"created_at_unix_ms":(1<<128)-1,
                    "text":"x"*length,"model_output":"","assigned_worker":None})
            yield {"name":prefix+"alignment-"+str(length),"kind":kind,"group":"alignment",
                   "raw":raw+b"\n"+good+b"\r\n"}
    for mask in range(16):
        obj={"ts_unix_ms":(1<<128)-1,"task_id":(1<<64)-1,"status":"汉🙂\0\n"}
        for i,name in enumerate(ack_cases.FIELDS[3:]):
            obj[name]="" if mask>>i&1 else None
        yield {"name":"ack-option-mask-"+str(mask),"kind":1,"group":"option-mask",
               "raw":json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()+b"\n"}
    for mask in range(32):
        nested={name:("" if mask>>i&1 else None) for i,name in enumerate(ingress_cases.PROVENANCE)}
        obj={**ingress_cases.FULL,"created_at_unix_ms":(1<<128)-1,"llm_provenance":nested}
        yield {"name":"ingress-nested-mask-"+str(mask),"kind":2,"group":"option-mask",
               "raw":ingress_cases.encoded(obj)+b"\n"}
    # Deterministic, source-bound sampling across the independently authored
    # primitive corpora. This is additional integration coverage, not a claim
    # to rerun every primitive decoder case here.
    for kind,iterator,good in ((1,ack_cases.cases(),ACK),(2,ingress_cases.cases(full_domain=False),INGRESS)):
        for index,row in enumerate(iterator):
            if row["group"] in ("wide","full-domain"):
                break
            if index%97 and row["group"]!="depth":
                continue
            raw=b"\xe3\x80\x80\r\n\n"+good+b"\r\n"+row["raw"]+b"\n"+good+b"\n"
            yield {"name":("ack-" if kind==1 else "ingress-")+"sample-"+str(index),
                   "kind":kind,"group":"primitive-integration-"+row["group"],"raw":raw,
                   "primitive_case":row["name"]}

def full_domain_cases():
    yield {"name":"ack-record-limit-100000","kind":1,"group":"full-domain",
           "raw":(ACK+b"\n")*100000}
    for kind in (1,2):
        yield {"name":str(kind)+"-record-cap-before-json","kind":kind,"group":"full-domain",
               "raw":b"{}\n"*100001}
        yield {"name":str(kind)+"-utf8-before-record-cap","kind":kind,"group":"full-domain",
               "raw":b"{}\n"*100001+b"\xff\n"}
        yield {"name":str(kind)+"-incomplete-before-record-cap","kind":kind,"group":"full-domain",
               "raw":b"{}\n"*100001+b"x"}
        yield {"name":str(kind)+"-exact-byte-blank","kind":kind,"group":"full-domain",
               "raw":b" "*(LIMIT-1)+b"\n"}
        yield {"name":str(kind)+"-byte-cap-before-incomplete-json","kind":kind,"group":"full-domain",
               "raw":b"{}"+b" "*(LIMIT-1)}
    prefix=b'{"ts_unix_ms":340282366920938463463374607431768211455,"task_id":1,"status":"'
    suffix=b'"}\n'
    yield {"name":"ack-exact64mib-string","kind":1,"group":"full-domain",
           "raw":prefix+b"x"*(LIMIT-len(prefix)-len(suffix))+suffix}
    base=ingress_cases.encoded({**ingress_cases.BASE,"text":""})
    tail=(INGRESS+b"\n")*99999
    extra=LIMIT-len(tail)-len(base)-1
    large=ingress_cases.encoded({**ingress_cases.BASE,"text":"q"*extra})
    raw=large+b"\n"+tail
    assert len(raw)==LIMIT
    yield {"name":"ingress-exact64mib-100000-records","kind":2,"group":"full-domain","raw":raw}
    text="汉🙂"*(300000)
    for kind in (1,2):
        value={"ts_unix_ms":1,"task_id":2,"status":text} if kind==1 else {**ingress_cases.FULL,"text":text}
        yield {"name":str(kind)+"-wide-unicode-string","kind":kind,"group":"wide",
               "raw":json.dumps(value,ensure_ascii=False,separators=(",",":")).encode()+b"\r\n"}

def snapshot(path):
    try:
        st=os.lstat(path)
    except FileNotFoundError:
        return {"exists":False}
    import stat
    value={"exists":True,"mode":stat.S_IMODE(st.st_mode),"type":stat.S_IFMT(st.st_mode),
           "bytes":st.st_size,"nlink":st.st_nlink,"inode":st.st_ino,"device":st.st_dev}
    if stat.S_ISREG(st.st_mode):
        value["sha256"]=hashlib.sha256(Path(os.fsdecode(path)).read_bytes()).hexdigest()
    elif stat.S_ISLNK(st.st_mode):
        value["target_hex"]=os.fsencode(os.readlink(path)).hex()
    return value

def create(directory,case):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
    raw=case["raw"];mode=case.get("mode","regular")
    path=os.fsencode(directory/"journal")
    if mode=="non-utf8-path":
        path+=b"-\xff"
    if mode=="directory":
        os.mkdir(path,0o700)
    elif mode=="fifo":
        os.mkfifo(path,0o600)
    elif mode!="missing":
        target=path if mode!="symlink" else os.fsencode(directory/"target")
        with open(target,"xb") as stream:stream.write(raw)
        os.chmod(target,0o622 if mode=="other-writable" else 0o600)
        if mode=="symlink":os.symlink(target,path)
        if mode=="hardlink":os.link(path,os.fsencode(directory/"alias"))
    supplied=path+b"\0ignored" if mode=="nul-path" else path
    (directory/"path.raw").write_bytes(supplied)
    (directory/"source.raw").write_bytes(raw)
    return supplied,path,snapshot(path)
