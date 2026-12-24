"""Read-only prospective source checks. Never authorizes or consumes any record."""
from dataclasses import dataclass
import re
import subprocess

from public_native_fit import ROOT,CLASSES,H,u64,identity,require
from experiments.model_loop import features
import useful_learning_gate as gate


NS = "public-source-window-inventory-research-v1"
MAX_AGE = (1<<63)-1
MAX_BODY = 2*1024*1024
LIMIT = 64*1024*1024
TAGS = ("path","blob","file","task","normalized","tokens","features","origin")


def digest(name,value):
    return gate.digest([NS,name,value])


def blob(data):
    """Read-only object identifier. No object is written."""
    return subprocess.check_output(["git","-C",ROOT,"hash-object","--stdin"],input=data,
                                   timeout=10).decode("ascii").strip()


def pieces(commit,path,body):
    text = body.decode("utf8").replace("\r\n","\n").replace("\r","\n")
    text = re.sub(r"(?m)^\s*//.*$","",text)
    starts = [m.start() for m in re.finditer(
        r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+[A-Za-z_]\w*",text)] or [0]
    for i,start in enumerate(starts):
        section = text[start:starts[i+1] if i+1<len(starts) else len(text)][:4096]
        if len(section)>=80:
            value = re.sub(r"\s+"," ",section).strip()
            words = re.findall(r"[a-zA-Z_][a-zA-Z_0-9]*",value.lower())
            words = [w for w in words if not w.startswith("trnm") and w not in {"m00","m04","m10"}][:1024]
            task = H("source-task",commit.encode(),path.encode(),u64(start)).hex()
            yield task,value,tuple(words),tuple(features(value))


def marks(piece):
    task,value,words,vector = piece
    return (("task",task),("normalized",identity(value.encode("utf8"))),
            ("tokens",digest("tokens",words)),("features",digest("features",vector)))


def labels(path,oid):
    return (("path",digest("path",path)),("blob",digest("blob",oid)))


def file_marks(revision,path,body):
    require(type(body) is bytes and 0<len(body)<=MAX_BODY,"file size")
    result = [*labels(path,blob(body)),("file",digest("file",identity(body)))]
    count = 0
    for piece in pieces(revision,path,body):
        require(0<len(piece[1].encode("utf8"))<=4096,"unsupported snippet")
        result.extend(marks(piece))
        count += 1
        require(count<=4096,"too many snippets")
    require(count>0,"no supported snippets")
    return tuple(result)


def encode(raw):
    return gate.digest(["capacity-v3/prior-identity",raw])


@dataclass(frozen=True)
class Archive:
    # Raw digests and pre-encoded legacy digests are different namespaces.
    old_encoded: frozenset
    old_raw: frozenset
    records: frozenset
    unknown_blobs: frozenset
    versions: tuple
    packages: tuple
    synthetic: bool

    def count(self):
        return len(self.old_encoded)+len(self.old_raw)+len(self.records)

    def root(self):
        return digest("exclusion",[sorted(self.old_encoded),sorted(self.old_raw),sorted(self.records),
                      sorted(self.unknown_blobs),self.versions,self.packages,self.synthetic])


def exclude(archive,seen,current):
    """Reject all catalogue and exact observable collisions, including across identity roles."""
    present = set()
    for role,key in current:
        require(role in TAGS,"unknown role")
        gate.root(key)
        require(key not in archive.old_raw and encode(key) not in archive.old_encoded,"prior catalogue")
        require(key not in seen and key not in present,"reused "+role)
        present.add(key)
    return present


@dataclass(frozen=True)
class Window:
    bindings: tuple
    blocked: str
    opened: int
    closed: int
    files_per_part: int


@dataclass(frozen=True)
class Item:
    sequence: int
    time: int
    valid_until: int
    revision: str
    unit: str
    lineage: tuple
    module: str
    path: str
    body: bytes


@dataclass(frozen=True)
class Cut:
    # Supplied separately from the batch by the trusted local experiment controller.
    plan: str
    roster: str
    checked_at: int
    revoked: tuple
    generation: int


def anchor(plan):
    require(type(plan) is Window and type(plan.bindings) is tuple and len(plan.bindings)==5,
            "expected candidate, two controls, training and policy")
    for root in (plan.blocked,*plan.bindings):
        gate.root(root)
    require(len(set(plan.bindings))==5,"repeated binding")
    gate.integer(plan.opened,0,MAX_AGE-1,"window start")
    gate.integer(plan.closed,plan.opened+1,MAX_AGE,"window end")
    gate.integer(plan.files_per_part,20,4096,"fixed size")
    return digest("plan",vars(plan))


def roster(plan,items):
    require(type(items) is tuple and len(items)<=3*4096,"bounded tuple")
    total = 0
    entries = []
    for item in items:
        require(type(item) is Item and type(item.body) is bytes and 0<len(item.body)<=MAX_BODY,"item")
        total += len(item.body)
        require(total<=LIMIT,"batch size")
        require(type(item.lineage) is tuple and 1<=len(item.lineage)<=32,"lineage size")
        require(type(item.path) is str and 0<len(item.path)<=512,"path size")
        require(type(item.revision) is str and re.fullmatch("[0-9a-f]{40}",item.revision)
                and item.revision!="0"*40,"revision")
        require(type(item.module) is str and item.module in CLASSES,"source module")
        for key in (item.unit,*item.lineage):
            gate.root(key)
        gate.integer(item.sequence,0,3*4096-1,"sequence")
        gate.integer(item.time,0,MAX_AGE,"time")
        gate.integer(item.valid_until,0,MAX_AGE,"validity")
        entries.append(dict(vars(item),body=identity(item.body)))
    return digest("roster",[anchor(plan),entries])


def live_root(cut):
    require(type(cut) is Cut,"current cut")
    gate.root(cut.plan)
    gate.root(cut.roster)
    gate.integer(cut.generation,1,MAX_AGE,"generation")
    gate.integer(cut.checked_at,0,MAX_AGE,"read time")
    require(type(cut.revoked) is tuple and len(cut.revoked)<=gate.MAX_EXPOSURE_ROOTS,"revocation count")
    for key in cut.revoked:
        gate.root(key)
    require(cut.revoked==tuple(sorted(set(cut.revoked))),"revocation order")
    return digest("current",vars(cut))


def validate_file(item,archive):
    require(item.revision not in archive.versions,"old revision")
    require(re.fullmatch(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)+\.rs",item.path) and
            not item.path.endswith("/tests.rs") and "/tests/" not in item.path,"path")
    require([owner for prefix,owner in archive.packages if item.path.startswith(prefix)]==[item.module],
            "package owner")
    require(item.lineage==tuple(sorted(set(item.lineage))) and item.unit not in item.lineage,
            "lineage")
    return tuple(("origin",k) for k in (item.unit,*item.lineage))+file_marks(
                 item.revision,item.path,item.body)


def review(archive,plan,items,cut,*,registered,latest):
    """No persistence or admission. The caller cannot establish trust by supplying both pins."""
    gate.root(registered)
    gate.root(latest)
    require(type(archive) is Archive and anchor(plan)==registered and plan.blocked==archive.root(),
            "unregistered scope")
    require(live_root(cut)==latest and cut.plan==registered,"stale checkpoint")
    require(cut.checked_at>=plan.closed,"window still open")
    require(type(items) is tuple and len(items)==3*plan.files_per_part,"incomplete or oversized")
    require(roster(plan,items)==cut.roster,"unregistered or reordered batch")
    require(not archive.unknown_blobs,"incomplete content history")
    require(archive.synthetic is True,"real independent owner unavailable")
    seen = {key for _,key in archive.records}
    revoked = set(cut.revoked)
    previous = plan.opened
    count = archive.count()
    assigned = [0]*3
    for i,item in enumerate(items):
        require(item.sequence==i and previous<=item.time<plan.closed,"ordering")
        require(cut.checked_at<item.valid_until,"expired")
        previous = item.time
        assigned[i%3] += 1
        keys = exclude(archive,seen,validate_file(item,archive))
        require(revoked.isdisjoint(keys),"withdrawn")
        seen.update(keys)
        count += len(keys)
        require(count<=gate.MAX_EXPOSURE_ROOTS,"capacity")
    return dict(schema=NS,synthetic=True,structural_check=True,rows_per_part=assigned,
                projected_records=count,fresh_files=0,model_evaluations=0,independent=False,
                qualification=False,production=False,authority=False,payment=False)
