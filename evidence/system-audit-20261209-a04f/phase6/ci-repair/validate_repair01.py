import base64,datetime,gzip,hashlib,json,os,pathlib,shutil,stat,subprocess,sys,tarfile,time,traceback
BASE=pathlib.Path("/home/qq/chain-ci-complete-tree-73c7-a04f-02")
ROOT=BASE/"repair-01"
SOURCE=BASE/"checkout"
CAP_SHA="86198d1de08ece0d23d89034a6cbea931a44fc5d5cb8b0b8bfbd789040cf9e5f"
START=time.monotonic()
DEADLINE=START+1100
raw=sys.stdin.buffer.read(20000)
assert len(raw)==15569 and hashlib.sha256(raw).hexdigest()==CAP_SHA
cap=json.loads(raw)
assert cap["base_head"]=="73c7e2b51aecc8358dff733e2a75826e61c5da8b"
assert not ROOT.exists() and shutil.disk_usage(BASE).free>12<<30
ROOT.mkdir(mode=0o700)
EVIDENCE=ROOT/"evidence";EVIDENCE.mkdir()
(EVIDENCE/"driver.py").write_text(sys.argv[1])
(EVIDENCE/"source-capsule.json").write_bytes(raw)
patch=base64.b64decode(cap["patch"],validate=True)
assert hashlib.sha256(patch).hexdigest()==cap["patch_sha256"]
(EVIDENCE/"reviewed.patch").write_bytes(patch)
def save(name,value): (EVIDENCE/name).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")
def run(label,argv,cwd,limit):
    timeout=min(limit,DEADLINE-time.monotonic()-20)
    assert timeout>0
    started=time.monotonic()
    with (EVIDENCE/(label+".stdout")).open("xb") as out,(EVIDENCE/(label+".stderr")).open("xb") as err:
        p=subprocess.run(argv,cwd=cwd,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",GIT_NO_LAZY_FETCH="1",GIT_TERMINAL_PROMPT="0"),stdout=out,stderr=err,timeout=timeout)
    result=dict(argv=argv,cwd=str(cwd),exit_code=p.returncode,seconds=time.monotonic()-started)
    save(label+".receipt.json",result)
    print(json.dumps(dict(stage=label,**result)),flush=True)
    if p.returncode: raise RuntimeError(label+" failed")
def verify(checkout,expected,label):
    changed=[];total=0
    for name,row in expected.items():
        p=checkout/name
        mode=p.lstat()
        if not stat.S_ISREG(mode.st_mode): raise ValueError("nonregular source "+name)
        with p.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
        total+=mode.st_size
        if mode.st_size!=row["bytes"] or digest!=row["sha256"]:changed.append(name)
    actual={p.relative_to(checkout).as_posix() for p in checkout.rglob("*") if p.is_file() and ".git" not in p.relative_to(checkout).parts}
    added=sorted(actual-set(expected));missing=sorted(set(expected)-actual)
    result=dict(files=len(expected),bytes=total,changed=changed,added=added,missing=missing,all_matched=not(changed or added or missing))
    save(label+".json",result)
    assert result["all_matched"],result
    return result
state=dict(schema="trnm-retained-raw-ci-repair-validation-v1",status="STARTED",python=sys.version,
           source_head=cap["base_head"],source_projection_not_git_head=True,patch_sha256=cap["patch_sha256"],
           source_capsule_sha256=CAP_SHA,rust_tests_executed=0,planned_python_tests=70)
expected=None;checkout=ROOT/"checkout"
try:
    base_inventory=BASE/"complete-source-inventory.json"
    original=json.loads(base_inventory.read_text())
    assert hashlib.sha256(base_inventory.read_bytes()).hexdigest()=="a9f62f3a4b9dea522fbb87b3512403fff30ef0e0bb79d8705fe431d453232ad9"
    assert len(original)==45568
    run("copy-exact-base",["cp","-a","--reflink=auto",str(SOURCE),str(checkout)],BASE,120)
    verify(checkout,original,"original-source-readback")
    run("preflight-before-edit",["bash","scripts/project-preflight.sh"],checkout,30)
    run("patch-check",["git","apply","--check",str(EVIDENCE/"reviewed.patch")],checkout,30)
    run("apply-reviewed-patch",["git","apply",str(EVIDENCE/"reviewed.patch")],checkout,30)
    expected=dict(original)
    for name,row in cap["files"].items():
        actual=(checkout/name).read_bytes()
        assert len(actual)==row["bytes"] and hashlib.sha256(actual).hexdigest()==row["sha256"]
        expected[name]=dict(original[name],**row)
    verify(checkout,expected,"candidate-source-before-tests")
    run("preflight-before-validation",["bash","scripts/project-preflight.sh"],checkout,30)
    core="import json;from check_repository import check;print(json.dumps(check(),sort_keys=True))"
    run("complete-repository-validation-core",[sys.executable,"-B","-c",core],checkout/"scripts/ci",180)
    tests_code=r'''
import json,pathlib,sys,unittest
import test_repository
suite=unittest.defaultTestLoader.loadTestsFromModule(test_repository)
def ids(node):
    for item in node:
        if isinstance(item,unittest.TestSuite):yield from ids(item)
        else:yield item.id()
planned=list(ids(suite));assert len(planned)==70 and len(set(planned))==70
class Result(unittest.TextTestResult):
    def __init__(self,*a,**k):super().__init__(*a,**k);self.started=[]
    def startTest(self,test):self.started.append(test.id());super().startTest(test)
result=unittest.TextTestRunner(verbosity=2,resultclass=Result).run(suite)
report=dict(planned_test_ids=planned,started_test_ids=result.started,tests_run=result.testsRun,
            failures=[x.id() for x,_ in result.failures],errors=[x.id() for x,_ in result.errors],
            skipped=[x.id() for x,_ in result.skipped],success=result.wasSuccessful())
report["passed"]=report["success"] and result.testsRun==70 and not result.skipped and sorted(result.started)==sorted(planned)
pathlib.Path(sys.argv[1]).write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
print(json.dumps(report,sort_keys=True))
sys.exit(0 if report["passed"] else 1)
'''
    (EVIDENCE/"test-recorder.py").write_text(tests_code)
    run("all-repository-controls",[sys.executable,"-B","-c",tests_code,str(EVIDENCE/"tests-summary.json")],checkout/"scripts/ci",850)
    state["tests"]=json.loads((EVIDENCE/"tests-summary.json").read_text())
    state["status"]="PASS_COMPONENT_SOURCE_VALIDATION"
except Exception as error:
    state["status"]="FAIL_PRESERVED";state["error"]=repr(error)
    (EVIDENCE/"exception.txt").write_text(traceback.format_exc())
finally:
    if expected is not None:
        try:state["final_source"]=verify(checkout,expected,"candidate-source-after-tests")
        except Exception as error:
            state["status"]="FAIL_PRESERVED";state["final_source_error"]=repr(error)
    state["elapsed_seconds"]=time.monotonic()-START
    state["ended_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    save("RESULT.json",state)
    archive=ROOT/"validation-evidence.tar.gz"
    with tarfile.open(archive,"w:gz") as tar:
        for p in sorted(EVIDENCE.rglob("*")):
            if p.is_file():tar.add(p,arcname=p.relative_to(EVIDENCE).as_posix())
    with archive.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
    print(json.dumps(dict(status=state["status"],result=str(EVIDENCE/"RESULT.json"),archive=str(archive),archive_bytes=archive.stat().st_size,archive_sha256=sha,seconds=state["elapsed_seconds"])),flush=True)
sys.exit(0 if state["status"]=="PASS_COMPONENT_SOURCE_VALIDATION" else 1)
