"""Exact original real-child and parent-owned live HIA reducer diagnostic."""
import hashlib
import os
from pathlib import Path
import selectors
import subprocess
import tempfile
import time

import worker_owner_live_diagnostic as prior
from hia.tests import worker_attempt_transition_matrix as matrix

LEAF = Path(__file__).with_name("worker_live_attempt_overlay.rs")
CASES = tuple("tests::run_adapter_with_retry_" + suffix for suffix in (
    "stops_after_duplicate_terminal_receipt",
    "stops_after_nonce_rejected_terminal_receipt",
    "stops_after_slo_violation_terminal_receipt",
    "keeps_last_seen_tx_hash_after_retriable_exhaustion",
    "preserves_last_seen_tx_hash_before_slo_violation_terminal_stop",
    "preserves_last_seen_tx_hash_after_successful_retry",
    "prefers_latest_success_receipt_hash_over_prior_retry_hash",
))
COUNTS = (1, 1, 1, 3, 2, 2, 2)
INJECTED = "hia_worker_live_attempt_injected_original_control"
REQ = b"HIA_ATTEMPT_REQ "
OBS = b"HIA_ATTEMPT_OBS "
ERR = b"HIA_ATTEMPT_ORIGINAL_INJECTED_COLLECTION_ERR"

ENTRANCE = b"        if out.status.success() {\n"
NATIVE = b"""        #[cfg(test)]
        let hia_mode = std::env::var("TRNM_WORKER_ATTEMPT_MODE").unwrap_or_default();
        #[cfg(test)]
        let hia_frame = hia_attempt_frame(out.status.success(), rc, attempt, max_retries,
                                          backoff_ms, tx_hash.is_some(), last_tx_hash.is_some());
        #[cfg(test)]
        let hia_receipt = if tx_hash.is_some() { 2 } else { last_tx_hash.is_some() as u8 };
        #[cfg(test)]
        if hia_mode == "native" {
            let (action, receipt, delay) = hia_attempt_native(&hia_frame);
            hia_attempt_observe(&hia_mode, &hia_frame, action, receipt, delay);
            last_tx_hash = match receipt {
                0 => { assert!(tx_hash.is_none() && last_tx_hash.is_none()); None }
                1 => Some(last_tx_hash.expect("native selected prior receipt")),
                2 => Some(tx_hash.expect("native selected current receipt")),
                _ => unreachable!(),
            };
            last_rc = rc;
            match action {
                0 => return Ok(AdapterExecResult { ok: true, rc: RC_OK,
                    tx_hash: last_tx_hash, terminal: true }),
                1 => return Ok(AdapterExecResult { ok: false, rc,
                    tx_hash: last_tx_hash, terminal: true }),
                2 => { assert_eq!(attempt, max_retries); }
                3 => {
                    assert!(attempt < max_retries);
                    if delay != 0 { sleeper(Duration::from_millis(delay)); }
                }
                _ => unreachable!(),
            }
            continue;
        }
"""
MARKS = (
    (ENTRANCE, 0, "0"),
    (b"        if is_deterministic_rejection(rc) {\n", 1, "0"),
    (b"            let delay_ms = backoff_delay_ms(backoff_ms, attempt);\n", 3, "delay_ms"),
)
LOOP_CLOSE = b"        }\n    }\n\n    Ok(AdapterExecResult {\n"
END = b"        #[cfg(test)]\n        if attempt == max_retries {\n" + (
    b"            hia_attempt_observe(&hia_mode, &hia_frame, 2, hia_receipt, 0);\n        }\n"
)


def prepare(root, head):
    main, _, tests = prior.original.prepare(root, frozen_candidate_head=head)
    raw = main.encode()
    begin = raw.index(b"fn run_adapter_with_retry_inner")
    last = raw.index(b"\n#[cfg(test)]\nfn run_adapter_with_retry(", begin)
    original = raw[begin:last]
    edited = original
    inserts = []
    for anchor, action, delay in MARKS:
        addition = (b"            #[cfg(test)]\n            hia_attempt_observe(&hia_mode, &hia_frame, "
                    + f"{action}, hia_receipt, {delay});\n".encode())
        if edited.count(anchor) != 1:
            raise ValueError("exact original transition branch changed")
        edited = edited.replace(anchor, anchor+addition)
        inserts.append(addition)
    if edited.count(LOOP_CLOSE) != 1:
        raise ValueError("exact original transaction loop tail changed")
    edited = edited.replace(LOOP_CLOSE, b"        }\n"+END+LOOP_CLOSE[10:])
    edited = edited.replace(ENTRANCE,NATIVE+ENTRANCE)
    check = edited
    for addition in (NATIVE, *inserts, END):
        if check.count(addition) != 1:
            raise ValueError("unexpected original overlay splice")
        check = check.replace(addition,b"")
    if check != original:
        raise ValueError("frozen original transition logic changed")
    source = raw[:begin] + edited + raw[last:] + LEAF.read_bytes()
    (root / prior.original.MAIN).write_bytes(source)
    return source,tests


def argv(binary,case):
    if case not in (*CASES, INJECTED):
        raise ValueError("not an exact Worker reducer fixture")
    return [binary,"--exact",case,"--nocapture","--test-threads=1"]


def env(mode):
    return {**os.environ,"TRNM_WORKER_ATTEMPT_MODE":mode}


def line_record(line, marker, case):
    left, found, right = line.partition(marker)
    if not found:
        return None
    if left not in (b"",f"test {case} ... ".encode()):
        raise ValueError("unmatched known Worker receipt")
    return right


def captured(binary,root,case,count):
    old = subprocess.run(argv(binary,case),cwd=root,env=env("capture"),stdin=subprocess.DEVNULL,
                         capture_output=True,timeout=20)
    if (old.returncode or old.stderr or len(old.stdout)>65536
            or b"running 1 test\n" not in old.stdout or b"1 passed; 0 failed" not in old.stdout
            or old.stdout.count(ERR)!=int(case==INJECTED) or REQ in old.stdout):
        raise ValueError((old.stdout+old.stderr)[-3000:].decode(errors="replace"))
    values = [line_record(line, OBS, case) for line in old.stdout.splitlines()]
    rows = [tuple(bytes.fromhex(x.decode()) for x in val.split(b":")) for val in values if val is not None]
    if len(rows)!=count or any((len(f),len(o))!=(23,10) for f,o in rows):
        raise ValueError("wrong original transition count or framing")
    return rows


def result(native,frame,timeout):
    call = native.call("f0",(frame,matrix.OUT,matrix.SCRATCH),timeout=timeout).require_returned()
    raw,out,scratch = call.arguments
    if (call.value!=0 or raw!=frame or out[10:]!=matrix.OUT[10:] or scratch!=matrix.SCRATCH):
        raise ValueError("invalid native Worker decision result")
    return out[:10]


def live(binary,root,case,rows,native):
    end = time.monotonic()+30
    sent, seen, tail = [], [], b""
    log = bytearray()
    def remaining():
        left=end-time.monotonic()
        if left<=0: raise TimeoutError("Worker reducer fixture expired")
        return left
    with subprocess.Popen(argv(binary,case),cwd=root,env=env("native"),
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as child:
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(child.stdout,selectors.EVENT_READ,False)
                sel.register(child.stderr,selectors.EVENT_READ,True)
                os.set_blocking(child.stdin.fileno(),False)
                extent=0
                while sel.get_map():
                    events=sel.select(remaining())
                    if not events: raise TimeoutError("Worker reducer output expired")
                    for key,_ in events:
                        block=os.read(key.fd,4096)
                        if not block:
                            sel.unregister(key.fileobj)
                            continue
                        if key.data: raise ValueError(f"unexpected Worker stderr: {block[:400]!r}")
                        extent+=len(block)
                        if extent>65536: raise ValueError("Worker reducer fixture output exceeded")
                        lines=(tail+block).split(b"\n")
                        tail=lines.pop()
                        if len(tail)>512: raise ValueError("Worker reducer record exceeded")
                        for line in lines:
                            req=line_record(line,REQ,case)
                            obs=line_record(line,OBS,case)
                            if req is not None:
                                n=len(sent)
                                seq,digest,text=req.split(b":")
                                frame=bytes.fromhex(text.decode())
                                if (n>=len(rows) or n!=len(seen) or seq!=str(n).encode()
                                        or len(frame)!=23 or frame.hex().encode()!=text
                                        or hashlib.sha256(frame).hexdigest().encode()!=digest
                                        or frame!=rows[n][0]):
                                    raise ValueError("Worker request not exact live bounded attempt")
                                decision=result(native,frame,min(3,remaining()))
                                remaining()
                                reply=b":".join((seq,digest,decision.hex().encode()))+b"\n"
                                # One outstanding <110-byte response; a full pipe is a broken peer.
                                if os.write(child.stdin.fileno(),reply)!=len(reply):
                                    raise ValueError("short Worker reducer response")
                                sent.append((frame,decision))
                            elif obs is not None:
                                seen.append(obs)
                                if len(seen)!=len(sent): raise ValueError("unexpected Worker reducer consumption")
                            else:
                                log.extend(line+b"\n")
            exact = [f"{frame.hex()}:{out.hex()}".encode() for frame,out in rows]
            if (child.wait(timeout=remaining()) or tail or seen!=exact or sent!=rows
                    or log.count(ERR)!=int(case==INJECTED) or b"running 1 test\n" not in log
                    or b"1 passed; 0 failed" not in log):
                raise ValueError(f"Worker reducer output not exact original: {log[-1000:]!r}")
        finally:
            child.stdin.close()
            if child.poll() is None:
                try: child.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
    return hashlib.sha256(b"".join(frame+out for frame,out in sent)).hexdigest()


def run(binary,root,report,*,only_injected=False):
    cases=(INJECTED,) if only_injected else (INJECTED,*CASES)
    counts=(3,) if only_injected else (3,*COUNTS)
    old=[captured(binary,root,case,count) for case,count in zip(cases,counts,strict=True)]
    for stock in ("direct","selfhost"):
        with prior.NativeModule(matrix.SOURCE,byte_exports=("f0",),backend=stock) as native:
            report.write(f"{stock}_image_sha256={native.artifact_sha256}\n")
            for case,count,rows in zip(cases,counts,old,strict=True):
                digest=live(binary,root,case,rows,native)
                stage="INJECTED" if case==INJECTED else "REAL_CHILD"
                report.write(f"{stage} {stock} {case} decisions={count} sha256={digest}\n")


def main():
    path=Path(os.environ["WORKER_LIVE_ATTEMPT_REPORT"])
    head=os.environ["EXPECTED_WORKER_HEAD"]
    verdict="NOT_QUALIFIED"
    with path.open("w",encoding="utf-8") as report:
        report.write(f"head={head} run={os.environ.get('GITHUB_RUN_ID','local')} "
                     f"attempt={os.environ.get('GITHUB_RUN_ATTEMPT','local')}\n")
        try:
            exact=prior.phase1.source(head)
            report.write(f"tree={exact[0]} lock/main/collector/fixtures_sha256={exact[1]}\n")
            prior.phase1.self_children()
            report.write("own_procfs_children=present\n")
            with tempfile.TemporaryDirectory(prefix="worker-live-attempt-") as tmp:
                root=Path(tmp)
                edited,tests=prepare(root,head)
                report.write("frozen_original_source_binding=" + (root/"frozen-worker-binding.json").read_text().strip() + "\n")
                binary=prior.original.compile_worker(root)
                sha=hashlib.sha256(binary.read_bytes()).hexdigest()
                report.write(f"overlay_binary_sha256={sha}\n")
                run(binary,root,report)
                if ((root/prior.original.MAIN).read_bytes(),(root/prior.original.TESTS).read_bytes())!=(edited,tests):
                    raise ValueError("original fixture bytes changed")
                if hashlib.sha256(binary.read_bytes()).hexdigest()!=sha or prior.phase1.source(head)!=exact:
                    raise ValueError("exact original corpus or binary changed")
            verdict="LIVE_TRANSACTION_REDUCER_PASS"
        except (AssertionError,OSError,ValueError,RuntimeError,prior.phase1.NotQualified,subprocess.SubprocessError) as exc:
            report.write(f"DIAGNOSTIC {type(exc).__name__}: {str(exc)[:3000]}\n")
        finally:
            report.write(f"RESULT {verdict}\n")
    print(verdict)
    return int(verdict!="LIVE_TRANSACTION_REDUCER_PASS")


if __name__=="__main__":
    raise SystemExit(main())
