"""Optional diagnostic: feed actual Worker post-collection text to both HIA stocks."""
import hashlib
import os
from pathlib import Path
import re
import selectors
import subprocess
import tempfile
import time

import worker_owner_live_diagnostic as prior

MARK = b"HIA_WORKER_REQUEST "
OBSERVED = b"HIA_WORKER_LIVE "
MAX_RECORD = 17000
MAX_OUTPUT = 256 * 1024
FIXTURE_BUDGET = 30


def bounded_response(native, raw, remaining):
    result = native.call("f0", (raw, prior.OUT, prior.SCRATCH),
                         timeout=min(3, remaining)).require_returned()
    if result.arguments[0] != raw:
        raise ValueError("stock changed post-lossy input")
    output = result.arguments[1]
    if result.value == 1 and output == prior.OUT:
        return b""
    size = int.from_bytes(output[:2], "little")
    if (result.value != 0 or not 8 <= size <= 128
            or output[2+size:] != prior.OUT[2+size:]
            or not re.fullmatch(b"[0-9a-f]{8,128}", output[2:2+size])):
        raise ValueError("stock verdict failed bounded ABI")
    return output[2:2+size]


def fixture_argv(binary, name):
    if name not in (*prior.phase1.TESTS, prior.BOUNDARY):
        raise ValueError("not a fixed original Worker fixture")
    return [binary, "--exact", name, "--nocapture", "--test-threads=1"]


def run_fixture(binary, root, case, native, captured):
    terminal = time.monotonic() + FIXTURE_BUDGET
    bounded = [r for r in captured if r[1] <= 8192]
    requests, observed, pending = [], [], b""
    diagnostics = bytearray()
    memory = {"stdout": bytearray(), "stderr": bytearray()}
    total = 0

    def remaining():
        seconds = terminal - time.monotonic()
        if seconds <= 0:
            raise TimeoutError("Worker native fixture exceeded outer deadline")
        return seconds

    with selectors.DefaultSelector() as pipes, subprocess.Popen(
        fixture_argv(binary, case), cwd=root,
        env={**os.environ, "TRNM_WORKER_LIVE_TEST": "lockstep"},
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ) as worker:
        try:
            for name in memory:
                stream = getattr(worker, name)
                os.set_blocking(stream.fileno(), False)
                pipes.register(stream, selectors.EVENT_READ, name)
            os.set_blocking(worker.stdin.fileno(), False)
            while pipes.get_map():
                events = pipes.select(remaining())
                if not events:
                    raise TimeoutError("Worker native fixture pipe expired")
                for key, _ in events:
                    name = key.data
                    if name == "stdin":
                        try:
                            pending = pending[os.write(key.fd, pending):]
                        except BlockingIOError:
                            continue
                        if not pending:
                            pipes.unregister(key.fileobj)
                        continue

                    try:
                        data = os.read(key.fd, 4096)
                    except BlockingIOError:
                        continue
                    if not data:
                        if memory[name]:
                            raise ValueError("trailing incomplete Worker output record")
                        pipes.unregister(key.fileobj)
                        continue

                    total += len(data)
                    if total > MAX_OUTPUT:
                        raise ValueError("Worker fixture output extent exceeded")
                    memory[name].extend(data)
                    while b"\n" in memory[name]:
                        line, extra = bytes(memory[name]).split(b"\n", 1)
                        memory[name][:] = extra
                        if len(line) > MAX_RECORD:
                            raise ValueError("Worker fixture record extent exceeded")
                        if name == "stderr":
                            raise ValueError(f"unexpected Worker stderr: {line[:256]!r}")
                        before, marker, record = line.partition(MARK)
                        if marker:
                            if (before not in (b"", f"test {case} ... ".encode())
                                    or pending or len(requests) >= len(bounded)):
                                raise ValueError("unexpected or overlapping Worker request")
                            seq, tag, size, digest, field = record.split(b":")
                            expected = bounded[len(requests)]
                            raw = bytes.fromhex(field.decode("ascii"))
                            if (seq != str(len(requests)).encode()
                                    or tag != expected[0].encode()
                                    or size != str(len(raw)).encode()
                                    or len(raw) > 8192 or field != raw.hex().encode()
                                    or hashlib.sha256(raw).hexdigest().encode() != digest
                                    or expected[1:4] != (len(raw), digest.decode(), raw)):
                                raise ValueError("Worker native request body or sequence mismatch")
                            raw.decode("utf-8", errors="strict")
                            # Compute only now, from this received runtime request, in the
                            # parent-owned native fixture child. Do not use the old result.
                            value = bounded_response(native, raw, remaining())
                            remaining()
                            requests.append((tag, raw, value))
                            pending = b":".join((seq, tag, digest, value)) + b"\n"
                            pipes.register(worker.stdin, selectors.EVENT_WRITE, "stdin")
                        elif OBSERVED in line:
                            before, _, record = line.partition(OBSERVED)
                            if before not in (b"", f"test {case} ... ".encode()):
                                raise ValueError("unexpected Worker observation preamble")
                            observed.append(record)
                            if len(observed) > len(captured):
                                raise ValueError("extra Worker observation")
                        else:
                            diagnostics.extend(line + b"\n")
                    if len(memory[name]) > MAX_RECORD:
                        raise ValueError("Worker fixture incomplete record extent exceeded")

            expected_observed = [
                f"{tag}:{n}:{d}:{raw.hex()}:{value}".encode()
                for tag, n, d, raw, value in captured
            ]
            if (worker.wait(timeout=remaining()) or pending or observed != expected_observed
                    or requests != [(tag.encode(), raw, value.encode()) for tag, _, _, raw, value in bounded]
                    or b"running 1 test\n" not in diagnostics
                    or b"1 passed; 0 failed" not in diagnostics):
                raise ValueError(f"real Worker terminal output differed: {diagnostics[-1000:]!r}")
        finally:
            # EOF releases a blocked test-only receiver; let original adapter
            # cleanup/its unmodified 10s command budget finish if still running.
            # No access to unrelated or independently-owned process groups.
            worker.stdin.close()
            if worker.poll() is None:
                try:
                    worker.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    worker.kill()
                    worker.wait()
    return len(requests), hashlib.sha256(b"".join(
        b":".join((tag, raw.hex().encode(), value)) + b"\n"
        for tag, raw, value in requests
    )).hexdigest()


def control(binary, root, native):
    rows = prior.invoke(binary, root, prior.BOUNDARY, "capture")
    if tuple((tag, size, receipt) for tag, size, _, _, receipt in rows) != prior.BOUNDARY_SHAPE:
        raise ValueError("original post-lossy boundary differing")
    count, digest = run_fixture(binary, root, prior.BOUNDARY, native, rows)
    if count != 2:
        raise ValueError("wrong injected boundary native request count")
    return digest


def main():
    head = os.environ["EXPECTED_WORKER_HEAD"]
    path = Path(os.environ["WORKER_LOCKSTEP_REPORT"])
    verdict = "NOT_QUALIFIED"
    with path.open("w", encoding="utf-8") as report:
        report.write(f"head={head} run={os.environ.get('GITHUB_RUN_ID','local')} "
                     f"attempt={os.environ.get('GITHUB_RUN_ATTEMPT','local')}\n")
        try:
            exact = prior.phase1.source(head)
            report.write(f"tree={exact[0]} lock/main/collector/fixtures_sha256={exact[1]}\n")
            prior.phase1.self_children()
            report.write("own_procfs_children=present\n")
            with tempfile.TemporaryDirectory(prefix="worker-native-lockstep-") as temp:
                root = Path(temp)
                edited, tests = prior.overlay(root, head)
                report.write("frozen_original_source_binding=" + (root/"frozen-worker-binding.json").read_text().strip() + "\n")
                binary = prior.original.compile_worker(root)
                binary_sha = hashlib.sha256(binary.read_bytes()).hexdigest()
                report.write(f"overlay_binary_sha256={binary_sha}\n")
                cases = prior.phase1.TESTS
                captured = [prior.invoke(binary, root, case, "capture") for case in cases]
                for rows, expected in zip(captured, prior.SEQUENCES, strict=True):
                    if (tuple((row[0], row[4]) for row in rows) != expected
                            or any(row[1] > 8192 for row in rows)):
                        raise ValueError("wrong original live parse envelope")
                for stock in ("direct", "selfhost"):
                    with prior.NativeModule(prior.original.SOURCE, byte_exports=("f0",), backend=stock) as native:
                        report.write(f"{stock}_image_sha256={native.artifact_sha256}\n")
                        digest = control(binary, root, native)
                        report.write(f"{stock} injected_output_only live_calls=2 frames_sha256={digest}\n")
                        for case, rows in zip(cases, captured, strict=True):
                            count, digest = run_fixture(binary, root, case, native, rows)
                            report.write(f"{stock} {case} live_calls={count} frames_sha256={digest}\n")
                if (((root / prior.original.MAIN).read_bytes(), (root / prior.original.TESTS).read_bytes())
                        != (edited, tests) or hashlib.sha256(binary.read_bytes()).hexdigest() != binary_sha
                        or prior.phase1.source(head) != exact):
                    raise ValueError("original inputs or overlay changed")
            verdict = "LIVE_NATIVE_CALL_PASS"
        except (AssertionError, OSError, ValueError, RuntimeError, prior.phase1.NotQualified,
                subprocess.SubprocessError) as exc:
            report.write(f"DIAGNOSTIC {type(exc).__name__}: {str(exc)[:3000]}\n")
        finally:
            report.write(f"RESULT {verdict}\n")
    print(verdict)
    return int(verdict != "LIVE_NATIVE_CALL_PASS")


if __name__ == "__main__":
    raise SystemExit(main())
