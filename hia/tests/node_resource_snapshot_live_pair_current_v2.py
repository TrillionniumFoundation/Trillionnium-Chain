"""Current V9 live-lock admission, separated from the frozen .149 projection."""
from __future__ import annotations
import hashlib,os,re,stat,subprocess,tomllib
from pathlib import Path

LOCK_PATHS=("trillionnium/Cargo.lock","tests/fuzz/Cargo.lock")
CURRENT={
    LOCK_PATHS[0]:{"bytes":42774,"sha256":"7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae","git_blob":"6427d6a15c34747ca49768ef271b6fd102e67e4f"},
    LOCK_PATHS[1]:{"bytes":35547,"sha256":"00d729611b9d2314630863472321e69c5cb7c7cdde643e4c0901c036d4e25694","git_blob":"75619594d0075273dd729af693800e43efec2bee"},
}
HISTORICAL_TEST="hia/tests/test_node_resource_snapshot_fold.py"
HISTORICAL_TEST_SHA="59c2d3afce5039d3f5bb4ff65531246f790825c9132b1788b5628ae2b75e3e0e"
HISTORICAL_PROJECTION="hia/tests/fixtures/node_resource_snapshot_fold_v1.Cargo.lock"
HISTORICAL_PROJECTION_SHA="fc28f9732dd90051d8588d73439987a24fe9a695047b8e1c70d6ab01933898f5"
OLD_WORKSPACE_FIXTURE="tests/fixtures/w1-lifetime-current-v4-lock-d0d9/Cargo.lock"
OLD_WORKSPACE_SHA="1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"
OLD_FUZZ_SHA="a04de14631d729ac7de8028d50ba29bb69925b49a493d53724661e4ee62c1b13"
OLD_GIT="d0d9d686315dc8e34ecb1440b63794c990d36ac1"

def need(ok,message):
    if not ok:raise ValueError("current Node snapshot admission: "+message)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def identity(raw):
    return {"bytes":len(raw),"sha256":sha(raw),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()}

def read_regular(path,*,limit=1<<20):
    p=Path(path);need(p.is_absolute() and p.resolve(strict=True)==p and not any(x.is_symlink() for x in (p,*p.parents)),"linked/noncanonical provenance input")
    before=p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=limit and not before.st_mode&0o111,
         "nonregular, linked, executable or oversized provenance input")
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mode,s.st_nlink,s.st_mtime_ns,s.st_ctime_ns)
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        need(key(os.fstat(f.fileno()))==key(before),"provenance input replaced before reading")
        raw=f.read(limit+1)
        need(len(raw)==before.st_size and key(os.fstat(f.fileno()))==key(before),"provenance input changed during reading")
    need(key(p.lstat())==key(before),"provenance input changed after reading")
    return raw

def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),"--no-replace-objects",*args],
        env={**os.environ,"GIT_NO_REPLACE_OBJECTS":"1","GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"},timeout=30)

def validate_live_lock_pair(root):
    """Admit only the exact reviewed *current* tracked pair, never an old/mixed pair."""
    root=Path(root).absolute()
    need(root.resolve(strict=True)==root and not any(x.is_symlink() for x in (root,*root.parents)),"linked current repository")
    head=git(root,"rev-parse","--verify","HEAD").decode("ascii").strip()
    need(re.fullmatch("[0-9a-f]{40}",head) and git(root,"cat-file","-t",head).strip()==b"commit","invalid current HEAD")
    need(not git(root,"diff","--cached","--raw",head,"--",*LOCK_PATHS),"staged change to live lockfile")
    observed={}
    for path in LOCK_PATHS:
        row=git(root,"ls-tree","--full-tree",head,"--",path)
        need(row.startswith(b"100644 blob ") and row.endswith(b"\t"+path.encode()+b"\n") and len(row.splitlines())==1,
             "live lockfile is not a regular tracked file: "+path)
        oid=row.split(b"\t",1)[0].split()[2].decode("ascii")
        need(re.fullmatch("[0-9a-f]{40}",oid),"invalid tracked blob identity")
        raw=read_regular(root/path);committed=git(root,"cat-file","blob",oid)
        need(committed==raw,"live lockfile differs from HEAD: "+path)
        got=identity(raw);need(got["git_blob"]==oid,"tracked Git blob bytes differ: "+path)
        observed[path]=got
    need(observed==CURRENT,"unreviewed or mixed current live snapshot lock pair")
    # Recheck the exact source interval, including both live files and staged index.
    need(git(root,"rev-parse","--verify","HEAD").decode("ascii").strip()==head
         and not git(root,"diff","--cached","--raw",head,"--",*LOCK_PATHS),"current HEAD or staged index changed")
    for path in LOCK_PATHS:
        need(identity(read_regular(root/path))==observed[path],"live lockfile changed after pair admission: "+path)
    return {"head":head,"locks":observed,"historical_projection_qualified_by_this_admission":False,
            "node_authority_changed":False,"production_activation":False}

def historical_projection_identity(root):
    """Check unchanged old test/standalone projected lock, not current native execution."""
    root=Path(root).resolve(strict=True)
    old_test=read_regular(root/HISTORICAL_TEST)
    old_lock=read_regular(root/HISTORICAL_PROJECTION)
    need(sha(old_test)==HISTORICAL_TEST_SHA and sha(old_lock)==HISTORICAL_PROJECTION_SHA,
         "historical projection fixture/source changed")
    rows=[x for x in tomllib.loads(old_lock.decode())["package"] if x["name"]=="serde_json"]
    need(len(rows)==1 and rows[0]["version"]=="1.0.149" and rows[0]["checksum"]=="83fc039473c5595ace860d8c4fafa220ff474b3fc6bfdb4293327f1a37e94d86",
         "historical projected serde lock row changed")
    return {HISTORICAL_TEST:identity(old_test),HISTORICAL_PROJECTION:identity(old_lock)}
