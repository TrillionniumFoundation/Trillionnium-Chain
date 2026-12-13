"""Opt-in hosted differential for the nonauthoritative normal Worker seam."""
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import worker_live_composed_flush_diagnostic as hosted
from hia.tests import worker_flush_production_candidate as normal

original_owner=hosted.original_owner
frozen=hosted.frozen
composed=hosted.composed
BRIDGE=ROOT/"hia/tests/rust_worker_flush_live_shadow_bridge.rs"
EXPECTED=[b"HIA_WORKER_SHADOW 109 equal",b"HIA_WORKER_SHADOW 110 equal"]
CALL=b"""        let result=process_submission_record(&rec,&ingress,true,true,&adapter,0,0,1000,
            &ack,&event,&progress,"fixed-composed-run",||7,&mut accepted).unwrap();"""
SHADOW=b"""        assert!(real, "normal candidate shadow is hosted-owned-child only");
        let (result,comparison)=worker_flush_verdict_shadow::scoped(hia_live_shadow_observe,||
            process_submission_record(&rec,&ingress,true,true,&adapter,0,0,1000,
            &ack,&event,&progress,"fixed-composed-run",||7,&mut accepted));
        assert_eq!(comparison,Some(worker_flush_verdict_shadow::Receipt::Equal));
        println!("HIA_WORKER_SHADOW {task} equal");
        let result=result.unwrap();"""


def digest(data):
    return sha256(data).hexdigest()


def binding(head):
    exact=hosted.binding(head)
    for path in (hosted.CHILD,composed.RUST,composed.INGRESS_RUST,composed.CAS_RUST,
                 composed.SOURCE,composed.INGRESS,composed.CAS,composed.VERDICT):
        original=original_owner.git("rev-parse",f"{normal.FROZEN}:{path.relative_to(ROOT)}")
        current=original_owner.git("rev-parse",f"{head}:{path.relative_to(ROOT)}")
        if current!=original:
            raise ValueError("exact #416 child/fixture or native source changed")
    return exact, tuple(digest(p.read_bytes()) for p in
                        (Path(__file__),BRIDGE,Path(normal.__file__),normal.LEAF))


def scope(raw):
    first=raw.index(b"fn classify_flush_ack(")
    last=raw.index(b"\n#[cfg(test)]\nmod tests",first)
    return first,last


def install_candidate(root,original):
    """Both originals remain immutable; change only the candidate overlay."""
    candidate=normal.candidate(original)
    first,last=scope(candidate)
    native_normal=candidate[first:last]
    path=root/composed.ACTUAL
    base=path.read_bytes()
    a,b=scope(base)
    replacement=base[:a]+native_normal+base[b:]
    if replacement.replace(native_normal,base[a:b],1)!=base:
        raise ValueError("candidate normal classifier inverse differs")
    if (replacement.count(CALL)!=1 or SHADOW in replacement
            or replacement[:a]!=base[:a] or replacement.count(b"persisted_ack_hashes_for_task(ack_log,")!=2):
        raise ValueError("exact original child caller and snapshot sites differ")
    suffix=b"\n"+normal.LEAF.read_bytes()+b"\n"+BRIDGE.read_bytes()
    final=replacement.replace(CALL,SHADOW,1)+suffix
    if final.removesuffix(suffix).replace(SHADOW,CALL,1)!=replacement:
        raise ValueError("candidate fixture bridge inverse differs")
    path.write_bytes(final)


def prepared(root,is_candidate,original,head):
    frozen.prepare(root,ack_spans=True,frozen_candidate_head=head)
    if is_candidate:
        install_candidate(root,original)
    child=root/"worker-owned-flush-fixture.py"
    with child.open("xb") as out:
        out.write(hosted.CHILD.read_bytes())
    child.chmod(0o400)
    inputs=(root/frozen.MAIN,root/frozen.TESTS,root/composed.ACTUAL,
            root/composed.CAS_JOURNAL,child)
    pins=tuple(digest(p.read_bytes()) for p in inputs)
    binary=frozen.compile_worker(root)
    return binary,inputs,pins,digest(binary.read_bytes())


def stable(binary,inputs,pins,pin):
    if digest(binary.read_bytes())!=pin or tuple(digest(p.read_bytes()) for p in inputs)!=pins:
        raise ValueError("locked original/candidate test bytes changed")


def main():
    report_path=Path(os.environ["WORKER_LIVE_FLUSH_SHADOW_REPORT"])
    result="NOT_QUALIFIED"
    with report_path.open("w",encoding="utf-8") as report:
        try:
            head=os.environ["EXPECTED_WORKER_HEAD"]
            run=os.environ.get("GITHUB_RUN_ID","")
            attempt=os.environ.get("GITHUB_RUN_ATTEMPT","")
            report.write(f"head={head} run={run} attempt={attempt}\n")
            if (os.environ.get("GITHUB_ACTIONS")!="true" or not run.isdecimal()
                    or not attempt.isdecimal()
                    or (platform.system(),platform.machine())!=("Linux","x86_64")):
                raise original_owner.NotQualified("requires the existing authorized Linux x64 hosted lane")
            if any(os.environ.get(k) for k in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH")):
                raise original_owner.NotQualified("dynamic loader override present")
            bound=binding(head)
            original_owner.self_children()
            old_original=normal.run(["git","-C",ROOT,"show",f"{normal.FROZEN}:{composed.ACTUAL}"]).stdout
            if digest(old_original)!=normal.ORIGINAL_FLUSH:
                raise ValueError("wrong immutable frozen classifier")
            report.write(f"exact_bound_sources={bound!r}\nown_procfs_children=present\n")
            with tempfile.TemporaryDirectory(prefix="worker-shadow-baseline-") as d:
                root=Path(d)
                old,inputs,pins,old_hash=prepared(root,False,old_original,head)
                report.write("frozen_original_source_binding=" + (root/"frozen-worker-binding.json").read_text().strip() + "\n")
                rows,frames,details=composed.capture(old,root,compose=True,owned_child=True)
                stable(old,inputs,pins,old_hash)
                report.write(f"old_binary={old_hash} original_commit=2 original_reveal=2\n")
            with tempfile.TemporaryDirectory(prefix="worker-shadow-candidate-") as d:
                root=Path(d)
                new,inputs,pins,new_hash=prepared(root,True,old_original,head)
                report.write("frozen_original_source_binding=" + (root/"frozen-worker-binding.json").read_text().strip() + "\n")
                if old_hash==new_hash:
                    raise ValueError("candidate did not build a distinct binary")
                report.write(f"normal_candidate_binary={new_hash}\n")
                receipts=[]
                for stock in ("direct","selfhost"):
                    with ExitStack() as modules:
                        def image(source):
                            return modules.enter_context(hosted.NativeModule(source,backend=stock,byte_exports=("f0",)))
                        v,p,i,h=map(image,(composed.VERDICT,composed.SOURCE,composed.INGRESS,composed.CAS))
                        trace=composed.drive(new,root,rows,frames,details,i,cas_native=h,
                                             compose_modules=(v,p),owned_child=True,shadow_receipts=EXPECTED)
                        receipts.append(trace)
                        report.write(f"stock={stock} original_commit=2 original_reveal=2 "
                                     f"live_calls=14 shadow_equal=2 shadow_authority=none "
                                     f"cold_composed_trace_sha256={trace} verdict_image={v.artifact_sha256}\n")
                stable(new,inputs,pins,new_hash)
                if len(set(receipts))!=1 or binding(head)!=bound:
                    raise ValueError("frozen owner bytes or dual-stock evidence drifted")
            result="LIVE_OWNED_NORMAL_FLUSH_SHADOW_PASS"
        except (AssertionError,OSError,ValueError,RuntimeError,original_owner.NotQualified,
                subprocess.SubprocessError) as error:
            report.write(f"DIAGNOSTIC {type(error).__name__}: {str(error)[:3000]}\n")
        finally:
            report.write(f"RESULT {result}\n")
    print(result)
    return int(result!="LIVE_OWNED_NORMAL_FLUSH_SHADOW_PASS")


if __name__=="__main__":
    raise SystemExit(main())
