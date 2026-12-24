"""Real public file-ABI allocation/FD census; test-only, no verdict oracle."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
sys.path.insert(0, "/workspace/scratch/e0aa4b159a46/Trillionnium-Chain")
from hia.tests.test_release_finality_files import paths_frame
from hia.tests.test_release_finality_bundle import COMMITTEE, CONTEXT, FIXTURE
root=Path(__file__).resolve().parent
sha=lambda value:hashlib.sha256(value).hexdigest()
files=root/"documents"
files.mkdir(exist_ok=True)
paths=[]
for name, source in zip(("committee.json","context.json","bundle.json"),(COMMITTEE,CONTEXT,FIXTURE),strict=True):
    path=files/name
    path.write_bytes(source.read_bytes())
    paths.append(path)
request=paths_frame(paths)
(root/"paths.bin").write_bytes(request)
observer=root/"allocation-observer"
results=[]
for backend in ("selfhost", "direct"):
    directory=Path("/tmp/release-finality-files-final-"+backend)
    receipt=json.loads((directory/"build.json").read_text())
    library=directory/"finality-files.so"
    assert receipt["result"]=="PASS"
    assert sha(library.read_bytes())==receipt["artifact_sha256"]
    def observe(fail):
        result=subprocess.run([str(observer),str(library),str(root/"paths.bin"),"137",str(fail)],capture_output=True,check=True,timeout=55)
        assert not result.stderr,result.stderr
        assert len(result.stdout)==48+137+len(request)
        code,calls,denied,live,before,after=struct.unpack_from("<6Q",result.stdout)
        assert before==after, (backend,fail,"descriptor leak",before,after)
        assert result.stdout[48+137:]==request,"input changed"
        return code,calls,denied,live,before,after,result.stdout[48:48+137]
    code,count,denied,live,before,after,out=observe(0)
    assert (code,denied,live)==(0,0,0)
    assert out[120:]==b"\xa5"*17
    success=out[:120].hex()
    rows=[]
    for failure in range(1,count+1):
        code,calls,denied,live,before,after,out=observe(failure)
        assert (code,calls,denied,live)==(4,failure,1,0),(backend,failure,code,calls,denied,live)
        assert out==b"\xa5"*137,(backend,failure,"output changed")
        rows.append(dict(fail_at=failure,code=code,calls=calls,denied=denied,live=live,fd_count_before=before,fd_count_after=after))
    report=dict(result="PASS",owner_backend=backend,raw_backend="selfhost",native_callocs=count,failures=rows,
                native_artifact_sha256=sha(library.read_bytes()),build_receipt=receipt,
                source_sha256=sha((root/"allocation-observer.c").read_bytes()),
                observer_sha256=sha(observer.read_bytes()),request_sha256=sha(request),
                success_value=success,all_input_unchanged=True,all_failed_outputs_unchanged=True,
                descriptor_census="fcntl(F_GETFD) of 0..1023 before/after; fixture uses ordinary low descriptors",
                all_live_allocations_after=0,independent_agent_review=False)
    results.append(report)
    print(json.dumps({k:v for k,v in report.items() if k not in ("failures","build_receipt","success_value")},sort_keys=True),flush=True)
(root/"file-allocation-observations.json").write_text(json.dumps(results,indent=2,sort_keys=True)+"\n")
