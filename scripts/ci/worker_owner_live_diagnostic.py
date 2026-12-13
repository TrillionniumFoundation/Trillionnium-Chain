"""Replay proven stock verdicts in the actual original owned-child retry loop."""
import hashlib
import os
from pathlib import Path
import re
import sys
import subprocess
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from hia.tests import worker_adapter_tx_receipt_probe as original
from hia.tests.native_support import NativeModule
from scripts.ci import worker_original_owner_diagnostic as phase1

SITE = b"        let tx_hash = parse_tx_hash(&stdout).or_else(|| parse_tx_hash(&stderr));"
PATCH = b"""        #[cfg(not(test))]
""" + SITE + b"""
        #[cfg(test)]
        let tx_hash = hia_test_worker_pick("O", &stdout)
            .or_else(|| hia_test_worker_pick("E", &stderr));"""
LEAF = Path(__file__).with_name("worker_owner_live_overlay.rs")
SEQUENCES = (
    (("O", ""), ("E", "abcd1234"), ("O", "cafe1234")),
    (("O", ""), ("E", "abcd1234"), ("O", ""), ("E", "")),
    (("O", ""), ("E", "abcd1234"), ("O", ""), ("E", "beef5678")),
)
BOUNDARY = "hia_worker_live_lossy_boundary_control"
BOUNDARY_SHAPE = (("O", 8192, "abcd1234"), ("O", 8193, "abcd1234"),
                  ("O", 8193, ""), ("E", 18, "beef5678"))
OUT, SCRATCH = b"\xa5" * 137, b"\xc7" * 36224


def overlay(directory, head):
    # Reuse the archived, exact pinned Rust manifest and original bytes; remove
    # the earlier parser-observer overlay, keeping only the local live callsite.
    main, _, tests = original.prepare(directory, frozen_candidate_head=head)
    main = main.encode()
    leaf = LEAF.read_bytes()
    if main.count(SITE) != 1:
        raise ValueError("exact live Worker callsite is absent")
    edited = main.replace(SITE, PATCH) + leaf
    if edited.removesuffix(leaf).replace(PATCH, SITE) != main:
        raise ValueError("unexpected scoped Worker source difference")
    (directory / original.MAIN).write_bytes(edited)
    return edited, tests


def invoke(binary, root, name, mode, payload=b""):
    result = subprocess.run(
        [binary, "--exact", name, "--nocapture", "--test-threads=1"],
        input=payload, cwd=root, env={**os.environ, "TRNM_WORKER_LIVE_TEST": mode},
        capture_output=True, timeout=20,
    )
    if (result.returncode or result.stderr or len(result.stdout) > 256 * 1024
            or b"running 1 test" not in result.stdout or b"1 passed; 0 failed" not in result.stdout):
        raise ValueError((result.stdout + result.stderr)[-3000:].decode(errors="replace"))
    rows = []
    for line in result.stdout.decode("ascii").splitlines():
        if "HIA_WORKER_LIVE " not in line:
            continue
        tag, length, digest, raw, receipt = line.split("HIA_WORKER_LIVE ", 1)[1].split(":")
        size = int(length)
        raw = bytes.fromhex(raw)
        if (tag not in ("O", "E") or size < 0 or size <= 8192 and
                (size != len(raw) or digest != hashlib.sha256(raw).hexdigest())
                or size > 8192 and raw or not re.fullmatch("[0-9a-f]{64}", digest)
                or receipt and not re.fullmatch("[0-9a-f]{8,128}", receipt)):
            raise ValueError("invalid original Worker capture")
        rows.append((tag, size, digest, raw, receipt))
    return rows


def verdicts(native, rows):
    bounded = [row for row in rows if row[1] <= 8192]
    specs = [("f0", (row[3], OUT, SCRATCH)) for row in bounded]
    frames = []
    for row, result in zip(bounded, native.call_many(specs, timeout=40), strict=True):
        tag, _, _, raw, old = row
        result.require_returned()
        output = result.arguments[1]
        count = int.from_bytes(output[:2], "little") if result.value == 0 else 0
        if not (result.value == 1 and output == OUT or result.value == 0 and
                8 <= count <= 128 and output[2+count:] == OUT[2+count:] and
                re.fullmatch(b"[0-9a-f]{8,128}", output[2:2+count])):
            raise ValueError("invalid stock verdict/output")
        value = output[2:2+count].decode("ascii")
        if result.arguments[0] != raw or value != old:
            raise ValueError("actual stock differs from frozen Worker parser")
        frames.append(f"{tag}:{raw.hex()}:{value}\n".encode("ascii"))
    return b"".join(frames)


def verify_boundary(binary, root, report):
    rows = invoke(binary, root, BOUNDARY, "capture")
    if tuple((tag, size, receipt) for tag, size, _, _, receipt in rows) != BOUNDARY_SHAPE:
        raise ValueError("wrong post-lossy boundary and original fallback record")
    for stock in ("direct", "selfhost"):
        with NativeModule(original.SOURCE, byte_exports=("f0",), backend=stock) as native:
            payload = verdicts(native, rows)
            consumed = invoke(binary, root, BOUNDARY, "replay", payload)
            if consumed != rows or len(payload.splitlines()) != 2:
                raise ValueError("only two in-domain lossiness frames may enter the stock")
            report.write(f"{stock} injected_output_only post_lossy=8192,8193,8193,18 "
                         f"native_frames=2 frames_sha256={hashlib.sha256(payload).hexdigest()}\n")


def main():
    path = Path(os.environ["WORKER_LIVE_REPORT"])
    head = os.environ["EXPECTED_WORKER_HEAD"]
    verdict = "NOT_QUALIFIED"
    with path.open("w", encoding="utf-8") as report:
        report.write(f"head={head} run={os.environ.get('GITHUB_RUN_ID','local')} "
                     f"attempt={os.environ.get('GITHUB_RUN_ATTEMPT','local')}\n")
        try:
            exact = phase1.source(head)
            report.write(f"tree={exact[0]} lock/main/collector/fixtures_sha256={exact[1]}\n")
            phase1.self_children()
            report.write("own_procfs_children=present\n")
            with tempfile.TemporaryDirectory(prefix="worker-live-overlay-") as tmp:
                root = Path(tmp)
                edited, tests = overlay(root, head)
                report.write("frozen_original_source_binding=" + (root/"frozen-worker-binding.json").read_text().strip() + "\n")
                binary = original.compile_worker(root)
                digest = hashlib.sha256(binary.read_bytes()).hexdigest()
                report.write(f"overlay_binary_sha256={digest}\n")
                verify_boundary(binary, root, report)
                capture = [invoke(binary, root, case, "capture") for case in phase1.TESTS]
                for rows, expected in zip(capture, SEQUENCES, strict=True):
                    if tuple((row[0], row[4]) for row in rows) != expected:
                        raise ValueError("wrong real child parse order or verdict")
                    if any(row[1] > 8192 for row in rows):
                        raise ValueError("unexpected out-of-domain three-fixture capture")
                for stock in ("direct", "selfhost"):
                    with NativeModule(original.SOURCE, byte_exports=("f0",), backend=stock) as native:
                        report.write(f"{stock}_image_sha256={native.artifact_sha256}\n")
                        for case, rows in zip(phase1.TESTS, capture, strict=True):
                            payload = verdicts(native, rows)
                            consumed = invoke(binary, root, case, "replay", payload)
                            if consumed != rows or len(payload.splitlines()) != len(consumed):
                                raise ValueError("real native verdict replay differs or did not consume all frames")
                            report.write(f"{stock} {case} captures={len(consumed)} "
                                         f"frames_sha256={hashlib.sha256(payload).hexdigest()}\n")
                if ((root / original.MAIN).read_bytes(), (root / original.TESTS).read_bytes()) != (edited, tests):
                    raise ValueError("disposable original bytes changed")
                if hashlib.sha256(binary.read_bytes()).hexdigest() != digest or phase1.source(head) != exact:
                    raise ValueError("overlay executable or original repository changed")
            verdict = "LIVE_FIXTURE_REPLAY_PASS"
        except (AssertionError, OSError, ValueError, RuntimeError, phase1.NotQualified, subprocess.SubprocessError) as exc:
            report.write(f"DIAGNOSTIC {type(exc).__name__}: {str(exc)[:3000]}\n")
        finally:
            report.write(f"RESULT {verdict}\n")
    print(verdict)
    return int(verdict != "LIVE_FIXTURE_REPLAY_PASS")


if __name__ == "__main__":
    raise SystemExit(main())
