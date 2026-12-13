"""Opt-in hosted only; the actual frozen original collector must succeed."""
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import worker_original_owner_diagnostic as original_owner
from hia.tests import worker_ack_publish_receipt as composed
from hia.tests import worker_adapter_tx_receipt_probe as frozen
from hia.tests.native_support import NativeModule

CHILD = Path(__file__).with_name("worker_owned_flush_fixture.py")
SOURCE_PATHS = (Path(__file__), CHILD, Path(composed.__file__), composed.RUST,
                composed.INGRESS_RUST, composed.CAS_RUST, composed.SOURCE,
                composed.INGRESS, composed.CAS, composed.VERDICT,
                ROOT / "hia/toolchain.lock.json")


def binding(head):
    core = original_owner.source(head)
    digest = tuple((str(p.relative_to(ROOT)), sha256(p.read_bytes()).hexdigest())
                   for p in SOURCE_PATHS)
    return core, digest


def main():
    out = Path(os.environ["WORKER_LIVE_COMPOSED_FLUSH_REPORT"])
    verdict = "NOT_QUALIFIED"
    with out.open("w", encoding="utf-8") as report:
        try:
            head = os.environ["EXPECTED_WORKER_HEAD"]
            run = os.environ.get("GITHUB_RUN_ID", "")
            attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
            report.write(f"head={head} run={run} attempt={attempt}\n")
            if (os.environ.get("GITHUB_ACTIONS") != "true" or not run.isdecimal()
                    or not attempt.isdecimal()
                    or (platform.system(),platform.machine()) != ("Linux","x86_64")):
                raise original_owner.NotQualified("requires exact hosted Linux x64 lane")
            if any(os.environ.get(k) for k in ("LD_PRELOAD","LD_AUDIT","LD_LIBRARY_PATH")):
                raise original_owner.NotQualified("dynamic loader override present")
            bound = binding(head)
            original_owner.self_children()  # No alternative /proc or runner path.
            report.write(f"exact_original_and_test_sources={bound!r}\nown_procfs_children=present\n")
            with tempfile.TemporaryDirectory(prefix="worker-live-composed-flush-") as tmp:
                root = Path(tmp)
                frozen.prepare(root, ack_spans=True, frozen_candidate_head=head)
                report.write("frozen_original_source_binding=" + (root/"frozen-worker-binding.json").read_text().strip() + "\n")
                path = root / "worker-owned-flush-fixture.py"
                raw = CHILD.read_bytes()
                with path.open("xb") as f:
                    f.write(raw)
                path.chmod(0o400)
                paths = (root/frozen.MAIN, root/frozen.TESTS, root/composed.ACTUAL,
                         root/composed.CAS_JOURNAL, path)
                before = tuple(sha256(p.read_bytes()).hexdigest() for p in paths)
                binary = frozen.compile_worker(root)
                binary_hash = sha256(binary.read_bytes()).hexdigest()
                report.write(f"binary_sha256={binary_hash} fixed_fixture_sha256={sha256(raw).hexdigest()}\n")
                rows,inputs,details = composed.capture(binary,root,compose=True,owned_child=True)
                evidence = {}
                for stock in ("direct","selfhost"):
                    with ExitStack() as modules:
                        def image(source):
                            return modules.enter_context(NativeModule(source,backend=stock,byte_exports=("f0",)))
                        v,p,i,h = map(image,(composed.VERDICT,composed.SOURCE,composed.INGRESS,composed.CAS))
                        trace=composed.drive(binary,root,rows,inputs,details,i,cas_native=h,
                                             compose_modules=(v,p),owned_child=True)
                        evidence[stock]=trace
                        report.write(f"stock={stock} owned_flushes=2 original_commit=2 original_reveal=2 "
                                     f"live_hia_calls=14 trace_sha256={trace} image_sha256="
                                     f"{','.join(m.artifact_sha256 for m in (v,p,i,h))}\n")
                if (len(set(evidence.values()))!=1 or binding(head)!=bound
                        or before!=tuple(sha256(p.read_bytes()).hexdigest() for p in paths)
                        or sha256(binary.read_bytes()).hexdigest()!=binary_hash):
                    raise ValueError("original exact test inputs or dual-stock evidence changed")
            verdict = "LIVE_OWNED_COMPOSED_FLUSH_PASS"
        except (AssertionError, OSError, ValueError, RuntimeError, original_owner.NotQualified,
                subprocess.SubprocessError) as error:
            report.write(f"DIAGNOSTIC {type(error).__name__}: {str(error)[:3000]}\n")
        finally:
            report.write(f"RESULT {verdict}\n")
    print(verdict)
    return int(verdict!="LIVE_OWNED_COMPOSED_FLUSH_PASS")


if __name__ == "__main__":
    raise SystemExit(main())
